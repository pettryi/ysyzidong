import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { buildProbePlan, createProbeContext, probeSite, probeSites } from '../src/probe';

const ALIVE_JSON = JSON.stringify({ class: [{ 1: '电影' }], list: [{ vod_id: 1, vod_name: '测试片' }] });
const EMPTY_JSON = JSON.stringify({ class: [], list: [] });
const NESTED_JSON = JSON.stringify({ code: 1, msg: 'ok', data: { list: [{ vod_id: 9, vod_name: '嵌套片' }] } });

async function startServer(): Promise<{ server: Server; base: string }> {
  const server = createServer((req, res) => {
    const url = req.url ?? '/';
    if (url.startsWith('/ok')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(ALIVE_JSON);
      return;
    }
    if (url.startsWith('/empty')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(EMPTY_JSON);
      return;
    }
    if (url.startsWith('/nested')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(NESTED_JSON);
      return;
    }
    if (url.startsWith('/xml')) {
      res.writeHead(200, { 'Content-Type': 'text/xml' });
      res.end('<?xml version="1.0"?><rss><list page="1"><video><id>1</id></video></list></rss>');
      return;
    }
    if (url.startsWith('/html')) {
      res.writeHead(200, { 'Content-Type': 'text/html' });
      res.end('<html><body>访问受限，请完成安全验证</body></html>');
      return;
    }
    if (url.startsWith('/forbidden')) {
      res.writeHead(403);
      res.end('forbidden');
      return;
    }
    if (url.startsWith('/gone')) {
      res.writeHead(410);
      res.end('gone');
      return;
    }
    if (url.startsWith('/slow')) {
      // 永不响应，触发超时
      return;
    }
    res.writeHead(404);
    res.end('not found');
  });

  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;
  return { server, base: `http://127.0.0.1:${port}` };
}

test('测活三态：200 有数据 alive，空结果 alive+empty', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const alive = await probeSite({ type: 1, api: `${base}/ok` }, ctx);
    assert.equal(alive.state, 'alive');
    assert.equal(alive.empty, false);

    const empty = await probeSite({ type: 1, api: `${base}/empty` }, ctx);
    assert.equal(empty.state, 'alive');
    assert.equal(empty.empty, true);
  } finally {
    server.close();
  }
});

test('嵌套信封：data.list 里的视频条目也能识别为真视频', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 1, api: `${base}/nested` }, ctx);
    assert.equal(result.state, 'alive');
    assert.equal(result.probeKind, 'vod');
    assert.ok(result.confidence === 'verified' || result.confidence === 'usable');
  } finally {
    server.close();
  }
});

test('测活三态：XML 接口 alive', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 0, api: `${base}/xml` }, ctx);
    assert.equal(result.state, 'alive');
  } finally {
    server.close();
  }
});

test('测活三态：404/410 判 dead，403 与人机验证归 uncertain', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    assert.equal((await probeSite({ type: 1, api: `${base}/nothere` }, ctx)).state, 'dead');
    assert.equal((await probeSite({ type: 1, api: `${base}/gone` }, ctx)).state, 'dead');
    assert.equal((await probeSite({ type: 1, api: `${base}/forbidden` }, ctx)).state, 'uncertain');
    assert.equal((await probeSite({ type: 1, api: `${base}/html` }, ctx)).state, 'uncertain');
  } finally {
    server.close();
  }
});

test('测活三态：超时归 uncertain，不判死', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 300, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 1, api: `${base}/slow` }, ctx);
    assert.equal(result.state, 'uncertain');
  } finally {
    server.close();
  }
});

test('死站保守判定：全程 404 的站点不会被误判为 alive', async () => {
  const server = createServer((req, res) => {
    res.writeHead(404);
    res.end('not found');
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 1, retryDelayMs: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 1, api: `http://127.0.0.1:${port}/x` }, ctx);
    // 404 只能是 dead / uncertain，绝不标 alive
    assert.notEqual(result.state, 'alive');
  } finally {
    server.close();
  }
});

test('3xx 跟随：http 跳 https、加尾斜杠这类正常站不再误判', async () => {
  const server = createServer((req, res) => {
    const url = req.url ?? '/';
    if (url === '/jump') {
      res.writeHead(301, { Location: '/ok' });
      res.end();
      return;
    }
    if (url === '/ok') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(ALIVE_JSON);
      return;
    }
    res.writeHead(404);
    res.end('not found');
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 1, api: `http://127.0.0.1:${port}/jump` }, ctx);
    assert.equal(result.state, 'alive');
  } finally {
    server.close();
  }
});

test('还原出来的首页 404 时不判死，按不确定保留', async () => {
  const server = createServer((req, res) => {
    if ((req.url ?? '').startsWith('/cfg/lib/rule.json')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ 首页推荐链接: `http://127.0.0.1:${(server.address() as AddressInfo).port}` }));
      return;
    }
    // 首页 404：很多站根路径不挂内容，不代表站死了
    res.writeHead(404);
    res.end('not found');
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite(
      { type: 3, api: 'csp_XBPQ', ext: './lib/rule.json' },
      ctx,
      `http://127.0.0.1:${port}/cfg/config.json`,
    );
    assert.equal(result.state, 'uncertain');
  } finally {
    server.close();
  }
});

test('同一个规则文件被多个站引用时只抓一次', async () => {
  let ruleHits = 0;
  const server = createServer((req, res) => {
    if ((req.url ?? '').startsWith('/cfg/lib/rule.json')) {
      ruleHits += 1;
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ 首页推荐链接: `http://127.0.0.1:${(server.address() as AddressInfo).port}` }));
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end(`<html><body>${'<a href="/v/1">片</a>'.repeat(5)}<div>${'内容。'.repeat(120)}</div></body></html>`);
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const origin = `http://127.0.0.1:${port}/cfg/config.json`;
    const sites = [
      { key: 'a', site: { type: 3, api: 'csp_XBPQ', ext: './lib/rule.json' }, origin },
      { key: 'b', site: { type: 3, api: 'csp_XYQHiker', ext: './lib/rule.json' }, origin },
    ];
    const results = await probeSites(sites, ctx, 2);
    assert.equal(results.get('a')!.state, 'alive');
    assert.equal(results.get('b')!.state, 'alive');
    assert.equal(ruleHits, 1);
  } finally {
    server.close();
  }
});

test('并发批量测活返回每个 key 的结果', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const results = await probeSites(
      [
        { key: 'a', site: { type: 1, api: `${base}/ok` } },
        { key: 'b', site: { type: 1, api: `${base}/nothere` } },
        { key: 'c', site: { type: 3, api: 'csp_AppYsV2' } },
      ],
      ctx,
      3,
    );
    assert.equal(results.get('a')!.state, 'alive');
    assert.equal(results.get('b')!.state, 'dead');
    assert.equal(results.get('c')!.state, 'uncertain');
  } finally {
    server.close();
  }
});

/** 通用壳（XBPQ/XYQHiker）的站：ext 是规则文件路径，真实域名写在文件里 */
test('ext 是规则文件路径时：抓文件 → 抽域名 → 探首页判 alive', async () => {
  const RULE = JSON.stringify({
    规则名: 'PPT',
    首页推荐链接: 'PLACEHOLDER_HOME',
    首页片单链接加前缀: 'PLACEHOLDER_HOME',
    分类链接: 'PLACEHOLDER_HOME/cat/{cateId}?page={catePg}',
  });
  const HTML = `<!doctype html><html><body>
    <a href="/v/1">片1</a><a href="/v/2">片2</a><a href="/v/3">片3</a>
    <div>${'影视内容占位文字。'.repeat(30)}</div>
  </body></html>`;

  const server = createServer((req, res) => {
    const url = req.url ?? '/';
    if (url.startsWith('/cfg/lib/rule.json')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(RULE.replace(/PLACEHOLDER_HOME/g, `http://127.0.0.1:${(server.address() as AddressInfo).port}`));
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end(HTML);
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const site = { type: 3, api: 'csp_XBPQ', ext: './lib/rule.json' };
    const plan = buildProbePlan(site);
    assert.equal(plan.urls.length, 0);
    assert.equal(plan.extRef, './lib/rule.json');

    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite(site, ctx, `http://127.0.0.1:${port}/cfg/config.json`);
    assert.equal(result.state, 'alive');
    assert.equal(result.reconstructed, true);
    assert.match(result.reason, /HTML/);
  } finally {
    server.close();
  }
});

test('ext 规则文件拿不到时仍按 uncertain 保留，不判死', async () => {
  const { server, base } = await startServer();
  try {
    const ctx = createProbeContext({ timeoutMs: 1000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite({ type: 3, api: 'csp_XBPQ', ext: './lib/missing.json' }, ctx, `${base}/cfg/config.json`);
    assert.equal(result.state, 'uncertain');
    assert.equal(result.unresolved, true);
  } finally {
    server.close();
  }
});

test('HTML 是空壳页时不因 allowHtml 误判 alive', async () => {
  const server = createServer((req, res) => {
    if ((req.url ?? '').startsWith('/cfg/lib/rule.json')) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ 首页推荐链接: `http://127.0.0.1:${(server.address() as AddressInfo).port}` }));
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end('<html><body></body></html>');
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as AddressInfo;

  try {
    const ctx = createProbeContext({ timeoutMs: 2000, retryDead: 0, allowPrivate: true }, async () => {});
    const result = await probeSite(
      { type: 3, api: 'csp_XBPQ', ext: './lib/rule.json' },
      ctx,
      `http://127.0.0.1:${port}/cfg/config.json`,
    );
    assert.equal(result.state, 'uncertain');
  } finally {
    server.close();
  }
});
