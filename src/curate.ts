import type { ProbeResult } from './probe.js';
import type { SiteEntry } from './dedupe.js';
import type { SiteStateRecord } from './sitestate.js';
import { QUALITY_RANK } from './quality.js';

/**
 * 精选仓挑选逻辑：
 * - 每日精选：当日「内容层级优先 → 响应最快」，从全量保留站里取 Top N。
 * - 每周高质量精选：在「存活且拿到真视频（或媒体可达）」的站点里，
 *   再按稳定性 → 层级 → 延迟 → 画质证据排序，取 Top N。
 *
 * 排序用到的多项测活指标：内容层级(probeKind)、响应延迟(latencyMs)、
 * 存活稳定性(账本 everAlive / badDays / 层级)、媒体可达(media)、画质证据(qualityTier)。
 */

function kindTier(result: ProbeResult | undefined): number {
  if (!result) return 3;
  switch (result.probeKind) {
    case 'vod':
      return 0;
    case 'empty':
      return 1;
    case 'spider':
      return 2;
    default:
      return 3;
  }
}

/** 稳定性分：连续达标、历史存活过的优先；有衰减记录的靠后 */
function stabilityScore(record: SiteStateRecord | undefined): number {
  if (!record) return 1;
  if (record.tier === 'watch' || record.tier === 'out') return 2;
  if (record.everAlive && record.badDays === 0) return 0;
  return 1;
}

/** 每周精选准入：必须存活，且要么拿到真视频，要么媒体探测通过 */
export function weeklyEligible(result: ProbeResult | undefined): boolean {
  if (!result || result.state !== 'alive') return false;
  return result.probeKind === 'vod' || result.media === 'ok';
}

/** 每日精选准入：口径与每周一致，避免空结果/未验证爬虫站混进精选仓 */
export function dailyEligible(result: ProbeResult | undefined): boolean {
  return weeklyEligible(result);
}

/** 每日精选排序键：层级 → 延迟 */
export function dailyRankKey(a: SiteEntry, b: SiteEntry, results: Map<string, ProbeResult>): number {
  const ra = results.get(String(a.site.key ?? ''));
  const rb = results.get(String(b.site.key ?? ''));
  const ta = kindTier(ra);
  const tb = kindTier(rb);
  if (ta !== tb) return ta - tb;
  return (ra?.latencyMs ?? 0) - (rb?.latencyMs ?? 0);
}

/** 每周精选排序键：稳定性 → 层级 → 延迟 → 画质 */
export function weeklyRankKey(
  a: SiteEntry,
  b: SiteEntry,
  results: Map<string, ProbeResult>,
  ledger: Map<string, SiteStateRecord | undefined>,
): number {
  const ka = String(a.site.key ?? '');
  const kb = String(b.site.key ?? '');
  const ra = results.get(ka);
  const rb = results.get(kb);
  const sa = stabilityScore(ledger.get(ka));
  const sb = stabilityScore(ledger.get(kb));
  if (sa !== sb) return sa - sb;
  const ta = kindTier(ra);
  const tb = kindTier(rb);
  if (ta !== tb) return ta - tb;
  const latency = (ra?.latencyMs ?? 0) - (rb?.latencyMs ?? 0);
  if (latency !== 0) return latency;
  const qa = ra?.qualityTier ? QUALITY_RANK[ra.qualityTier] : 0;
  const qb = rb?.qualityTier ? QUALITY_RANK[rb.qualityTier] : 0;
  return qb - qa;
}

/** 每日 Top N：准入过滤后按层级+速度取前 N */
export function dailyPick(
  entries: SiteEntry[],
  results: Map<string, ProbeResult>,
  n: number,
): SiteEntry[] {
  const eligible = entries.filter((e) => dailyEligible(results.get(String(e.site.key ?? ''))));
  const sorted = eligible.sort((a, b) => dailyRankKey(a, b, results));
  return n > 0 ? sorted.slice(0, n) : sorted;
}

/** 每周高质量 Top N：准入过滤后按稳定性+层级+速度+画质取前 N */
export function weeklyPick(
  entries: SiteEntry[],
  results: Map<string, ProbeResult>,
  ledger: Map<string, SiteStateRecord | undefined>,
  n: number,
): SiteEntry[] {
  const eligible = entries.filter((e) => weeklyEligible(results.get(String(e.site.key ?? ''))));
  const sorted = eligible.sort((a, b) => weeklyRankKey(a, b, results, ledger));
  return n > 0 ? sorted.slice(0, n) : sorted;
}
