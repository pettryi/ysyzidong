import type { SiteConfig } from './types.js';

/** 站名/key 命中黑名单关键词 */
function nameHit(site: SiteConfig, keywords: string[]): boolean {
  if (keywords.length === 0) return false;
  const hay = `${site.name ?? ''}\n${site.key ?? ''}`.toLowerCase();
  return keywords.some((k) => k && hay.includes(k.toLowerCase()));
}

/** jar / spider 类名命中黑名单（csp_Xxx、py_Xxx、js_Xxx 类名） */
function jarClassHit(site: SiteConfig, classes: string[]): boolean {
  if (classes.length === 0) return false;
  const hay = [site.jar, site.api, (site as Record<string, unknown>).spider]
    .map((v) => String(v ?? ''))
    .join('\n')
    .toLowerCase();
  return classes.some((c) => c && hay.includes(c.toLowerCase()));
}

/** 站点是否命中任一黑名单（命中即从产物剔除） */
export function matchesBlacklist(site: SiteConfig, names: string[], jarClasses: string[]): boolean {
  return nameHit(site, names) || jarClassHit(site, jarClasses);
}

/** 成人站站名脱敏：配置了代号时，把站名整体替换为代号，真实名称不写进产物/报告 */
export function maskAdultName(site: SiteConfig, mask: string): void {
  if (!mask) return;
  if (typeof site.name === 'string' && site.name.trim()) site.name = mask;
}
