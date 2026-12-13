import { request as httpRequest } from 'node:http';
import { request as httpsRequest } from 'node:https';
import type { SiteConfig } from './types.js';
import { parseJsonLenient } from './parse.js';
import { isHttpUrl, isPrivateAddress, truncate } from './utils.js';
import { canonicalUrlKey, siteProbeRef } from './urlkey.js';
import { qualityFromBody, qualityFromResolution, type QualityTier } from './quality.js';

export type LivenessState = 'alive' | 'dead' | 'uncertain';
export type ProbeKind = 'json' | 'xml' | 'spider' | 'external' | 'unknown';
/** 探测到的内容层级：拿到真视频 > 标准空结果 > 爬虫未测内容 > 失败，供排序使用 */
export type ProbeContentKind = 'vod' | 'empty' | 'spider' | 'fail';
/**
 * 置信度分层（区分「接口通了」与「真有内容可播」）：
 * - verified：拿到真视频且媒体探测通过
 * - usable：拿到真视频条目，但媒体未验/未通过
 * - low：结构正常但列表为空
 * - unverified：爬虫站无法还原 / 网络失败 / 内容无效
 */
export type Confidence = 'verified' | 'usable' | 'low' | 'unverified';

export interface TlsAuditEntry {
  host: string;
  error: string;
  at: string;
}

export interface ProbeResult {
  state: LivenessState;
  reason: string;
  kind: ProbeKind;
  probeUrl: string | null;
  /** spider 站是否用推导出的地址探测（不是配置里写的地址） */
  reconstructed?: boolean;
  /** 根本没拿到可探测地址（如 spider 站 ext 里没有 URL），只能按 uncertain 保留 */
  unresolved?: boolean;
  status?: number;
  /** 200 但结果为空（活着但没内容） */
  empty?: boolean;
  media?: 'ok' | 'fail' | 'skipped';
  /** 响应耗时（ms），供速度排序使用 */
  latencyMs: number;
  /** 内容层级：vod / empty / spider / fail，供排序使用 */
  probeKind: ProbeContentKind;
  /** 置信度：verified / usable / low / unverified，供分级出仓使用 */
  confidence: Confidence;
  qualityTier?: QualityTier;
  qualityEvidence?: string;
  resolution?: string;
  elapsedMs: number;
}

export interface ProbeOptions {
  timeoutMs: number;
  /** basic = 只验接口能不能出数据；full = 再走「搜索→详情→取链→媒体探测」 */
  depth: 'basic' | 'full';
  /** 死站同轮复探次数 */
  retryDead: number;
  /** 复探前的等待，避免瞬时限流被当成死站 */
  retryDelayMs: number;
  tlsDowngrade: boolean;
  /** 允许探测内网/本机地址（仅测试与本地调试用） */
  allowPrivate: boolean;
  /** 搜索兜底关键词：换词再判，避免单一词恰好空结果误杀 */
  keywords: string[];
  /** 有效响应体最小长度（字节），过短按无效处理 */
  minBody: number;
  /** 命中即判错误页的特征词（验证码/登录墙/空壳提示等） */
  invalidKeywords: string[];
  /** 命中即视为异常响应的关键词（风控/限流提示等） */
  badKeywords: string[];
  /** 标准空结果（结构正常、列表为空）是否视为存活 */
  allowEmptyResult: boolean;
  /** 对 http CMS 拿到真视频后，是否再走「详情→取链→媒体探测」轻量校验 */
  mediaVerify: boolean;
}

export const DEFAULT_PROBE_OPTIONS: ProbeOptions = {
  timeoutMs: 6000,
  depth: 'basic',
  retryDead: 1,
  retryDelayMs: 800,
  tlsDowngrade: true,
  allowPrivate: false,
  keywords: ['电影', '热门', '新片'],
  minBody: 20,
  invalidKeywords: [],
  badKeywords: [],
  allowEmptyResult: true,
  mediaVerify: true,
};

interface RawResponse {
  status: number;
  body: string;
  tlsError?: string;
  error?: string;
  /** 3xx 的跳转目标，用来判断站点是不是还活着（很多站 http→https、加尾斜杠） */
  location?: string;
}

const MAX_BODY = 256 * 1024;

/** 不跟随重定向以外的一切花活：拿到状态码和前 256KB 就够判定 */
function rawRequest(target: string, timeoutMs: number, insecure: boolean, allowPrivate = false): Promise<RawResponse> {
  return new Promise((resolve) => {
    let settled = false;
    const done = (res: RawResponse): void => {
      if (settled) return;
      settled = true;
      resolve(res);
    };

    let u: URL;
    try {
      u = new URL(target);
    } catch {
      done({ status: 0, body: '', error: '地址不合法' });
      return;
    }

    if (!allowPrivate && isPrivateAddress(u.hostname)) {
      done({ status: 0, body: '', error: `拒绝探测内网地址：${u.hostname}` });
      return;
    }

    const isHttps = u.protocol === 'https:';
    const req = (isHttps ? httpsRequest : httpRequest)(
      {
        protocol: u.protocol,
        hostname: u.hostname,
        port: u.port || undefined,
        path: `${u.pathname}${u.search}`,
        method: 'GET',
        timeout: timeoutMs,
        rejectUnauthorized: isHttps ? !insecure : undefined,
        headers: {
          'User-Agent': 'Mozilla/5.0',
          Accept: 'application/json,text/xml,text/plain,*/*',
          'Accept-Encoding': 'identity',
        },
      },
      (res) => {
        const chunks: Buffer[] = [];
        let size = 0;
        res.on('data', (chunk: Buffer) => {
          size += chunk.length;
          if (size <= MAX_BODY) chunks.push(chunk);
        });
        res.on('end', () => {
          done({
            status: res.statusCode ?? 0,
            body: Buffer.concat(chunks).toString('utf-8'),
            location: res.headers.location,
          });
          res.destroy();
        });
        res.on('error', (err: Error) => done({ status: res.statusCode ?? 0, body: '', error: err.message }));
      },
    );

    req.on('timeout', () => {
      req.destroy(new Error('timeout'));
    });
    req.on('error', (err: NodeJS.ErrnoException) => {
      const code = err.code ?? '';
      const message = err.message ?? '';
      const tlsLike =
        /CERT|TLS|SSL|SELF_SIGNED|UNABLE_TO_VERIFY|ERR_TLS|ALTNAME|EPROTO/i.test(code) ||
        /certificate|self signed|SSL|TLS/i.test(message);
      done({ status: 0, body: '', tlsError: tlsLike ? `${code || 'TLS'} ${message}` : undefined, error: code || message });
    });
    req.end();
  });
}

function isTlsError(res: RawResponse): boolean {
  return Boolean(res.tlsError);
}

interface HostState {
  insecure: boolean;
}

/** 按 host 只降级一次，降级事实写进审计，供 status.json 与 Actions 摘要上报 */
async function requestOnce(
  target: string,
  opts: ProbeOptions,
  hostStates: Map<string, HostState>,
  audit: TlsAuditEntry[],
): Promise<RawResponse> {
  let host = '';
  try {
    host = new URL(target).hostname;
  } catch {
    return { status: 0, body: '', error: '地址不合法' };
  }

  const state = hostStates.get(host) ?? { insecure: false };
  hostStates.set(host, state);

  const first = await rawRequest(target, opts.timeoutMs, state.insecure, opts.allowPrivate);
  if (!isTlsError(first) || state.insecure || !opts.tlsDowngrade) return first;

  // 证书链有问题：该 host 降级一次并记账，后续同 host 直接沿用降级状态
  const retry = await rawRequest(target, opts.timeoutMs, true, opts.allowPrivate);
  if (retry.status > 0 || !isTlsError(retry)) {
    state.insecure = true;
    audit.push({ host, error: truncate(first.tlsError ?? 'TLS 校验失败', 120), at: new Date().toISOString() });
    return retry;
  }
  return first;
}

/**
 * 跟随 3xx（最多 3 跳）。
 * 不跟随会把「http 跳 https」「加尾斜杠」「跳 www」的正常站点误判成 uncertain，
 * 上一版就是这样漏掉了一批活站。
 */
async function requestWithTlsFallback(
  target: string,
  opts: ProbeOptions,
  hostStates: Map<string, HostState>,
  audit: TlsAuditEntry[],
  depth = 0,
): Promise<RawResponse> {
  const res = await requestOnce(target, opts, hostStates, audit);
  const redirect = res.status === 301 || res.status === 302 || res.status === 303 || res.status === 307 || res.status === 308;
  if (!redirect || !res.location || depth >= 3) return res;

  let next = '';
  try {
    next = new URL(res.location, target).toString();
  } catch {
    return res;
  }
  if (!/^https?:\/\//i.test(next)) return res;
  return requestWithTlsFallback(next, opts, hostStates, audit, depth + 1);
}

function kindOf(site: SiteConfig): ProbeKind {
  const type = Number(site.type ?? 1);
  if (type === 0) return 'xml';
  if (type === 1) return 'json';
  if (type === 3) return 'spider';
  if (type === 4) return 'external';
  return 'unknown';
}

/** 从 ext 里捞出第一个 http 地址（spider 站常把真实地址藏在 ext） */
function urlInside(value: unknown): string {
  if (typeof value === 'string') {
    const m = value.match(/https?:\/\/[^\s"'\\,}]+/i);
    return m ? m[0] : '';
  }
  if (value && typeof value === 'object') {
    for (const v of Object.values(value as Record<string, unknown>)) {
      const hit = urlInside(v);
      if (hit) return hit;
    }
  }
  return '';
}

function withParam(base: string, extra: string): string {
  if (/\bac=/.test(base)) return base;
  return base + (base.includes('?') ? '&' : '?') + extra;
}

/**
 * 还原真实 API：
 *   - api 本身是 http 地址 → 直接用它
 *   - spider 站（api 是 csp_Xxx 类名）→ ext 里的地址 → 无法还原就报 uncertain，不判死
 *   - ext 是 `./lib/xxx.json` 这种规则文件路径 → 交给 resolveExtOrigin 去抓文件找域名
 */
export function buildProbePlan(site: SiteConfig): {
  urls: string[];
  reconstructed: boolean;
  kind: ProbeKind;
  extRef?: string;
  allowHtml?: boolean;
} {
  const kind = kindOf(site);
  const api = String(site.api ?? '').trim();

  if (isHttpUrl(api)) {
    const cleaned = canonicalUrlKey(api) || api;
    const urls = kind === 'xml'
      ? [withParam(cleaned, 'ac=videolist'), withParam(cleaned, 'ac=list'), cleaned]
      : [withParam(cleaned, 'ac=detail'), cleaned];
    return { urls: Array.from(new Set(urls)), reconstructed: false, kind };
  }

  const fromExt = urlInside(site.ext);
  if (fromExt) {
    const urls = kind === 'xml' ? [withParam(fromExt, 'ac=videolist'), fromExt] : [withParam(fromExt, 'ac=detail'), fromExt];
    return { urls: Array.from(new Set(urls)), reconstructed: true, kind };
  }

  // ext 指向一个规则文件（XBPQ / XYQHiker 这类通用壳全这么配），真实域名在文件里
  const extRef = refInside(site.ext);
  if (extRef) return { urls: [], reconstructed: false, kind, extRef };

  return { urls: [], reconstructed: false, kind: kind === 'unknown' ? 'unknown' : kind };
}

/** ext 里不含 http，但是个文件引用就取出来（规则文件的相对/绝对路径） */
function refInside(value: unknown, depth = 0): string {
  if (depth > 4) return '';
  if (typeof value === 'string') {
    const text = value.trim();
    if (!text || isHttpUrl(text)) return '';
    if (/\.(json|txt|js)$/i.test(text) || /^\.?\//.test(text)) return text;
    return '';
  }
  if (value && typeof value === 'object') {
    for (const v of Object.values(value as Record<string, unknown>)) {
      const hit = refInside(v, depth + 1);
      if (hit) return hit;
    }
  }
  return '';
}

/** 把 extRef 按配置源地址解析成绝对地址（配置源地址可能是文件也可能是目录） */
function resolveRef(ref: string, origin: string): string {
  if (!origin) return '';
  try {
    return new URL(ref.replace(/^\.\//, ''), origin).toString();
  } catch {
    return '';
  }
}

/** 规则文件里挑最可信的那条链接：首页推荐链接 > 首页片单前缀 > 分类链接 > 其他 */
function pickRuleUrl(rule: unknown, depth = 0): { url: string; score: number } {
  let best = { url: '', score: 0 };
  if (depth > 4 || !rule || typeof rule !== 'object') return best;

  for (const [key, value] of Object.entries(rule as Record<string, unknown>)) {
    if (typeof value === 'string') {
      const m = value.match(/https?:\/\/[^\s"'\\,}]+/i);
      if (!m) continue;
      let score = 1;
      if (/首页推荐链接|首页链接|站点地址|主域名/.test(key)) score = 5;
      else if (/片单链接加前缀|链接加前缀/.test(key)) score = 4;
      else if (/分类链接/.test(key)) score = 3;
      else if (/链接|网址|域名|主页/.test(key)) score = 2;
      if (score > best.score) best = { url: m[0], score };
    } else if (value && typeof value === 'object') {
      const nested = pickRuleUrl(value, depth + 1);
      if (nested.score > best.score) best = nested;
    }
  }
  return best;
}

function originOf(url: string): string {
  try {
    const u = new URL(url);
    return `${u.protocol}//${u.host}`;
  } catch {
    return '';
  }
}


interface ContentVerdict {
  ok: boolean;
  empty: boolean;
  /** 明确是错误页 / 无效内容（区别于「标准空结果」） */
  invalid: boolean;
  reason: string;
  kind: 'vod' | 'empty' | 'invalid';
  qualityTier?: QualityTier;
  qualityEvidence?: string;
}

/** 视频条目常见字段（苹果 CMS / TVBox 各类聚合接口） */
const VOD_ITEM_KEYS = new Set([
  'vod_id', 'vod_name', 'vod_pic', 'vod_play_url', 'vod_remarks',
  'vod_class', 'vod_time', 'vod_tag', 'vod_actor', 'vod_director',
  'name', 'title', 'url', 'play_url', 'id', 'pic',
]);
/** CMS 结构标志字段：出现这些说明是标准视频源框架，即使 list 为空也算有效源 */
const CMS_META_KEYS = new Set(['code', 'msg', 'page', 'pageindex', 'pagecount', 'pagesize', 'recordcount', 'total', 'limit', 'class', 'list', 'data']);

function looksLikeVodItem(obj: unknown): boolean {
  if (!obj || typeof obj !== 'object') return false;
  const keys = new Set(Object.keys(obj as Record<string, unknown>).map((k) => k.toLowerCase()));
  for (const k of keys) if (VOD_ITEM_KEYS.has(k)) return true;
  return false;
}

/**
 * 递归收集 JSON 里所有可能是视频列表的数组（含嵌套信封 data.list / data.items /
 * records / vod_list 等），深度上限 3，避免把整棵对象树翻到底。
 */
function collectArrays(node: unknown, out: [string, unknown[]][], depth: number): void {
  if (depth > 3) return;
  if (Array.isArray(node)) {
    out.push(['list', node]);
    for (const child of node) collectArrays(child, out, depth + 1);
    return;
  }
  if (!node || typeof node !== 'object') return;
  for (const [k, v] of Object.entries(node as Record<string, unknown>)) {
    if (Array.isArray(v)) out.push([k, v]);
    else collectArrays(v, out, depth + 1);
  }
}

/**
 * 区分「真视频 / 标准空结果 / 错误页」。
 * 口径移植自 Python 仓 main.py::classify_content，并结合本仓的 HTML 壳站处理。
 */
function judgeContent(
  kind: ProbeKind,
  body: string,
  opts: ProbeOptions,
  allowHtml = false,
): ContentVerdict {
  const text = body.trim();
  if (!text) return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: '响应为空' };
  if (text.length < opts.minBody) {
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: `响应过短（${text.length} 字节）` };
  }
  const lower = text.toLowerCase();
  for (const bad of opts.badKeywords) {
    if (bad && lower.includes(bad.toLowerCase())) {
      return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: `命中异常关键词：${bad}` };
    }
  }

  if (/^</.test(text)) {
    if (/<html|<!doctype|<head[\s>]/i.test(text)) {
      if (/验证码|captcha|cloudflare|访问受限|安全验证|人机|verifycode/i.test(text)) {
        return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: '返回人机验证页' };
      }
      if (allowHtml) {
        // 爬虫站还原出来的是站点首页，HTML 才是正常形态：有链接有文字就算活着
        const links = (text.match(/<a\s/gi) ?? []).length;
        const bodyText = text.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>|<[^>]+>/g, ' ').trim();
        if (links >= 3 || bodyText.length >= 200) {
          return { ok: true, empty: false, invalid: false, kind: 'vod', reason: '站点首页可访问（HTML 结构正常）' };
        }
        return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: 'HTML 页面内容过少，疑似空壳页' };
      }
      return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: '返回 HTML 页面而不是接口数据' };
    }
    if (/<list[\s>]|<class[\s>]|<video[\s>]/i.test(text)) {
      const empty = !/<video[\s>]/i.test(text);
      return { ok: true, empty, invalid: false, kind: empty ? 'empty' : 'vod', reason: empty ? 'XML 结构正常但列表为空' : 'XML 结构正常' };
    }
    if (/<error[\s>]/i.test(text)) return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: '接口返回 error 节点' };
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: 'XML 结构不认识' };
  }

  if (kind === 'xml') {
    // 少数 xml 接口在 ac=videolist 下返回 json
    return judgeContent('json', text, opts, allowHtml);
  }

  let data: unknown;
  try {
    data = parseJsonLenient(text);
  } catch (err) {
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: `JSON 解析失败：${truncate(String((err as Error)?.message ?? err), 60)}` };
  }
  if (!data || typeof data !== 'object') return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: 'JSON 不是对象' };

  const containers: [string, unknown[]][] = [];
  collectArrays(data, containers, 0);

  // 任意列表里出现视频条目 → 有效
  for (const [, list] of containers) {
    if (list.length > 0 && looksLikeVodItem(list[0])) {
      const [qualityTier, qualityEvidence] = qualityFromBody(text);
      return {
        ok: true, empty: false, invalid: false, kind: 'vod',
        reason: `接口返回视频条目（${list.length} 条）`,
        ...(qualityTier ? { qualityTier, qualityEvidence } : {}),
      };
    }
  }

  const d = data as Record<string, unknown>;
  const dkeys = new Set(Object.keys(d).map((k) => k.toLowerCase()));
  const code = d.code;
  const hasVod = containers.some(([, list]) => list.length > 0 && looksLikeVodItem(list[0]));
  // code 显式为失败码（-1/400/500/error）且无视频条目 → 错误响应；code=0/1/200 视为成功
  if (code !== undefined && code !== null && !['0', '1', '200', 'true'].includes(String(code).toLowerCase()) && !hasVod) {
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: `错误响应 code=${String(code)}` };
  }

  const emptyList = containers.some(
    ([k, v]) => ['list', 'data', 'videos', 'results', 'result', 'items', 'records', 'vod_list'].includes(k) && v.length === 0,
  );
  const hasCmsMeta = [...dkeys].filter((k) => CMS_META_KEYS.has(k)).length >= 2;

  if (emptyList && hasCmsMeta) {
    // 标准空结果：源结构正常，只是没搜到内容
    if (!opts.allowEmptyResult) {
      return { ok: false, empty: true, invalid: true, kind: 'invalid', reason: '空结果（未允许）' };
    }
    return { ok: true, empty: true, invalid: false, kind: 'empty', reason: '标准空结果（源正常，无匹配）' };
  }

  if (containers.length > 0) {
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: '列表无视频字段' };
  }
  if (d.error || d.msg) {
    return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: `接口报错：${truncate(String(d.error ?? d.msg), 60)}` };
  }
  return { ok: false, empty: false, invalid: true, kind: 'invalid', reason: 'JSON 里没有 list/class 字段' };
}

/** 状态码三态判定：只有 404/410/DNS 永久失败才判死，其余一律归 uncertain */
function stateOfStatus(status: number): LivenessState {
  if (status === 404 || status === 410) return 'dead';
  if (status >= 200 && status < 300) return 'alive';
  if (status === 0) return 'uncertain';
  if (status >= 500) return 'uncertain';
  return 'uncertain';
}

function dnsPermanent(error: string): boolean {
  return /ENOTFOUND|EAI_NONAME|EAI_NODATA|EAI_FAIL/i.test(error);
}

async function probeOnce(
  site: SiteConfig,
  plan: { urls: string[]; kind: ProbeKind; reconstructed: boolean; allowHtml?: boolean },
  opts: ProbeOptions,
  hostStates: Map<string, HostState>,
  audit: TlsAuditEntry[],
): Promise<ProbeResult> {
  const startedAt = Date.now();
  const base: ProbeResult = {
    state: 'uncertain',
    reason: '',
    kind: plan.kind,
    probeUrl: null,
    reconstructed: false,
    latencyMs: 0,
    probeKind: 'fail',
    confidence: 'unverified',
    elapsedMs: 0,
  };

  if (plan.urls.length === 0) {
    return {
      ...base,
      state: 'uncertain',
      reason: plan.kind === 'spider' ? 'spider 站无法还原真实 API（ext 里没有地址）' : '没有可探测的接口地址',
      unresolved: plan.urls.length === 0,
      elapsedMs: Date.now() - startedAt,
    };
  }

  // 在 detail/list 之外，追加换词搜索地址：单一关键词恰好空结果不代表站死
  const searchUrls: string[] = [];
  for (const url of plan.urls) {
    for (const kw of opts.keywords) {
      if (!kw) continue;
      searchUrls.push(withParam(url, `wd=${encodeURIComponent(kw)}`));
    }
  }
  const candidates = [...plan.urls, ...Array.from(new Set(searchUrls))];

  let lastReason = '';
  let lastStatus = 0;
  let sawDead = false;
  let lastVerdict: ContentVerdict | null = null;

  for (const url of candidates) {
    // HTTP/HTTPS 协议互切：一个协议被墙/证书坏，不代表站点死
    const variants = [url];
    if (/^https:\/\//i.test(url)) variants.push(url.replace(/^https:/i, 'http:'));
    else if (/^http:\/\//i.test(url)) variants.push(url.replace(/^http:/i, 'https:'));

    for (const target of variants) {
      const res = await requestWithTlsFallback(target, opts, hostStates, audit);
      lastStatus = res.status;

      if (res.error && res.status === 0) {
        lastReason = res.tlsError ? `TLS 失败：${truncate(res.tlsError, 60)}` : `网络错误：${res.error}`;
        if (dnsPermanent(res.error)) {
          sawDead = true;
          lastReason = `DNS 永久失败：${res.error}`;
        }
        continue;
      }

      const byStatus = stateOfStatus(res.status);
      if (byStatus === 'dead') {
        // 还原出来的地址是推导的（规则文件里抽的域名 + 拼出来的首页），
        // 它 404 不代表站点死了，只能算测不到
        if (plan.reconstructed) {
          lastReason = `HTTP ${res.status}（还原地址，按不确定保留）`;
          continue;
        }
        sawDead = true;
        lastReason = `HTTP ${res.status}`;
        continue;
      }
      if (res.status < 200 || res.status >= 300) {
        lastReason = `HTTP ${res.status}`;
        continue;
      }

      const verdict = judgeContent(plan.kind, res.body, opts, plan.allowHtml === true);
      lastVerdict = verdict;
      if (verdict.ok) {
        return {
          ...base,
          state: 'alive',
          reason: verdict.reason,
          probeUrl: target,
          reconstructed: plan.reconstructed,
          status: res.status,
          empty: verdict.empty,
          media: 'skipped',
          latencyMs: Date.now() - startedAt,
          probeKind: verdict.kind === 'vod' ? 'vod' : 'empty',
          ...(verdict.qualityTier ? { qualityTier: verdict.qualityTier, qualityEvidence: verdict.qualityEvidence } : {}),
          elapsedMs: Date.now() - startedAt,
        };
      }

      lastReason = verdict.reason;
      // 200 但内容不对：可能是反爬/验证，归 uncertain，不判死
    }
  }

  const probeKind: ProbeContentKind = plan.kind === 'spider' ? 'spider' : 'fail';
  return {
    ...base,
    state: sawDead ? 'dead' : 'uncertain',
    reason: lastReason || '未取得有效响应',
    status: lastStatus || undefined,
    latencyMs: Date.now() - startedAt,
    probeKind,
    ...(lastVerdict?.qualityTier ? { qualityTier: lastVerdict.qualityTier, qualityEvidence: lastVerdict.qualityEvidence } : {}),
    elapsedMs: Date.now() - startedAt,
  };
}

/** 排序键：内容层级越靠前越好，同级按响应耗时升序；返回可比较的元组 */
export function rankKey(
  result: Pick<ProbeResult, 'probeKind' | 'latencyMs' | 'media'>,
): [number, number, number] {
  const tier = result.probeKind === 'vod' ? 0 : result.probeKind === 'empty' ? 1 : result.probeKind === 'spider' ? 2 : 3;
  const mediaOk = result.media === 'ok' ? 0 : 1;
  return [tier, mediaOk, Number(result.latencyMs || 0)];
}

interface MediaVerify {
  media: 'ok' | 'fail' | 'skipped';
  resolution?: string;
  qualityTier?: QualityTier;
}

/** 从 m3u8 文本里逐级收集 RESOLUTION（分辨率可能出现在任一级） */
function collectResolutions(text: string, out: Set<string>): void {
  const re = /RESOLUTION\s*=\s*(\d+)\s*[xX]\s*(\d+)/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    const h = Number(m[2]);
    if (h >= 320 && h <= 4320) out.add(`${m[1]}x${m[2]}`);
  }
}

function m3u8Entries(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith('#'));
}

/**
 * 深媒体校验：搜索 → 详情 → 取播放地址 → 逐级解析 m3u8，
 * 认 TS 分片魔数 0x47 或标准 AES-128 密钥；逐级收集 RESOLUTION。
 * 不下载整段视频，不依赖 ffprobe。
 */
async function probeMedia(site: SiteConfig, opts: ProbeOptions): Promise<MediaVerify> {
  const api = String(site.api ?? '').trim();
  if (!isHttpUrl(api)) return { media: 'skipped' };

  const search = await rawRequest(withParam(canonicalUrlKey(api), 'ac=detail&wd=电影'), opts.timeoutMs, false, opts.allowPrivate);
  if (search.status !== 200) return { media: 'skipped' };

  let id = '';
  try {
    const data = parseJsonLenient(search.body) as Record<string, unknown>;
    const list = (data.list ?? data.data) as unknown;
    if (Array.isArray(list) && list.length > 0) {
      const first = list[0] as Record<string, unknown>;
      id = String(first.vod_id ?? first.id ?? '');
    }
  } catch {
    return { media: 'skipped' };
  }
  if (!id) return { media: 'skipped' };

  const detail = await rawRequest(
    `${withParam(canonicalUrlKey(api), 'ac=detail')}&ids=${encodeURIComponent(id)}`,
    opts.timeoutMs,
    false,
    opts.allowPrivate,
  );
  if (detail.status !== 200) return { media: 'skipped' };

  let playUrl = '';
  try {
    const data = parseJsonLenient(detail.body) as Record<string, unknown>;
    const list = (data.list ?? data.data) as unknown;
    if (Array.isArray(list) && list.length > 0) {
      const first = list[0] as Record<string, unknown>;
      const raw = String(first.vod_play_url ?? '');
      const m = raw.match(/https?:\/\/[^\s#$]+\.(m3u8|mp4|flv|mkv)[^\s#$]*/i);
      if (m) playUrl = m[0]!;
    }
  } catch {
    return { media: 'skipped' };
  }
  if (!playUrl) return { media: 'fail' };

  // 非 m3u8（mp4/flv/mkv）：状态码 2xx-3xx 即视为可取流
  if (!/\.m3u8/i.test(playUrl)) {
    const media = await rawRequest(playUrl, opts.timeoutMs, false, opts.allowPrivate);
    const ok = media.status >= 200 && media.status < 400;
    return { media: ok ? 'ok' : 'fail' };
  }

  const resolutions = new Set<string>();
  let aesKey = false;
  let current = playUrl;
  let level = 0;
  let segmentUrl = '';

  while (level < 2) {
    const res = await rawRequest(current, opts.timeoutMs, false, opts.allowPrivate);
    if (res.status < 200 || res.status >= 300 || !res.body) return { media: 'fail' };
    const text = res.body;
    if (!/#EXTM3U/.test(text)) return { media: 'fail' };
    collectResolutions(text, resolutions);
    if (/EXT-X-KEY:METHOD=AES-128/i.test(text)) aesKey = true;
    const entries = m3u8Entries(text);
    if (entries.length === 0) return { media: 'fail' };
    const next = new URL(entries[0]!, current).toString();
    if (/\.m3u8/i.test(entries[0]!)) {
      current = next;
      level += 1;
    } else {
      segmentUrl = next;
      break;
    }
  }
  if (!segmentUrl) {
    const res = await rawRequest(current, opts.timeoutMs, false, opts.allowPrivate);
    const entries = m3u8Entries(res.body);
    if (entries.length > 0) segmentUrl = new URL(entries[0]!, current).toString();
  }
  if (!segmentUrl) return { media: 'fail' };

  const seg = await rawRequest(segmentUrl, opts.timeoutMs, false, opts.allowPrivate);
  if (seg.status < 200 || seg.status >= 400) return { media: 'fail' };
  const tsMagic = seg.body.length > 0 && seg.body.charCodeAt(0) === 0x47;
  const ok = tsMagic || aesKey;
  const resolution = resolutions.size > 0 ? [...resolutions].sort().join('|') : undefined;
  const qualityTier = qualityFromResolution([...resolutions]);
  return { media: ok ? 'ok' : 'fail', resolution, ...(qualityTier ? { qualityTier } : {}) };
}

export interface ProbeContext {
  options: ProbeOptions;
  hostStates: Map<string, HostState>;
  audit: TlsAuditEntry[];
  /** 规则文件抓取缓存：绝对地址 → 抽出来的站点 origin（空串表示抓不到或抽不出）。存 Promise 以便并发同文件只抓一次 */
  ruleCache: Map<string, Promise<string>>;
  /** 爬虫脚本抓取缓存：脚本地址 → 文本（空串表示抓不到或超限） */
  scriptCache: Map<string, Promise<string>>;
  /** 复探用的等待，测试里可以置 0 */
  wait: (ms: number) => Promise<void>;
}

export function createProbeContext(options: Partial<ProbeOptions> = {}, wait?: (ms: number) => Promise<void>): ProbeContext {
  return {
    options: { ...DEFAULT_PROBE_OPTIONS, ...options },
    hostStates: new Map(),
    audit: [],
    ruleCache: new Map(),
    scriptCache: new Map(),
    wait: wait ?? ((ms: number) => new Promise((resolve) => setTimeout(resolve, ms))),
  };
}

/** 爬虫脚本（csp_/js/py）里抠真实 CMS 接口的正则，移植自 Python 仓 main.py */
const SCRIPT_API_RE = /https?:\/\/[^\s"'<>{}|,;\\`()]+/gi;

/** 从脚本文本里去重抠出候选 api 地址（只保留带 CMS 接口路径的） */
export function extractApiFromScript(script: string, max = 8): string[] {
  if (!script) return [];
  const found: string[] = [];
  const seen = new Set<string>();
  let m: RegExpExecArray | null;
  SCRIPT_API_RE.lastIndex = 0;
  while ((m = SCRIPT_API_RE.exec(script)) !== null) {
    let u = m[0]!.trim().replace(/[\\/.,;)]}+$/, '').replace(/\\\//g, '/').replace(/&amp;/g, '&');
    if (!/\/(api\.php|provide\/vod)/i.test(u)) continue;
    if (u.length < 12 || seen.has(u)) continue;
    seen.add(u);
    found.push(u);
    if (found.length >= max) return found;
  }
  return found;
}

/** 解析 ext / spider 字段里的脚本地址（相对路径按配置源 origin 拼接） */
function scriptRefs(site: SiteConfig, origin: string): string[] {
  const refs: string[] = [];
  const push = (raw: unknown): void => {
    const s = String(raw ?? '').trim();
    if (!s) return;
    if (/^https?:\/\//i.test(s)) refs.push(s);
    else if (origin) {
      try {
        refs.push(new URL(s.replace(/^\.\//, ''), origin).toString());
      } catch {
        /* 忽略不可解析的相对路径 */
      }
    }
  };
  push(site.ext);
  push(site.jar);
  push((site as Record<string, unknown>).spider);
  return Array.from(new Set(refs));
}

async function loadScript(url: string, ctx: ProbeContext): Promise<string> {
  let pending = ctx.scriptCache.get(url);
  if (!pending) {
    pending = (async () => {
      const res = await requestWithTlsFallback(url, ctx.options, ctx.hostStates, ctx.audit);
      if (res.status < 200 || res.status >= 300 || !res.body) return '';
      if (res.body.length > 4 * 1024 * 1024) return '';
      return res.body;
    })();
    ctx.scriptCache.set(url, pending);
  }
  return pending;
}

/**
 * ext 指向规则文件时，先把文件抓下来，从「首页推荐链接/片单前缀/分类链接」里取域名，
 * 再探该域名首页。XBPQ / XYQHiker 这类通用壳的站全靠这一步才有可能测到。
 * 同一个规则文件被多个站引用时只抓一次。
 */
async function resolveExtOrigin(
  extRef: string,
  origin: string,
  ctx: ProbeContext,
): Promise<{ probeUrl: string } | null> {
  const target = resolveRef(extRef, origin);
  if (!target) return null;

  let pending = ctx.ruleCache.get(target);
  if (!pending) {
    pending = (async () => {
      const res = await requestWithTlsFallback(target, ctx.options, ctx.hostStates, ctx.audit);
      if (res.status < 200 || res.status >= 300 || !res.body) return '';
      try {
        const picked = pickRuleUrl(parseJsonLenient(res.body));
        return picked.url ? originOf(picked.url) : '';
      } catch {
        return '';
      }
    })();
    ctx.ruleCache.set(target, pending);
  }

  const siteOrigin = await pending;
  return siteOrigin ? { probeUrl: `${siteOrigin}/` } : null;
}

/** 单个站点测活：三态 + 死站同轮复探 */
export async function probeSite(site: SiteConfig, ctx: ProbeContext, origin?: string): Promise<ProbeResult> {
  let plan: { urls: string[]; kind: ProbeKind; reconstructed: boolean; allowHtml?: boolean; extRef?: string } =
    buildProbePlan(site);

  // ext 是规则文件：抓文件 → 抽域名 → 探首页（HTML 形态）
  if (plan.urls.length === 0 && plan.extRef) {
    const resolved = await resolveExtOrigin(plan.extRef, origin ?? '', ctx);
    if (resolved) {
      plan = { urls: [resolved.probeUrl], reconstructed: true, kind: plan.kind, allowHtml: true };
    }
  }

  // 脚本抠接口：下载 csp/js/py 脚本，正则提取真实 api.php 再探（两级还原的第二级）
  if (plan.urls.length === 0) {
    for (const ref of scriptRefs(site, origin ?? '')) {
      const script = await loadScript(ref, ctx);
      const apis = extractApiFromScript(script);
      if (apis.length > 0) {
        plan = { urls: apis, reconstructed: true, kind: plan.kind };
        break;
      }
    }
  }

  let result = await probeOnce(site, plan, ctx.options, ctx.hostStates, ctx.audit);

  let retries = ctx.options.retryDead;
  while (result.state === 'dead' && retries > 0) {
    retries -= 1;
    await ctx.wait(ctx.options.retryDelayMs);
    const again = await probeOnce(site, plan, ctx.options, ctx.hostStates, ctx.audit);
    // 复探只要不再判死，就按不确定处理——避免一次抖动把站杀了
    result = again.state === 'dead' ? again : { ...again, state: 'uncertain', reason: `复探结果：${again.reason}` };
  }

  // 媒体轻量校验：拿到真视频条目后，再走「详情→取链→媒体探测」（仅 http CMS）
  if (
    result.state === 'alive' &&
    result.probeKind === 'vod' &&
    ctx.options.mediaVerify &&
    isHttpUrl(String(site.api ?? ''))
  ) {
    const mv = await probeMedia(site, ctx.options);
    result.media = mv.media;
    if (mv.resolution) result.resolution = mv.resolution;
    if (mv.qualityTier) result.qualityTier = mv.qualityTier;
  }
  result.confidence = deriveConfidence(result);
  return result;
}

/** 由内容层级 + 媒体结果推导置信度分层 */
export function deriveConfidence(result: ProbeResult): Confidence {
  if (result.probeKind === 'vod') return result.media === 'ok' ? 'verified' : 'usable';
  if (result.probeKind === 'empty') return 'low';
  return 'unverified';
}

/** 并发跑一批站点，返回 key → 结果。origin = 该站点所属配置源的地址（解析 ext 相对路径要用） */
export async function probeSites(
  items: { key: string; site: SiteConfig; origin?: string }[],
  ctx: ProbeContext,
  concurrency: number,
  onProgress?: (done: number, total: number) => void,
): Promise<Map<string, ProbeResult>> {
  const out = new Map<string, ProbeResult>();
  let cursor = 0;
  let done = 0;

  const workers = Array.from({ length: Math.max(1, Math.min(concurrency, items.length)) }, async () => {
    for (;;) {
      const index = cursor;
      cursor += 1;
      const item = items[index];
      if (!item) return;
      try {
        out.set(item.key, await probeSite(item.site, ctx, item.origin));
      } catch (err) {
        out.set(item.key, {
          state: 'uncertain',
          reason: `探测异常：${truncate(String((err as Error)?.message ?? err), 80)}`,
          kind: 'unknown',
          probeUrl: null,
          latencyMs: 0,
          probeKind: 'fail',
          confidence: 'unverified',
          elapsedMs: 0,
        });
      }
      done += 1;
      onProgress?.(done, items.length);
    }
  });

  await Promise.all(workers);
  return out;
}

export { siteProbeRef };
