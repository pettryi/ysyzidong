import type {
  IjkConfig,
  LiveConfig,
  ParseConfig,
  ResolvedRepo,
  SingleConfig,
  SiteConfig,
} from './types.js';
import { absolutizeSpider, cleanIjk, cleanLive, cleanParse } from './normalize.js';
import { isMissing, normalizeApi, stableStringify, truncate } from './utils.js';

export interface MergedSections {
  spider: string;
  logo?: string;
  wallpaper?: string;
  flags: unknown[];
  parses: ParseConfig[];
  lives: LiveConfig[];
  ijk: IjkConfig[];
  ads: unknown[];
  rules: unknown[];
  hosts: unknown[];
  doh: unknown[];
  headers: unknown[];
  proxy: unknown[];
  danmaku?: string;
  warnings: string[];
}

function dedupeKeepOrder<T>(
  items: T[],
  fpOf: (item: T) => string,
  onConflict?: (kept: T, dropped: T) => void,
): T[] {
  const seen = new Map<string, T>();
  const out: T[] = [];

  for (const item of items) {
    const fp = fpOf(item);
    if (!fp) {
      out.push(item);
      continue;
    }
    const hit = seen.get(fp);
    if (hit) {
      onConflict?.(hit, item);
      continue;
    }
    seen.set(fp, item);
    out.push(item);
  }

  return out;
}

function stringFp(item: unknown): string {
  if (typeof item === 'string') return item.trim();
  if (item && typeof item === 'object') return stableStringify(item);
  return String(item ?? '');
}

/**
 * 合并各源的「非站点」配置段。
 * 列表类字段按各自最稳的键去重：parses 用 url+type，lives 用 url，ijk 用 group+type+url。
 */
export function mergeSections(repos: ResolvedRepo[], warnings: string[]): MergedSections {
  const parses: ParseConfig[] = [];
  const lives: LiveConfig[] = [];
  const ijk: IjkConfig[] = [];
  const flags: unknown[] = [];
  const ads: unknown[] = [];
  const rules: unknown[] = [];
  const hosts: unknown[] = [];
  const doh: unknown[] = [];
  const headers: unknown[] = [];
  const proxy: unknown[] = [];
  let danmaku: string | undefined;

  let spider = '';
  let logo: string | undefined;
  let wallpaper: string | undefined;
  const spiderSources: string[] = [];

  for (const repo of repos) {
    const config = repo.config;
    const base = repo.origin;

    if (!isMissing(config.spider)) {
      const value = absolutizeSpider(config.spider, base);
      if (value) {
        if (!spider) spider = value;
        spiderSources.push(`${repo.name}: ${truncate(value, 60)}`);
      }
    }

    if (!logo && typeof config.logo === 'string' && config.logo.trim()) {
      logo = config.logo.trim();
    }
    if (!wallpaper && typeof config.wallpaper === 'string' && config.wallpaper.trim()) {
      wallpaper = config.wallpaper.trim();
    }

    for (const raw of config.parses ?? []) {
      const cleaned = cleanParse(raw);
      if (cleaned.item) parses.push(cleaned.item);
      else warnings.push(`「${repo.name}」的解析配置被丢弃：${cleaned.reason}`);
    }

    for (const raw of config.lives ?? []) {
      const cleaned = cleanLive(raw, { base, sourceId: repo.sourceId, sourceName: repo.name, warnings });
      if (cleaned.item) lives.push(cleaned.item);
      else warnings.push(`「${repo.name}」的直播源被丢弃：${cleaned.reason}`);
    }

    for (const raw of config.ijk ?? []) {
      const cleaned = cleanIjk(raw);
      if (cleaned.item) ijk.push(cleaned.item);
      else warnings.push(`「${repo.name}」的ijk配置被丢弃：${cleaned.reason}`);
    }

    if (Array.isArray(config.flags)) flags.push(...config.flags);
    if (Array.isArray(config.ads)) ads.push(...config.ads);
    if (Array.isArray(config.rules)) rules.push(...config.rules);
    if (Array.isArray(config.hosts)) hosts.push(...config.hosts);
    if (Array.isArray(config.doh)) doh.push(...config.doh);
    if (Array.isArray(config.headers)) headers.push(...config.headers);
    if (Array.isArray(config.proxy)) proxy.push(...config.proxy);
    if (!danmaku && typeof config.danmaku === 'string' && config.danmaku.trim()) {
      danmaku = config.danmaku.trim();
    }
  }

  if (spiderSources.length > 1) {
    warnings.push(`多个源声明了不同的全局 spider，已按优先级取第一个：${spiderSources.join(' | ')}`);
  }

  return {
    spider,
    logo,
    wallpaper,
    flags: dedupeKeepOrder(flags, stringFp),
    parses: dedupeKeepOrder(parses, (p) => `${p.type ?? ''}|${normalizeApi(p.url ?? '')}`),
    lives: dedupeKeepOrder(lives, (l) => normalizeApi(l.url ?? '') || String(l.name ?? '').trim()),
    ijk: dedupeKeepOrder(ijk, (i) => `${i.group ?? ''}|${i.type ?? ''}|${normalizeApi(i.url ?? '')}`),
    ads: dedupeKeepOrder(ads, stringFp),
    rules: dedupeKeepOrder(rules, (r) => {
      const host = (r as { host?: string } | null)?.host;
      return host ? `host:${host}` : stringFp(r);
    }),
    hosts: dedupeKeepOrder(hosts, stringFp),
    doh: dedupeKeepOrder(doh, stringFp),
    headers: dedupeKeepOrder(headers, stringFp),
    proxy: dedupeKeepOrder(proxy, stringFp),
    danmaku,
    warnings,
  };
}

/** 组装一个合法的单仓配置对象 */
export function buildSingleConfig(
  sites: SiteConfig[],
  sections: MergedSections,
  extra: { name?: string; warningText?: string } = {},
): SingleConfig {
  const config: SingleConfig = { sites };
  if (sections.spider) config.spider = sections.spider;
  if (sections.logo) config.logo = sections.logo;
  if (sections.wallpaper) config.wallpaper = sections.wallpaper;
  if (sections.lives.length) config.lives = sections.lives;
  if (sections.parses.length) config.parses = sections.parses;
  if (sections.flags.length) config.flags = sections.flags;
  if (sections.ijk.length) config.ijk = sections.ijk;
  if (sections.ads.length) config.ads = sections.ads;
  if (sections.rules.length) config.rules = sections.rules;
  if (sections.hosts.length) config.hosts = sections.hosts;
  if (sections.doh.length) config.doh = sections.doh;
  if (sections.headers.length) config.headers = sections.headers;
  if (sections.proxy.length) config.proxy = sections.proxy;
  if (sections.danmaku) config.danmaku = sections.danmaku;
  if (extra.name) config.__name = extra.name;
  if (extra.warningText) config.warningText = extra.warningText;
  return config;
}
