import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dailyPick, weeklyPick, weeklyEligible } from '../src/curate.js';
import type { SiteEntry } from '../src/dedupe.js';
import { deriveConfidence, type ProbeResult } from '../src/probe.js';
import type { SiteStateRecord } from '../src/sitestate.js';

let orderSeq = 0;
function entry(key: string): SiteEntry {
  return { site: { key, name: key }, repoName: '测试仓', sourceId: 's1', order: orderSeq++, origin: 'https://x.com/box.json' };
}

function result(over: Partial<ProbeResult>): ProbeResult {
  const base: ProbeResult = {
    state: 'alive',
    reason: '',
    kind: 'json',
    probeUrl: null,
    latencyMs: 100,
    probeKind: 'vod',
    confidence: 'usable',
    elapsedMs: 0,
    ...over,
  };
  base.confidence = deriveConfidence(base);
  return base;
}

test('每日精选：层级优先，同级按延迟升序，取前 N', () => {
  const entries = [entry('a'), entry('b'), entry('c'), entry('d')];
  const results = new Map<string, ProbeResult>([
    ['a', result({ probeKind: 'vod', latencyMs: 300 })],
    ['b', result({ probeKind: 'empty', latencyMs: 100 })],
    ['c', result({ probeKind: 'vod', latencyMs: 200 })],
    ['d', result({ probeKind: 'spider', latencyMs: 50 })],
  ]);
  const picked = dailyPick(entries, results, 2);
  assert.deepEqual(picked.map((e) => e.site.key), ['c', 'a']);
});

test('每周精选：只准入存活且拿到真视频或媒体可达的站；稳定性高者优先', () => {
  const entries = [entry('stable'), entry('unstable'), entry('dead'), entry('empty')];
  const results = new Map<string, ProbeResult>([
    ['stable', result({ probeKind: 'vod', latencyMs: 200 })],
    ['unstable', result({ probeKind: 'vod', latencyMs: 100 })],
    ['dead', result({ state: 'dead', probeKind: 'fail', latencyMs: 10 })],
    ['empty', result({ state: 'uncertain', probeKind: 'empty' })],
  ]);
  const ledger = new Map<string, SiteStateRecord | undefined>();
  // stable 历史存活且无衰减；unstable 有 watch 记录
  ledger.set('stable', { tier: 'main', everAlive: true, badDays: 0 } as SiteStateRecord);
  ledger.set('unstable', { tier: 'watch', everAlive: true, badDays: 3 } as SiteStateRecord);

  assert.equal(weeklyEligible(results.get('stable')), true);
  assert.equal(weeklyEligible(results.get('dead')), false);
  assert.equal(weeklyEligible(results.get('empty')), false);

  const picked = weeklyPick(entries, results, ledger, 2);
  assert.deepEqual(picked.map((e) => e.site.key), ['stable', 'unstable']);
});
