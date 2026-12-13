// 把成人单仓「依赖外部仓库」的两类资源搬到自己仓库：
//   1. jar（爬虫容器）→ 换成 jar/ 目录里的镜像副本
//   2. ext / api 指向的配套资源（XYQHiker 的 json、GM 的 userScript、py 脚本）→ 下载到 adult-assets/
//
// 为什么必须搬：这些字段原本是 `./lib/x.json`、`./js/x.user.js` 这种相对路径，
// 客户端会按「配置所在目录」去取；配置一旦被合并到本仓库，原目录不存在，站点就表现为分类/列表全空。
// 构建阶段已把相对路径绝对化到上游地址（src/normalize.ts），这里再把上游文件抓到自己仓库，
// 与订阅 JSON 同 host 发布——JSON 拉得到，资源就拉得到。
//
// 产出：dist/adult.json（主产物）+ 同内容的 dist/adult-mirror.json（兼容旧测试地址）。
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, extname } from 'node:path';

const distDir = process.argv[2] ?? 'dist';
const jarDir = 'jar';
const indexPath = join(jarDir, 'index.json');
const assetDir = join(distDir, 'adult-assets');

const repo = process.env.GITHUB_REPOSITORY ?? 'pettryi/ysyzidong';
const base = (process.env.GITHUB_PAGES_URL ?? `https://raw.githubusercontent.com/${repo}/gh-pages`).replace(/\/+$/, '');

const adultPath = join(distDir, 'adult.json');
if (!existsSync(adultPath)) {
  console.log(`跳过：缺少 ${adultPath}`);
  process.exit(0);
}

const adult = JSON.parse(readFileSync(adultPath, 'utf-8'));
const sites = [...(adult.sites ?? [])];

// —— 一、jar 换成本仓镜像 ——
const jarIndex = existsSync(indexPath) ? JSON.parse(readFileSync(indexPath, 'utf-8')) : { entries: [] };
const jarEntries = Array.isArray(jarIndex.entries) ? jarIndex.entries : Object.values(jarIndex.entries ?? {});
const byUrl = new Map();
const byMd5 = new Map();
for (const entry of jarEntries) {
  if (!entry?.file || !entry.md5) continue;
  if (entry.original) byUrl.set(entry.original.split(';')[0].trim(), entry);
  byMd5.set(String(entry.md5).toLowerCase(), entry);
}

const copiedJars = new Set();
let jarRewritten = 0;
let jarSkipped = 0;

for (let i = 0; i < sites.length; i += 1) {
  const site = sites[i];
  if (typeof site.jar !== 'string' || !site.jar.trim()) continue;
  const parts = site.jar.split(';').map((s) => s.trim());
  const url = parts[0];
  const pin = parts[2]?.toLowerCase();
  const hit = (pin && byMd5.get(pin)) || byUrl.get(url);
  const src = hit ? join(jarDir, hit.file) : null;
  if (!hit || !src || !existsSync(src)) {
    jarSkipped += 1;
    continue;
  }
  if (!copiedJars.has(hit.file)) {
    mkdirSync(join(distDir, 'jar'), { recursive: true });
    const dest = join(distDir, 'jar', hit.file);
    copyFileSync(src, dest);
    if (statSync(dest).size !== statSync(src).size) throw new Error(`复制不完整：${hit.file}`);
    copiedJars.add(hit.file);
  }
  sites[i] = { ...site, jar: `${base}/jar/${hit.file};md5;${hit.md5}` };
  jarRewritten += 1;
}

// —— 二、ext / api 配套资源搬到本仓 ——
const ASSET_LIMIT = 240;
const ASSET_BYTES_LIMIT = 60 * 1024 * 1024;
const CHANNELS = (url) => [url.replace(/^http:\/\//i, 'https://'), url];

// 只搬明确的文件：`ext` 里还有站点根地址（`https://host`）、带凭据的 `https://host|key`、
// `null$$$https://…$$$proxy` 这类复合值，把首页 HTML 抓来当配置只会把能用的站弄坏。
function isFileRef(value) {
  if (typeof value !== 'string') return false;
  const raw = value.trim();
  if (!/^https?:\/\//i.test(raw)) return false;
  if (raw.includes('|') || raw.includes('$$$') || raw.includes(' ')) return false;
  try {
    const url = new URL(raw);
    return /\.(json|js|py|txt)(\?|#|$)/i.test(url.pathname + url.search);
  } catch {
    return false;
  }
}

function assetUrlsOf(site) {
  const urls = [];
  const push = (v) => {
    if (isFileRef(v)) urls.push(v.trim());
  };
  if (typeof site.ext === 'string') push(site.ext);
  else if (site.ext && typeof site.ext === 'object' && !Array.isArray(site.ext)) {
    for (const field of ['userScript', 'url', 'api', 'ext']) push(site.ext[field]);
  }
  if (typeof site.api === 'string' && /^https?:\/\//i.test(site.api.trim()) && /\.(js|py|json|txt)(\?|$)/i.test(site.api.trim())) {
    push(site.api);
  }
  return urls;
}

const assetTargets = new Set();
for (const site of sites) for (const url of assetUrlsOf(site)) assetTargets.add(url);

const assetMap = new Map();
let assetBytes = 0;
let assetFailed = 0;
const queue = [...assetTargets].slice(0, ASSET_LIMIT);
mkdirSync(assetDir, { recursive: true });

const fetchAsset = async (url) => {
  for (const channel of CHANNELS(url)) {
    try {
      const res = await fetch(channel, {
        headers: { 'User-Agent': 'Mozilla/5.0', Accept: '*/*' },
        signal: AbortSignal.timeout(25000),
        redirect: 'follow',
      });
      if (!res.ok) continue;
      const buf = Buffer.from(await res.arrayBuffer());
      if (buf.length === 0) continue;
      return buf;
    } catch {
      /* 换通道重试 */
    }
  }
  return null;
};

const worker = async () => {
  for (;;) {
    const url = queue.shift();
    if (!url) return;
    if (assetBytes > ASSET_BYTES_LIMIT) return;
    const buf = await fetchAsset(url);
    if (!buf) {
      assetFailed += 1;
      continue;
    }
    const hash = createHash('sha1').update(url).digest('hex').slice(0, 12);
    let ext = '';
    try {
      ext = extname(new URL(url).pathname).toLowerCase();
    } catch {
      ext = '';
    }
    if (!/^\.[a-z0-9]{1,5}$/.test(ext)) ext = '.txt';
    const file = `${hash}${ext}`;
    writeFileSync(join(assetDir, file), buf);
    assetBytes += buf.length;
    assetMap.set(url, `${base}/adult-assets/${file}`);
  }
};

await Promise.all(Array.from({ length: Math.min(8, Math.max(1, queue.length)) }, worker));

for (let i = 0; i < sites.length; i += 1) {
  const site = sites[i];
  let changed = false;
  const next = { ...site };
  if (typeof site.ext === 'string' && assetMap.has(site.ext)) {
    next.ext = assetMap.get(site.ext);
    changed = true;
  } else if (site.ext && typeof site.ext === 'object' && !Array.isArray(site.ext)) {
    const ext = { ...site.ext };
    for (const field of ['userScript', 'url', 'api', 'ext']) {
      const v = ext[field];
      if (typeof v === 'string' && assetMap.has(v)) {
        ext[field] = assetMap.get(v);
        changed = true;
      }
    }
    if (changed) next.ext = ext;
  }
  if (typeof site.api === 'string' && assetMap.has(site.api)) {
    next.api = assetMap.get(site.api);
    changed = true;
  }
  if (changed) sites[i] = next;
}

// —— 三、落盘（自检通过才写） ——
const out = {
  ...adult,
  name: adult.name ?? '成人专区',
  warningText: 'jar 与 ext 配套资源均由本仓库托管（同一 host）；若上游站点本身失效仍会打不开',
  sites,
};

if (sites.length !== (adult.sites ?? []).length) throw new Error('站点数发生变化，拒绝写出');
const missingKey = sites.filter((s) => !s.key);
if (missingKey.length > 0) throw new Error(`${missingKey.length} 个站点缺少 key，拒绝写出`);

const text = JSON.stringify(out, null, 2) + '\n';
JSON.parse(text);
for (const name of ['adult.json', 'adult-mirror.json']) writeFileSync(join(distDir, name), text);

let jarBytes = 0;
for (const file of copiedJars) jarBytes += statSync(join(jarDir, file)).size;
const digest = createHash('sha256').update(text).digest('hex').slice(0, 12);
console.log(
  `jar：改写 ${jarRewritten} 站 / 跳过 ${jarSkipped} 站，托管 ${copiedJars.size} 个（${(jarBytes / 1048576).toFixed(1)}MB）`,
);
console.log(
  `ext/api：目标 ${assetTargets.size} 个，成功 ${assetMap.size}，失败 ${assetFailed}，` +
    `共 ${(assetBytes / 1048576).toFixed(1)}MB`,
);
console.log(`产出 ${adultPath} 与 adult-mirror.json，site 数 ${sites.length}（sha256 ${digest}）`);
