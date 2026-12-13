import { dirname, resolve as resolvePath } from 'node:path';
import type { IjkConfig, LiveConfig, ParseConfig, SiteConfig, SingleConfig } from './types.js';
import { isHttpUrl, isMissing, isPrivateAddress, normalizeApi } from './utils.js';

const SPIDER_CLASS = /^(csp_|py_|js_|csp|py|js|spider_)/i;
const OTHER_SCHEME = /^(data|file|clan|assets|content):/i;

/**
 * 把相对引用转成绝对地址。
 * 生态里 `spider: "./jar/pg.jar;md5;xxx"` 不是坏地址——客户端会以「配置地址」为基准解析。
 * 一旦把配置合并进另一个文件，这个基准就变了，必须显式绝对化，否则合并产物全军覆没。
 */
export function absolutizeRef(ref: string, base: string): string {
  const raw = String(ref ?? '').trim();
  if (!raw) return '';
  if (SPIDER_CLASS.test(raw)) return raw; // csp_/py_/js_ 是类名引用，不是地址
  if (OTHER_SCHEME.test(raw)) return raw;
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(raw)) return raw;

  const looksLikePath = raw.startsWith('/') || raw.startsWith('./') || raw.startsWith('../') || raw.includes('/') || /\.[a-z0-9]{2,5}\b/i.test(raw);
  if (!looksLikePath) return raw;

  if (isHttpUrl(base)) {
    try {
      return new URL(raw, base).toString();
    } catch {
      return raw;
    }
  }
  if (!base) return raw;
  return resolvePath(dirname(base), raw);
}

/** spider 字段可能是 `url;md5;xxx` 形式，只绝对化地址部分 */
export function absolutizeSpider(value: unknown, base: string): string {
  const raw = String(value ?? '').trim();
  if (!raw) return '';
  const parts = raw.split(';');
  const head = parts.shift() ?? '';
  return [absolutizeRef(head, base), ...parts].join(';');
}

/**
 * ext / api 指向的配套资源（`./lib/x.json`、`./js/xx.user.js`、`./py/x.py`）。
 * 合并后配置基准地址变了，这类相对路径在客户端会直接 404，站点表现为「分类/列表一片空白」。
 *
 * 只认明确的文件路径，避免把 `proxy`、`null$$$https://...`、整段 JSON 拼成怪地址。
 */
export function looksLikeRelativeAsset(raw: string): boolean {
  const value = raw.trim();
  if (!value) return false;
  if (/^(https?:|data:|file:|content:|clan:|assets:)/i.test(value)) return false;
  if (value.includes('://') || value.includes('$$$') || value.startsWith('{') || value.startsWith('[')) return false;
  if (value.startsWith('./') || value.startsWith('../') || value.startsWith('/')) return true;
  return /^[A-Za-z0-9_[\]\-.]+(\/[A-Za-z0-9_[\]\-.]+)+\.(json|js|py|txt)$/i.test(value)
    || /^[A-Za-z0-9_[\]\-.]+\.(json|js|py|txt)$/i.test(value);
}

/** 相对资源引用转绝对地址；不是相对路径就原样返回 */
export function absolutizeAssetRef(value: unknown, base: string): string {
  if (typeof value !== 'string') return value as string;
  if (!looksLikeRelativeAsset(value)) return value;
  return absolutizeRef(value, base);
}

function toNumber(value: unknown): number | undefined {
  if (typeof value === 'number' && !Number.isNaN(value)) return value;
  if (typeof value === 'boolean') return value ? 1 : 0;
  if (typeof value === 'string' && value.trim() !== '' && !Number.isNaN(Number(value))) {
    return Number(value);
  }
  return undefined;
}

function toBoolFlag(value: unknown): number | undefined {
  if (typeof value === 'boolean') return value ? 1 : 0;
  if (typeof value === 'number') return value ? 1 : 0;
  if (typeof value === 'string') {
    const t = value.trim().toLowerCase();
    if (t === 'true' || t === '1') return 1;
    if (t === 'false' || t === '0' || t === '') return 0;
  }
  return undefined;
}

function compact(obj: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined || v === null) continue;
    out[k] = v;
  }
  return out;
}

export interface CleanContext {
  base: string;
  sourceId: string;
  sourceName: string;
  warnings: string[];
}

export interface CleanResult<T> {
  item: T | null;
  reason?: string;
}

/** 清洗单个站点：字段归一、本地地址剔除、jar 绝对化 */
export function cleanSite(raw: unknown, ctx: CleanContext): CleanResult<SiteConfig> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    return { item: null, reason: '不是对象' };
  }
  const site = { ...(raw as Record<string, unknown>) };

  const key = String(site.key ?? '').trim();
  const name = String(site.name ?? '').trim();
  const api = String(site.api ?? '').trim();

  if (!name && !api) return { item: null, reason: '缺少 name 和 api' };

  // 占位/分组行：只有名字，没有任何可加载的接口或脚本引用（http api / csp·py·js 类名 / jar·ext 脚本），
  // 客户端点开是空站，直接剔除，不进产物。
  const extRef = site.ext;
  const hasScriptRef =
    (typeof extRef === 'string' && extRef.trim().length > 0) ||
    (extRef && typeof extRef === 'object' && !Array.isArray(extRef));
  const jarRef = typeof site.jar === 'string' && site.jar.trim().length > 0;
  const apiIsClass = !isHttpUrl(api) && SPIDER_CLASS.test(api);
  const apiIsScript = !isHttpUrl(api) && !apiIsClass && looksLikeRelativeAsset(api);
  if (!isHttpUrl(api) && !apiIsClass && !apiIsScript && !hasScriptRef && !jarRef) {
    return { item: null, reason: '无可用接口（占位/分组行）' };
  }

  if (api && isHttpUrl(api)) {
    try {
      const host = new URL(api).hostname;
      if (isPrivateAddress(host) || /^localhost$/i.test(host)) {
        return { item: null, reason: `接口是本地/内网地址（${host}），对外不可用` };
      }
    } catch {
      ctx.warnings.push(`站点「${name}」的 api 不是合法 URL：${api}`);
    }
  }

  const cleaned: Record<string, unknown> = {
    ...site,
    key: key || undefined,
    name: name || key || api,
    api: api || undefined,
  };

  const type = toNumber(site.type);
  if (type !== undefined) cleaned.type = type;

  for (const flag of ['searchable', 'quickSearch', 'filterable', 'changeable']) {
    const v = toBoolFlag(site[flag]);
    if (v !== undefined) cleaned[flag] = v;
  }

  const timeOut = toNumber(site.timeOut);
  if (timeOut !== undefined) cleaned.timeOut = timeOut;

  if (typeof site.jar === 'string' && site.jar.trim()) {
    cleaned.jar = absolutizeRef(site.jar, ctx.base);
  }

  if (typeof site.ext === 'string') {
    cleaned.ext = absolutizeAssetRef(site.ext, ctx.base);
  } else if (site.ext && typeof site.ext === 'object' && !Array.isArray(site.ext)) {
    // 对象型 ext（GM/WebView 爬虫）里也会塞相对脚本路径，例如 userScript
    const ext = { ...(site.ext as Record<string, unknown>) };
    for (const field of ['userScript', 'url', 'api', 'ext']) {
      if (typeof ext[field] === 'string') ext[field] = absolutizeAssetRef(ext[field] as string, ctx.base);
    }
    cleaned.ext = ext;
  }

  // py/js 型站点的 api 是脚本地址，相对路径同样要在合并时绝对化
  if (typeof cleaned.api === 'string' && cleaned.api && !isHttpUrl(cleaned.api)) {
    cleaned.api = absolutizeAssetRef(cleaned.api, ctx.base);
  }

  if (site.categories !== undefined && !Array.isArray(site.categories)) {
    cleaned.categories = [site.categories];
  }

  // 保留所有未知字段——生态里站点字段一直在长，丢字段会丢功能
  return { item: compact(cleaned) as SiteConfig, reason: undefined };
}

export function cleanLive(raw: unknown, ctx: CleanContext): CleanResult<LiveConfig> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { item: null, reason: '不是对象' };
  const live = { ...(raw as Record<string, unknown>) };
  const url = String(live.url ?? '').trim();
  if (!url) return { item: null, reason: '缺少 url' };
  if (!isHttpUrl(url)) return { item: null, reason: `直播源地址不是 http(s)：${url}` };
  return { item: compact({ ...live, url }) as LiveConfig };
}

export function cleanParse(raw: unknown): CleanResult<ParseConfig> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { item: null, reason: '不是对象' };
  const parse = { ...(raw as Record<string, unknown>) };
  const url = String(parse.url ?? '').trim();
  if (!url) return { item: null, reason: '缺少 url' };
  const type = toNumber(parse.type) ?? parse.type;
  return { item: compact({ ...parse, url, type }) as ParseConfig };
}

export function cleanIjk(raw: unknown): CleanResult<IjkConfig> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { item: null, reason: '不是对象' };
  const ijk = { ...(raw as Record<string, unknown>) };
  const url = String(ijk.url ?? '').trim();
  if (!url) return { item: null, reason: '缺少 url' };
  return { item: compact({ ...ijk, url }) as IjkConfig };
}

/** 统计站点接口类型分布 */
export function typeOf(site: SiteConfig): number {
  const t = toNumber(site.type);
  return t === undefined ? 1 : t;
}

/** 站点指纹用的 api 归一化（导出给 dedupe 用） */
export function siteApi(site: SiteConfig): string {
  return normalizeApi(site.api ?? '');
}

export function hasValue(value: unknown): boolean {
  return !isMissing(value);
}
