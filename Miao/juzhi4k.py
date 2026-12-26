# -*- coding: utf-8 -*-
# 橘汁|4K  (key: juzhi4k) —— 猫源 cat/index.js 同族网关(/api/proto/v5)移植
# 说明: 椰椰自有 API 域(yezi1/2/3.椰椰域名)当前全站 520/0字节，
#       本源改走同族网关 az.txt 下发域名(默认 vip1.hzhcbkj.cn)，线路按 4K 优先排序。
# -*- coding: utf-8 -*-
import re, base64, os, json, random, string, time, urllib.parse
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def varint(n):
    n=int(n); out=bytearray()
    while True:
        b=n & 127; n >>= 7
        if n: out.append(b|128)
        else: out.append(b); return bytes(out)
def read_varint(d,i):
    n=0; r=1
    while i<len(d):
        b=d[i]; n+=(b&127)*r
        if not b&128: return n,i+1
        r*=128; i+=1
    raise ValueError('varint')
def parse_pb(data):
    out={}; i=0; n=len(data)
    try:
        while i<n:
            tag,i=read_varint(data,i); no=tag>>3; wt=tag&7
            if wt==0: val,i=read_varint(data,i)
            elif wt==2:
                l,i=read_varint(data,i); val=data[i:i+l]; i+=l
            elif wt==1: val=data[i:i+8]; i+=8
            elif wt==5: val=data[i:i+4]; i+=4
            else: break
            out.setdefault(no,[]).append(val)
    except Exception: pass
    return out
def one(f,no,default=None):
    a=f.get(no) if f else None
    return a[0] if a else default
def s_of(v):
    if v is None: return ''
    if isinstance(v,(bytes,bytearray)): return v.decode('utf-8','ignore')
    return str(v)


SBOX = (
0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16)
RCON = [0x00,0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]

def _xt(a):
    a <<= 1
    return (a ^ 0x11b) if (a & 0x100) else a

def _expand(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [[key[4*i], key[4*i+1], key[4*i+2], key[4*i+3]] for i in range(nk)]
    for i in range(nk, 4*(nr+1)):
        t = w[i-1][:]
        if i % nk == 0:
            t = [SBOX[t[1]] ^ RCON[i//nk], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
        elif nk > 6 and i % nk == 4:
            t = [SBOX[t[0]], SBOX[t[1]], SBOX[t[2]], SBOX[t[3]]]
        w.append([w[i-nk][j] ^ t[j] for j in range(4)])
    return w, nr

def _enc_block(block, w, nr):
    s = [block[i] ^ w[i//4][i%4] for i in range(16)]
    for rnd in range(1, nr+1):
        s = [SBOX[x] for x in s]
        s = [s[4*((c+r)%4)+r] for c in range(4) for r in range(4)]
        if rnd != nr:
            out = [0]*16
            for c in range(4):
                i = 4*c; a0,a1,a2,a3 = s[i],s[i+1],s[i+2],s[i+3]
                out[i]   = _xt(a0) ^ _xt(a1) ^ a1 ^ a2 ^ a3
                out[i+1] = a0 ^ _xt(a1) ^ _xt(a2) ^ a2 ^ a3
                out[i+2] = a0 ^ a1 ^ _xt(a2) ^ _xt(a3) ^ a3
                out[i+3] = _xt(a0) ^ a0 ^ a1 ^ a2 ^ _xt(a3)
            s = out
        rk = w[4*rnd:4*rnd+4]
        s = [s[i] ^ rk[i//4][i%4] for i in range(16)]
    return bytes(s)

def _pad(data):
    n = 16 - len(data) % 16
    return data + bytes([n])*n

def _aes_ecb_b64(plain, key):
    if isinstance(key, str): key = key.encode()
    if isinstance(plain, str): plain = plain.encode()
    w, nr = _expand(key)
    d = _pad(plain)
    out = b''.join(_enc_block(d[i:i+16], w, nr) for i in range(0, len(d), 16))
    return base64.b64encode(out).decode()

def _aes_cbc_hex(plain, key, iv=None):
    if isinstance(key, str): key = key.encode()
    if isinstance(plain, str): plain = plain.encode()
    if iv is None: iv = key[:16]
    if isinstance(iv, str): iv = iv.encode()
    w, nr = _expand(key)
    d = _pad(plain)
    prev = list(iv); out = bytearray()
    for i in range(0, len(d), 16):
        blk = [d[i+j] ^ prev[j] for j in range(16)]
        e = _enc_block(blk, w, nr)
        out.extend(e); prev = list(e)
    return out.hex()

def _rsa_pkcs1_b64(text, n_hex, e=65537):
    if isinstance(text, str): text = text.encode()
    n = int(n_hex, 16) if isinstance(n_hex, str) else n_hex
    k = (n.bit_length()+7)//8
    ps = bytearray()
    while len(ps) < k - len(text) - 3:
        b = os.urandom(1)[0]
        if b: ps.append(b)
    em = b'\x00\x02' + bytes(ps) + b'\x00' + text
    return base64.b64encode(pow(int.from_bytes(em, 'big'), e, n).to_bytes(k, 'big')).decode()


try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

# ============ 常量 ============
HOST_DEFAULT = "https://vip1.hzhcbkj.cn"
_BOOT = {}   # 域名引导结果进程内缓存（避免每次冷启动多条 6s 超时）
CFG_URLS = ["https://1848463092.cdn.123clouddisk.com/1848463092/cct/az.txt",
            "https://1848463092.v.123yx.com/1848463092/cct/az.txt"]
HOST_FALLBACKS = ["https://vip1.hzhcbkj.cn", "http://vip1.hzhcbkj.cn",
                  "https://juziappcc.hzhcbkj.cn", "http://juziappcc.hzhcbkj.cn"]
JZ_SAFE_CODE = "ZU1DSFFWNENKMDYXVUQRN0ZJDUC4PQ=="
JZ_SAFE_SECRET = "OC1A06E197EF10CF3F6058CA7A803B5E"
JZ_RSA_N = ("a9f44938c0895002dc059ee05196c162a30dadafee1439c88678d29b63b9cbef"
            "87ad52a51be9fbe939238784511f69695fc14a4e075ef1dc910bdcda35f677e3"
            "09e558ad83e3949720a2a5161ffb5f21f140416bedc4120194a6b3921c3c7770"
            "a1cac5a679646290aaa406c551638a2a34fba3e2c8e6e99ba5b74538238a6b45")
JZ_VAPP = "3070"
JZ_ALNUM = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
# 只要影视：电视剧 / 电影 / 综艺（去掉动漫、短剧、直播、漫剧）
# 已知稳定可播线路 token 优先（点击换线时也按此顺序展示）
PREF = ["zijianm3u8", "PAN1", "bfzym3u8", "shvip", "vod_1080", "newxfyun", "tocyyds", "zy1080_01"]

CATS = [("21", "电视剧"), ("20", "电影"), ("22", "综艺")]
BAD_SOURCES = {"JD4K", "pylg", "tmdb", "bfzym3u8", "aichangsu"}
PRIORITY = ["tocyyds", "newxfyun", "vod_1080", "qsvip", "zy1080_01", "PAN1", "qq", "youku"]
UA = "okhttp/3.12.1"
DETAIL_CACHE = {}


def _token(n):
    return ''.join(random.choice(JZ_ALNUM) for _ in range(n - 1)) + '='


def _aes_b64(key, plain):
    return _aes_ecb_b64(plain, key)


def _rsa_b64(data):
    return _rsa_pkcs1_b64(data, JZ_RSA_N, 65537)


def _fstr(no, val):
    raw = val if isinstance(val, bytes) else str(val).encode()
    return varint(no * 8 + 2) + varint(len(raw)) + raw


def _fint(no, val):
    return varint(no * 8) + varint(val)


def _build_body(params, ts):
    kv = '&'.join('%s=%s' % (k, params[k]) for k in params)
    r8 = _token(8)
    fake = _token(20)
    enc = _aes_b64(JZ_SAFE_CODE, kv + str(ts))
    merged = r8 + enc
    return _fstr(1, merged[:20]) + _fstr(2, merged[20:]) + _fstr(3, fake) + _fint(4, ts) + _fstr(5, r8)


def _public_params(ts, r16):
    p = {"country": "CN", "vName": "3.0.7.0",
         "cpuId": "Qualcomm%20Technologies%2C%20Inc%20MSM8998", "young": 0,
         "facturer": "samsung", "pkg": "com.asjdhjhd.mgd.p3",
         "uuid": "3342CF6E5B34747029419DBA6B159A35", "resolution": "720x1280",
         "mac": "00%3Adb%3A1e%3A1b%3Aa8%3Ae8", "abid": "4365", "model": "SM-N9700",
         "plat": "android", "udid": "3342CF6E5B34747029419DBA6B159A35", "dpi": "320",
         "net": "1", "lang": "zh", "brand": "samsung", "density": "2.0",
         "appName": "%E6%A9%98%E6%B1%81", "cpu": "x86_64", "chid": "10000",
         "carrier": "%E7%A7%BB%E5%8A%A8", "v": "1", "tenantId": "", "_vOsCode": "28",
         "vOs": "9", "vApp": JZ_VAPP, "device": "0", "androidID": "f00b0e69983f85a9",
         "timestamp": ts, "random_str": r16}
    p["sig"] = _rsa_b64(str(ts) + r16 + JZ_VAPP)
    sa = _aes_b64(JZ_SAFE_SECRET, str(ts) + r16)
    p["sig2"] = sa[:8]
    p["sig3"] = sa[8:]
    return json.dumps(p, separators=(',', ':'), ensure_ascii=False)


def _qp(s):
    return urllib.parse.quote(str(s), safe='-_.~').replace('%20', '+')


def _q(s):
    return urllib.parse.quote(str(s), safe='-_.~')


class Gateway(object):
    def __init__(self, host=None):
        self.host = (host or HOST_DEFAULT).rstrip('/')
        self.s = requests.Session()
        self.booted = bool(host)

    def bootstrap(self):
        if self.booted:
            return
        self.booted = True
        d = _BOOT.get('host')
        if d:
            self.host = d
            return
        try:
            from concurrent.futures import ThreadPoolExecutor

            def _get(u):
                try:
                    r = self.s.get(u, timeout=2, verify=False, headers={"User-Agent": UA})
                    if r.status_code == 200 and r.text.strip():
                        c = json.loads(r.text.strip())
                        h = str(c.get("domain") or '').rstrip('/')
                        if h.startswith("http"):
                            return h
                except Exception:
                    pass
                return ''

            with ThreadPoolExecutor(max_workers=len(CFG_URLS)) as ex:
                for h in ex.map(_get, CFG_URLS):
                    if h:
                        self.host = h
                        _BOOT['host'] = h
                        return
        except Exception:
            pass

    def call(self, path, params, timeout=12):
        self.bootstrap()
        ts = int(time.time() * 1000)
        body = _build_body(params, ts)
        query = '&'.join('%s=%s' % (urllib.parse.quote(k, safe=''), _qp(v))
                         for k, v in params.items())
        hosts = [self.host] + [h for h in HOST_FALLBACKS if h != self.host]
        deadline = time.time() + max(3.0, float(timeout or 12))
        for base in hosts:
            remain = deadline - time.time()
            if remain <= 0.5:
                break
            url = base + path + ('?' + query if query else '')
            hdrs = {"publicParams": _public_params(ts, _token(16)),
                    "Content-Type": "application/x-protobuf",
                    "Accept": "application/x-protobuf",
                    "User-Agent": UA}
            try:
                r = self.s.post(url, data=body, headers=hdrs,
                                timeout=min(float(timeout or 12), remain), verify=False)
                if r.status_code == 200 and r.content:
                    self.host = base
                    return r.content
            except Exception:
                continue
        return b''

    def api(self, path, params, kind='list', timeout=12):
        raw = self.call(path, params, timeout)
        if not raw:
            return {"error": "接口没有返回内容"}
        head = raw.lstrip()[:12].decode('utf-8', 'ignore')
        if head.startswith('{'):
            try:
                return {"error": str(json.loads(raw.decode('utf-8', 'ignore')).get('message') or '接口报错')}
            except Exception:
                return {"error": "接口返回的数据无法解析"}
        if head.lower().startswith('<'):
            return {"error": "网关错误（域名失效或服务不可用）"}
        f = parse_pb(raw)
        code = one(f, 1, -1)
        if code != 200:
            return {"error": s_of(one(f, 2)) or ("请求失败(%s)" % code)}
        data = one(f, 3) or b''
        if not data:
            return {"error": "接口没有返回数据"}
        fields = parse_pb(data)
        if kind == 'list':
            return {"items": [parse_pb(seg) for seg in (fields.get(1) or [])]}
        return {"fields": fields}


_PAGE_HOSTS = ('v.qq.com', 'tv.sohu.com', 'm.tv.sohu.com', 'www.iqiyi.com',
               'v.youku.com', 'www.mgtv.com', 'film.sohu.com', 'm.iqiyi.com')


def _is_page(url):
    h = url.split('//')[-1].split('/')[0].lower()
    return any(p in h for p in _PAGE_HOSTS)


def _strip(t):
    t = re.sub(r'<br\s*/?>', '\n', str(t or ''), flags=re.I)
    t = re.sub(r'<[^>]*>', '', t)
    for a, b in (('&lt;', '<'), ('&gt;', '>'), ('&quot;', '"'), ('&nbsp;', ' '), ('&amp;', '&')):
        t = t.replace(a, b)
    return t.strip()


def _cover(seg):
    if not seg:
        return ''
    f = parse_pb(seg)
    return s_of(one(f, 2)) or s_of(one(f, 1))


def _video(f):
    vid = one(f, 3)
    name = s_of(one(f, 5))
    if not vid or not name:
        return None
    return {"vod_id": str(vid), "vod_name": name, "vod_pic": _cover(one(f, 2)),
            "vod_remarks": s_of(one(f, 13)), "vod_year": s_of(one(f, 14)),
            "vod_area": s_of(one(f, 1)), "vod_actor": s_of(one(f, 12)),
            "vod_director": s_of(one(f, 7)), "vod_content": _strip(s_of(one(f, 4)))}


def _is4k(name):
    t = str(name or '').lower().replace('４', '4')
    return ('4k' in t) or ('2160' in t) or ('uhd' in t)


def _b64e(obj):
    return "zj:" + base64.urlsafe_b64encode(
        json.dumps(obj, separators=(',', ':')).encode()).decode().rstrip('=')


def _b64d(text):
    raw = str(text or '')
    if raw.startswith('zj:'):
        raw = raw[3:]
    raw += '=' * (-len(raw) % 4)
    return json.loads(base64.urlsafe_b64decode(raw).decode())


def _is_img(u):
    ul = str(u or '').lower()
    if 'byteimg.com' in ul or 'heycan-sign' in ul:
        return True
    if '~tplv-' in ul and 'image' in ul:
        return True
    return re.search(r'\.(jpe?g|png|webp|gif)(\?|$)', ul) is not None


def _sort_lines(sources, gmap):
    def key(s):
        return 0 if (_is4k(s) or _is4k(gmap.get(s, ''))) else 1
    return sorted(sources, key=key)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.gw = Gateway()
        self.name = NAME
        self.host = self.gw.host

    def init(self, extend=''):
        try:
            ext = (extend or '').strip()
            if ext.startswith('http'):
                self.gw = Gateway(ext)
            elif ext.startswith('{'):
                cfg = json.loads(ext)
                h = str(cfg.get('host') or '').rstrip('/')
                if h.startswith('http'):
                    self.gw = Gateway(h)
        except Exception:
            pass
        return {}

    def homeContent(self, filter=False):
        return {"class": [{"type_id": i, "type_name": n} for i, n in CATS],
                "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = int(pg or 1)
        if str(tid) not in [i for i, _ in CATS]:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 0, "total": 0}
        r = self.gw.api("/api/proto/v5/drama/category",
                        {"typeId1": str(tid), "page": str(pg), "pagesize": "20"})
        items = [] if r.get("error") else [_video(f) for f in r.get("items", [])]
        items = [x for x in items if x]
        more = len(items) >= 20
        return {"list": items, "page": pg,
                "pagecount": (pg + 1) if more else pg,
                "limit": len(items),
                "total": (pg * 20) if more else ((pg - 1) * 20 + len(items))}

    def searchContent(self, key, quick=False, pg=1):
        key = str(key or '').strip()
        pg = int(pg or 1)
        if not key:
            return {"list": []}
        params = {"page": str(pg), "pagesize": "20", "searchKeys": key}
        r = self.gw.api("/api/proto/v5/drama/search", params)
        if r.get("error"):
            time.sleep(0.3)
            r = self.gw.api("/api/proto/v5/drama/search", params, timeout=15)
        if r.get("error"):
            return {"list": []}
        return {"list": [x for x in (_video(f) for f in r.get("items", [])) if x]}

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ''
        else:
            vid = str(ids or '')
        vid = vid.strip()
        if not vid:
            return {"list": []}
        r = self.gw.api("/api/proto/v5/drama/getDetail", {"id": vid}, kind='detail')
        if r.get("error"):
            return {"list": []}
        fields = r.get("fields") or {}
        segs = fields.get(29) or []
        groups, order, eps_all = {}, [], []
        for seg in segs:
            vf = parse_pb(seg)
            source = s_of(one(vf, 9)) or s_of(one(vf, 11)) or "default"
            path = s_of(one(vf, 4))
            if not path:
                continue
            if source not in groups:
                groups[source] = {"name": s_of(one(vf, 10)) or source, "eps": []}
                order.append(source)
            ep = one(vf, 13) or 0
            nm = s_of(one(vf, 2))
            if not nm or nm.isdigit():
                nm = ("第%s集" % ep) if ep else "正片"
            groups[source]["eps"].append((nm, source, path, ep))
            eps_all.append((source, path, ep))
        if not groups:
            return {"list": []}
        gmap = {s: groups[s]["name"] for s in order}
        order = _sort_lines(order, gmap)
        # 逐线路并发探活：能出真地址的排前面，屏蔽地址(****)/图链/网页线丢掉，死线放最后
        try:
            from concurrent.futures import ThreadPoolExecutor

            def _probe(src):
                eps = groups[src]["eps"]
                try:
                    u = self._usable(src, eps[0][2], timeout=2.5)
                except Exception:
                    u = ''
                return src, (u or '')

            def _rank(s):
                if s in PREF:
                    return (0, PREF.index(s), order.index(s))
                p = groups[s]["eps"][0][2] or ''
                return (1, 0 if p.startswith('http') else 1, order.index(s))
            order = sorted(order, key=_rank)
            with ThreadPoolExecutor(max_workers=8) as ex:
                res = dict(ex.map(_probe, order))
            alive = [s for s in order if res.get(s) and '****' not in res.get(s)]
            order = alive + [s for s in order if s not in alive]
        except Exception:
            pass
        play_from, play_url = [], []
        for source in order:
            g = groups[source]
            if not g["eps"]:
                continue
            label = g["name"] or source
            if label in play_from:
                label = label + "-" + str(len(play_from))
            play_from.append(label)
            play_url.append("#".join(
                "%s$%s" % (nm, _b64e({"s": s, "p": p, "d": vid, "e": e}))
                for nm, s, p, e in g["eps"]))
        DETAIL_CACHE[vid] = (time.time(), eps_all)
        item = {"vod_id": vid, "vod_name": s_of(one(fields, 9)),
                "vod_pic": _cover(one(fields, 2)),
                "vod_remarks": s_of(one(fields, 26)),
                "vod_year": s_of(one(fields, 18)),
                "vod_area": s_of(one(fields, 1)),
                "vod_actor": s_of(one(fields, 25)),
                "vod_director": s_of(one(fields, 12)),
                "vod_content": _strip(s_of(one(fields, 6))),
                "vod_play_from": "$$$".join(play_from),
                "vod_play_url": "$$$".join(play_url)}
        return {"list": [item]}

    _OK_CACHE = {}

    def _ok(self, url, timeout=3.0):
        """真拉一次，确认能出 #EXTM3U（或 mp4 头），避免"地址拿得到但播不了"的线排前面"""
        c = self._OK_CACHE.get(url)
        if c is not None:
            return c
        res = False
        try:
            sess = getattr(getattr(self, 'gw', None), 's', None) or requests
            r = sess.get(url, headers={"User-Agent": UA, "Range": "bytes=0-1023"},
                         timeout=timeout, verify=False)
            if r.status_code in (200, 206):
                body = (r.content or b'')[:600]
                res = (b'#EXTM3U' in body) or (b'ftyp' in body) or (b'#EXTINF' in body)
        except Exception:
            res = False
        self._OK_CACHE[url] = res
        return res

    def _usable(self, source, path, timeout=12):
        r = self.gw.api("/api/proto/v5/videoUsableUrl",
                        {"vodPlayFrom": source, "playUrl": _q(path)},
                        kind='detail', timeout=timeout)
        if r.get("error"):
            return ''
        url = s_of(one(r.get("fields") or {}, 1)).strip()
        if not url.startswith('http') or _is_img(url) or _is_page(url):
            return ''
        if '/Tencent/' in url or '/Youku/' in url or '/qq/' in url.lower():
            return ''
        u = url.lower().split('?')[0]
        if u.endswith('.html') or u.endswith('.htm'):
            return ''
        return url if self._ok(url) else ''

    def playerContent(self, flag, pid, vipFlags=None):
        header = {"User-Agent": UA}
        raw = str(pid or '').strip()
        if '$' in raw:
            raw = raw.split('$')[-1].strip()
        try:
            payload = _b64d(raw)
        except Exception:
            return {"parse": 0, "url": "", "header": header}
        source = str(payload.get('s') or '')
        path = str(payload.get('p') or '')
        vid = str(payload.get('d') or '')
        ep = int(payload.get('e') or 0)
        if not source or not path:
            return {"parse": 0, "url": "", "header": header}
        url = self._usable(source, path)
        if not url and vid and ep:
            cached = DETAIL_CACHE.get(vid)
            if not cached or time.time() - cached[0] > 600:
                self.detailContent([vid])
                cached = DETAIL_CACHE.get(vid)
            cand = {}
            for s, p, e in (cached[1] if cached else []):
                if s == source or s in BAD_SOURCES:
                    continue
                if e == ep and s not in cand:
                    cand[s] = p
            keys = [s for s in PRIORITY if s in cand]
            keys += [s for s in cand if s not in keys]
            for s in _sort_lines(keys, {})[:5]:
                url = self._usable(s, cand[s], timeout=8)
                if url:
                    break
        if not url.startswith('http'):
            return {"parse": 0, "url": "", "header": header}
        return {"parse": 0, "url": url, "header": header}


NAME = "橘汁4K"

# ===== 隐藏短剧分类标签（2026-12-26 用户要求：所有源不显示短剧标签）=====
try:
    _HIDE_WORDS = ("短剧", "短剧片", "热门短剧", "红果短剧")

    def _hide_home(self, filter):
        r = _ORIG_HOME(self, filter) or {}
        try:
            cls = r.get("class") or []
            keep = [c for c in cls
                    if not any(w in str(c.get("type_name") or "") for w in _HIDE_WORDS)]
            r["class"] = keep
            f = r.get("filters")
            if isinstance(f, dict) and f:
                ids = set(str(c.get("type_id")) for c in keep)
                r["filters"] = {k: v for k, v in f.items() if str(k) in ids}
        except Exception:
            pass
        return r

    _ORIG_HOME = Spider.homeContent
    Spider.homeContent = _hide_home
except Exception:
    pass
