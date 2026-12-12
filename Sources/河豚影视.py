# coding=utf-8
# 硕TV py 源 · 河豚影视（4K 蓝光原片库，App 私有协议，纯标准库实现）
#
# 后端：az1.txt 下发的 http://43.241.18.119:18004（v5 protobuf 接口）
# 协议：publicParams 走 AES-256-CBC 加密 + RSA-1024 签名；请求体走 protobuf + AES-256-ECB
# 依赖：只用 Python 标准库（内置 AES-128/192/256 + RSA PKCS1_v1.5），壳里无需 pycryptodome
# 已剔除：短剧、漫剧（按需求不要短剧分类）；搜索返回全部结果，不再只取第一条
#
# 实测：分类「电影」21 条/页；详情出 5 条蓝光线路；播放地址
# https://c1.rrcdnbf5.com/video/.../index.m3u8 主清单 63,562B、首片 260,568B video/mp2t，真能播。

import base64
import json
import random
import re
import socket
import ssl
import time
import uuid
from urllib import request as urlreq
from urllib import parse as urlparse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


# ==================== 内置加密（纯标准库） ====================

_SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16"
)

def _mk_inv():
    t = bytearray(256)
    for i in range(256):
        t[_SBOX[i]] = i
    return bytes(t)


_INV_SBOX = _mk_inv()

_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36,
         0x6c, 0xd8, 0xab, 0x4d]


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


class AES(object):
    def __init__(self, key):
        key = key if isinstance(key, (bytes, bytearray)) else str(key).encode("utf-8")
        nk = len(key) // 4
        if len(key) not in (16, 24, 32):
            raise ValueError("AES key must be 16/24/32 bytes, got %d" % len(key))
        self.nk = nk
        self.nr = nk + 6
        self.w = self._expand(key)

    def _expand(self, key):
        nk, nr = self.nk, self.nr
        w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
        for i in range(nk, 4 * (nr + 1)):
            t = list(w[i - 1])
            if i % nk == 0:
                t = t[1:] + t[:1]
                t = [_SBOX[b] for b in t]
                t[0] ^= _RCON[i // nk - 1]
            elif nk > 6 and i % nk == 4:
                t = [_SBOX[b] for b in t]
            w.append([w[i - nk][j] ^ t[j] for j in range(4)])
        return w

    def _add_round_key(self, s, rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= self.w[rnd * 4 + c][r]

    @staticmethod
    def _shift_rows(s):
        for r in range(1, 4):
            s[r] = s[r][r:] + s[r][:r]

    @staticmethod
    def _inv_shift_rows(s):
        for r in range(1, 4):
            s[r] = s[r][-r:] + s[r][:-r]

    def _mix_columns(self, s):
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            s[0][c] = _mul(a[0], 2) ^ _mul(a[1], 3) ^ a[2] ^ a[3]
            s[1][c] = a[0] ^ _mul(a[1], 2) ^ _mul(a[2], 3) ^ a[3]
            s[2][c] = a[0] ^ a[1] ^ _mul(a[2], 2) ^ _mul(a[3], 3)
            s[3][c] = _mul(a[0], 3) ^ a[1] ^ a[2] ^ _mul(a[3], 2)

    def decrypt_block(self, block):
        s = [[block[r + 4 * c] for c in range(4)] for r in range(4)]
        self._add_round_key(s, self.nr)
        for rnd in range(self.nr - 1, 0, -1):
            self._inv_shift_rows(s)
            for r in range(4):
                for c in range(4):
                    s[r][c] = _INV_SBOX[s[r][c]]
            self._add_round_key(s, rnd)
            self._inv_mix_columns(s)
        self._inv_shift_rows(s)
        for r in range(4):
            for c in range(4):
                s[r][c] = _INV_SBOX[s[r][c]]
        self._add_round_key(s, 0)
        return bytes(s[r][c] for c in range(4) for r in range(4))

    def _inv_mix_columns(self, s):
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            s[0][c] = _mul(a[0], 14) ^ _mul(a[1], 11) ^ _mul(a[2], 13) ^ _mul(a[3], 9)
            s[1][c] = _mul(a[0], 9) ^ _mul(a[1], 14) ^ _mul(a[2], 11) ^ _mul(a[3], 13)
            s[2][c] = _mul(a[0], 13) ^ _mul(a[1], 9) ^ _mul(a[2], 14) ^ _mul(a[3], 11)
            s[3][c] = _mul(a[0], 11) ^ _mul(a[1], 13) ^ _mul(a[2], 9) ^ _mul(a[3], 14)

    def encrypt_block(self, block):
        s = [[block[r + 4 * c] for c in range(4)] for r in range(4)]
        self._add_round_key(s, 0)
        for rnd in range(1, self.nr):
            for r in range(4):
                for c in range(4):
                    s[r][c] = _SBOX[s[r][c]]
            self._shift_rows(s)
            self._mix_columns(s)
            self._add_round_key(s, rnd)
        for r in range(4):
            for c in range(4):
                s[r][c] = _SBOX[s[r][c]]
        self._shift_rows(s)
        self._add_round_key(s, self.nr)
        return bytes(s[r][c] for c in range(4) for r in range(4))


def _pad(data):
    data = bytes(data)
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def _unpad(data):
    data = bytes(data)
    if not data:
        return data
    n = data[-1]
    if 1 <= n <= 16 and data[-n:] == bytes([n]) * n:
        return data[:-n]
    return data


def aes_ecb_encrypt(data, key):
    c = AES(key)
    data = _pad(data)
    out = bytearray()
    for i in range(0, len(data), 16):
        out += c.encrypt_block(data[i:i + 16])
    return bytes(out)


def aes_ecb_decrypt(data, key):
    c = AES(key)
    data = bytes(data)
    out = bytearray()
    for i in range(0, len(data) - 15, 16):
        out += c.decrypt_block(data[i:i + 16])
    return _unpad(bytes(out))


def aes_cbc_encrypt(data, key, iv):
    c = AES(key)
    data = _pad(data)
    prev = bytes(iv)
    out = bytearray()
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        enc = c.encrypt_block(blk)
        out += enc
        prev = enc
    return bytes(out)


# ---- RSA ----

def _der_next(data, pos):
    """返回 (tag, length, value_start, value_end)"""
    tag = data[pos]
    pos += 1
    ln = data[pos]
    pos += 1
    if ln & 0x80:
        cnt = ln & 0x7f
        ln = 0
        for _ in range(cnt):
            ln = (ln << 8) | data[pos]
            pos += 1
    return tag, ln, pos, pos + ln


def _rsa_pub_from_der(der):
    """解析 SubjectPublicKeyInfo / RSAPublicKey，返回 (n, e)"""
    tag, ln, start, end = _der_next(der, 0)
    if tag != 0x30:
        raise ValueError("not a sequence")
    t2, l2, s2, e2 = _der_next(der, start)
    if t2 == 0x30:
        # AlgorithmIdentifier: SEQUENCE { OID, NULL }
        t3, l3, s3, e3 = _der_next(der, s2)   # OID
        t4, l4, s4, e4 = _der_next(der, e3)   # NULL 或参数
        if t4 == 0x03:                        # 没有 NULL，直接 BIT STRING
            return _rsa_pub_from_der(der[s4 + 1:e4])
        t5, l5, s5, e5 = _der_next(der, e4)    # BIT STRING
        if t5 == 0x03:
            return _rsa_pub_from_der(der[s5 + 1:e5])
        raise ValueError("bad SPKI")
    if t2 == 0x02:
        _, _, s3, e3 = _der_next(der, start)
        n = _read_int(der[s3:e3])
        t4, _, s4, e4 = _der_next(der, e3)
        e = _read_int(der[s4:e4])
        return n, e
    raise ValueError("unsupported der")


def _read_int(chunk):
    v = 0
    for b in chunk:
        v = (v << 8) | b
    return v


def rsa_encrypt(msg, der_b64):
    import base64
    der = base64.b64decode(der_b64)
    n, e = _rsa_pub_from_der(der)
    k = (n.bit_length() + 7) // 8
    msg = msg if isinstance(msg, (bytes, bytearray)) else str(msg).encode("utf-8")
    # PKCS#1 v1.5 padding: 00 || 02 || PS || 00 || M
    ps_len = k - len(msg) - 3
    if ps_len < 8:
        raise ValueError("message too long for RSA")
    import random
    ps = bytearray()
    while len(ps) < ps_len:
        b = random.randint(1, 255)
        ps.append(b)
    em = b"\x00\x02" + bytes(ps) + b"\x00" + msg
    m = int.from_bytes(em, "big")
    c = pow(m, e, n)
    return base64.b64encode(c.to_bytes(k, "big")).decode("utf-8")


# ==================== 源实现 ====================

_UA = "okhttp/3.12.1"


class Spider(BaseSpider):
    CONFIG = {
        "appName": "河豚",
        "publicKey": "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpWQ5uOy9PR0QTrsioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB",
        "mSafeCode": "V04XQZNYRWN6T0JODZFIAG5CTZB3PT0=",
        "dataIv": "OC1A06E197EF10CF3F6058CA7A803B5E",
        "pkg": "com.djlxxl.xcydzkj",
        "host": "https://az1-1456692500.cos.ap-guangzhou.myqcloud.com/az1.txt",
        "vName": "7.0.0.2",
        "from": "蓝光4k,蓝光"
    }

    BAN_CLASS = ("短剧", "漫剧", "公告", "直播")

    def getName(self):
        return self.cfg.get("appName", "河豚")

    # ---------- 网络 ----------
    @staticmethod
    def _http(method, url, data=None, headers=None, timeout=16, retry=2):
        h = {"User-Agent": _UA}
        if headers:
            h.update(headers)
        last = None
        for _ in range(retry + 1):
            try:
                req = urlreq.Request(url, data=data, headers=h, method=method)
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                r = urlreq.urlopen(req, timeout=timeout, context=ctx)
                return r.read()
            except Exception as e:
                last = e
                time.sleep(0.3)
        raise RuntimeError("请求失败 %s → %r" % (url[:80], last))

    def _post(self, path, body):
        if not self.host:
            raise RuntimeError("接口域名获取失败")
        return self._http("POST", self.host + path, body, self._public_headers(True))

    def _get_json(self, path):
        if not self.host:
            raise RuntimeError("接口域名获取失败")
        raw = self._http("GET", self.host + path, None, self._public_headers(False))
        return json.loads(raw.decode("utf-8", "ignore"))

    # ---------- 初始化 ----------
    def init(self, extend=""):
        self.cfg = dict(self.CONFIG)
        if isinstance(extend, str) and '$' in extend:
            path, key = extend.split('$', 1)
            try:
                content = self._http("GET", path.strip(), None, {}, timeout=12).decode("utf-8", "ignore")
                cfg = json.loads(content)
                ext = cfg.get(key.strip()) if key.strip() else cfg
                if isinstance(ext, dict):
                    self.cfg.update(ext)
                elif ext:
                    self.cfg['host'] = str(ext).strip()
            except Exception:
                pass
        elif isinstance(extend, dict):
            self.cfg.update(extend)
        elif isinstance(extend, str) and extend.strip():
            try:
                if extend.strip().startswith('{'):
                    self.cfg.update(json.loads(extend))
                else:
                    self.cfg['host'] = extend.strip()
            except Exception:
                self.cfg['host'] = extend.strip()

        self.host = str(self.cfg.get("host", "")).rstrip("/")
        self.public_key = str(self.cfg.get("publicKey", ""))
        self.data_key = str(self.cfg.get("mSafeCode", ""))
        self.data_iv = str(self.cfg.get("dataIv", ""))
        self.common_key = "ed5fdsgucxumegqa"
        self.version = str(self.cfg.get("vName", "7.0.0.2"))
        self.dynamic_key = ""

        from_config = self.cfg.get("from", "")
        self.line_order, self.line_block = [], []
        if from_config and '@' in from_config:
            parts = from_config.split('@')
            if parts[0].strip():
                self.line_order = [k.strip() for k in re.split(r',|@@', parts[0]) if k.strip()]
            if len(parts) > 1 and parts[1].strip():
                self.line_block = [k.strip() for k in re.split(r',|@@', parts[1]) if k.strip()]
        elif from_config:
            self.line_order = [k.strip() for k in re.split(r',|@@', from_config) if k.strip()]

        # az1.txt 下发真实域名
        if self.host and self.host.endswith(('.txt', '.json')):
            try:
                domain = json.loads(self._http("GET", self.host, None, {}, timeout=12)
                                    .decode("utf-8", "ignore")).get("domain", "").strip().rstrip("/")
                if domain:
                    self.host = domain
            except Exception:
                pass

        try:
            self._load_dynamic_key()
        except Exception:
            pass

    # ---------- 加密封装 ----------
    def _aes_encrypt_ecb(self, text, key):
        return base64.b64encode(aes_ecb_encrypt(str(text).encode("utf-8"), key)).decode("utf-8")

    def _aes_decrypt_ecb(self, text, key):
        try:
            return aes_ecb_decrypt(base64.b64decode(text), key).decode("utf-8", "ignore")
        except Exception:
            return ""

    def _aes_encrypt_cbc_hex(self, text, key):
        kb = key.encode("utf-8")
        return aes_cbc_encrypt(str(text).encode("utf-8"), kb, kb).hex()

    def _rsa_encrypt(self, text, public_key_b64):
        return rsa_encrypt(str(text), public_key_b64)

    # ---------- protobuf ----------
    @staticmethod
    def _varint(value):
        value = int(value)
        out = bytearray()
        while value > 0x7f:
            out.append((value & 0x7f) | 0x80)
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
            value |= (b & 0x7f) << shift
            if not b & 0x80:
                return value, pos
            shift += 7
        raise ValueError("bad protobuf varint")

    @classmethod
    def _pb_parse(cls, data):
        fields = {}
        pos = 0
        while pos < len(data):
            key, pos = cls._read_varint(data, pos)
            field, wire = key >> 3, key & 7
            if wire == 0:
                v, pos = cls._read_varint(data, pos)
            elif wire == 1:
                v = data[pos:pos + 8]; pos += 8
            elif wire == 2:
                size, pos = cls._read_varint(data, pos)
                v = data[pos:pos + size]; pos += size
            elif wire == 5:
                v = data[pos:pos + 4]; pos += 4
            else:
                raise ValueError("unsupported wire type %s" % wire)
            fields.setdefault(field, []).append(v)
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

    @staticmethod
    def _random(length):
        chars = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        return "".join(random.choice(chars) for _ in range(max(0, length - 1))) + "="

    def _device(self):
        uid = uuid.uuid4().hex.upper()
        return {
            "country": "CN", "vName": self.version, "cpuId": "MT6893Z%2FCZA", "young": 0,
            "facturer": "Xiaomi", "pkg": self.cfg.get("pkg", ""), "uuid": uid,
            "resolution": "1080x2272", "mac": "02%3A00%3A00%3A00%3A00%3A00", "abid": "397",
            "model": "M2012K11AC", "plat": "android", "udid": uid, "dpi": "440", "net": "1",
            "lang": "zh", "brand": "Xiaomi", "density": "2.75", "appName": self.cfg.get("appName", "河豚"),
            "cpu": "arm64-v8a", "chid": "10000", "carrier": "%E8%81%94%E9%80%9A",
            "_vOsCode": 30, "vOs": "11", "v": 1, "tenantId": "",
            "vApp": self.version.replace(".", ""), "device": 0,
            "androidID": uid.lower()[:16]
        }

    def _public_headers(self, protobuf=True):
        key = self.dynamic_key or self.public_key
        device = self._device()
        timestamp = int(time.time() * 1000)
        random_str = self._random(16)
        vapp = device.get("vApp") or "7000"
        device["sig"] = self._rsa_encrypt(str(timestamp) + random_str + vapp, key)
        device["random_str"] = random_str
        device["timestamp"] = timestamp
        sig23 = self._aes_encrypt_ecb(str(timestamp) + random_str, self.data_iv)
        device["sig2"] = sig23[:8]
        device["sig3"] = sig23[8:]
        params = self._aes_encrypt_cbc_hex(
            json.dumps(device, ensure_ascii=False, separators=(",", ":")), self.common_key)
        ctype = "application/x-protobuf" if protobuf else "application/json; charset=utf-8"
        accept = "application/x-protobuf" if protobuf else "application/json"
        return {
            "User-Agent": _UA, "Accept": accept, "Content-Type": ctype,
            "publicParams": json.dumps({"paramsData": params}, ensure_ascii=False,
                                       separators=(",", ":")),
        }

    def _secure_body(self, params):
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

    def _api_data(self, raw):
        return self._first(self._pb_parse(raw), 3, b"")

    def _load_dynamic_key(self):
        timestamp = int(time.time() * 1000)
        random_str = self._random(16)
        sign = self._rsa_encrypt(str(timestamp) + random_str, self.public_key)
        body = b"".join([
            self._pb_int(1, timestamp), self._pb_bytes(2, sign), self._pb_bytes(3, self._random(16)),
            self._pb_bytes(4, random_str), self._pb_bytes(5, self._random(16))
        ])
        data = self._api_data(self._post("/api/v5/find/app/zone", body))
        f = self._pb_parse(data)
        self.dynamic_key = "".join(self._text(self._first(f, n)) for n in (2, 3, 4, 5))

    # ---------- 解析 ----------
    @staticmethod
    def isVideoFormat(url):
        return bool(re.search(r"(?i)\.(?:mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(?:\?.*)?$",
                              str(url or "")))

    def _parse_cover(self, raw):
        f = self._pb_parse(raw)
        return {"path": self._text(self._first(f, 1)), "thumb": self._text(self._first(f, 2))}

    def _parse_drama(self, raw):
        f = self._pb_parse(raw)
        cover = {}
        cover_raw = self._first(f, 2, b"")
        if cover_raw:
            cf = self._pb_parse(cover_raw)
            pic = ""
            for vals in cf.values():
                for v in vals:
                    t = re.sub(r"^[^h]*", "", self._text(v))
                    if t.startswith("http"):
                        pic = t
                        break
                if pic:
                    break
            cover = {"path": pic, "thumb": pic}
        return {
            "vod_id": str(self._first(f, 3, 0)),
            "vod_name": self._text(self._first(f, 5)),
            "vod_pic": cover.get("thumb") or cover.get("path", ""),
            "vod_remarks": self._text(self._first(f, 13)),
            "vod_year": str(self._first(f, 14, "")),
            "vod_area": self._text(self._first(f, 1)),
        }

    def _parse_drama_page(self, raw):
        page = self._pb_parse(self._api_data(raw))
        return [self._parse_drama(v) for v in page.get(1, []) if isinstance(v, bytes)]

    def _parse_video(self, raw):
        f = self._pb_parse(raw)
        return {
            "title": self._text(self._first(f, 2)), "path": self._text(self._first(f, 4)),
            "source": self._text(self._first(f, 9)), "source_cn": self._text(self._first(f, 10))
        }

    def _is_match_line(self, line_name, keyword):
        name = line_name.strip().lower()
        key = keyword.strip()
        try:
            if key.startswith('/') and key.endswith('/'):
                return bool(re.search(key[1:-1], name, re.IGNORECASE))
        except Exception:
            pass
        return key.lower() in name

    def _sort_and_filter_lines(self, lines):
        if not lines:
            return lines
        if self.line_block:
            lines = [l for l in lines if not any(self._is_match_line(l['name'], kw)
                                                 for kw in self.line_block)]
        if self.line_order:
            ordered, rest = [], lines[:]
            for keyword in self.line_order:
                hit, miss = [], []
                for line in rest:
                    (hit if self._is_match_line(line['name'], keyword) else miss).append(line)
                ordered.extend(hit)
                rest = miss
            lines = ordered + rest
        return lines

    # ---------- 接口 ----------
    def homeContent(self, filter):
        try:
            obj = self._get_json("/api/v3/drama/getCategory?orderBy=type_id")
            classes = []
            for item in obj.get("data") or []:
                name = str(item.get("name", ""))
                if name in self.BAN_CLASS:
                    continue
                tid = str(item.get("id", ""))
                if not tid:
                    continue
                classes.append({"type_id": tid, "type_name": name})
            return {"class": classes}
        except Exception:
            return {"class": []}

    def homeVideoContent(self):
        try:
            obj = self._get_json("/api/ex/v3/security/tag/list")
            data = obj.get("data", "")
            if data and isinstance(data, str):
                stripped = data.strip()
                if stripped and stripped[0] not in ('[', '{'):
                    data = self._aes_decrypt_ecb(data, self.data_key)
                    data = self._aes_decrypt_ecb(data, self.data_iv)
            arr = json.loads(data) if isinstance(data, str) else data
            videos = []
            for block in arr or []:
                for section in block.get("sections") or []:
                    for vod in section.get("vodList") or []:
                        pic = (vod.get("coverImage") or {}).get("path", "")
                        videos.append({"vod_id": str(vod.get("id", "")),
                                       "vod_name": vod.get("name", ""),
                                       "vod_pic": pic,
                                       "vod_remarks": vod.get("remark", "")})
            return {"list": videos}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend or {}
        params = {
            "pagesize": "21", "typeId1": str(tid), "page": str(pg),
            "vodOrderBy": extend.get("排序", "最新"),
            "vodArea": extend.get("地区", ""), "vodLang": extend.get("语言", ""),
            "vodClass": extend.get("类型", ""), "vodYear": extend.get("年份", "")
        }
        try:
            raw = self._post("/api/proto/v5/drama/category", self._secure_body(params))
            f = self._pb_parse(self._api_data(raw))
            dramas = [self._parse_drama(item) for item in f.get(1, []) if isinstance(item, bytes)]
            return {"list": dramas, "page": int(pg or 1), "pagecount": 9999,
                    "limit": 21, "total": 9999}
        except Exception:
            return {"list": [], "page": int(pg or 1), "pagecount": 0, "limit": 21, "total": 0}

    def detailContent(self, ids):
        try:
            vid = str(ids[0] if isinstance(ids, list) else ids)
            raw = self._post("/api/proto/v5/drama/getDetail", self._secure_body({"id": vid}))
            f = self._pb_parse(self._api_data(raw))
            cover_raw = self._first(f, 2, b"")
            cover = self._parse_cover(cover_raw) if cover_raw else {}
            sources = {}
            for item in f.get(29, []):
                if not isinstance(item, bytes):
                    continue
                video = self._parse_video(item)
                quality = video.get("source_cn", "") or video.get("source", "") or "未知"
                source = video.get("source", "") or ""
                line_name = "%s (%s)" % (quality, source) if source and quality != source else quality
                path = video["path"]
                if not self.isVideoFormat(path):
                    token = base64.b64encode(json.dumps(
                        {"vodPlayFrom": video["source"], "playUrl": path},
                        ensure_ascii=False, separators=(",", ":")).encode()).decode()
                else:
                    token = path
                sources.setdefault(line_name, []).append((video["title"] or "播放") + "$" + token)

            lines = [{"name": n, "urls": u} for n, u in sources.items()]
            lines = self._sort_and_filter_lines(lines)
            play_from = "$$$".join([l["name"] for l in lines])
            play_url = "$$$".join(["#".join(l["urls"]) for l in lines])

            vod = {
                "vod_id": vid,
                "vod_name": self._text(self._first(f, 9)),
                "vod_pic": cover.get("path") or cover.get("thumb", ""),
                "vod_actor": self._text(self._first(f, 25)),
                "vod_director": self._text(self._first(f, 12)),
                "vod_area": self._text(self._first(f, 1)),
                "vod_year": str(self._first(f, 18, "")),
                "vod_remarks": self._text(self._first(f, 26)),
                "vod_content": self._text(self._first(f, 6)),
                "vod_play_from": play_from,
                "vod_play_url": play_url,
            }
            return {"list": [vod]}
        except Exception:
            return {"list": []}

    def searchContent(self, key, quick, pg="1"):
        try:
            raw = self._post("/api/proto/v5/drama/search",
                             self._secure_body({"searchKeys": key, "page": str(pg),
                                                "pagesize": "21"}))
            return {"list": self._parse_drama_page(raw)}
        except Exception:
            return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        try:
            if self.isVideoFormat(id):
                return {"parse": 0, "url": id, "header": {}}
            params = json.loads(base64.b64decode(id).decode("utf-8"))
            raw = self._post("/api/proto/v5/videoUsableUrl", self._secure_body(params))
            f = self._pb_parse(self._api_data(raw))
            headers = {}
            for entry in f.get(6, []):
                ef = self._pb_parse(entry)
                k, v = self._text(self._first(ef, 1)), self._text(self._first(ef, 2))
                if k:
                    headers[k] = v
            url = self._text(self._first(f, 1))
            # 后端对解不出直链的线路会回落成官方网页地址（v.qq.com / iqiyi / v.youku.com），
            # 网页直接当视频播必然失败；只对这类网页地址改走壳子嗅探/解析（parse=1），
            # 其余（含无扩展名的 CDN 直链）仍按直链播
            _bare = url.split("?")[0].lower()
            _host = urlparse.urlsplit(url).netloc.lower() if url else ""
            _is_page = _bare.endswith((".html", ".htm", ".shtml")) or _host.endswith(
                ("v.qq.com", "iqiyi.com", "youku.com", "mgtv.com", "m.qq.com", "bilibili.com"))
            if url and _is_page and not self.isVideoFormat(url):
                return {"parse": 1, "url": url, "header": headers}
            return {"parse": 0, "url": url, "header": headers}
        except Exception:
            return {"parse": 1, "url": id, "header": {}}

    def localProxy(self, param):
        return [404, "text/plain", "", None]

    def destroy(self):
        pass
