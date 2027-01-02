# -*- coding: utf-8 -*-
"""
橘汁(橘子) 影视源 —— 适配 3.2.8 新版客户端（包名 com.djlxxl.xcydzkj）

与旧版(橘汁 3.0.2.3 / com.mxj.wylcjbxyx)的关键差异：
  1. 后端换机：202.189.6.51:18004 -> 43.241.18.121:11003
     域名从 6 个腾讯云 COS 配置文件动态下发(active-domain (2).txt)。
  2. 公共参数 publicparams 的设备 JSON 结构整体重写：
     plat/vApp/vName/pkg/forHTTPHeaderField/appName/_vOsCode/vOs/device/mac/
     timestamp/sig/sig2/sig3/random_str/isEnabledSecurity/tenantId
  3. sig 不再用内置公钥，而是先握手 /api/v5/find/app/zone 拿动态 RSA 公钥。
  4. 请求体/响应密文的对称密钥换了：
     外层 AES-256-ECB = V04XQZNYRWN6T0JODZFIAG5CTZB3PT0=
     内层 AES-256-ECB = OC1A06E197EF10CF3F6058CA7A803B5E
     公共参数 AES-128-CBC = ed5fdsgucxumegqa (key=iv)
  5. 播放接口由 /api/proto/v5/videoUsableUrl 改为 /api/proto/v5/drama/playback
  6. 首页推荐接口数据改成双层密文(旧版单层)，需两次 AES-ECB 解密

新增能力：
  * 分类剔除冗余项：CCTV / 地方卫视 / 杜比视界 三个分类站方取数恒为 0 条，直接不显示。
  * 直播分包跨包去重：直播分类下每条是一个"频道包"，实测「体育频道」包的两集与
    「CCTV直播」包完全重复，这里按 playUrl 集合把被完全覆盖的包剔除(结果缓存 30 分钟)。
  * 直播剧集显示频道名：直播详情里 f3 就是频道名(CCTV1综合/凉山甘洛综合)，
    不再显示"第1集"；普通剧集 f3 是更新日期，仍按"第N集"显示。
  * 弹幕：优先站方 /api/danmu/getMovieDanmuList.do(接口通，但该内容站全站返回空)，
    再走 APP 内置的第三方弹幕聚合服务(只支持腾讯/爱奇艺/优酷等站点页面 URL，
    站内 token 与 m3u8 直链一律 403)，统一转成 TVBox 的 danmu 格式。
"""
import base64
import json
import random
import re
import time
import urllib.parse
import uuid

try:
    import requests
except Exception:
    requests = None

try:
    from Crypto.Cipher import AES, PKCS1_v1_5
    from Crypto.PublicKey import RSA
    from Crypto.Util.Padding import pad, unpad
except Exception:
    AES = PKCS1_v1_5 = RSA = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    CONFIG = {
        # ---------- 密钥 ----------
        # 握手用的静态 RSA 公钥(服务端持有对应私钥)，仅用于 /api/v5/find/app/zone
        "publicKey": "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpWQ5uOy9PR0QTrsioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB",
        # 对称密钥
        "dataKey": "V04XQZNYRWN6T0JODZFIAG5CTZB3PT0=",   # AES-256-ECB 外层
        "dataIv": "OC1A06E197EF10CF3F6058CA7A803B5E",    # AES-256-ECB 内层
        "commonKey": "ed5fdsgucxumegqa",                 # AES-128-CBC 公共参数(key=iv)

        # ---------- 客户端身份 ----------
        "appName": "华谊影视",
        "pkg": "com.djlxxl.xcydzkj",
        "vName": "3.0.2.8",
        "vApp": "3028",
        "tenantId": "jz",
        "ua": "Dart/3.12 (dart:io)",

        # ---------- 后端节点 ----------
        # 域名配置(腾讯云 COS)，内容形如 {"domain":"http://43.241.18.121:11003","enabled":true}
        "sites": [
            "https://juzi0001-1500988788.cos.ap-nanjing.myqcloud.com/active-domain%20%282%29.txt",
            "https://juzi0002-1500988788.cos.ap-guangzhou.myqcloud.com/active-domain%20%282%29.txt",
            "https://juzi0003-1500988788.cos.ap-chengdu.myqcloud.com/active-domain%20%282%29.txt",
            "https://juzi0004-1500988788.cos.ap-hongkong.myqcloud.com/active-domain%20%282%29.txt",
            "https://juzi0005-1500988788.cos.ap-beijing.myqcloud.com/active-domain%20%282%29.txt",
            "https://juzi0006-1500988788.cos.ap-shanghai.myqcloud.com/active-domain%20%282%29.txt",
        ],
        "host": "http://43.241.18.121:11003",
        "fallbackHosts": [
            "http://43.241.18.121:11003",
        ],

        # ---------- 需要剔除的分类 ----------
        # "公告" 是站方的停运公告位；
        # "CCTV"/"地方卫视" 在"直播"里已经以分包形式提供，这三个分类取数恒为 0 条；
        # "杜比视界" 是画质标签而非内容分类，取数恒为 0 条。
        "dropClasses": ["公告", "CCTV", "地方卫视", "杜比视界"],

        # ---------- 直播(频道包) ----------
        "liveTypeIds": ["20"],          # 站方 type_id = 直播
        "liveDedupCache": 1800,         # 直播分包去重结果缓存(秒)

        # ---------- 弹幕 ----------
        # APP 内置的第三方弹幕聚合服务：只支持"站点页面 URL"(腾讯/爱奇艺/优酷等)，
        # 站方自己的 /api/danmu/getMovieDanmuList.do 目前全站返回空数组。
        "danmuService": "http://111.170.141.172:7890/danmaku",
        "danmuKey": "dm_VbLRvv00d1F5bhACPyyVarMTkDmtM1J7zM85tWnIito",
        "danmuHosts": ["iqiyi.com", "v.qq.com", "youku.com", "mgtv.com", "fengbao"],
        "danmuMax": 3000,
    }

    def getName(self):
        return "橘汁"

    # ------------------------------------------------------------------ #
    # 初始化：解析节点 + 握手拿动态签名公钥
    # ------------------------------------------------------------------ #
    def init(self, extend=""):
        self.cfg = dict(self.CONFIG)
        if isinstance(extend, dict):
            self.cfg.update(extend)
        elif isinstance(extend, str) and extend.strip():
            try:
                self.cfg.update(json.loads(extend))
            except Exception:
                pass

        self.host = ""
        self.public_key = str(self.cfg.get("publicKey", ""))
        self.sig_key = ""            # 握手拿到的动态 RSA 公钥(签 publicparams.sig 用)
        self.data_key = str(self.cfg.get("dataKey", ""))
        self.data_iv = str(self.cfg.get("dataIv", ""))
        self.common_key = str(self.cfg.get("commonKey", ""))
        self.session = requests.Session() if requests else None
        if not self.session:
            return

        candidates = self._resolve_hosts()
        # 逐节点探测：能握手成功(拿到动态公钥)即为可用节点
        for cand in candidates:
            self.host = cand
            try:
                if self._handshake():
                    return
            except Exception:
                self.sig_key = ""
        if candidates:
            self.host = candidates[0]

    def _resolve_hosts(self):
        """按 域名配置 -> 配置 host -> fallbackHosts 的顺序收集候选节点"""
        candidates = []

        def push(x):
            x = str(x or "").strip().rstrip("/")
            if x and x not in candidates:
                candidates.append(x)

        for site in self.cfg.get("sites", []) or []:
            try:
                obj = self.session.get(site, timeout=10).json()
                if isinstance(obj, dict) and obj.get("enabled") is not False:
                    push(obj.get("domain"))
            except Exception:
                continue
        push(self.cfg.get("host", ""))
        for x in self.cfg.get("fallbackHosts", []) or []:
            push(x)
        return candidates

    # ------------------------------------------------------------------ #
    # protobuf 基础
    # ------------------------------------------------------------------ #
    @staticmethod
    def _varint(value):
        value = int(value)
        out = bytearray()
        while value > 0x7F:
            out.append((value & 0x7F) | 0x80)
            value >>= 7
        out.append(value)
        return bytes(out)

    @classmethod
    def _pb_int(cls, field, value):
        return cls._varint(field << 3) + cls._varint(value)

    @classmethod
    def _pb_bytes(cls, field, value):
        if isinstance(value, str):
            value = value.encode("utf-8")
        return cls._varint((field << 3) | 2) + cls._varint(len(value)) + value

    @staticmethod
    def _read_varint(data, pos):
        value = 0
        shift = 0
        while pos < len(data):
            b = data[pos]
            pos += 1
            value |= (b & 0x7F) << shift
            if not b & 0x80:
                return value, pos
            shift += 7
            if shift > 70:
                raise ValueError("bad protobuf varint")
        raise ValueError("truncated protobuf varint")

    @classmethod
    def _pb_parse(cls, data):
        fields = {}
        pos = 0
        while pos < len(data):
            key, pos = cls._read_varint(data, pos)
            field, wire = key >> 3, key & 7
            if wire == 0:
                value, pos = cls._read_varint(data, pos)
            elif wire == 1:
                value = data[pos:pos + 8]
                pos += 8
            elif wire == 2:
                size, pos = cls._read_varint(data, pos)
                value = data[pos:pos + size]
                pos += size
            elif wire == 5:
                value = data[pos:pos + 4]
                pos += 4
            else:
                raise ValueError("unsupported protobuf wire type: %s" % wire)
            fields.setdefault(field, []).append(value)
        return fields

    @staticmethod
    def _first(fields, number, default=b""):
        values = fields.get(number)
        return values[0] if values else default

    @staticmethod
    def _text(value):
        if isinstance(value, bytes):
            return value.decode("utf-8", "ignore")
        return str(value or "")

    # ------------------------------------------------------------------ #
    # 加解密
    # ------------------------------------------------------------------ #
    @staticmethod
    def _check_crypto():
        if AES is None or RSA is None:
            raise RuntimeError("缺少 pycryptodome")

    @classmethod
    def _aes_encrypt_ecb(cls, text, key):
        cls._check_crypto()
        cipher = AES.new(key.encode("utf-8"), AES.MODE_ECB)
        return base64.b64encode(cipher.encrypt(pad(text.encode("utf-8"), AES.block_size))).decode("utf-8")

    @classmethod
    def _aes_decrypt_ecb(cls, text, key):
        cls._check_crypto()
        raw = base64.b64decode(text)
        cipher = AES.new(key.encode("utf-8"), AES.MODE_ECB)
        return unpad(cipher.decrypt(raw), AES.block_size).decode("utf-8", "ignore")

    @classmethod
    def _aes_encrypt_cbc_hex(cls, text, key):
        cls._check_crypto()
        key_b = key.encode("utf-8")
        cipher = AES.new(key_b, AES.MODE_CBC, iv=key_b)
        return cipher.encrypt(pad(text.encode("utf-8"), AES.block_size)).hex()

    @classmethod
    def _rsa_encrypt(cls, text, public_key_b64):
        cls._check_crypto()
        der = base64.b64decode(public_key_b64)
        key = RSA.import_key(der)
        return base64.b64encode(PKCS1_v1_5.new(key).encrypt(text.encode("utf-8"))).decode("utf-8")

    def _decrypt_payload(self, text):
        """新版接口返回的 data 字段密文 -> 明文对象/文本

        结构: data = base64( AES-ECB(dataKey, base64( AES-ECB(dataIv, 明文) )) )
        """
        if not isinstance(text, str) or not text:
            return text
        try:
            outer = base64.b64decode(text)
            layer1 = AES.new(self.data_key.encode("utf-8"), AES.MODE_ECB).decrypt(outer)
            inner = base64.b64decode(layer1)
            plain = AES.new(self.data_iv.encode("utf-8"), AES.MODE_ECB).decrypt(inner)
            try:
                plain = unpad(plain, AES.block_size)
            except Exception:
                pass
            text2 = plain.decode("utf-8", "ignore")
        except Exception:
            return text
        try:
            return json.loads(text2)
        except Exception:
            return text2

    # ------------------------------------------------------------------ #
    # 公共参数与请求体
    # ------------------------------------------------------------------ #
    @staticmethod
    def _random(length):
        chars = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        return "".join(random.choice(chars) for _ in range(max(1, length)))

    def _device_params(self, timestamp, random_str, sign_key):
        vapp = str(self.cfg.get("vApp", "3028"))
        device = {
            "plat": "android",
            "vApp": vapp,
            "vName": str(self.cfg.get("vName", "3.0.2.8")),
            "pkg": str(self.cfg.get("pkg", "")),
            "forHTTPHeaderField": "tenantId",
            "appName": str(self.cfg.get("appName", "")),
            "_vOsCode": "37",
            "vOs": "17",
            "device": "0",
            "mac": "020000000000",
            "timestamp": timestamp,
            "sig": self._rsa_encrypt(str(timestamp) + random_str + vapp, sign_key),
            "sig2": "",
            "sig3": "",
            "random_str": random_str,
            "isEnabledSecurity": False,
            "tenantId": str(self.cfg.get("tenantId", "jz")),
        }
        sig23 = self._aes_encrypt_ecb(str(timestamp) + random_str, self.data_iv)
        device["sig2"] = sig23[:8]
        device["sig3"] = sig23[8:]
        return device

    def _public_params(self, sign_key):
        timestamp = int(time.time() * 1000)
        random_str = self._random(16)
        device = self._device_params(timestamp, random_str, sign_key)
        params = self._aes_encrypt_cbc_hex(
            json.dumps(device, ensure_ascii=False, separators=(",", ":")),
            self.common_key)
        return json.dumps({"paramsData": params}, ensure_ascii=False, separators=(",", ":"))

    def _public_headers(self, protobuf=True):
        sign_key = self.sig_key or self.public_key
        ctype = "application/x-protobuf" if protobuf else "application/json; charset=utf-8"
        accept = "application/x-protobuf" if protobuf else "application/json"
        return {
            "User-Agent": str(self.cfg.get("ua", "Dart/3.12 (dart:io)")),
            "Accept": accept,
            "Content-Type": ctype,
            "publicparams": self._public_params(sign_key),
            "forhttpheaderfield": "tenantId",
        }

    def _secure_body(self, params):
        """请求体: 随机8字节 + base64(AES-256-ECB(查询串 + 时间戳))"""
        timestamp = int(time.time() * 1000)
        random8 = self._random(8)
        fake20 = self._random(20)
        query = "&".join("%s=%s" % (k, v) for k, v in params.items()
                         if v is not None and str(v) != "")
        encrypted = random8 + self._aes_encrypt_ecb(query + str(timestamp), self.data_key)
        return b"".join([
            self._pb_bytes(1, encrypted[:20]), self._pb_bytes(2, encrypted[20:]),
            self._pb_bytes(3, fake20), self._pb_int(4, timestamp), self._pb_bytes(5, random8)
        ])

    # ------------------------------------------------------------------ #
    # 握手 + 网络
    # ------------------------------------------------------------------ #
    def _handshake(self):
        """POST /api/v5/find/app/zone -> 下发动态 RSA 公钥(parts 1+3+4+5) 与 16 位随机串"""
        timestamp = int(time.time() * 1000)
        random_str = self._random(16)
        sign = self._rsa_encrypt(str(timestamp) + random_str, self.public_key)
        body = b"".join([
            self._pb_int(1, timestamp), self._pb_bytes(2, sign), self._pb_bytes(3, self._random(16)),
            self._pb_bytes(4, random_str), self._pb_bytes(5, self._random(16))
        ])
        raw = self._post_raw("/api/v5/find/app/zone", body)
        fields = self._pb_parse(raw)
        if self._first(fields, 1, 0) != 200:
            return False
        data = self._first(fields, 3, b"")
        if not data:
            return False
        inner = self._pb_parse(data)
        key = "".join(self._text(self._first(inner, n)) for n in (1, 3, 4, 5))
        if len(key) < 100:
            return False
        self.sig_key = key
        self.session_key = self._text(self._first(inner, 2))
        return True

    def _post_raw(self, path, body):
        if not self.session or not self.host:
            raise RuntimeError("橘汁接口域名获取失败")
        last = None
        for attempt in range(3):
            try:
                r = self.session.post(self.host + path, data=body,
                                      headers=self._public_headers(True), timeout=20)
                r.raise_for_status()
                return r.content
            except requests.exceptions.RequestException as e:
                last = e
                time.sleep(0.8)
        raise last

    def _post_pb(self, path, params):
        """POST protobuf 接口, 返回 (code, msg, data_bytes)"""
        raw = self._post_raw(path, self._secure_body(params))
        fields = self._pb_parse(raw)
        code = self._first(fields, 1, 0)
        msg = self._text(self._first(fields, 2, b""))
        data = self._first(fields, 3, b"")
        if code == 100002 and self._handshake():
            # 动态签名过期 -> 重新握手后重试一次
            raw = self._post_raw(path, self._secure_body(params))
            fields = self._pb_parse(raw)
            code = self._first(fields, 1, 0)
            msg = self._text(self._first(fields, 2, b""))
            data = self._first(fields, 3, b"")
        return code, msg, data

    def _get_json(self, path):
        if not self.session or not self.host:
            raise RuntimeError("橘汁接口域名获取失败")
        last = None
        for attempt in range(3):
            try:
                r = self.session.get(self.host + path, headers=self._public_headers(False), timeout=20)
                r.raise_for_status()
                obj = r.json()
                if isinstance(obj, dict) and obj.get("code") == 100002 and self._handshake():
                    continue
                return obj
            except requests.exceptions.RequestException as e:
                last = e
                time.sleep(0.8)
        raise last

    # ------------------------------------------------------------------ #
    # 解析
    # ------------------------------------------------------------------ #
    def isVideoFormat(self, url):
        return bool(re.search(r"(?i)\.(?:mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(?:\?.*)?$", str(url)))

    def manualVideoCheck(self):
        return False

    def _parse_cover(self, raw):
        f = self._pb_parse(raw)
        return {"path": self._text(self._first(f, 1)), "thumb": self._text(self._first(f, 2))}

    def _parse_drama(self, raw):
        f = self._pb_parse(raw)
        cover_raw = self._first(f, 2, b"")
        cover = self._parse_cover(cover_raw) if cover_raw else {}
        return {
            "vod_id": str(self._first(f, 3, 0)), "vod_name": self._text(self._first(f, 5)),
            "vod_pic": cover.get("thumb") or cover.get("path", ""),
            "vod_remarks": self._text(self._first(f, 13)),
            "vod_year": str(self._first(f, 14, "")),
            "vod_area": self._text(self._first(f, 1)),
        }

    def _parse_drama_page(self, raw):
        page = self._pb_parse(raw)
        return [self._parse_drama(v) for v in page.get(1, [])]

    def _parse_video(self, raw):
        f = self._pb_parse(raw)
        return {
            "title": self._text(self._first(f, 2)), "path": self._text(self._first(f, 4)),
            "source": self._text(self._first(f, 9)), "source_cn": self._text(self._first(f, 10)),
            # f3：普通剧集是更新日期，直播则是频道名(凉山甘洛综合/CCTV1综合)
            "ep_name": self._text(self._first(f, 3))
        }

    # ------------------------------------------------------------------ #
    # 对外接口
    # ------------------------------------------------------------------ #
    def homeContent(self, filter):
        try:
            obj = self._get_json("/api/v3/drama/getCategory?orderBy=type_id")
            classes, filters = [], {}
            drop = [str(x) for x in (self.cfg.get("dropClasses", []) or [])]
            for item in obj.get("data") or []:
                if str(item.get("name", "")) in drop:
                    continue
                tid, name = str(item.get("id", "")), str(item.get("name", ""))
                if not tid:
                    continue
                classes.append({"type_id": tid, "type_name": name})

                fl = []
                try:
                    ext_obj = self._get_json("/api/ex/v3/drama/typeExtend?cate=" + tid)
                    ext_data = ext_obj.get("data", {})
                    if isinstance(ext_data, dict):
                        mapping = [
                            ("movieClass", "class", "类型"),
                            ("area", "area", "地区"),
                            ("lang", "lang", "语言"),
                            ("year", "year", "年份"),
                            ("extendSort", "extend_sort", "排序"),
                        ]
                        for src_key, dst_key, dst_name in mapping:
                            value = ext_data.get(src_key, "")
                            if value:
                                vals = [x for x in str(value).split(",") if x]
                                fl.append({"key": dst_key, "name": dst_name,
                                           "value": [{"n": x, "v": x} for x in vals]})
                except Exception:
                    pass

                if not fl:
                    raw_filter = item.get("converUrl") or ""
                    try:
                        ext = json.loads(raw_filter) if isinstance(raw_filter, str) else raw_filter
                    except Exception:
                        ext = {}
                    for key in ("class", "lang", "area", "year", "extend_sort"):
                        value = ext.get(key, "") if isinstance(ext, dict) else ""
                        if value:
                            vals = [x for x in str(value).split("|") if x]
                            fl.append({"key": key, "name": key,
                                       "value": [{"n": x, "v": x} for x in vals]})

                if fl:
                    filters[tid] = fl
            return {"class": classes, "filters": filters}
        except Exception as e:
            return {"class": [], "filters": {}, "error": str(e)}

    def homeVideoContent(self):
        videos = []
        err_msg = ""
        try:
            obj = self._get_json("/api/ex/v3/security/tag/list")
            raw_data = obj.get("data", "")
            arr = raw_data
            if isinstance(raw_data, str):
                arr = self._decrypt_payload(raw_data)
            if isinstance(arr, str):
                try:
                    arr = json.loads(arr)
                except Exception:
                    arr = []
            if not isinstance(arr, list):
                arr = []
            for block in arr:
                if not isinstance(block, dict):
                    continue
                if "vodList" in block:
                    for vod in block.get("vodList") or []:
                        self._append_vod(videos, vod)
                    continue
                for section in block.get("sections") or []:
                    if not isinstance(section, dict):
                        continue
                    for vod in section.get("vodList") or []:
                        self._append_vod(videos, vod)
            if videos:
                return {"list": videos}
        except Exception as e:
            err_msg = "推荐接口异常: " + str(e)
        # 兜底：走分类首屏
        try:
            home = self.homeContent(False)
            classes = home.get("class", [])
            if classes:
                first_tid = classes[0].get("type_id", "")
                if first_tid:
                    cat = self.categoryContent(first_tid, "1", False, {})
                    fallback = cat.get("list", [])
                    if fallback:
                        return {"list": fallback, "note": "首页推荐降级至分类内容"}
        except Exception as e2:
            err_msg += " | 降级也失败: " + str(e2)
        return {"list": videos, "error": err_msg}

    def _append_vod(self, videos, vod):
        if not isinstance(vod, dict):
            return
        pic = ""
        cover = vod.get("coverImage") or vod.get("cover") or {}
        if isinstance(cover, dict):
            pic = (cover.get("path") or cover.get("thumbnailPath") or
                   cover.get("thumb") or cover.get("url") or "")
        elif isinstance(cover, str):
            pic = cover
        videos.append({
            "vod_id": str(vod.get("id") or vod.get("vod_id") or ""),
            "vod_name": str(vod.get("name") or vod.get("vod_name") or ""),
            "vod_pic": pic,
            "vod_remarks": str(vod.get("remark") or vod.get("vod_remarks") or "")
        })

    def _episode_title(self, video):
        """剧集显示名

        普通剧集: f2 是集号, f3 多为更新日期(2026年12月31日) -> 显示"第N集"
        直播频道: f2 是序号, f3 就是频道名(凉山甘洛综合 / CCTV1综合) -> 显示频道名
        """
        idx = (video.get("title") or "").strip()
        name = (video.get("ep_name") or "").strip()
        source = "%s%s" % (video.get("source_cn") or "", video.get("source") or "")
        if "直播" in source or (video.get("source") or "") == "cctv":
            return name or (("第%s集" % idx) if idx else "播放")
        if name and not re.match(r"^\d{4}\s*[-年/.]\s*\d{1,2}\s*[-月/.]\s*\d{1,2}", name):
            return name
        return ("第%s集" % idx) if idx else "播放"

    def _dedup_live_packs(self, videos):
        """直播分类下每条是一个"频道包", 包与包之间会有重复频道
        (实测: 体育频道包的两集与 CCTV直播包完全重复)。
        这里按各包 playUrl 集合剔除"被其它包完全覆盖"的包。"""
        if len(videos) < 2:
            return videos
        ttl = int(self.cfg.get("liveDedupCache", 1800))
        now = time.time()
        key = "|".join(sorted(v.get("vod_id", "") for v in videos))
        cache = getattr(self, "_live_dedup", None)
        if cache and cache.get("key") == key and now - cache.get("ts", 0) < ttl:
            return cache.get("list", videos)

        def _pack(v):
            try:
                code, msg, raw = self._post_pb("/api/proto/v5/drama/getDetail", {"id": v.get("vod_id")})
                if code != 200:
                    return v.get("vod_id"), set()
                f = self._pb_parse(raw)
                urls = set()
                for item in f.get(29, []):
                    p = self._text(self._first(self._pb_parse(item), 4))
                    if p:
                        urls.add(p)
                return v.get("vod_id"), urls
            except Exception:
                return v.get("vod_id"), set()

        packs = {}
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as pool:
                for vid, urls in pool.map(_pack, videos):
                    packs[vid] = urls
        except Exception:
            for v in videos:
                vid, urls = _pack(v)
                packs[vid] = urls

        drop = set()
        for a, sa in packs.items():
            for b, sb in packs.items():
                if a == b or not sa or not sb:
                    continue
                if sa.issubset(sb) and len(sb) > len(sa):
                    drop.add(a)
                    break
        out = [v for v in videos if v.get("vod_id") not in drop]
        self._live_dedup = {"key": key, "ts": now, "list": out}
        return out

    def categoryContent(self, tid, pg, filter, extend):
        params = {
            "pagesize": "21", "typeId1": str(tid), "page": str(pg),
            "vodOrderBy": (extend or {}).get("extend_sort", "最新"),
            "vodArea": (extend or {}).get("area", ""), "vodLang": (extend or {}).get("lang", ""),
            "vodClass": (extend or {}).get("class", ""), "vodYear": (extend or {}).get("year", "")
        }
        try:
            code, msg, raw = self._post_pb("/api/proto/v5/drama/list", params)
            if code != 200:
                return {"list": [], "page": int(pg or 1), "pagecount": 1, "limit": 21,
                        "total": 0, "error": "接口返回 %s %s" % (code, msg)}
            videos = self._parse_drama_page(raw)
            if str(tid) in [str(x) for x in (self.cfg.get("liveTypeIds", []) or [])]:
                videos = self._dedup_live_packs(videos)
            page = int(pg or 1)
            return {"list": videos, "page": page,
                    "pagecount": page + (1 if len(videos) >= 21 else 0),
                    "limit": 21, "total": 999999}
        except Exception as e:
            return {"list": [], "page": int(pg or 1), "pagecount": 1, "limit": 21,
                    "total": 0, "error": str(e)}

    def detailContent(self, ids):
        try:
            code, msg, raw = self._post_pb("/api/proto/v5/drama/getDetail", {"id": str(ids[0])})
            if code != 200:
                return {"list": [], "error": "接口返回 %s %s" % (code, msg)}
            f = self._pb_parse(raw)
            cover_raw = self._first(f, 2, b"")
            cover = self._parse_cover(cover_raw) if cover_raw else {}
            sources = {}
            movie_id = str(ids[0])
            for item in f.get(29, []):
                video = self._parse_video(item)
                source = video["source_cn"] or video["source"] or "橘汁"
                path = video["path"]
                if not path:
                    continue
                title = self._episode_title(video)
                if not self.isVideoFormat(path):
                    token = base64.b64encode(json.dumps(
                        {"p": {"vodPlayFrom": video["source"], "playUrl": path},
                         "movieId": movie_id},
                        ensure_ascii=False, separators=(",", ":")).encode()).decode()
                else:
                    token = path
                sources.setdefault(source, []).append(title + "$" + token)
            vod = {
                "vod_id": str(ids[0]), "vod_name": self._text(self._first(f, 9)),
                "vod_pic": cover.get("path") or cover.get("thumb", ""),
                "vod_actor": self._text(self._first(f, 25)),
                "vod_director": self._text(self._first(f, 12)),
                "vod_area": self._text(self._first(f, 1)),
                "vod_year": str(self._first(f, 18, "")),
                "vod_remarks": self._text(self._first(f, 26)),
                "vod_content": self._text(self._first(f, 6)),
                "vod_play_from": "$$$".join(sources.keys()),
                "vod_play_url": "$$$".join("#".join(v) for v in sources.values())
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [], "error": str(e)}

    def _search_via_debug(self, key, pg="1"):
        """备用搜索通道: GET /api/v3/debug/drama/search (JSON)"""
        url = self.host + "/api/v3/debug/drama/search?searchKeys=%s&page=%s&pagesize=21" % (
            urllib.parse.quote(str(key)), str(pg or "1"))
        r = self.session.get(url, headers=self._public_headers(False), timeout=20)
        r.raise_for_status()
        data = (r.json() or {}).get("data") or {}
        items = data.get("list") or []
        out = []
        for it in items:
            if not isinstance(it, dict):
                continue
            vid, name = it.get("id"), it.get("name")
            if vid is None or not name:
                continue
            cover = it.get("coverImage") or {}
            out.append({
                "vod_id": str(vid),
                "vod_name": str(name),
                "vod_pic": cover.get("thumbnailPath") or cover.get("path") or "",
                "vod_remarks": str(it.get("remark") or ""),
                "vod_area": str(it.get("area") or ""),
                "vod_year": str(it.get("year") or ""),
            })
        return out

    def searchContent(self, key, quick, pg="1"):
        try:
            code, msg, raw = self._post_pb("/api/proto/v5/drama/search", {
                "searchKeys": key, "page": str(pg or "1"), "pagesize": "21"})
            if code == 200:
                lst = self._parse_drama_page(raw)
                if lst:
                    return {"list": lst}
        except Exception:
            pass
        try:
            return {"list": self._search_via_debug(key, pg)}
        except Exception as e:
            return {"list": [], "error": str(e)}

    def playerContent(self, flag, id, vipFlags):
        try:
            if self.isVideoFormat(id):
                return {"parse": 0, "url": id, "header": {}}
            payload = json.loads(base64.b64decode(id).decode("utf-8"))
            if isinstance(payload, dict) and "p" in payload:
                params = payload.get("p") or {}
                movie_id = payload.get("movieId") or ""
            else:                      # 兼容旧版扁平 token
                params = payload
                movie_id = ""
            code, msg, raw = self._post_pb("/api/proto/v5/drama/playback", params)
            if code != 200:
                return {"parse": 1, "url": id, "header": {}, "error": "接口返回 %s %s" % (code, msg)}
            f = self._pb_parse(raw)
            url = self._text(self._first(f, 1))
            headers = {}
            for entry in f.get(6, []):
                ef = self._pb_parse(entry)
                k, v = self._text(self._first(ef, 1)), self._text(self._first(ef, 2))
                if k:
                    headers[k] = v
            result = {"parse": 0, "url": url, "header": headers}
            danmu = self._fetch_danmu(params.get("playUrl", "") if isinstance(params, dict) else "",
                                       movie_id)
            if danmu:
                result["danmu"] = danmu
            return result
        except Exception as e:
            return {"parse": 1, "url": id, "header": {}, "error": str(e)}

    # ------------------------------------------------------------------ #
    # 弹幕
    # ------------------------------------------------------------------ #
    def _fetch_danmu(self, play_url, movie_id=""):
        """取弹幕。

        1) 站方 /api/danmu/getMovieDanmuList.do —— 接口通，但该内容站目前全站返回空数组
        2) APP 内置的第三方弹幕聚合服务 —— 只支持"站点页面 URL"(腾讯/爱奇艺/优酷…),
           站内 token 与 m3u8 直链一律 403「非法链接」
        """
        danmu = []
        if movie_id:
            try:
                url = (self.host + "/api/danmu/getMovieDanmuList.do?movieId=%s&movieKey=1"
                       "&danmuStart=0&danmuEnd=100000" % movie_id)
                r = self.session.get(url, headers=self._public_headers(False), timeout=12)
                data = (r.json() or {}).get("data") or []
                if isinstance(data, list) and data:
                    danmu = self._convert_danmu(data)
            except Exception:
                pass
        if danmu:
            return danmu
        try:
            url = str(play_url or "")
            if not url.lower().startswith("http"):
                return []
            host = re.match(r"https?://([^/]+)", url).group(1).lower()
            if not any(h in host for h in (self.cfg.get("danmuHosts", []) or [])):
                return []
            svc = str(self.cfg.get("danmuService", ""))
            if not svc:
                return []
            r = self.session.get(svc, params={"key": str(self.cfg.get("danmuKey", "")),
                                               "url": url}, timeout=4)
            obj = r.json() or {}
            items = obj.get("danmuku") or []
            return self._convert_danmu(items)
        except Exception:
            return []

    def _convert_danmu(self, items):
        """统一转成 TVBox 弹幕格式 {name,time,text,color,size,mode}"""
        out = []
        limit = int(self.cfg.get("danmuMax", 3000))
        items = list(items or [])
        if len(items) > limit:
            # 条数超限时按时间均匀抽样，避免只截到开头几秒的弹幕
            step = len(items) / float(limit)
            items = [items[int(i * step)] for i in range(limit)]
        for it in items:
            try:
                if isinstance(it, (list, tuple)):
                    # 第三方: [时间, 位置, 颜色, 昵称, 内容, ?, ?, 字号]
                    t = it[0]
                    pos = it[1] if len(it) > 1 else "right"
                    color = it[2] if len(it) > 2 else "#FFFFFF"
                    nick = it[3] if len(it) > 3 else ""
                    text = it[4] if len(it) > 4 else ""
                    size = it[7] if len(it) > 7 else 14
                elif isinstance(it, dict):
                    t = it.get("time", it.get("progress", 0))
                    pos = it.get("position", it.get("mode", "right"))
                    color = it.get("color", "#FFFFFF")
                    nick = it.get("name", it.get("nickname", ""))
                    text = it.get("text", it.get("content", ""))
                    size = it.get("size", 14)
                else:
                    continue
                text = str(text or "").strip()
                if not text:
                    continue
                size = int(re.sub(r"[^0-9]", "", str(size)) or 14)
                p = str(pos).lower()
                mode = 1 if p in ("right", "scroll", "1") else (5 if p == "top" else 4)
                out.append({"name": str(nick or ""), "time": float(t or 0), "text": text,
                            "color": str(color or "#FFFFFF"), "size": size, "mode": mode})
            except Exception:
                continue
            if len(out) >= limit:
                break
        return out

    def localProxy(self, param):
        return [404, "text/plain", "", None]
