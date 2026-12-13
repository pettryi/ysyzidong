/**
 * 把订阅里引用的外部 jar 镜像到本仓库（jar/ 目录），多个配置源合并去重。
 *
 * 为什么放在 Actions 里跑：jar 是二进制，本地连接器只能写文本文件，
 * 只有 CI 里才有 git 和稳定的外网，所以镜像动作必须在这里完成。
 *
 * 输入（环境变量）：
 *   SOURCES  逗号或换行分隔的订阅地址，默认主仓 all.json + 成人仓 adult.json
 *   LIMIT    只处理引用站点最多的前 N 个（0 = 全部）
 *   DRY      设 1 时只列目标不下载，用来预演
 *
 * 触发文件 jar-mirror/trigger/job.json 里的 sources / limit 会被优先读取。
 *
 * 安全约束：
 *  - 只镜像「能下载到且是合法 zip」的 jar，拿不到的直接跳过并记进 index.json 的 failed
 *  - 文件名带 md5 前 8 位，同名不同内容不会互相覆盖
 *  - 记录原地址、md5、sha256、字节数、被哪些配置源引用
 *  - 已存在的文件不重复下载；抓不到的 3 天内不再重试（冷却）
 */
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { existsSync, readFileSync } from 'node:fs';

const DEFAULT_SOURCES = [
  'https://pettryi.github.io/ysyzidong/all.json',
  'https://cdn.jsdelivr.net/gh/pettryi/tvbox-subscribe-adult@gh-pages/adult.json',
];
const SOURCES = (process.env.SOURCES ?? '')
  .split(/[,\n]/)
  .map((s) => s.trim())
  .filter(Boolean);
const TARGETS = SOURCES.length > 0 ? SOURCES : DEFAULT_SOURCES;

/** 触发文件兜底：workflow 里的 shell 解析偶尔拿不到值，这里直接读 json 更稳 */
function jobFile() {
  try {
    return JSON.parse(readFileSync('jar-mirror/trigger/job.json', 'utf-8'));
  } catch {
    return {};
  }
}
const job = (process.env.SOURCES ?? '').trim() ? {} : jobFile();
const LIMIT = Number(process.env.LIMIT ?? '') || Number(job.limit ?? 0) || 0;
/** 抓不到的目标冷却天数：默认 3 天内不再重试，避免每次运行空转 */
const FAIL_TTL_DAYS = Number(process.env.FAIL_TTL_DAYS ?? '3') || 3;
if (!(process.env.SOURCES ?? '').trim() && Array.isArray(job.sources) && job.sources.length > 0) {
  TARGETS.length = 0;
  TARGETS.push(...job.sources);
}
const JAR_DIR = 'jar';
const INDEX_FILE = `${JAR_DIR}/index.json`;

function rawOf(url) {
  const proxied = url.match(/^https?:\/\/[^/]*gh-?proxy[^/]*\/(https?:\/\/.+)$/i);
  if (proxied) return proxied[1];
  const jsd = url.match(/^https?:\/\/cdn\.jsdelivr\.net\/gh\/([^@]+)@([^/]+)\/(.+)$/i);
  if (jsd) return `https://raw.githubusercontent.com/${jsd[1]}/${jsd[2]}/${jsd[3]}`;
  return url;
}

function candidates(url) {
  const out = [{ url, tag: 'direct' }];
  const raw = rawOf(url);
  if (raw !== url) out.push({ url: raw, tag: 'raw' });
  const m = raw.match(/^https?:\/\/raw\.githubusercontent\.com\/([^/]+)\/([^/]+)\/([^/]+)\/(.+)$/i);
  if (m) {
    out.push({ url: `https://cdn.jsdelivr.net/gh/${m[1]}/${m[2]}@${m[3]}/${m[4]}`, tag: 'jsdelivr' });
    out.push({ url: `https://ghproxy.net/${raw}`, tag: 'ghproxy' });
    out.push({ url: `https://gh-proxy.com/${raw}`, tag: 'gh-proxy' });
  }
  if (url.startsWith('http://')) out.push({ url: url.replace('http://', 'https://'), tag: 'https' });
  return out;
}

function splitJar(field) {
  const parts = String(field).split(';');
  const url = (parts[0] ?? '').trim();
  const pin = parts.find((p) => /^md5;/i.test(p.trim()));
  return { url, pin: pin ? pin.trim().slice(4) : '' };
}

function safeName(url, md5) {
  const base = decodeURIComponent(url.split('?')[0].split('/').pop() ?? 'spider.jar').replace(/[^\w.\-\u4e00-\u9fa5]/g, '_');
  const stem = base.replace(/\.(jar|zip)$/i, '') || 'spider';
  return `${stem}-${md5.slice(0, 8)}.jar`;
}

async function download(url) {
  let last = '';
  for (const c of candidates(url)) {
    for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
        const res = await fetch(c.url, {
          signal: AbortSignal.timeout(30000),
          headers: { 'User-Agent': 'Mozilla/5.0', Accept: '*/*' },
          redirect: 'follow',
        });
        const buf = Buffer.from(await res.arrayBuffer());
        if (res.status === 200 && buf.length > 4 && buf.readUInt32LE(0) === 0x04034b50) {
          return { ok: true, buf, via: c.tag };
        }
        last = `HTTP ${res.status} / ${buf.length}B`;
      } catch (err) {
        last = String(err?.message ?? err).slice(0, 100);
      }
    }
  }
  return { ok: false, error: last, via: 'none' };
}

function labelOf(configUrl) {
  const tail = configUrl.split('/').filter(Boolean).pop() ?? configUrl;
  return tail.replace(/\.json$/i, '');
}

async function collectUsage() {
  /** url → { url, sites:Set, sources:Set } */
  const usage = new Map();
  for (const configUrl of TARGETS) {
    let cfg;
    try {
      const res = await fetch(configUrl, { signal: AbortSignal.timeout(60000) });
      cfg = await res.json();
    } catch (err) {
      console.log(`  ! 配置抓取失败 ${configUrl}：${String(err?.message ?? err).slice(0, 80)}`);
      continue;
    }
    const sites = Array.isArray(cfg.sites) ? cfg.sites : [];
    const label = labelOf(configUrl);
    console.log(`  读 ${label}：${sites.length} 个站点`);

    const add = (field, siteName) => {
      if (!/^https?:\/\//i.test(String(field ?? ''))) return;
      const { url, pin } = splitJar(field);
      if (!/\.(jar|zip)(\?|$)/i.test(url)) return;
      const item = usage.get(url) ?? { url, sites: new Set(), sources: new Set(), pin: '' };
      if (siteName) item.sites.add(`${label}:${siteName}`);
      item.sources.add(label);
      if (pin) item.pin = pin;
      usage.set(url, item);
    };

    for (const site of sites) {
      if (Number(site.type ?? 0) !== 3) continue;
      add(site.jar, String(site.name ?? ''));
    }
    add(cfg.spider, '（全局 spider）');
  }
  return Array.from(usage.values())
    .map((x) => ({ url: x.url, sites: x.sites.size, sources: Array.from(x.sources), pin: x.pin }))
    .sort((a, b) => b.sites - a.sites);
}

async function main() {
  console.log(`配置源 ${TARGETS.length} 个：`);
  for (const t of TARGETS) console.log(`  - ${t}`);
  const targets = await collectUsage();
  const picked = LIMIT > 0 ? targets.slice(0, LIMIT) : targets;
  console.log(`\njar 引用去重后 ${targets.length} 个，本次处理 ${picked.length} 个`);

  if (process.env.DRY) {
    for (const t of picked) console.log(`  · ${t.sites} 站 [${t.sources.join(',')}] ${t.url}`);
    console.log('DRY 模式，只列目标不下载');
    return;
  }

  await mkdir(JAR_DIR, { recursive: true });
  const index = existsSync(INDEX_FILE)
    ? JSON.parse(await readFile(INDEX_FILE, 'utf-8'))
    : { generatedAt: '', entries: [], failed: [] };
  const byOriginal = new Map(index.entries.map((e) => [e.original, e]));
  const failed = new Map((index.failed ?? []).map((f) => [f.original, f]));

  let added = 0;
  let skipped = 0;

  for (const item of picked) {
    const known = byOriginal.get(item.url);
    if (known && existsSync(`${JAR_DIR}/${known.file}`)) {
      // 已镜像过：只补记新出现的引用来源
      known.sources = Array.from(new Set([...(known.sources ?? []), ...item.sources]));
      known.sites = Math.max(known.sites ?? 0, item.sites);
      skipped += 1;
      continue;
    }
    const dead = failed.get(item.url);
    if (dead && Date.now() - Date.parse(dead.failedAt ?? 0) < FAIL_TTL_DAYS * 864e5) {
      // 近期抓过且失败的先冷却，避免每次运行都空转几十分钟
      dead.sites = Math.max(dead.sites ?? 0, item.sites);
      dead.sources = Array.from(new Set([...(dead.sources ?? []), ...item.sources]));
      console.log(`  - 冷却中跳过 ${item.url.slice(0, 70)}（${dead.error}）`);
      continue;
    }
    const got = await download(item.url);
    if (!got.ok) {
      failed.set(item.url, {
        original: item.url,
        error: got.error,
        sites: item.sites,
        sources: item.sources,
        failedAt: new Date().toISOString(),
      });
      console.log(`  ✗ ${item.sites} 站 ${got.error} ${item.url.slice(0, 70)}`);
      continue;
    }
    const md5 = createHash('md5').update(got.buf).digest('hex');
    const sha256 = createHash('sha256').update(got.buf).digest('hex');
    const file = safeName(item.url, md5);
    await writeFile(`${JAR_DIR}/${file}`, got.buf);
    byOriginal.set(item.url, {
      original: item.url,
      file,
      md5,
      sha256,
      bytes: got.buf.length,
      sites: item.sites,
      sources: item.sources,
      pin: item.pin,
      via: got.via,
      fetchedAt: new Date().toISOString(),
    });
    failed.delete(item.url);
    added += 1;
    console.log(`  ✓ ${item.sites} 站 ${(got.buf.length / 1024).toFixed(0)}KB ${file}`);
  }

  const payload = {
    generatedAt: new Date().toISOString(),
    note: '镜像自公开配置引用的第三方 jar，仅作可达性兜底；版权归原作者',
    sources: TARGETS,
    entries: Array.from(byOriginal.values()).sort((a, b) => b.sites - a.sites),
    failed: Array.from(failed.values()).sort((a, b) => b.sites - a.sites),
  };
  await writeFile(INDEX_FILE, `${JSON.stringify(payload, null, 2)}\n`);
  console.log(
    `\n新增 ${added}，已存在跳过 ${skipped}，累计 ${payload.entries.length} 个可用镜像，${payload.failed.length} 个抓不到`,
  );
}

await main();
