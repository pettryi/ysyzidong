import { test } from 'node:test';
import assert from 'node:assert/strict';
import { absolutizeAssetRef, cleanSite, looksLikeRelativeAsset } from '../src/normalize';

const base = 'https://raw.githubusercontent.com/yigedashu/xwck/main/18.json';
const clean = (raw: Record<string, unknown>) => cleanSite(raw, { base, warnings: [], sourceId: 's1', sourceName: '测试源' });

test('ext 相对路径：合并后绝对化成上游地址', () => {
  const { item } = clean({ key: 'a', name: 'A', type: 3, api: 'csp_XBPQ', ext: './lib/JAVSB.json' });
  assert.equal(item?.ext, 'https://raw.githubusercontent.com/yigedashu/xwck/main/lib/JAVSB.json');
});

test('ext 非路径（开关词 / null$$$ / 整段 JSON）保持原样', () => {
  for (const ext of ['proxy', 'null$$$https://www.javbus.com$$$proxy', '{"a":1}', 'https://x.test/a.json']) {
    const { item } = clean({ key: 'a', name: 'A', type: 3, api: 'csp_XBPQ', ext });
    assert.equal(item?.ext, ext);
  }
});

test('对象型 ext：userScript 相对路径绝对化，其它字段不动', () => {
  const { item } = clean({
    key: 'a',
    name: 'A',
    type: 3,
    api: 'csp_GM',
    ext: { userScript: './js/missav.user.js', debug: false, webViewSettings: { blockNetworkImage: true } },
  });
  const ext = item?.ext as Record<string, unknown>;
  assert.equal(ext.userScript, 'https://raw.githubusercontent.com/yigedashu/xwck/main/js/missav.user.js');
  assert.equal(ext.debug, false);
});

test('py/js 站点的 api 相对路径绝对化，csp 类名不动', () => {
  assert.equal(
    clean({ key: 'p', name: 'P', type: 3, api: './js/ss/91porn.py', jar: '' }).item?.api,
    'https://raw.githubusercontent.com/yigedashu/xwck/main/js/ss/91porn.py',
  );
  assert.equal(clean({ key: 'c', name: 'C', type: 3, api: 'csp_XBPQ' }).item?.api, 'csp_XBPQ');
  assert.equal(clean({ key: 'd', name: 'D', type: 3, api: 'js_drpy' }).item?.api, 'js_drpy');
});

test('占位/分组行：无接口、无类名、无脚本引用的只留名字行被剔除', () => {
  const ph = clean({ key: '1', name: '--- 1 ---' });
  assert.equal(ph.item, null);
  assert.match(ph.reason ?? '', /无可用接口/);
  // 带 csp 类名或 ext 脚本的爬虫站仍保留
  assert.ok(clean({ name: '爬虫站', api: 'csp_XBPQ' }).item);
  assert.ok(clean({ name: '脚本站', ext: './lib/a.json' }).item);
});

test('相对资源判定：只认文件路径，不误伤类名与开关', () => {
  assert.equal(looksLikeRelativeAsset('./lib/a.json'), true);
  assert.equal(looksLikeRelativeAsset('json/a.json'), true);
  assert.equal(looksLikeRelativeAsset('proxy'), false);
  assert.equal(looksLikeRelativeAsset('csp_XBPQ'), false);
  assert.equal(absolutizeAssetRef('', base), '');
});
