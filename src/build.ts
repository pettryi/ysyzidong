import { existsSync } from 'node:fs';
import { join, resolve as resolvePath } from 'node:path';
import type { AppConfig, SourceConfigEntry } from './config.js';
import { loadAppConfig, resolveBaseUrl, sortSources } from './config.js';
import { createLoader, type FetchOptions } from './fetch.js';
import { resolveSource } from './resolve.js';
import type { ResolvedRepo, SiteConfig, SourceStatus } from './types.js';
import { absolutizeSpider, cleanSite, typeOf } from './normalize.js';
import type { SiteEntry } from './dedupe.js';
import { dedupeSites, ensureUniqueKeys } from './dedupe.js';
import { buildSingleConfig, mergeSections, type MergedSections } from './merge.js';
import { assignPerSiteJar, checkJars, collectJarUrls, voteSpider, type JarHealth } from './spider.js';
import { selfCheck, type SelfCheck } from './selfcheck.js';
import { HealthLedger } from './health.js';
import type { ArtifactEntry, ReportData } from './report.js';
import { buildPanel, buildReport } from './report.js';
import { ensureDir, publicUrl, readJson, resetDir, writeJson, writeJsonAtomic, writeText } from './output.js';
import { splitAdult, DEFAULT_ADULT_KEYWORDS } from './classify.js';
import { createProbeContext, probeSites, rankKey, type ProbeResult } from './probe.js';
import { SiteLedger, shouldDrop } from './sitestate.js';
import { governJars } from './jargovern.js';
import { matchesBlacklist, maskAdultName } from './blacklist.js';
import { dailyPick, weeklyPick } from './curate.js';
import type { SiteStateRecord } from './sitestate.js';
import {
  applyJarFix,
  jarFixTargets,
  loadJarIndex,
  planJarFix,
  refreshJarIndex,
  saveJarIndex,
  type JarReplacement,
} from './jarfix.js';
import { buildMirrorIndex, type MirrorEntry } from './mirrors.js';
import { siteProbeRef, urlFingerprint } from './urlkey.js';

export interface BuildOptions {
  cwd?: string;
  configPath?: string;
  baseUrl?: string;
  skipJarCheck?: boolean;
  /** 跳过测活（本地快速看合并结果用） */
  skipProbe?: boolean;
  log?: (message: string) => void;
}

export interface BuildResult {
  exitCode: number;
  data: ReportData;
  multiUrl: string;
  allUrl: string;
  reportFile: string;
}

interface PerSourceBundle {
  source: SourceConfigEntry;
  repos: ResolvedRepo[];
  entries: SiteEntry[];
  /** 仓内去重、补 key 后真正写进产物的站点 */
  written: SiteEntry[];
  sections: MergedSections;
  check: SelfCheck;
  file: string;
}

const TYPE_LABEL: Record<number, string> = {
  0: 'XML 接口',
  1: 'JSON 接口',
  3: '爬虫站点',
  4: '外链站点',
};

export async function build(options: BuildOptions = {}): Promise<BuildResult> {
  const cwd = options.cwd ?? process.cwd();
  const log = options.log ?? (() => {});
  const config: AppConfig = loadAppConfig(cwd, options.configPath);
  const baseResolved = resolveBaseUrl(options.baseUrl ?? config.baseUrl);
  const baseUrl = baseResolved.baseUrl;

  const distDir = resolvePath(cwd, config.outputDir);
  const cacheDir = resolvePath(cwd, config.cacheDir);
  const previous = readJson<{ sites?: SiteConfig[] }>(join(distDir, 'all.json'));
  // 熔断要跟「上一次真正的产物」比。CI 里 dist 每次都是干净的，
  // 所以以上一次构建留下的 .cache/status-previous.json 为准，dist 只作本地兜底。
  const previousStatus =
    readJson<{ totals?: { sites?: number; fullSites?: number } }>(join(cacheDir, 'status-previous.json')) ??
    readJson<{ totals?: { sites?: number; fullSites?: number } }>(join(distDir, 'status.json'));

  const fetchOptions: Partial<FetchOptions> = {
    timeoutMs: config.options.timeoutMs,
    retries: config.options.retries,
    userAgent: config.options.userAgent,
    maxBytes: config.options.maxBytes,
    allowPrivate: config.options.allowPrivate,
    cacheDir,
    offlineFallback: config.options.offlineFallback,
    intervalMs: config.options.intervalMs,
  };
  const loader = createLoader(fetchOptions, cwd);

  const warnings: string[] = [];
  const sources = sortSources(config.sources.filter((s) => s.enabled));
  const statuses: SourceStatus[] = [];
  const bundles: PerSourceBundle[] = [];
  const allRepos: ResolvedRepo[] = [];
  const globalEntries: SiteEntry[] = [];
  const repoSpiderByName = new Map<string, string>();
  const droppedReasons = new Map<string, number>();
  let order = 0;

  for (const source of sources) {
    const startedAt = Date.now();
    let repos: ResolvedRepo[] = [];
    let usedUrl: string | null = null;
    let errorText: string | null = null;

    for (const url of source.urls) {
      try {
        const result = await resolveSource({ id: source.id, name: source.name }, url, loader, {
          maxDepth: config.options.maxDepth,
          maxNodes: config.options.maxNodes,
          maxChildrenPerRepo: config.options.maxChildrenPerRepo,
          timeBudgetMs: config.options.sourceBudgetMs,
          warn: (message) => warnings.push(message),
        });

        for (const err of result.errors) {
          warnings.push(`「${source.name}」子仓解析失败 ${err.ref}：${err.error}`);
        }

        if (result.repos.length > 0) {
          repos = result.repos;
          usedUrl = url;
          break;
        }
        errorText = result.errors[0]?.error ?? '没有解析出任何可用配置';
        log(`  ${source.name}：${url} 未能解析出配置，尝试下一个地址`);
      } catch (err) {
        errorText = String((err as Error)?.message ?? err);
        log(`  ${source.name}：${url} 抓取失败（${errorText}），尝试下一个地址`);
      }
    }

    let cached = false;
    if (usedUrl) {
      try {
        const outcome = await loader(usedUrl);
        cached = outcome.via === 'cache';
        if (outcome.error) warnings.push(`「${source.name}」使用缓存：${outcome.error}`);
      } catch {
        /* 已成功解析过，这里失败不影响结果 */
      }
    }

    if (usedUrl && !/^https?:\/\//i.test(usedUrl)) {
      warnings.push(
        `「${source.name}」是本地文件，其中的相对 spider/jar 会按本机路径绝对化，部署到线上后不可用；正式使用请改成在线地址`,
      );
    }

    const entries: SiteEntry[] = [];
    for (const repo of repos) {
      const spider = absolutizeSpider(repo.config.spider, repo.origin);
      repoSpiderByName.set(repo.name, spider);

      for (const raw of repo.config.sites ?? []) {
        const cleaned = cleanSite(raw, {
          base: repo.origin,
          sourceId: source.id,
          sourceName: source.name,
          warnings,
        });
        if (!cleaned.item) {
          const reason = cleaned.reason ?? '未知原因';
          droppedReasons.set(reason, (droppedReasons.get(reason) ?? 0) + 1);
          continue;
        }
        entries.push({
          site: cleaned.item,
          repoName: repo.name,
          sourceId: source.id,
          order: order++,
          origin: repo.origin,
        });
      }
    }

    const status: SourceStatus = {
      id: source.id,
      name: source.name,
      ok: repos.length > 0,
      cached,
      usedUrl,
      triedUrls: source.urls.length,
      error: repos.length > 0 ? null : errorText,
      repos: repos.length,
      sites: entries.length,
      spider: repos.length > 0 ? absolutizeSpider(repos[0]!.config.spider, repos[0]!.origin) || null : null,
      elapsedMs: Date.now() - startedAt,
    };
    statuses.push(status);
    allRepos.push(...repos);
    globalEntries.push(...entries);

    if (entries.length > 0) {
      const ownDedupe = dedupeSites(entries);
      const ownVote = voteSpider(repos);
      const ownKeys = ensureUniqueKeys(ownDedupe.sites, config.options.keyConflict);
      const sections = mergeSections(repos, warnings);
      const singleConfig = buildSingleConfig(
        ownKeys.sites.map((e) => e.site),
        sections,
        { warningText: sourceWarningText(source.name) },
      );
      const file = join(distDir, 'site', `${source.id}.json`);
      const check = selfCheck(source.name, singleConfig);
      bundles.push({ source, repos, entries, written: ownKeys.sites, sections, check, file });

      log(
        `  ${source.name}：${repos.length} 个仓 / ${entries.length} 个站点` +
          (ownDedupe.mergedAway > 0 ? `（仓内去重 ${ownDedupe.mergedAway}）` : '') +
          (cached ? '（缓存）' : ''),
      );
    } else {
      log(`  ${source.name}：抓取失败${errorText ? `（${errorText}）` : ''}`);
    }
  }

  if (droppedReasons.size > 0) {
    const detail = Array.from(droppedReasons.entries())
      .sort((a, b) => b[1] - a[1])
      .map(([reason, count]) => `${reason}（${count} 个）`)
      .join('；');
    warnings.push(`清洗阶段丢弃了 ${Array.from(droppedReasons.values()).reduce((a, b) => a + b, 0)} 个站点：${detail}`);
  }

  // —— 全局去重 ——
  const globalDedupe = dedupeSites(globalEntries);
  const spiderDecision = voteSpider(allRepos);
  const jarAssign = assignPerSiteJar(globalDedupe.sites, repoSpiderByName, spiderDecision.winner);
  for (const note of jarAssign.notes) warnings.push(note);
  const uniqueKeys = ensureUniqueKeys(jarAssign.sites, config.options.keyConflict);
  const globalSections = mergeSections(allRepos, []);

  // —— jar 治理：md5 pin 预收集 / 统一 / 继承 ——
  const jarGovern = governJars(uniqueKeys.sites.map((e) => e.site), globalSections.spider, {
    unifyPin: config.options.jarUnifyPin,
    dropHttpNoPin: config.options.jarDropHttpNoPin,
  });
  for (const note of jarGovern.notes) warnings.push(note);
  const governedSites: SiteEntry[] = uniqueKeys.sites.map((entry, index) => ({
    ...entry,
    site: jarGovern.sites[index] ?? entry.site,
  }));
  const governedSpider = jarGovern.spider ?? globalSections.spider;

  // —— 黑名单剔除：站名 / jar 类名命中即不进任何产物 ——
  const blacklisted = governedSites.filter((e) =>
    matchesBlacklist(e.site, config.options.blacklistNames, config.options.blacklistJarClasses),
  );
  if (blacklisted.length > 0) {
    warnings.push(`按黑名单剔除 ${blacklisted.length} 个站点`);
    log(`  黑名单剔除 ${blacklisted.length} 个站点`);
  }
  const keptSites = governedSites.filter(
    (e) => !matchesBlacklist(e.site, config.options.blacklistNames, config.options.blacklistJarClasses),
  );

  // —— 成人站分流 ——
  const adultKeywords = config.options.adultKeywords.length > 0 ? config.options.adultKeywords : DEFAULT_ADULT_KEYWORDS;
  const split = splitAdult(keptSites, adultKeywords);
  if (split.adult.length > 0) {
    log(`  识别到 ${split.adult.length} 个成人站，单独出仓`);
  }

  // —— 站点测活 ——
  const ledger = SiteLedger.load(join(cacheDir, 'site-state.json'), {
    watchDays: config.options.decayWatchDays,
    outDays: config.options.decayOutDays,
    pruneDays: config.options.decayPruneDays,
  });

  const probeResults = new Map<string, ProbeResult>();
  const fingerprintByKey = new Map<string, string>();
  const ctx = createProbeContext({
    timeoutMs: config.options.probeTimeoutMs,
    depth: config.options.probeDepth,
    retryDead: config.options.probeRetryDead,
    retryDelayMs: config.options.probeRetryDelayMs,
    tlsDowngrade: config.options.tlsDowngrade,
    allowPrivate: config.options.allowPrivate,
    keywords: config.options.probeKeywords,
    minBody: config.options.probeMinBody,
    invalidKeywords: config.options.invalidKeywords,
    badKeywords: config.options.badKeywords,
    allowEmptyResult: config.options.allowEmptyResult,
    mediaVerify: config.options.mediaVerify,
  });

  let probed = 0;
  if (config.options.probeEnabled && !options.skipProbe) {
    const all = [...split.normal, ...split.adult];
    const limited = config.options.probeLimit > 0 ? all.slice(0, config.options.probeLimit) : all;
    const items = limited.map((entry) => {
      const key = String(entry.site.key ?? '');
      fingerprintByKey.set(key, urlFingerprint(siteProbeRef(entry.site) || String(entry.site.name ?? '')));
      // origin 是「这个站从哪个配置源来的」，spider 站的 ext 常写相对路径，要靠它拼绝对地址
      return { key, site: entry.site, origin: entry.origin };
    });

    log(`  开始测活 ${items.length} 个站点（并发 ${config.options.probeConcurrency}，深度 ${config.options.probeDepth}）...`);
    const startedAt = Date.now();
    const results = await probeSites(items, ctx, config.options.probeConcurrency, (done, total) => {
      if (done % 500 === 0 || done === total) log(`    测活进度 ${done}/${total}`);
    });
    for (const [key, result] of results) {
      probeResults.set(key, result);
      ledger.apply(fingerprintByKey.get(key) ?? key, result.state, result.reason);
    }
    probed = results.size;
    log(`  测活完成，用时 ${Math.round((Date.now() - startedAt) / 1000)}s`);
  }

  const recordOf = (entry: SiteEntry) => {
    const key = String(entry.site.key ?? '');
    return ledger.get(fingerprintByKey.get(key) ?? key);
  };
  const resultOf = (entry: SiteEntry): ProbeResult | undefined =>
    probeResults.get(String(entry.site.key ?? ''));

  /** 账本衰减/连续失败口径下是否剔除（与内容门槛无关） */
  const ledgerDrop = (entry: SiteEntry, scope: 'main' | 'full'): boolean => {
    const result = resultOf(entry);
    if (!result) return false;
    return shouldDrop(result.state, recordOf(entry), scope);
  };

  /** 内容准入：达到配置的最低层级才允许进主订阅/精选 */
  const admitsContent = (entry: SiteEntry): boolean => {
    const result = resultOf(entry);
    const min = config.options.mainMinProbeKind;
    if (!result || min === 'any') return true;
    if (min === 'empty') return result.probeKind !== 'fail' && result.probeKind !== 'spider';
    return result.probeKind === 'vod';
  };

  const byRank = (a: SiteEntry, b: SiteEntry): number => {
    const ra = probeResults.get(String(a.site.key ?? ''));
    const rb = probeResults.get(String(b.site.key ?? ''));
    const ka = rankKey(ra ?? { probeKind: 'fail', latencyMs: 0 });
    const kb = rankKey(rb ?? { probeKind: 'fail', latencyMs: 0 });
    return ka[0] - kb[0] || ka[1] - kb[1] || ka[2] - kb[2];
  };

  // 主订阅：账本剔除 + 内容准入；筛完低于保底数量时放宽内容门槛，避免空仓
  let mainSites = split.normal.filter((e) => !ledgerDrop(e, 'main') && admitsContent(e));
  if (mainSites.length < config.options.guardMinMainSites) {
    mainSites = split.normal.filter((e) => !ledgerDrop(e, 'main'));
  }

  // 全量合集：默认保留未验证站并排在最后；关闭 fullKeepUnverified 时同样按内容准入
  let fullSites = split.normal.filter((e) => !ledgerDrop(e, 'full'));
  if (!config.options.fullKeepUnverified) {
    const strict = fullSites.filter((e) => admitsContent(e));
    if (strict.length >= config.options.guardMinAllSites) fullSites = strict;
  }
  fullSites = fullSites.sort(byRank);

  const adultSites = split.adult.filter((entry) => !ledgerDrop(entry, 'full'));

  // 主订阅：按「内容层级 → 响应耗时」排序，取 Top N（0 = 不限），快速线路优先
  mainSites = mainSites.sort(byRank);
  if (config.options.mainTopN > 0) mainSites = mainSites.slice(0, config.options.mainTopN);

  // 成人站名脱敏：代号非空时，真实站名不写进产物
  if (config.options.adultNameMask) {
    for (const entry of adultSites) maskAdultName(entry.site, config.options.adultNameMask);
  }

  const livenessStats = (() => {
    const values = Array.from(probeResults.values());
    return {
      probed,
      alive: values.filter((r) => r.state === 'alive').length,
      dead: values.filter((r) => r.state === 'dead').length,
      uncertain: values.filter((r) => r.state === 'uncertain').length,
      empty: values.filter((r) => Boolean(r.empty)).length,
      unresolved: values.filter((r) => Boolean(r.unresolved)).length,
      reconstructed: values.filter((r) => Boolean(r.reconstructed)).length,
      mediaOk: values.filter((r) => r.media === 'ok').length,
      mediaFail: values.filter((r) => r.media === 'fail').length,
      confidence: {
        verified: values.filter((r) => r.confidence === 'verified').length,
        usable: values.filter((r) => r.confidence === 'usable').length,
        low: values.filter((r) => r.confidence === 'low').length,
        unverified: values.filter((r) => r.confidence === 'unverified').length,
      },
      qualityTiers: values.reduce<Record<string, number>>((acc, r) => {
        if (r.qualityTier) acc[r.qualityTier] = (acc[r.qualityTier] ?? 0) + 1;
        return acc;
      }, {}),
    };
  })();

  const decayStats = ledger.stats();
  const pruned = ledger.prune();
  if (pruned > 0) log(`  账本清理掉 ${pruned} 条超期记录`);
  ledger.save();

  // —— 回归熔断：站点数骤降时不覆盖已有产物 ——
  const previousFull = previousStatus?.totals?.fullSites ?? previousStatus?.totals?.sites ?? 0;
  const dropRatio = previousFull > 0 ? 1 - fullSites.length / previousFull : 0;
  const breakerTripped =
    config.options.breakerEnabled && previousFull > 20 && dropRatio > config.options.breakerDropRatio;

  if (breakerTripped) {
    const message =
      `站点数从 ${previousFull} 降到 ${fullSites.length}（-${Math.round(dropRatio * 100)}%），` +
      `超过熔断阈值 ${Math.round(config.options.breakerDropRatio * 100)}%：已保留旧订阅，只写状态`;
    warnings.push(message);
    log(`  ${message}`);

    writeJsonAtomic(join(distDir, 'status.json'), {
      generatedAt: new Date().toISOString(),
      baseUrl,
      baseUrlSource: baseResolved.source,
      breaker: {
        tripped: true,
        previous: previousFull,
        current: fullSites.length,
        dropRatio: Number(dropRatio.toFixed(4)),
        threshold: config.options.breakerDropRatio,
        reason: message,
      },
      liveness: livenessStats,
      decay: decayStats,
      tlsDowngraded: ctx.audit,
      sources: statuses,
      warnings,
      totals: {
        sources: statuses.length,
        okSources: statuses.filter((s) => s.ok).length,
        sites: previousFull,
        fullSites: previousFull,
      },
    });

    return {
      exitCode: 0,
      data: {
        generatedAt: new Date().toISOString(),
        baseUrl,
        baseUrlSource: baseResolved.source,
        sources: statuses,
        checks: [],
        totals: {
          sources: statuses.length,
          okSources: statuses.filter((s) => s.ok).length,
          cachedSources: statuses.filter((s) => s.cached).length,
          repos: allRepos.length,
          rawSites: globalEntries.length,
          sites: previousFull,
          mergedAway: globalDedupe.mergedAway,
          lives: globalSections.lives.length,
          parses: globalSections.parses.length,
          jars: 0,
          jarDead: 0,
        },
        groups: globalDedupe.groups,
        conflicts: globalDedupe.conflicts,
        renamed: uniqueKeys.renamed,
        warnings,
        prunable: [],
        artifacts: {
          multi: { name: '多仓订阅', file: join(distDir, 'multi.json'), url: publicUrl(baseUrl, 'multi.json'), sites: previousFull },
          all: { name: '全部合集', file: join(distDir, 'all.json'), url: publicUrl(baseUrl, 'all.json'), sites: previousFull },
          perSource: [],
        },
      },
      multiUrl: publicUrl(baseUrl, 'multi.json'),
      allUrl: publicUrl(baseUrl, 'all.json'),
      reportFile: join(distDir, 'report.md'),
    };
  }

  // —— jar 可达性 ——
  let jarHealth: Map<string, JarHealth> | undefined;
  const jarUrls = collectJarUrls(
    fullSites.map((e) => e.site),
    governedSpider,
  );
  const httpJars = jarUrls.filter((url) => /^https?:\/\//i.test(url));
  if (config.options.jarCheck && !options.skipJarCheck && httpJars.length > 0) {
    const limited = httpJars.slice(0, config.options.jarCheckLimit);
    log(`  检查 ${limited.length} 个 jar 可达性...`);
    jarHealth = await checkJars(limited, { concurrency: 8 });
    const dead = Array.from(jarHealth.values()).filter((j) => !j.ok);
    if (dead.length > 0) {
      warnings.push(`${dead.length} 个 jar 不可达（站点未删除，仅提示）：${dead.slice(0, 3).map((j) => j.url).join('、')}`);
    }
  }

  // 自洽性要在「补 per-site jar 之前」评估，否则指标会被自己的补写行为掩盖
  const allCheck = selfCheck(
    '全部合集',
    buildSingleConfig(globalDedupe.sites.map((e) => e.site), globalSections),
    jarHealth,
  );
  const checks: SelfCheck[] = bundles.map((b) => b.check);
  checks.push(allCheck);

  // —— 死 jar 修复：不可达的 jar 换成一个仍可达、且 dex 里真带该站点类的 jar ——
  // 只动下载不到的目标；能下载的一律保持原样，避免给正常站点平白多一个失败点。
  let jarFix:
    | { enabled: boolean; replaced: number; unresolved: number; alive: number; dead: number; indexKnown: number; fetched: number }
    | undefined;
  const jarFixDetails: JarReplacement[] = [];
  if (config.options.jarFix && httpJars.length > 0) {
    const indexFile = join(cacheDir, 'jar-classes.json');
    const jarIndex = loadJarIndex(indexFile);
    const refresh = await refreshJarIndex(httpJars, jarIndex, {
      ttlDays: config.options.jarFixTtlDays,
      budget: config.options.jarFixLimit,
      onProgress: (done, total) => {
        if (done % 20 === 0 || done === total) log(`    jar 类索引 ${done}/${total}`);
      },
    });
    saveJarIndex(indexFile, jarIndex);

    const targets = jarFixTargets([...fullSites, ...adultSites].map((e) => e.site));
    const plan = planJarFix(targets, jarIndex);
    const byKey = new Map(plan.replacements.map((r) => [r.key, r]));
    const fixArray = (entries: SiteEntry[]): void => {
      for (const entry of entries) {
        const hit = byKey.get(String(entry.site.key ?? entry.site.name ?? ''));
        if (hit) entry.site = applyJarFix(entry.site, hit);
      }
    };
    fixArray(mainSites);
    fixArray(fullSites);
    fixArray(adultSites);

    jarFix = {
      enabled: true,
      replaced: plan.replacements.length,
      unresolved: plan.unresolved.length,
      alive: plan.alive,
      dead: plan.dead,
      indexKnown: Object.keys(jarIndex.entries).length,
      fetched: refresh.fetched,
    };
    jarFixDetails.push(...plan.replacements);
    if (plan.replacements.length > 0) {
      warnings.push(`把 ${plan.replacements.length} 个站点依赖的死 jar 换成了可用 jar（按 dex 类名匹配，原地址不可达）`);
    }
    if (plan.unresolved.length > 0) {
      warnings.push(`${plan.unresolved.length} 个站点依赖的 jar 不可达且找不到含同类名的替代 jar，保持原样`);
    }
    log(
      `  jar 修复：可达 ${plan.alive} 个 / 死 ${plan.dead} 个，替换 ${plan.replacements.length} 处，无解 ${plan.unresolved.length} 处`,
    );
  }

  // —— 产物（原子写） ——
  resetDir(distDir);
  ensureDir(join(distDir, 'site'));

  const atomicFailures: string[] = [];
  const atomicWrite = (file: string, data: unknown, expect?: (parsed: unknown) => string | null): void => {
    const result = writeJsonAtomic(file, data, expect);
    if (!result.ok) {
      atomicFailures.push(`${file}：${result.error}${result.rolledBack ? '（已回滚）' : ''}`);
    }
  };
  const expectSites = (parsed: unknown): string | null => {
    const obj = parsed as { sites?: unknown };
    return Array.isArray(obj.sites) ? null : '缺少 sites 数组';
  };

  const mainBySource = new Map<string, SiteEntry[]>();
  for (const entry of mainSites) {
    const list = mainBySource.get(entry.sourceId) ?? [];
    list.push(entry);
    mainBySource.set(entry.sourceId, list);
  }

  const allFile = join(distDir, 'all.json');
  atomicWrite(
    allFile,
    buildSingleConfig(fullSites.map((e) => e.site), { ...globalSections, spider: governedSpider }, {
      warningText:
        '本配置由多个公开源自动聚合，仅供学习交流；播放异常优先改用多仓里的单个源（自洽单仓更稳）',
    }),
    expectSites,
  );

  for (const bundle of bundles) {
    const sites = mainBySource.get(bundle.source.id) ?? [];
    if (sites.length === 0) continue;
    atomicWrite(
      bundle.file,
      buildSingleConfig(sites.map((e) => e.site), { ...bundle.sections, spider: governedSpider }, {
        warningText: sourceWarningText(bundle.source.name),
      }),
      expectSites,
    );
  }

  const groupArtifacts: ArtifactEntry[] = [];

  if (config.options.groupBy === 'source') {
    for (const bundle of bundles) {
      const sites = mainBySource.get(bundle.source.id) ?? [];
      if (sites.length === 0) continue;
      groupArtifacts.push({
        name: bundle.source.name,
        file: bundle.file,
        url: publicUrl(baseUrl, `site/${bundle.source.id}.json`),
        sites: sites.length,
        verdict: bundle.check.verdict,
      });
    }
  } else if (config.options.groupBy === 'type') {
    const byType = new Map<number, SiteEntry[]>();
    for (const entry of mainSites) {
      const type = typeOf(entry.site);
      const list = byType.get(type) ?? [];
      list.push(entry);
      byType.set(type, list);
    }
    for (const [type, list] of Array.from(byType.entries()).sort((a, b) => a[0] - b[0])) {
      const file = join(distDir, 'merged', `type-${type}.json`);
      atomicWrite(file, buildSingleConfig(list.map((e) => e.site), globalSections, {
        warningText: sourceWarningText(`${TYPE_LABEL[type] ?? `type ${type}`}`),
      }), expectSites);
      groupArtifacts.push({
        name: TYPE_LABEL[type] ?? `type ${type}`,
        file,
        url: publicUrl(baseUrl, `merged/type-${type}.json`),
        sites: list.length,
      });
    }
  }

  // —— 成人站独立单仓 ——
  const adultFile = join(distDir, 'adult.json');
  const adultArtifact: ArtifactEntry | undefined =
    adultSites.length > 0
      ? { name: '成人专区', file: adultFile, url: publicUrl(baseUrl, 'adult.json'), sites: adultSites.length }
      : undefined;
  if (adultArtifact) {
    atomicWrite(
      adultFile,
      buildSingleConfig(adultSites.map((e) => e.site), { ...globalSections, spider: governedSpider }, {
        warningText: '成人内容独立订阅，仅供个人学习；请自行确认所在地法律法规',
      }),
      expectSites,
    );
  }

  // —— 精选仓：每日 TopN（层级→速度）、每周高质量 TopN（稳定性→层级→速度→画质） ——
  const ledgerByKey = new Map<string, SiteStateRecord | undefined>();
  for (const entry of fullSites) {
    const key = String(entry.site.key ?? '');
    const fp = fingerprintByKey.get(key) ?? key;
    ledgerByKey.set(key, ledger.get(fp));
  }
  const dailyList = dailyPick(fullSites, probeResults, config.options.dailyTopN);
  const weeklyList = weeklyPick(fullSites, probeResults, ledgerByKey, config.options.weeklyTopN);

  const curatedArtifacts: ArtifactEntry[] = [];
  const dailyFile = join(distDir, 'daily.json');
  atomicWrite(
    dailyFile,
    buildSingleConfig(dailyList.map((e) => e.site), { ...globalSections, spider: governedSpider }, {
      warningText: sourceWarningText('每日60站精选'),
    }),
    expectSites,
  );
  curatedArtifacts.push({
    name: '每日60站精选',
    file: dailyFile,
    url: publicUrl(baseUrl, 'daily.json'),
    sites: dailyList.length,
  });
  const weeklyFile = join(distDir, 'weekly.json');
  atomicWrite(
    weeklyFile,
    buildSingleConfig(weeklyList.map((e) => e.site), { ...globalSections, spider: governedSpider }, {
      warningText: sourceWarningText('每周60站高质量精选'),
    }),
    expectSites,
  );
  curatedArtifacts.push({
    name: '每周60站高质量精选',
    file: weeklyFile,
    url: publicUrl(baseUrl, 'weekly.json'),
    sites: weeklyList.length,
  });

  const liveConfig = buildSingleConfig([], {
    ...globalSections,
    spider: governedSpider,
    lives: globalSections.lives,
  } as MergedSections, { warningText: sourceWarningText('直播') });
  const liveFile = join(distDir, 'live.json');
  const liveArtifact: ArtifactEntry | undefined =
    globalSections.lives.length > 0
      ? { name: '直播', file: liveFile, url: publicUrl(baseUrl, 'live.json'), sites: globalSections.lives.length }
      : undefined;
  if (liveArtifact) writeJson(liveFile, liveConfig);

  const multiUrls: { name: string; url: string }[] = [];
  const allArtifact: ArtifactEntry = {
    name: '全部合集',
    file: allFile,
    url: publicUrl(baseUrl, 'all.json'),
    sites: fullSites.length,
    verdict: allCheck.verdict,
  };

  if (config.options.includeMerged) {
    multiUrls.push({ name: '全部合集', url: allArtifact.url });
  }
  for (const artifact of groupArtifacts) multiUrls.push({ name: artifact.name, url: artifact.url });
  if (liveArtifact) multiUrls.push({ name: liveArtifact.name, url: liveArtifact.url });
  if (adultArtifact && config.options.adultIncludeInMulti) multiUrls.push({ name: adultArtifact.name, url: adultArtifact.url });
  for (const c of curatedArtifacts) multiUrls.push({ name: c.name, url: c.url });

  if (multiUrls.length === 0) {
    multiUrls.push({ name: '全部合集', url: allArtifact.url });
  }

  const multiFile = join(distDir, 'multi.json');
  atomicWrite(multiFile, { urls: multiUrls }, (parsed) => {
    const obj = parsed as { urls?: unknown };
    return Array.isArray(obj.urls) && obj.urls.length > 0 ? null : 'urls 为空';
  });
  writeText(join(distDir, '.nojekyll'), '');

  // —— 多通道候选索引 ——
  let mirrors: MirrorEntry[] = [];
  const repoSlug = (process.env.GITHUB_REPOSITORY ?? '').trim();
  if (repoSlug.includes('/')) {
    const parts = repoSlug.split('/');
    const owner = parts[0] ?? '';
    const repo = parts[1] ?? '';
    const branch = (process.env.GITHUB_REF_NAME ?? 'gh-pages').trim() || 'gh-pages';
    const artifactsForMirror = [
      { artifact: 'multi', path: 'multi.json' },
      { artifact: 'all', path: 'all.json' },
      ...(adultArtifact ? [{ artifact: 'adult', path: 'adult.json' }] : []),
      ...(liveArtifact ? [{ artifact: 'live', path: 'live.json' }] : []),
      ...groupArtifacts.map((a) => ({ artifact: a.name, path: `site/${a.file.split(/[\\/]/).pop() ?? ''}` })),
    ];
    log(`  探测 ${artifactsForMirror.length} 个产物的多通道可达性...`);
    mirrors = await buildMirrorIndex(artifactsForMirror, {
      owner,
      repo,
      branch,
      timeoutMs: config.options.mirrorTimeoutMs,
      ghproxy: config.options.ghproxy,
      jsdelivr: config.options.jsdelivr,
      gitee: config.options.giteeMirror || undefined,
    });
    atomicWrite(join(distDir, 'mirrors.json'), { generatedAt: new Date().toISOString(), entries: mirrors });
  }

  // —— 状态 / 报告 ——
  const okCount = statuses.filter((s) => s.ok).length;
  const statusFile = join(distDir, 'status.json');
  atomicWrite(statusFile, {
    generatedAt: new Date().toISOString(),
    baseUrl,
    baseUrlSource: baseResolved.source,
    totals: {
      sources: statuses.length,
      okSources: okCount,
      sites: mainSites.length,
      fullSites: fullSites.length,
      adultSites: adultSites.length,
      rawSites: globalEntries.length,
    },
    liveness: livenessStats,
    decay: decayStats,
    breaker: { tripped: false, previous: previousFull, current: fullSites.length, threshold: config.options.breakerDropRatio },
    tlsDowngraded: ctx.audit,
    adult: adultArtifact ? { file: 'adult.json', url: adultArtifact.url, count: adultSites.length } : null,
    curated: curatedArtifacts.map((c) => ({ name: c.name, url: c.url, count: c.sites })),
    jars: {
      total: jarUrls.length,
      dead: jarHealth ? Array.from(jarHealth.values()).filter((j) => !j.ok).length : 0,
      pinned: jarGovern.pinned,
      dropped: jarGovern.dropped,
      fix: jarFix ?? { enabled: false },
      fixedSites: jarFixDetails.length,
      fixedSamples: jarFixDetails.slice(0, 8).map((r) => ({
        name: r.name,
        api: r.api,
        cls: r.cls,
        from: r.from,
        to: r.to,
      })),
    },
    mirrors,
    sources: statuses,
    artifacts: { multi: publicUrl(baseUrl, 'multi.json'), all: allArtifact.url },
    warnings,
  });

  // 把本次 totals 落到 .cache，供下一次构建做熔断比较（CI 里 dist 不参与提交）
  writeJson(join(cacheDir, 'status-previous.json'), {
    generatedAt: new Date().toISOString(),
    totals: {
      sites: mainSites.length,
      fullSites: fullSites.length,
      adultSites: adultSites.length,
    },
  });

  writeJson(join(distDir, 'shield.json'), {
    schemaVersion: 1,
    label: '订阅源',
    message: `${okCount}/${statuses.length} 可用`,
    color: okCount === 0 ? 'red' : okCount < statuses.length ? 'orange' : 'green',
  });

  // —— 数据源健康账本 ——
  const sourceLedger = HealthLedger.load(join(cacheDir, 'health.json'));
  for (const status of statuses) {
    sourceLedger.record(status.id, status.ok, {
      via: status.cached ? 'cache' : 'network',
      error: status.error ?? undefined,
    });
  }
  sourceLedger.save();

  // —— 差异 ——
  const prevKeys = new Set((previous?.sites ?? []).map((s) => String(s.key ?? '')).filter(Boolean));
  const nextKeys = new Map(fullSites.map((e) => [String(e.site.key ?? ''), String(e.site.name ?? '')]));
  const diff = previous
    ? {
        added: Array.from(nextKeys.entries())
          .filter(([key]) => key && !prevKeys.has(key))
          .map(([, name]) => name),
        removed: Array.from(prevKeys)
          .filter((key) => key && !nextKeys.has(key))
          .map((key) => key),
      }
    : undefined;

  const data: ReportData = {
    generatedAt: new Date().toISOString(),
    baseUrl,
    baseUrlSource: baseResolved.source,
    sources: statuses,
    checks,
    totals: {
      sources: statuses.length,
      okSources: okCount,
      cachedSources: statuses.filter((s) => s.cached).length,
      repos: allRepos.length,
      rawSites: globalEntries.length,
      sites: fullSites.length,
      mergedAway: globalDedupe.mergedAway,
      lives: globalSections.lives.length,
      parses: globalSections.parses.length,
      jars: jarUrls.length,
      jarDead: jarHealth ? Array.from(jarHealth.values()).filter((j) => !j.ok).length : 0,
    },
    groups: globalDedupe.groups,
    conflicts: globalDedupe.conflicts,
    renamed: uniqueKeys.renamed,
    warnings,
    prunable: sourceLedger.prunable(3),
    diff,
    artifacts: {
      multi: { name: '多仓订阅', file: multiFile, url: publicUrl(baseUrl, 'multi.json'), sites: mainSites.length },
      all: allArtifact,
      live: liveArtifact,
      perSource: groupArtifacts,
    },
  };

  if (baseUrl === '') {
    data.warnings.unshift(
      '未配置 baseUrl / GITHUB_PAGES_URL：多仓子仓地址输出为相对地址，部分客户端无法解析，建议在 sources.yaml 里显式指定 baseUrl',
    );
  }
  if (atomicFailures.length > 0) {
    data.warnings.push(`原子写失败 ${atomicFailures.length} 个文件：${atomicFailures.slice(0, 3).join('；')}`);
  }

  const reportFile = join(distDir, 'report.md');
  const extraSection = [
    '',
    '## 站点测活',
    '',
    `- 探测 ${livenessStats.probed} 个：alive ${livenessStats.alive} / dead ${livenessStats.dead} / uncertain ${livenessStats.uncertain}`,
    `- 其中无法探测 ${livenessStats.unresolved} 个（spider 站 ext 里没有地址，按 uncertain 保留，不误杀）`,
    `- 可探测站点 ${livenessStats.probed - livenessStats.unresolved} 个，alive 率 ${
      livenessStats.probed - livenessStats.unresolved > 0
        ? `${Math.round((livenessStats.alive / (livenessStats.probed - livenessStats.unresolved)) * 100)}%`
        : '—'
    }`,
    `- 空结果 ${livenessStats.empty} 个（活着但没数据，未剔除）`,
    `- spider 站还原真实 API 探测 ${livenessStats.reconstructed} 个`,
    config.options.mediaVerify
      ? `- 媒体探测：可拉流 ${livenessStats.mediaOk} / 取不到 ${livenessStats.mediaFail}`
      : '- 媒体探测：本次未开启（mediaVerify=false）',
    '',
    '## 衰减与熔断',
    '',
    `- 账本跟踪 ${decayStats.tracked} 个站点：watch ${decayStats.watch} / out ${decayStats.out} / 回捞 ${decayStats.recovered}`,
    `- 熔断：未触发（上次 ${previousFull} → 本次 ${fullSites.length}，阈值 ${Math.round(config.options.breakerDropRatio * 100)}%）`,
    '',
    '## TLS 审计',
    '',
    ctx.audit.length === 0 ? '- 无 TLS 降级' : ctx.audit.map((a) => `- ${a.host}：${a.error}`).join('\n'),
    '',
  ].join('\n');

  writeText(reportFile, buildReport(data) + extraSection);
  writeText(join(distDir, 'index.html'), buildPanel(data));

  let exitCode = 0;
  if (okCount === 0) exitCode = 1;
  else if (config.options.failOnError && statuses.some((s) => !s.ok)) exitCode = 1;

  return {
    exitCode,
    data,
    multiUrl: publicUrl(baseUrl, 'multi.json'),
    allUrl: allArtifact.url,
    reportFile,
  };
}

function sourceWarningText(name: string): string {
  return `本配置由「${name}」等公开源自动聚合，仅供学习交流，请勿商用；版权归原作者所有`;
}

export { TYPE_LABEL };
export const __internal = { existsSync };
