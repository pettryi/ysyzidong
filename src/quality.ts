/**
 * 画质证据分层。
 *
 * 原则（与 Python 仓 tvbox-subscribe/governance.py 保持同一口径）：
 * - 只认明确的分辨率数字或公认档位名；"HD/高清/超清"这类泛指词不算证据，
 *   否则站名里带 HD 就会被误分到 720P。
 * - 找不到证据返回空档位，绝不靠猜建池。
 * - 证据片段截断，避免把整段内容写进产物。
 */

export type QualityTier = '4k' | '1080p' | '720p' | 'sd';

export const QUALITY_RANK: Record<QualityTier, number> = {
  '4k': 4,
  '1080p': 3,
  '720p': 2,
  sd: 1,
};

const QUALITY_PATTERNS: { re: RegExp; tier: QualityTier }[] = [
  { re: /(2160\s*p?|4\s*k\b|uhd|超高清)/i, tier: '4k' },
  { re: /(1080\s*p?|full\s*hd|fhd|蓝光)/i, tier: '1080p' },
  { re: /(720\s*p?|1280\s*[xX]\s*720)/i, tier: '720p' },
  { re: /(480\s*p?|标清)/i, tier: 'sd' },
];

const QUALITY_FIELDS = [
  'vod_remarks',
  'vod_class',
  'vod_tag',
  'vod_name',
  'remarks',
  'class',
  'tag',
  'name',
  'title',
  'desc',
];

/** 从一段文本里推断最高画质档，返回 [档位, 证据片段]；无证据返回 ['', ''] */
export function detectQuality(text: string): [QualityTier | '', string] {
  const s = String(text ?? '');
  if (!s) return ['', ''];
  const hits: { tier: QualityTier; token: string }[] = [];
  for (const { re, tier } of QUALITY_PATTERNS) {
    const m = s.match(re);
    if (m) hits.push({ tier, token: m[0]! });
  }
  if (hits.length === 0) return ['', ''];
  hits.sort((a, b) => QUALITY_RANK[b.tier] - QUALITY_RANK[a.tier]);
  const best = hits[0]!;
  return [best.tier, best.token.slice(0, 40)];
}

/** 从测活响应体里提取画质证据：优先结构化字段，回退原文片段 */
export function qualityFromBody(body: string, maxItems = 20): [QualityTier | '', string] {
  const text = String(body ?? '').slice(0, 200_000);
  if (!text) return ['', ''];
  const frags: string[] = [];
  let data: unknown = null;
  try {
    data = JSON.parse(text);
  } catch {
    data = null;
  }
  if (data !== null) {
    const stack: unknown[] = [data];
    let seen = 0;
    while (stack.length > 0 && seen < maxItems) {
      const cur = stack.shift()!;
      if (Array.isArray(cur)) {
        for (const v of cur.slice(0, maxItems)) stack.push(v);
      } else if (cur && typeof cur === 'object') {
        for (const [k, v] of Object.entries(cur as Record<string, unknown>)) {
          if (QUALITY_FIELDS.includes(k) && (typeof v === 'string' || typeof v === 'number')) {
            frags.push(String(v).slice(0, 120));
          } else if (Array.isArray(v) || (v && typeof v === 'object')) {
            stack.push(v);
          }
        }
      }
      seen += 1;
    }
  }
  if (frags.length === 0) frags.push(text.slice(0, 3000));
  return detectQuality(frags.join(' ').slice(0, 8000));
}

/** 从一组 m3u8 RESOLUTION（如 "1920x1080"）推断最高画质档 */
export function qualityFromResolution(resolutions: string[]): QualityTier | '' {
  let best: QualityTier | '' = '';
  let bestRank = 0;
  for (const res of resolutions) {
    const [tier] = detectQuality(res);
    if (tier && QUALITY_RANK[tier] > bestRank) {
      best = tier;
      bestRank = QUALITY_RANK[tier];
    }
  }
  return best;
}
