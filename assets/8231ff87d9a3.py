# -*- coding: utf-8 -*-
"""影探 (lyyytv.cn) 影视仓/TVBox py 源

CMS    http://fkcms.lyyytv.cn/api.php/app/<path>?token=&<params>
lvdou+ init 接口取 maccms_key -> 解密 -> 解析口(parsesId=10)换源 -> baidu.con 解密 -> CDN 直链
网盘线 解析口换源 -> 本地单线程 asyncio 代理(纠正 Content-Type, 可分块并发预取)
"""
import asyncio
import base64
import json
import os
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def init(self, extend=''):
            pass
try:
    from Crypto.Cipher import AES as _AES
    from Crypto.Util.Padding import unpad as _unpad
except Exception:
    _AES = None
    _unpad = None

YT_CMS_HOST = 'http://fkcms.lyyytv.cn'
YT_CMS_CANDS = ('http://fkcms.lyyytv.cn',)
YT_PARSE_APIS = ('http://4kzj.lyyytv.cn/api/index?appid=10001&videoUrl=',
                 'http://fys.lyyytv.cn/api/index?appid=10001&videoUrl=',
                 'http://yjy.lyyytv.cn/api/index?appid=10001&videoUrl=')
# 解析口轮替: 今天失效的组合明天可能恢复, 不要删
YT_PARSE_COMBOS = ((0, 10), (0, 9), (1, 13), (2, 9), (2, 10), (1, 7), (1, 5), (1, 8))
YT_UA = 'okhttp/4.12.0'
YT_BROWSER_UA = ('Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) '
                 'Chrome/120.0.0.0 Mobile Safari/537.36')
_CACHE = {}
B_CON = 'https://baidu.con/'


def _cached(key, ttl, fn):
    hit = _CACHE.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    val = fn()
    if val:
        _CACHE[key] = (time.time() + ttl, val)
    return val


def _get(url, timeout=10, headers=None):
    """标准库 GET, 返回 (status, body)。"""
    try:
        req = urllib.request.Request(url, headers=headers or {'User-Agent': YT_UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read()
        except Exception:
            return e.code, b''
    except Exception:
        return 0, b''


def _aes_dec(key, iv, data):
    try:
        return _unpad(_AES.new(key, _AES.MODE_CBC, iv).decrypt(data), 16)
    except Exception:
        return b''


def _fix_url(u):
    try:
        return re.sub(r'[^\x00-\x7f]', lambda m: ''.join('%%%02X' % b for b in m.group(0).encode('utf-8')), u or '')
    except Exception:
        return u


def _enc(*parts):
    q = lambda x: urllib.parse.quote(str(x if x is not None else ''), safe='')
    return '|'.join(q(p) for p in parts)


def _dec(raw):
    raw = str(raw or '')
    if '$' in raw:
        raw = raw.split('$', 1)[1]
    parts = [urllib.parse.unquote(p) for p in raw.split('|')]
    return parts if parts and parts[0] in ('nx', 'nxm', 'yt') else []


# ============================ 站方 CMS ============================
def _cms(path, params=None, timeout=10, host=None):
    q = urllib.parse.urlencode(params or {})
    last = ''
    for h in ((host,) if host else YT_CMS_CANDS):
        st, body = _get('%s/api.php/app/%s?token=&%s' % (h, path, q), timeout)
        if st != 200 or not body:
            last = 'http%s' % st
            continue
        try:
            d = json.loads(body.decode('utf-8', 'ignore'))
        except Exception:
            last = 'json'
            continue
        if isinstance(d, dict) and ('data' in d or 'list' in d):
            return d
        last = str(d)[:60]
    raise RuntimeError('cms %s 失败(%s)' % (path, last))


# ======================= 站方加密链接 lvdou+ =======================
LVDOU_KEY_FALLBACK = 'z0afJ8wfCMEuLwDMJCFHwFQmaxCzC5zM'


def _maccms_key(timeout=10):
    """站点密钥 siteConfig.maccms_key(32字符), 站点重建后会变, 半小时取一次。"""
    def _go():
        key = ''
        try:
            st, body = _get('http://4kzj.lyyytv.cn/api/main/init?app_id=10001&apk_mark=1', timeout)
            c = body.decode('utf-8', 'replace').strip().strip('"')
            if c:
                raw = base64.b64decode(c + '=' * ((4 - len(c) % 4) % 4))
                if len(raw) > 12 and (len(raw) - 12) % 16 == 0:
                    ck = c[:16].encode('utf-8')
                    pt = _aes_dec(ck, ck, raw[12:])
                    if pt:
                        obj = json.loads(pt.decode('utf-8', 'ignore'))
                        cand = ((obj.get('data') or {}).get('siteConfig') or {}).get('maccms_key') or ''
                        if isinstance(cand, str) and len(cand) >= 16:
                            key = cand.strip()
        except Exception:
            pass
        return key or LVDOU_KEY_FALLBACK
    return _cached('maccms_key', 1800, _go)


def _lvdou_decrypt(src):
    """lvdou+ 密文 -> 明文播放地址; 解不开返回空串。"""
    if not isinstance(src, str) or not src.startswith('lvdou+'):
        return ''
    mk = _maccms_key()
    if len(mk) < 16:
        return ''
    key = mk[:16].encode('utf-8')
    iv = (mk[16:32] if len(mk) >= 32 else mk[:16]).encode('utf-8')
    try:
        raw = base64.b64decode(src[6:] + '=' * ((4 - len(src[6:]) % 4) % 4))
    except Exception:
        return ''
    if not raw or len(raw) % 16:
        return ''
    for use in (iv, key):
        pt = _aes_dec(key, use, raw)
        if pt:
            r = pt.decode('utf-8', 'ignore').strip()
            if r.startswith('http'):
                return r
    return ''


def _yt_resolve(body):
    """从解析口响应里取播放地址; baidu.con 是路径令牌不是真域名, 要再解一次。"""
    body = (body or '').strip()
    if not body:
        return ''
    cand = body
    if body.startswith('{'):
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = None
        if isinstance(parsed, dict):
            for k in ('url', 'playUrl', 'link'):
                v = parsed.get(k)
                if v:
                    cand = str(v).strip()
                    break
            else:
                d = parsed.get('data')
                if isinstance(d, dict):
                    for k in ('url', 'playUrl', 'link'):
                        v = d.get(k)
                        if v:
                            cand = str(v).strip()
                            break
    if cand.startswith(B_CON):
        rest = cand[len(B_CON):]
        if len(rest) <= 16:
            return ''
        key = rest[:16].encode('utf-8')
        try:
            enc = base64.b64decode(rest[16:] + '=' * ((4 - len(rest[16:]) % 4) % 4))
        except Exception:
            return ''
        pt = _aes_dec(key, key, enc)
        if pt:
            r = pt.decode('utf-8', 'ignore').strip()
            if r.startswith('http'):
                return r
        return ''
    return cand if cand.startswith('http') else ''


def _parse_api(url, combos, budget=12, bust=False):
    """按 combos 轮替解析口换源, 直到拿到可用直链。"""
    deadline = time.time() + budget
    for idx, (bi, pid) in enumerate(combos):
        if bi >= len(YT_PARSE_APIS) or time.time() >= deadline:
            continue
        src = url
        if bust and idx == len(combos) - 1:
            src = '%s%s&v=%d' % (url, '&' if '?' in url else '?', int(time.time() * 1000))
        target = '%s%s&parsesId=%d' % (YT_PARSE_APIS[bi], urllib.parse.quote(src, safe="!'()*"), pid)
        left = deadline - time.time()
        if left <= 0:
            break
        st, body = _get(target, timeout=max(3, min(12, left)), headers={'User-Agent': YT_UA, 'Accept-Encoding': 'identity'})
        if st != 200 or not body:
            continue
        got = _yt_resolve(body.decode('utf-8', 'ignore'))
        if got:
            return got
    return ''


def _parse_lvdou(plain, budget=16, rounds=3):
    """lvdou+ 解密后的明文地址 -> 站方真实 CDN 直链(走 parsesId=10, 该口异步备源需重试)。"""
    if not plain:
        return ''
    for r in range(rounds):
        if r:
            time.sleep(3)
        got = _parse_api(plain, ((0, 10),), budget=budget, bust=(r == rounds - 1))
        if got:
            return got
    return ''


# ============================ 网盘线 nx ============================
def _nx_src(url):
    """站方网盘地址 -> 换源口要用的标准形式(保留集名)。"""
    m = re.search(r'^(https?://[^/]+)/d/file/([0-9a-f]{32,34})/', url or '', re.I)
    if not m:
        return ''
    fname = str(url or '').rstrip('/').rsplit('/', 1)[-1]
    if not fname or '.' not in fname:
        fname = 'v.mp4'
    return '%s/d/file/%s/%s' % (m.group(1).replace('lyyytw.cn', 'lyyytv.cn'), m.group(2)[-32:], fname)


def _nx_resolve(src_url, budget=8):
    """网盘明文地址 -> 真实 CDN 直链(站方解析口, 认不出就换组合)。"""
    got = _parse_api(src_url, ((0, 10), (0, 9), (2, 10)), budget)
    if got and not any(k in got for k in ('ym4kjx', 'lyyytv.cn', 'lyyytw.cn')):
        return got
    return ''


# ====================== 单线程 asyncio 取流代理 ======================
# 实测: 直连单流 55MB/s; 旧代理 24线程x256KB 只有 20MB/s(小块把吞吐打到 1/3);
# 本代理 4MBx8 并发 59MB/s。上游每个 Range 请求有 ~74ms 固定开销 -> 块必须 >=4MB。
# 上游还把 Matroska 谎报成 video/mp4, 代理负责纠正。
_NX_CFG = {'use_proxy': 1, 'pump_mode': 'auto', 'pump_w': 8, 'pump_chunk': 4194304,
           'pump_first': 524288, 'hls_prefetch': 8, 'min_rate': 6291456, 'timeout': 12}
_POOL = {}
_CRLF = chr(13) + chr(10)
_CRLFB = bytes([13, 10])
_LFB = bytes([10])
_EBUSY = bytes([0x1a, 0x45, 0xdf, 0xa3])


async def _conn(scheme, host, port):
    """取一条可复用的上游连接: 每块都新建 TLS 连接会把吞吐打到 1/3。"""
    key = (scheme, host, port)
    lst = _POOL.get(key)
    while lst:
        r, w = lst.pop()
        if not w.is_closing():
            return r, w
    ctx = None
    if scheme == 'https':
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return await asyncio.open_connection(host, port, ssl=ctx, server_hostname=host if ctx else None)


def _free(key, r, w, keep):
    if keep:
        lst = _POOL.setdefault(key, [])
        lst.append((r, w))
        while len(lst) > 8:
            try:
                lst.pop(0)[1].close()
            except Exception:
                pass
    else:
        try:
            w.close()
        except Exception:
            pass


class _Resp(object):
    """异步 HTTP 响应: 上游 Range 响应恒带 Content-Length, 按该长度收正文。"""
    def __init__(self, r, w, status, h, key):
        self.r, self.w, self.status, self.h, self.key = r, w, status, h, key
        try:
            self.left = int(h.get('content-length') or 0)
        except Exception:
            self.left = 0
        self.ok = False
    async def chunks(self, size=65536):
        try:
            while self.left > 0:
                d = await self.r.read(min(self.left, size))
                if not d:
                    return
                self.left -= len(d)
                yield d
            self.ok = True
        finally:
            self.close()
    def close(self):
        key = self.key
        if key is None:
            return
        self.key = None
        _free(key, self.r, self.w, self.ok and 'close' not in (self.h.get('connection') or '').lower())


async def _aget(url, headers=None, timeout=12, retry=True):
    """纯标准库异步 HTTP/1.1 GET(TVBox 的 Python 环境没有 aiohttp)。连接按 host 复用。"""
    try:
        p = urllib.parse.urlsplit(url)
        host = p.hostname or ''
        port = p.port or (443 if p.scheme == 'https' else 80)
        path = p.path or '/'
        if p.query:
            path += '?' + p.query
        key = (p.scheme, host, port)
        r, w = await asyncio.wait_for(_conn(p.scheme, host, port), timeout)
    except Exception:
        return None
    try:
        req = 'GET %s HTTP/1.1' % path + _CRLF + 'Host: ' + p.netloc + _CRLF + 'Connection: keep-alive' + _CRLF
        for k, v in (headers or {}).items():
            req += '%s: %s' % (k, v) + _CRLF
        req += _CRLF
        w.write(req.encode('latin-1', 'replace'))
        await w.drain()
        line = await asyncio.wait_for(r.readline(), timeout)
        if not line:
            _free(key, r, w, False)
            return await _aget(url, headers, timeout, False) if retry else None
        parts = line.split()
        hs = {}
        while True:
            hl = await asyncio.wait_for(r.readline(), timeout)
            if not hl or hl in (_CRLFB, _LFB):
                break
            k, _, v = hl.decode('latin-1', 'replace').partition(':')
            hs[k.strip().lower()] = v.strip()
        return _Resp(r, w, int(parts[1]) if len(parts) > 1 else 0, hs, key)
    except Exception:
        _free(key, r, w, False)
        return None


def _sniff(head, url=''):
    """返回 (shift, 真实容器类型)。"""
    if head:
        i = head.find(_EBUSY, 0, 64)
        j = head.find(b'ftyp', 0, 64)
        if j >= 4 and not 8 <= int.from_bytes(head[j - 4:j], 'big') <= 64:
            j = -1
        if i >= 0 and (j < 4 or i <= j - 4):
            return i, 'video/x-matroska'
        if j >= 4:
            return j - 4, 'video/mp4'
        if head[:3] == b'FLV':
            return 0, 'video/x-flv'
        if len(head) > 376 and head[0] == 71 and head[188] == 71 and head[376] == 71:
            return 0, 'video/mp2t'
    ext = os.path.splitext((url or '').split('?')[0].lower())[1]
    return 0, {'.mp4': 'video/mp4', '.mkv': 'video/x-matroska', '.m3u8': 'application/vnd.apple.mpegurl',
               '.ts': 'video/mp2t', '.flv': 'video/x-flv', '.mov': 'video/quicktime'}.get(ext, 'video/mp4')


class _NxAsync(object):
    """单线程 asyncio 事件循环代理: 本地 HTTP 服务 / 上游 Range 拉块 / HLS 预取同在一个循环线程。
    一协程负责一块(默认 4MB), pump_w 个并发, 按序装配; 零缓存不落盘;
    auto 模式先直通, 速率不足再自动切 block; 上游 403/404/410 自动回调重解析换新链。
    """
    _inst = None
    _lk = threading.Lock()
    @classmethod
    def instance(cls):
        with cls._lk:
            if cls._inst is None:
                cls._inst = cls()
            return cls._inst
    def __init__(self):
        self.cfg = dict(_NX_CFG)
        self._items, self._seq, self._lock = {}, 0, threading.Lock()
        self._loop, self._port, self._srv = None, 0, None
    def _ensure_loop(self):
        if self._loop is not None:
            return self._loop
        try:
            loop = asyncio.new_event_loop()
            ok = threading.Event()

            def _run():
                asyncio.set_event_loop(loop)
                ok.set()
                loop.run_forever()

            threading.Thread(target=_run, name='nx-async', daemon=True).start()
            ok.wait(3)
            self._loop = loop
        except Exception:
            self._loop = None
        return self._loop
    def _ensure_server(self):
        if self._port:
            return self._port
        loop = self._ensure_loop()
        if loop is None:
            return 0
        try:
            self._port = asyncio.run_coroutine_threadsafe(self._start(), loop).result(6)
        except Exception:
            self._port = 0
        return self._port
    async def _start(self):
        self._srv = await asyncio.start_server(self._on_client, '127.0.0.1', 0)
        return self._srv.sockets[0].getsockname()[1]
    def register(self, url, refresh=None):
        if not url or not int(self.cfg.get('use_proxy') or 0):
            return ''
        port = self._ensure_server()
        if not port:
            return ''
        with self._lock:
            self._seq += 1
            sid = '%08x' % (self._seq * 2654435761 & 4294967295)
            self._items[sid] = {'sid': sid, 'url': url, 'refresh': refresh, 'headers': {},
                                'ctype': '', 'segs': {}, 'seg_urls': {}}
            if len(self._items) > 64:
                for k in list(self._items.keys())[:32]:
                    self._items.pop(k, None)
        return 'http://127.0.0.1:%d/r/%s' % (port, sid)

    # ---------------- 本地 HTTP 服务 ----------------
    async def _on_client(self, reader, writer):
        try:
            raw = await reader.readuntil(_CRLFB + _CRLFB)
            lines = raw.decode('latin-1', 'replace').split(_CRLF)
            hs = {}
            for l in lines[1:]:
                if ':' in l:
                    k, _, v = l.partition(':')
                    hs[k.strip().lower()] = v.strip()
            seg = [s for s in lines[0].split()[1].split('?')[0].split('/') if s]
            with self._lock:
                it = self._items.get(seg[1]) if len(seg) > 1 else None
            if not it:
                await self._send(writer, 404, b'')
            elif len(seg) > 2:
                await self._hls_seg(it, seg[2], writer)
            else:
                await self._media(it, hs, writer)
        except Exception:
            pass
        finally:
            try:
                writer.close()
            except Exception:
                pass
    async def _head(self, writer, code, ctype, length=None, extra=None):
        head = 'HTTP/1.1 %d %s' % (code, 'OK' if code == 200 else 'Error') + _CRLF + 'Content-Type: ' + ctype + _CRLF
        if length is not None:
            head += 'Content-Length: %d' % length + _CRLF
        for k, v in (extra or {}).items():
            head += '%s: %s' % (k, v) + _CRLF
        writer.write((head + 'Connection: close' + _CRLF + _CRLF).encode('latin-1', 'replace'))
        await writer.drain()
    async def _send(self, writer, code, body=b'', ctype='application/octet-stream'):
        await self._head(writer, code, ctype, len(body))
        if body:
            writer.write(body)
            await writer.drain()
    @staticmethod
    async def _w(writer, data):
        writer.write(data)
        await writer.drain()

    # ---------------- 上游 ----------------
    async def _up(self, it, rng=None):
        h = dict(it.get('headers') or {})
        h.setdefault('User-Agent', YT_UA)
        h.setdefault('Accept', '*/*')
        h.setdefault('Accept-Encoding', 'identity')
        if rng:
            h['Range'] = rng
        return await _aget(it.get('url') or '', h, self.cfg.get('timeout') or 12)
    @staticmethod
    def _total(resp):
        m = re.search(r'/(\d+)\s*$', resp.h.get('content-range') or '')
        if m:
            return int(m.group(1))
        try:
            return int(resp.h.get('content-length') or 0)
        except Exception:
            return 0
    async def _refresh(self, it):
        fn = it.get('refresh')
        if not fn:
            return False
        try:
            out = await asyncio.get_event_loop().run_in_executor(None, fn)
        except Exception:
            return False
        if isinstance(out, (list, tuple)) and out and out[0]:
            it['url'] = out[0]
            if len(out) > 1 and out[1]:
                it['headers'] = dict(out[1])
            return True
        return False

    # ---------------- 媒体分发 ----------------
    async def _media(self, it, hs, writer):
        url = it.get('url') or ''
        if '.m3u8' in url.split('?')[0].lower():
            await self._hls(it, writer)
            return
        rng = (hs.get('range') or '').strip()
        start, end = 0, None
        m = re.match(r'bytes=(\d+)-(\d*)', rng)
        if m:
            start = int(m.group(1))
            if m.group(2):
                end = int(m.group(2))
        elif rng:
            m = re.match(r'bytes=-(\d+)', rng)
            if m:
                start, end = -1, int(m.group(1))
        if start < 0:
            total = await self._probe_total(it)
            if not total:
                await self._send(writer, 502)
                return
            start = max(0, total - end)
            end = total - 1
        up = 'bytes=%d-' % start if (end is None or start == 0) else 'bytes=%d-%d' % (start, end)
        resp = await self._up(it, up)
        if resp is not None and resp.status in (403, 404, 410):
            resp.close()
            resp = await self._up(it, up) if await self._refresh(it) else None
        if resp is None or resp.status >= 400:
            if resp is not None:
                resp.close()
            await self._send(writer, 502)
            return
        total = self._total(resp)
        gen = resp.chunks()
        buf = b''
        try:
            while len(buf) < 64:
                buf += await gen.__anext__()
        except StopAsyncIteration:
            pass
        except Exception:
            resp.close()
            await self._send(writer, 502)
            return
        shift, ctype = _sniff(buf, url)
        drop = shift if start == 0 else 0
        if start != 0 and it.get('ctype'):
            ctype = it['ctype']
        it['ctype'] = ctype
        total = max(0, total - drop)
        if end is None:
            end = total - 1
        end = min(end, total - 1)
        if total and end < start:
            end = start
        limit = max(0, end - start + 1)
        extra = {'Accept-Ranges': 'bytes'}
        if rng:
            extra['Content-Range'] = 'bytes %d-%d/%d' % (start, end, total)
        await self._head(writer, 206 if rng else 200, ctype, limit, extra)
        sent = [0]
        skip = [drop]

        async def emit(data):
            if skip[0]:
                if len(data) <= skip[0]:
                    skip[0] -= len(data)
                    return
                data = data[skip[0]:]
                skip[0] = 0
            if sent[0] + len(data) > limit:
                data = data[:limit - sent[0]]
            if data:
                await self._w(writer, data)
                sent[0] += len(data)

        await emit(buf)
        mode = str(self.cfg.get('pump_mode') or 'auto').lower()
        base = start + drop
        if mode == 'block':
            resp.close()
            await self._blocks(it, base + sent[0], base + limit - 1, writer)
            return
        t0 = time.time()
        try:
            async for c in gen:
                if sent[0] >= limit:
                    break
                await emit(c)
                if mode == 'auto' and sent[0] >= 4 * 1024 * 1024:
                    if sent[0] / max(time.time() - t0, 0.001) < (self.cfg.get('min_rate') or 0):
                        resp.close()
                        await self._blocks(it, base + sent[0], base + limit - 1, writer)
                        return
        finally:
            resp.close()
    async def _probe_total(self, it):
        r = await self._up(it, 'bytes=0-0')
        if r is None:
            return 0
        t = self._total(r)
        r.close()
        return t
    async def _blocks(self, it, up_from, up_to, writer):
        """一协程一块, pump_w 个协程并发拉取, 按序装配输出。零缓存: 用完即弃。"""
        chunk = max(262144, int(self.cfg.get('pump_chunk') or 4194304))
        w = max(1, int(self.cfg.get('pump_w') or 8))
        if up_to < up_from:
            return
        first = min(int(self.cfg.get('pump_first') or 524288), chunk, up_to - up_from + 1)
        d = await self._blk(it, up_from, up_from + first - 1)
        if d is None:
            return
        await self._w(writer, d)
        up_from += first
        if up_from > up_to:
            return
        nb = (up_to - up_from + 1 + chunk - 1) // chunk
        buf, ev = {}, asyncio.Event()
        st = {'c': 0, 'bad': False}

        async def worker(wid):
            i = wid
            while not st['bad']:
                while i >= st['c'] + w:
                    await asyncio.sleep(0.02)
                    if st['bad']:
                        return
                a = up_from + i * chunk
                b = min(up_to, a + chunk - 1)
                d = await self._blk(it, a, b)
                if d is None:
                    st['bad'] = True
                    ev.set()
                    return
                buf[i] = d
                ev.set()
                i += w

        ts = [asyncio.ensure_future(worker(k)) for k in range(max(1, min(w, nb)))]
        try:
            for i in range(nb):
                while i not in buf:
                    ev.clear()
                    await ev.wait()
                    if st['bad']:
                        return
                d = buf.pop(i)
                await self._w(writer, d)
                st['c'] = i + 1
        finally:
            for t in ts:
                t.cancel()
    async def _blk(self, it, a, b):
        want = b - a + 1
        for at in range(2):
            r = await self._up(it, 'bytes=%d-%d' % (a, b))
            if r is None:
                if at == 0 and await self._refresh(it):
                    continue
                return None
            if r.status in (403, 404, 410):
                r.close()
                if at == 0 and await self._refresh(it):
                    continue
                return None
            if r.status not in (200, 206):
                r.close()
                return None
            data = b''
            async for c in r.chunks():
                data += c
                if len(data) >= want:
                    break
            r.close()
            if len(data) >= want:
                return data[:want]
            if at == 0:
                continue
            return None
        return None

    # ---------------- HLS ----------------
    async def _hls(self, it, writer):
        """拉清单 -> 改写分片地址 -> 预取前 N 片(只在内存, 不落盘)。"""
        r = await self._up(it)
        if r is None or r.status >= 400:
            if r is not None:
                r.close()
            await self._send(writer, 502)
            return
        buf = b''
        async for c in r.chunks():
            buf += c
        r.close()
        text = buf.decode('utf-8', 'replace')
        if '#EXT-X-STREAM-INF' in text:
            lines = text.splitlines()
            for i, l in enumerate(lines):
                if l.startswith('#EXT-X-STREAM-INF') and i + 1 < len(lines):
                    it['url'] = urllib.parse.urljoin(it['url'], lines[i + 1].strip())
                    return await self._hls(it, writer)
        surl = it.setdefault('seg_urls', {})
        out, n = [], 0
        for l in text.splitlines():
            t = l.strip()
            if t and not t.startswith('#'):
                surl[str(n)] = urllib.parse.urljoin(it['url'], t)
                out.append('/r/%s/%d' % (it['sid'], n))
                n += 1
            else:
                out.append(l)
        for k in list(surl.keys())[:max(0, int(self.cfg.get('hls_prefetch') or 0))]:
            await self._hls_load(it, surl[k])
        await self._send(writer, 200, (chr(10).join(out) + chr(10)).encode('utf-8'), 'application/vnd.apple.mpegurl')
    async def _hls_load(self, it, url):
        segs = it.setdefault('segs', {})
        if url in segs:
            return segs[url]
        r = await _aget(url, {'User-Agent': YT_UA}, self.cfg.get('timeout') or 12)
        if r is None or r.status >= 400:
            if r is not None:
                r.close()
            return None
        data = b''
        async for c in r.chunks():
            data += c
        r.close()
        segs[url] = data
        return data
    async def _hls_seg(self, it, idx, writer):
        url = (it.get('seg_urls') or {}).get(idx)
        data = await self._hls_load(it, url) if url else None
        if data is None:
            await self._send(writer, 404 if not url else 502)
            return
        await self._send(writer, 200, data, 'video/mp2t')


# ================================ Spider ================================
class Spider(BaseSpider):
    HOME_CATS = [('home', '推荐'), ('1', '最新电影'), ('21', '热播国剧'), ('3', '新外语片'), ('25', '欧美剧'),
                 ('56', '韩剧'), ('28', '港台剧'), ('30', '好莱坞'), ('23', '国漫'), ('24', '国综'),
                 ('29', '少儿动画'), ('22', '短剧'), ('46', '恐怖片'), ('55', '纪录片')]
    HOME_KEYS = ['庆余年', '哪吒', '唐诡', '奔跑吧']
    FALLBACK_HOME = [('1608', '庆余年第二季', '4K 全剧集'), ('4044', '庆余年第一季', '4K 全剧集'),
                     ('4347', '哪吒之魔童降世', '4K'), ('64915', '哪吒传奇', '4K 全剧集'),
                     ('8875', '青少年哪吒', '4K修复'), ('47102', '哪吒之魔童闹海', '4K HDR')]

    def init(self, extend=''):
        cfg = {}
        for kv in (extend or '').split('&'):
            if '=' in kv:
                k, v = kv.split('=', 1)
                cfg[k.strip().lower()] = urllib.parse.unquote(v.strip())
        self.yt_host = (cfg.get('ythost') or '').strip() or YT_CMS_HOST
        self.yt_budget = int(cfg.get('ytbudget') or 12)
        nx = _NxAsync.instance()
        nx.cfg['use_proxy'] = 0 if str(cfg.get('use_proxy') or '1').lower() in ('0', 'false', 'no', 'off') else 1
        nx.cfg['pump_mode'] = str(cfg.get('pump_mode') or nx.cfg['pump_mode']).lower()
        nx.cfg['pump_w'] = max(1, min(32, int(cfg.get('pump_w') or nx.cfg['pump_w'])))
        nx.cfg['pump_chunk'] = max(262144, min(33554432, int(cfg.get('pump_chunk') or nx.cfg['pump_chunk'])))
        nx.cfg['pump_first'] = max(65536, min(4194304, int(cfg.get('pump_first') or nx.cfg['pump_first'])))
        nx.cfg['hls_prefetch'] = max(0, min(64, int(cfg.get('hls_prefetch') or nx.cfg['hls_prefetch'])))
        self._nx_cache = {}
        self._play_cache = {}

    def user(self):
        p = getattr(self.client, 'profile', None) or {}
        if not p:
            return None
        return {'uid': p.get('id'), 'username': p.get('username'), 'activeDays': p.get('activeDays'),
                'activityEndDate': p.get('activityEndDate'), 'balance': p.get('passportBalance')}

    def _cms(self, path, params=None, timeout=10):
        return _cms(path, params, timeout, host=self.yt_host if self.yt_host != YT_CMS_HOST else None)

    # ---------------- 首页 ----------------
    def _home_fallback(self):
        return [{'vod_id': v, 'vod_name': n, 'vod_pic': '', 'vod_remarks': r} for v, n, r in self.FALLBACK_HOME]

    def _home_vods(self, limit=40):
        def _go():
            data = self._cms('index_video')
            vods, seen = [], set()
            for g in data.get('list') or []:
                for it in (g or {}).get('vlist') or []:
                    vid = str(it.get('vod_id') or '')
                    if not vid or vid in seen:
                        continue
                    seen.add(vid)
                    vods.append({'vod_id': vid, 'vod_name': it.get('vod_name') or '',
                                 'vod_pic': it.get('vod_pic') or '', 'vod_remarks': it.get('vod_remarks') or ''})
                    if len(vods) >= limit:
                        break
                if len(vods) >= limit:
                    break
            return vods
        return _cached('home_vods', 1800, _go) or []

    def _home_list(self):
        def _go():
            vods, seen = [], set()
            for key in self.HOME_KEYS:
                try:
                    data = self._cms('search', {'text': key, 'pg': '1'})
                except Exception:
                    continue
                for it in data.get('list') or []:
                    vid = str(it.get('vod_id') or '')
                    if not vid or vid in seen:
                        continue
                    seen.add(vid)
                    vods.append({'vod_id': vid, 'vod_name': it.get('vod_name') or '',
                                 'vod_pic': it.get('vod_pic') or '', 'vod_remarks': it.get('vod_remarks') or ''})
                if len(vods) >= 30:
                    break
            return vods
        return _cached('home_list', 1800, _go) or self._home_fallback()

    def homeVideoContent(self):
        try:
            vods = self._home_vods()
            if vods:
                return {'list': vods}
        except Exception:
            pass
        try:
            return {'list': self._home_list()}
        except Exception:
            return {'list': self._home_fallback()}

    def homeContent(self, filter):
        vlist = [{'type_id': tid, 'type_name': name} for tid, name in self.HOME_CATS]
        filters = {}
        try:
            raw = _cached('nav_raw', 21600, lambda: self._cms('nav').get('list') or [])
            FN = {'class': '类型', 'area': '地区', 'lang': '语言', 'year': '年份', 'letter': '字母', 'by': '排序'}
            tids = [c['type_id'] for c in vlist]
            for item in raw or []:
                tid = str(item.get('type_id'))
                if tid not in tids:
                    continue
                ext = item.get('type_extend') or {}
                if isinstance(ext, str):
                    try:
                        ext = json.loads(ext)
                    except Exception:
                        ext = {}
                groups = []
                for k, disp in FN.items():
                    vals = []
                    for x in str(ext.get(k) or '').split(','):
                        x = x.strip()
                        if x and x not in vals:
                            vals.append(x)
                    if vals:
                        groups.append({'key': k, 'name': disp, 'init': '',
                                       'value': [{'n': '全部', 'v': ''}] + [{'n': v, 'v': v} for v in vals]})
                if groups:
                    filters[tid] = groups
        except Exception:
            filters = {}
        return {'class': vlist, 'filters': filters}

    def getHomeContent(self):
        res = self.homeContent(True)
        try:
            res['list'] = self._home_vods() or self._home_list()
        except Exception:
            res['list'] = []
        return res

    # ---------------- 分类 / 搜索 ----------------
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if str(tid) == 'home':
            vods = self._home_vods() or self._home_list()
            if vods:
                return {'list': vods, 'page': 1, 'pagecount': 1, 'limit': len(vods), 'total': len(vods)}
        if str(tid).isdigit():
            try:
                data = self._cms('video', {'tid': str(tid), 'pg': str(pg), 'limit': '18'})
                lst = data.get('list') or []
                if lst:
                    out = [{'vod_id': str(i.get('vod_id') or ''), 'vod_name': i.get('vod_name') or '',
                            'vod_pic': i.get('vod_pic') or '', 'vod_remarks': i.get('vod_remarks') or '',
                            'vod_score': i.get('vod_score') or '', 'vod_year': i.get('vod_year') or '',
                            'vod_content': i.get('vod_content') or ''} for i in lst]
                    try:
                        pc = int(data.get('pagecount') or 999)
                    except Exception:
                        pc = 999
                    return {'list': out, 'page': pg, 'pagecount': pc, 'limit': len(out), 'total': 999999}
            except Exception:
                pass
        return self._search_page(str(tid), pg)

    def _search_page(self, key, pg):
        try:
            data = self._cms('search', {'text': key, 'pg': str(pg)})
            out = [{'vod_id': str(i.get('vod_id') or ''), 'vod_name': i.get('vod_name') or '',
                    'vod_pic': i.get('vod_pic') or '', 'vod_remarks': i.get('vod_remarks') or ''}
                   for i in data.get('list') or []]
            more = len(out) >= 18
            return {'list': out, 'page': pg, 'pagecount': pg + 1 if more else pg,
                    'limit': len(out), 'total': 999999}
        except Exception:
            return {'list': [], 'page': pg, 'pagecount': pg, 'limit': 0, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        return self._search_page(str(key), int(pg or 1))

    # ---------------- 详情 ----------------
    def _lines(self, media_id, data=None):
        """CMS 播放线路: [(线路名, code, [(集名, 地址)])]。同名线路在详情页合并。"""
        def _go():
            d = data
            if d is None:
                try:
                    d = self._cms('video_detail', {'id': str(media_id)})
                except Exception:
                    return []
            dd = d.get('data')
            if not isinstance(dd, dict):
                return []
            players = dd.get('vod_url_with_player')
            names = str(dd.get('vod_play_from') or '').split('$$$')
            if not isinstance(players, list):
                players = [{'name': names[i] if i < len(names) else '',
                            'url': u} for i, u in enumerate(str(dd.get('vod_play_url') or '').split('$$$'))]
            out = []
            for idx, s in enumerate(players):
                if not isinstance(s, dict):
                    continue
                code = str(s.get('code') or '')
                name = str(s.get('name') or '') or (names[idx] if idx < len(names) else '') or code
                eps = []
                for entry in str(s.get('url') or '').split('#'):
                    sep = entry.find('$')
                    if sep <= 0:
                        continue
                    t, u = entry[:sep].strip(), entry[sep + 1:].strip()
                    low = u.lower()
                    if not u or '/d/ty/' in low or re.search(r'/d/\d+/file/', low):
                        continue
                    eps.append((t, u))
                if eps:
                    out.append((name, code, eps))
            return out
        return _cached('lines_%s' % media_id, 600, _go)

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        media_id = str(ids[0]).split('#')[0].split('|')[0]
        title = pic = content = ''
        data = None
        try:
            data = self._cms('video_detail', {'id': media_id})
            d = data.get('data') or {}
            title = d.get('vod_name') or ''
            pic = d.get('vod_pic') or ''
            content = d.get('vod_content') or ''
        except Exception:
            pass
        merged, order = {}, []
        try:
            for name, code, eps in self._lines(media_id, data):
                key = name or code or '线路'
                if key not in merged:
                    merged[key] = {'prio': 99, 'eps': [], 'seen': set()}
                    order.append(key)
                slot = merged[key]
                for etitle, src_url in eps:
                    safe = re.sub(r'[#\$|]', ' ', etitle or '').strip() or '正片'
                    if safe in slot['seen']:
                        continue
                    slot['seen'].add(safe)
                    nx_src = _nx_src(src_url)
                    slot['prio'] = min(slot['prio'], 1 if nx_src else 20)
                    # lvdou+ 解出的是整部剧一个文件, 不能按集名伪造, 原样交给换源流程
                    slot['eps'].append('%s$%s' % (safe, _enc('nx', nx_src) if nx_src else _enc('yt', code, src_url)))
        except Exception:
            pass
        rows = [(merged[k]['prio'], k, '#'.join(merged[k]['eps'])) for k in order if merged[k]['eps']]
        if not rows:
            return {'list': []}
        rows.sort(key=lambda x: x[0])
        return {'list': [{'vod_id': media_id, 'vod_name': title or '未知影片', 'vod_pic': pic,
                          'vod_content': content,
                          'vod_play_from': '$$$'.join(r[1] for r in rows),
                          'vod_play_url': '$$$'.join(r[2] for r in rows)}]}

    # ---------------- 播放 ----------------
    def _play_headers(self, url):
        hdrs = {'User-Agent': YT_BROWSER_UA, 'Accept': '*/*'}
        try:
            host = (urllib.parse.urlparse(url or '').hostname or '').lower()
        except Exception:
            host = ''
        if 'bilivideo' in host or 'hdslb' in host:
            hdrs['Referer'] = 'https://www.bilibili.com/'
        elif 'youku' in host:
            hdrs['Referer'] = 'https://v.youku.com/'
        return hdrs

    def _play_yt(self, code, src):
        """网页线/加密线播放。"""
        if isinstance(src, str) and src.startswith('lvdou+'):
            plain = _lvdou_decrypt(src)
            if not plain:
                return {'parse': 0, 'url': '', 'header': dict(self._play_headers('')),
                        'msg': '该集为站方加密链接(lvdou+)，本地无密钥，无法直连'}
            resolved = _parse_lvdou(plain, self.yt_budget + 6)
            if not resolved:
                resolved = _parse_api(src, YT_PARSE_COMBOS, self.yt_budget, bust=True)
            if not resolved:
                return {'parse': 0, 'url': '', 'header': dict(self._play_headers('')),
                        'msg': '该集为站方加密链接(lvdou+)，已解密但站方解析口未换到源'}
        else:
            original = _fix_url(src)
            hit = self._play_cache.get(original)
            if hit and hit[0] > time.time():
                resolved = hit[1]
            else:
                resolved = _parse_api(original, YT_PARSE_COMBOS, self.yt_budget, bust=True)
                if resolved:
                    self._play_cache[original] = (time.time() + 180, resolved)
                    if len(self._play_cache) > 64:
                        for k in list(self._play_cache.keys())[:32]:
                            self._play_cache.pop(k, None)
            if not resolved:
                return {'parse': 0, 'url': '', 'header': dict(self._play_headers(''))}
        resolved = _fix_url(resolved)
        return {'parse': 0, 'playUrl': '', 'url': resolved, 'header': self._play_headers(resolved)}

    def playerContent(self, flag, id, vipFlags):
        parts = _dec(id)
        if parts and parts[0] == 'nxm' and len(parts) >= 3:
            parts = ['nx', parts[1].rstrip('/') + '/' + parts[2]]
        if parts and parts[0] == 'nx' and len(parts) >= 2:
            src_url = parts[1]
            now = time.time()
            hit = self._nx_cache.get(src_url)
            if not (hit and hit[0] > now):
                got = _nx_resolve(src_url, budget=8)
                if not got:
                    return {'parse': 0, 'url': '', 'msg': '换链失败: 站方解析口未换到源'}
                self._nx_cache[src_url] = (now + 900, got)
                if len(self._nx_cache) > 200:
                    for k in list(self._nx_cache.keys())[:100]:
                        self._nx_cache.pop(k, None)
            else:
                got = hit[1]

            def _refresh_cb(_u=src_url):
                nu = _nx_resolve(_u, budget=6)
                return (nu, {'User-Agent': YT_UA}) if nu else None

            try:
                pxy = _NxAsync.instance().register(got, refresh=_refresh_cb)
                if pxy:
                    return {'parse': 0, 'url': pxy, 'header': {'User-Agent': YT_UA, 'Accept': '*/*'}}
            except Exception:
                pass
            return {'parse': 0, 'url': got, 'header': {'User-Agent': YT_UA, 'Accept': '*/*'}}
        if parts and parts[0] == 'yt' and len(parts) >= 3:
            return self._play_yt(parts[1], parts[2])
        return {'parse': 0, 'url': '', 'msg': '未知播放地址'}

    def isVideoFormat(self, url):
        return True

    def isChinese(self, html):
        return True
