// 把「所有单源产物」里引用的配套资源搬到自己仓库。
//
// 背景：很多源的站点写作 `ext: "./lib/x.json"`、`api: "./py/x.py"`。这类相对路径按「配置所在目录」解析，
// 源被合并到本仓库后目录变了，客户端取到 404，站点就变成空白列表。构建阶段已把相对路径绝对化到上游地址
// （src/normalize.ts），这里再把上游文件抓进 dist/assets/，与订阅同 host 发布：
//   JSON 拉得到 → 资源也拉得到。
//
// 处理范围：all.json、site/*.json、merged/*.json（adult.json 由 adult-jar-pages.mjs 单独负责，含 jar 换源）。
// 失败不致命：抓不到的文件保留上游原地址，并在日志里报数。
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, extname } from 'node:path';

const distDir = process.argv[2] ?? 'dist';
const assetDir = join(distDir, 'assets');
const repo = process.env.GITHUB_REPOSITORY ?? 'pettryi/ysyzidong';
const base = (process.env.GITHUB_PAGES_URL ?? `https://raw.githubusercontent.com/${repo}/gh-pages`).replace(/\/+$/, '');

const ASSET_LIMIT = 2600;
const BYTES_LIMIT = 250 * 1024 * 1024;
const TIME_BUDGET_MS = 10 * 60 * 1000;
const startedAt = Date.now();

function listJson(dir) {
  try {
    return readdirSync(dir)
      .filter((f) => f.toLowerCase().endsWith('.json'))
      .map((f) => join(dir, f));
  } catch {
    return [];
  }
}

const targets = [join(distDir, 'all.json'), ...listJson(join(distDir, 'site')), ...listJson(join(distDir, 'merged'))].filter(
  (f) => existsSync(f) && !/adult(-mirror)?\.json$/.test(f),
);

if (targets.length === 0) {
  console.log('跳过：没有需要处理的产物');
  process.exit(0);
}

const docs = targets.map((file) => ({ file, json: JSON.parse(readFileSync(file, 'utf-8')) }));

const isSelf = (url) => url.startsWith(base) || /pettryi\.github\.io\/(?:yingshicang|ysyzidong)\/(assets|adult-assets)\//.test(url);
const isHttp = (v) => typeof v === 'string' && /^https?:\/\//i.test(v.trim());

/**
 * 只搬「明确的文件」。`ext` 里还有大量是站点根地址（`https://www.xxx.com`）或带凭据的
 * `https://host|key`、`null$$$https://...$$$proxy` 这类复合值——把首页 HTML 抓来当配置，
 * 只会把本来能用的站点弄坏。
 */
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
    if (!isFileRef(v)) return;
    const url = v.trim();
    if (isSelf(url)) return;
    urls.push(url);
  };
  if (typeof site.ext === 'string') push(site.ext);
  else if (site.ext && typeof site.ext === 'object' && !Array.isArray(site.ext)) {
    for (const field of ['userScript', 'url', 'api', 'ext']) push(site.ext[field]);
  }
  const api = site.api;
  if (isHttp(api) && /\.(js|py|json|txt)(\?|$)/i.test(api.trim())) push(api);
  return urls;
}

const need = new Set();
for (const { json } of docs) {
  for (const site of json.sites ?? []) for (const url of assetUrlsOf(site)) need.add(url);
}

const urlToFile = new Map();
let bytes = 0;
let failed = 0;
mkdirSync(assetDir, { recursive: true });

const queue = [...need].slice(0, ASSET_LIMIT);

async function fetchAsset(url) {
  const channels = [url.replace(/^http:\/\//i, 'https://'), url];
  for (const channel of channels) {
    try {
      const res = await fetch(channel, {
        headers: { 'User-Agent': 'Mozilla/5.0', Accept: '*/*' },
        signal: AbortSignal.timeout(15000),
        redirect: 'follow',
      });
      if (!res.ok) continue;
      const buf = Buffer.from(await res.arrayBuffer());
      if (buf.length === 0) continue;
      return buf;
    } catch {
      /* 换通道再试 */
    }
  }
  return null;
}

async function worker() {
  for (;;) {
    if (Date.now() - startedAt > TIME_BUDGET_MS) return;
    const url = queue.shift();
    if (!url) return;
    if (bytes > BYTES_LIMIT) return;
    const buf = await fetchAsset(url);
    if (!buf) {
      failed += 1;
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
    const name = `${hash}${ext}`;
    writeFileSync(join(assetDir, name), buf);
    bytes += buf.length;
    urlToFile.set(url, `${base}/assets/${name}`);
  }
}

await Promise.all(Array.from({ length: Math.min(12, Math.max(1, queue.length)) }, worker));

// 清单：原始地址 → 本仓文件，便于核对与排查
writeFileSync(
  join(assetDir, 'index.json'),
  JSON.stringify(
    {
      generatedAt: new Date().toISOString(),
      total: need.size,
      hosted: urlToFile.size,
      failed,
      entries: Object.fromEntries(urlToFile),
    },
    null,
    1,
  ) + '\n',
);

let rewritten = 0;
for (const doc of docs) {
  let changed = false;
  const json = doc.json;
  const before = (json.sites ?? []).length;
  json.sites = (json.sites ?? []).map((site) => {
    const remap = (value) => {
      if (typeof value !== 'string') return value;
      return urlToFile.get(value.trim()) ?? value;
    };

    let ext = site.ext;
    if (typeof ext === 'string' && urlToFile.has(ext.trim())) {
      ext = remap(ext);
    } else if (ext && typeof ext === 'object' && !Array.isArray(ext)) {
      const clone = { ...ext };
      for (const field of ['userScript', 'url', 'api', 'ext']) {
        if (typeof clone[field] === 'string' && urlToFile.has(clone[field].trim())) {
          clone[field] = remap(clone[field]);
        }
      }
      ext = clone;
    }

    let api = site.api;
    if (typeof api === 'string' && urlToFile.has(api.trim())) {
      api = remap(api);
    }

    const extChanged = ext !== site.ext && JSON.stringify(ext) !== JSON.stringify(site.ext);
    const apiChanged = api !== site.api;
    if (!extChanged && !apiChanged) return site;
    changed = true;
    rewritten += 1;
    return { ...site, ext, api };
  });

  if (!changed) continue;
  // 落盘前自检：必须还能解析、站点数不变
  const text = JSON.stringify(json);
  const parsed = JSON.parse(text);
  if (!Array.isArray(parsed.sites) || parsed.sites.length !== before) {
    throw new Error(`${doc.file} 自检失败，拒绝写出`);
  }
  writeFileSync(doc.file, text);
}

// 紧凑写回：电视端拉订阅常只有十几秒超时，缩进空白足以把 1MB 级的全量产物推到加载失败。
// 内容不变，只是去掉 JSON.stringify 的 2 空格缩进。
for (const doc of docs) writeFileSync(doc.file, JSON.stringify(doc.json) + '\n');

// multi.json：给「全部合集」补一条 jsDelivr 加速入口。全量大仓在部分网络下 Pages 要 30s+，
// 电视端直接超时、表现为「这条线路里没有站」；两条地址内容相同，用户任选其一。
const multiFile = join(distDir, 'multi.json');
if (existsSync(multiFile)) {
  try {
    const multi = JSON.parse(readFileSync(multiFile, 'utf-8'));
    const urls = Array.isArray(multi.urls) ? multi.urls : [];
    const [owner, repoName] = repo.split('/');
    const base0 = urls.find((u) => u && u.name === '全部合集');
    const exists = urls.some((u) => u && u.name === '全部合集（加速）');
    if (base0 && owner && repoName && !exists) {
      const at = urls.indexOf(base0);
      urls.splice(at + 1, 0, {
        name: '全部合集（加速）',
        url: `https://cdn.jsdelivr.net/gh/${owner}/${repoName}@gh-pages/all.json`,
      });
      writeFileSync(multiFile, JSON.stringify({ ...multi, urls }) + '\n');
      console.log('multi.json：已并列「全部合集（加速）」jsDelivr 入口');
    }
  } catch {
    /* multi.json 缺失或损坏不影响主流程 */
  }
}

console.log(
  `配套资源自托管：产物 ${targets.length} 个，引用 ${need.size} 个，成功 ${urlToFile.size}，失败 ${failed}，` +
    `共 ${(bytes / 1048576).toFixed(2)}MB，改写站点 ${rewritten} 处`,
);
