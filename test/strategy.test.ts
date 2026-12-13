import { test } from 'node:test';
import assert from 'node:assert/strict';
import { detectQuality, qualityFromBody, qualityFromResolution } from '../src/quality';
import { extractApiFromScript, rankKey } from '../src/probe';
import { matchesBlacklist, maskAdultName } from '../src/blacklist';
import type { SiteConfig } from '../src/types';

test('画质识别：明确分辨率档位命中，泛指词不算证据', () => {
  assert.equal(detectQuality('4K 蓝光原盘')[0], '4k');
  assert.equal(detectQuality('2160P 超高清')[0], '4k');
  assert.equal(detectQuality('1080P FHD')[0], '1080p');
  assert.equal(detectQuality('720P')[0], '720p');
  assert.equal(detectQuality('480P 标清')[0], 'sd');
  // “高清/超清/HD”这类泛指不能误判
  assert.equal(detectQuality('HD 高清超清')[0], '');
  assert.equal(detectQuality('')[0], '');
});

test('画质识别：从响应体结构化字段取最高档', () => {
  const body = JSON.stringify({ list: [{ vod_name: '片子', vod_remarks: '1080P' }] });
  assert.equal(qualityFromBody(body)[0], '1080p');
  assert.equal(qualityFromResolution(['1920x1080', '1280x720']), '1080p');
  assert.equal(qualityFromResolution([]), '');
});

test('脚本抠接口：从 csp/js 文本正则提取 api.php', () => {
  const script = `var url = "https://demo.com/api.php/provide/vod/?ac=list"; const x = '/api.php/vod';`;
  const apis = extractApiFromScript(script);
  assert.ok(apis.some((u) => u.includes('demo.com/api.php/provide/vod')));
  assert.equal(extractApiFromScript('no api here').length, 0);
});

test('排序键：vod > empty > spider > fail，同级媒体可达优先，再按耗时升序', () => {
  assert.ok(rankKey({ probeKind: 'vod', latencyMs: 500 })[0] < rankKey({ probeKind: 'empty', latencyMs: 10 })[0]);
  assert.ok(rankKey({ probeKind: 'empty', latencyMs: 10 })[0] < rankKey({ probeKind: 'spider', latencyMs: 10 })[0]);
  assert.ok(rankKey({ probeKind: 'spider', latencyMs: 10 })[0] < rankKey({ probeKind: 'fail', latencyMs: 10 })[0]);
  assert.ok(rankKey({ probeKind: 'vod', latencyMs: 300, media: 'ok' })[1] < rankKey({ probeKind: 'vod', latencyMs: 100, media: 'fail' })[1]);
  assert.ok(rankKey({ probeKind: 'vod', latencyMs: 300 })[2] < rankKey({ probeKind: 'vod', latencyMs: 900 })[2]);
});

test('黑名单：站名与 jar 类名命中剔除；未命中保留', () => {
  const site: SiteConfig = { name: '测试站', key: 'test', api: 'https://a.com/api.php/vod' };
  assert.equal(matchesBlacklist(site, ['测试'], []), true);
  assert.equal(matchesBlacklist(site, ['不存在'], []), false);
  const jarSite: SiteConfig = { name: '爬虫站', api: 'csp_BadClass', jar: '' };
  assert.equal(matchesBlacklist(jarSite, [], ['badclass']), true);
});

test('成人站名脱敏：代号非空时替换站名', () => {
  const site: SiteConfig = { name: '真实成人站名', api: 'https://x.com/api' };
  maskAdultName(site, '1BJ');
  assert.equal(site.name, '1BJ');
  const kept: SiteConfig = { name: '普通站', api: 'https://y.com/api' };
  maskAdultName(kept, '');
  assert.equal(kept.name, '普通站');
});
