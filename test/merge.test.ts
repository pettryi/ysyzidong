import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mergeSections, buildSingleConfig } from '../src/merge';
import type { ResolvedRepo, SingleConfig } from '../src/types';

function repo(name: string, config: Partial<SingleConfig>): ResolvedRepo {
  return {
    sourceId: `s-${name}`,
    name,
    origin: 'https://example.com/box.json',
    config: config as SingleConfig,
    siteCount: 0,
    depth: 0,
  };
}

test('全局段：headers/proxy/danmaku 合并去重并写进产物', () => {
  const warnings: string[] = [];
  const sections = mergeSections(
    [
      repo('a', {
        headers: [{ host: 'hlsztemgsplive.miguvideo.com', header: { 'User-Agent': 'okHttp/Mod-1.5.0.0' } }],
        proxy: ['raw.githubusercontent.com', 'googlevideo.com'],
        danmaku: 'http://127.0.0.1:9978/proxy?do=danmaku&name={name}',
      }),
      repo('b', {
        headers: [{ host: 'hlsztemgsplive.miguvideo.com', header: { 'User-Agent': 'okHttp/Mod-1.5.0.0' } }],
        proxy: ['googlevideo.com'],
      }),
    ],
    warnings,
  );

  assert.equal(sections.headers.length, 1);
  assert.equal(sections.proxy.length, 2);
  assert.equal(sections.danmaku, 'http://127.0.0.1:9978/proxy?do=danmaku&name={name}');

  const out = buildSingleConfig([], sections);
  assert.deepEqual(out.headers, sections.headers);
  assert.deepEqual(out.proxy, sections.proxy);
  assert.equal(out.danmaku, sections.danmaku);
});

test('全局段：无声明时产物不出现对应空段', () => {
  const sections = mergeSections([repo('a', {})], []);
  const out = buildSingleConfig([], sections);
  assert.equal(out.headers, undefined);
  assert.equal(out.proxy, undefined);
  assert.equal(out.danmaku, undefined);
});
