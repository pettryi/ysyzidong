import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import YAML from 'yaml';
import { slugify } from './utils.js';

export interface SourceConfigEntry {
  id: string;
  name: string;
  /** 依次尝试的地址列表（主地址在前，备用在后） */
  urls: string[];
  priority: number;
  enabled: boolean;
}

export interface AppOptions {
  groupBy: 'source' | 'type' | 'none';
  timeoutMs: number;
  retries: number;
  offlineFallback: boolean;
  maxDepth: number;
  maxNodes: number;
  maxChildrenPerRepo: number;
  /** 单个源的展开时间预算（毫秒）：多仓子仓多、子仓又慢时，防止整体构建被拖住 */
  sourceBudgetMs: number;
  keyConflict: 'rename' | 'drop' | 'keep';
  failOnError: boolean;
  userAgent: string;
  maxBytes: number;
  allowPrivate: boolean;
  intervalMs: number;
  /** 多仓里是否附带「全部合集」单项 */
  includeMerged: boolean;
  jarCheck: boolean;
  jarCheckLimit: number;
  /** 死 jar 自动换成一个仍可达、且 dex 里确实带该站点类的 jar */
  jarFix: boolean;
  /** 单次构建最多新建多少条 jar 类索引记录（控制首轮成本，0 = 不限） */
  jarFixLimit: number;
  /** jar 类索引缓存有效期（天），过期重新下载校验 */
  jarFixTtlDays: number;

  // —— 站点测活 ——
  probeEnabled: boolean;
  probeConcurrency: number;
  probeTimeoutMs: number;
  probeDepth: 'basic' | 'full';
  /** 0 = 全部测；>0 只测前 N 个（本地快速验证用） */
  probeLimit: number;
  probeRetryDead: number;
  probeRetryDelayMs: number;
  tlsDowngrade: boolean;
  /** 搜索兜底关键词：换词再判，避免单一词恰好空结果误杀 */
  probeKeywords: string[];
  /** 有效响应体最小长度（字节） */
  probeMinBody: number;
  /** 命中即判错误页的特征词 */
  invalidKeywords: string[];
  /** 命中即视为异常响应的关键词 */
  badKeywords: string[];
  /** 标准空结果（结构正常、列表为空）是否视为存活 */
  allowEmptyResult: boolean;
  /** 对拿到真视频的 http CMS 站，是否再走详情→取链→媒体轻量校验 */
  mediaVerify: boolean;
  /** 主订阅/精选仓准入的最低内容层级：vod=只认真视频，empty=放宽到空结果，any=不筛内容 */
  mainMinProbeKind: 'vod' | 'empty' | 'any';
  /** 全量合集是否保留未验证站（unverified/low）；false 则全量也按准入层级剔除 */
  fullKeepUnverified: boolean;
  /** 主订阅筛完低于该数量时，放宽内容门槛，避免误杀到空仓 */
  guardMinMainSites: number;
  /** 全量合集筛完低于该数量时熔断式放宽，避免产物空仓 */
  guardMinAllSites: number;
  /** 主订阅按速度/类型排序后最多保留 N 站；0 = 不限 */
  mainTopN: number;
  /** 每日精选：当日按 层级→速度 取前 N 站；0 = 不限 */
  dailyTopN: number;
  /** 每周高质量精选：准入过滤后按 稳定性→层级→速度→画质 取前 N 站；0 = 不限 */
  weeklyTopN: number;
  /** 成人站名称脱敏代号；留空则保留站名原样 */
  adultNameMask: string;
  /** 站名黑名单（命中即从产物剔除） */
  blacklistNames: string[];
  /** jar 类名黑名单（命中即剔除站点依赖的 jar） */
  blacklistJarClasses: string[];

  // —— 失败记忆与衰减 ——
  decayWatchDays: number;
  decayOutDays: number;
  decayPruneDays: number;
  breakerEnabled: boolean;
  /** 存活站点数比上次骤降超过该比例就熔断，不覆盖产物 */
  breakerDropRatio: number;

  // —— 治理 ——
  adultKeywords: string[];
  adultIncludeInMulti: boolean;
  mirrorTimeoutMs: number;
  ghproxy: string;
  jsdelivr: boolean;
  giteeMirror: string;
  jarUnifyPin: boolean;
  jarDropHttpNoPin: boolean;
}

export interface AppConfig {
  baseUrl: string;
  outputDir: string;
  cacheDir: string;
  options: AppOptions;
  sources: SourceConfigEntry[];
}

export const DEFAULT_OPTIONS: AppOptions = {
  groupBy: 'source',
  timeoutMs: 15000,
  retries: 2,
  offlineFallback: true,
  maxDepth: 3,
  maxNodes: 200,
  maxChildrenPerRepo: 60,
  sourceBudgetMs: 120000,
  keyConflict: 'rename',
  failOnError: false,
  userAgent: 'Mozilla/5.0',
  maxBytes: 4 * 1024 * 1024,
  allowPrivate: false,
  intervalMs: 300,
  includeMerged: true,
  jarCheck: true,
  jarCheckLimit: 80,
  jarFix: true,
  jarFixLimit: 120,
  jarFixTtlDays: 7,

  probeEnabled: true,
  probeConcurrency: 12,
  probeTimeoutMs: 6000,
  probeDepth: 'basic',
  probeLimit: 0,
  probeRetryDead: 1,
  probeRetryDelayMs: 800,
  tlsDowngrade: true,
  probeKeywords: ['电影', '热门', '新片'],
  probeMinBody: 20,
  invalidKeywords: [],
  badKeywords: [],
  allowEmptyResult: true,
  mediaVerify: true,
  mainMinProbeKind: 'vod',
  fullKeepUnverified: true,
  guardMinMainSites: 3,
  guardMinAllSites: 3,
  mainTopN: 0,
  dailyTopN: 60,
  weeklyTopN: 60,
  adultNameMask: '',
  blacklistNames: [],
  blacklistJarClasses: [],

  decayWatchDays: 3,
  decayOutDays: 7,
  decayPruneDays: 30,
  breakerEnabled: true,
  breakerDropRatio: 0.2,

  adultKeywords: [],
  adultIncludeInMulti: true,
  mirrorTimeoutMs: 2500,
  ghproxy: 'https://ghproxy.net/',
  jsdelivr: true,
  giteeMirror: '',
  jarUnifyPin: true,
  jarDropHttpNoPin: false,
};

interface RawSource {
  id?: unknown;
  name?: unknown;
  url?: unknown;
  urls?: unknown;
  priority?: unknown;
  enabled?: unknown;
}

function toUrlList(raw: RawSource): string[] {
  const list: string[] = [];
  if (typeof raw.url === 'string' && raw.url.trim()) list.push(raw.url.trim());
  if (Array.isArray(raw.urls)) {
    for (const item of raw.urls) {
      if (typeof item === 'string' && item.trim()) list.push(item.trim());
    }
  }
  return Array.from(new Set(list));
}

/** 读取并校验 sources.yaml */
export function loadAppConfig(cwd = process.cwd(), configPath?: string): AppConfig {
  const file = resolve(cwd, configPath ?? 'sources.yaml');
  if (!existsSync(file)) {
    throw new Error(`找不到配置文件：${file}`);
  }

  const raw = YAML.parse(readFileSync(file, 'utf-8')) as Record<string, unknown> | null;
  if (!raw || typeof raw !== 'object') throw new Error('配置文件为空或格式不对');

  const optionsIn = (raw.options ?? {}) as Partial<AppOptions>;
  const options: AppOptions = { ...DEFAULT_OPTIONS, ...cleanOptions(optionsIn) };

  const rawSources = Array.isArray(raw.sources) ? (raw.sources as RawSource[]) : [];
  const sources: SourceConfigEntry[] = [];
  const usedIds = new Set<string>();

  rawSources.forEach((entry, index) => {
    if (!entry || typeof entry !== 'object') return;
    const name = String(entry.name ?? '').trim() || `源${index + 1}`;
    const urls = toUrlList(entry);
    if (urls.length === 0) {
      throw new Error(`源「${name}」没有配置 url 或 urls`);
    }
    let id = String(entry.id ?? '').trim() || slugify(name, index);
    while (usedIds.has(id)) id = `${id}-2`;
    usedIds.add(id);

    sources.push({
      id,
      name,
      urls,
      priority: typeof entry.priority === 'number' ? entry.priority : 0,
      enabled: entry.enabled === undefined ? true : Boolean(entry.enabled),
    });
  });

  if (sources.length === 0) throw new Error('sources 列表为空，至少配置一个源');

  return {
    baseUrl: typeof raw.baseUrl === 'string' ? raw.baseUrl.trim() : '',
    outputDir: typeof raw.outputDir === 'string' ? raw.outputDir.trim() : 'dist',
    cacheDir: typeof raw.cacheDir === 'string' ? raw.cacheDir.trim() : '.cache',
    options,
    sources,
  };
}

function cleanOptions(input: Partial<AppOptions>): Partial<AppOptions> {
  const out: Partial<AppOptions> = {};
  for (const [key, value] of Object.entries(input)) {
    if (value === undefined || value === null) continue;
    (out as Record<string, unknown>)[key] = value;
  }
  return out;
}

/**
 * 多仓子仓地址前缀。
 * 优先级：显式配置 > --base-url > GITHUB_PAGES_URL > GITHUB_REPOSITORY 推导 > 空（相对地址）
 */
export function resolveBaseUrl(
  configured: string,
  env: Record<string, string | undefined> = process.env,
): { baseUrl: string; source: string } {
  if (configured) return { baseUrl: configured.replace(/\/+$/, ''), source: 'sources.yaml' };

  const pages = env.GITHUB_PAGES_URL?.trim();
  if (pages) return { baseUrl: pages.replace(/\/+$/, ''), source: 'GITHUB_PAGES_URL' };

  const repo = env.GITHUB_REPOSITORY?.trim();
  if (repo && repo.includes('/')) {
    const [owner, name] = repo.split('/');
    return {
      baseUrl: `https://${owner}.github.io/${name}`,
      source: 'GITHUB_REPOSITORY',
    };
  }

  return { baseUrl: '', source: '相对地址' };
}

/** 按 priority 降序、同优先级保持原顺序 */
export function sortSources(sources: SourceConfigEntry[]): SourceConfigEntry[] {
  return sources
    .map((source, index) => ({ source, index }))
    .sort((a, b) => b.source.priority - a.source.priority || a.index - b.index)
    .map((item) => item.source);
}
