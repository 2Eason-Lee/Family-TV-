# -*- coding: utf-8 -*-
import base64, hashlib, hmac, json, time, urllib.parse, os
import requests
try:
    from Crypto.Cipher import AES
except Exception:
    AES = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "小鹿4K"
API = "https://jar.td866181.com:5010"
VER = "11000"
CH = "selfOperated"
SIGN = "a12f56de370c3882757939710bfc153a157353f27f5799f2d45f4e927f609823"
KEY = b"AD42F8897B035B7580E4FEF999857481"
IV = b"8866668865741258"
UA = "okhttp/4.12.0"
HDR = {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Connection": "close"}
FLT = [("class", "类型"), ("area", "地区"), ("lang", "语言"), ("year", "年份")]


def _s(v):
    return "" if v is None else str(v)


def _int(v, d=0):
    try:
        return int(str(v).strip())
    except Exception:
        return d


def _clean(v):
    import re
    return " ".join(re.sub(r"<[^>]+>", "", _s(v)).split())


def _pic(v):
    v = _s(v).strip()
    return "https:" + v if v.startswith("//") else v


def _unjson(txt):
    txt = _s(txt).strip()
    try:
        return json.loads(txt)
    except Exception:
        pass
    if AES is None:
        return {}
    try:
        data = base64.b64decode(txt)
        dec = AES.new(KEY, AES.MODE_CBC, IV)
        raw = dec.decrypt(data)
        pad = raw[-1]
        if 1 <= pad <= 16:
            raw = raw[:-pad]
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return {}


def _arr(v):
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        for k in ("list", "data", "records"):
            if isinstance(v.get(k), list):
                return v[k]
        return []
    txt = _s(v).strip()
    if not txt:
        return []
    obj = _unjson(txt)
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        return _arr(obj)
    return []


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self._sess = requests.Session()
        self._api_bases = [API]
        self._vod_bases = [API]
        self._cfg_exp = 0
        self._cache = {}

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower().split("?")[0]
        return u.endswith(".m3u8") or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def _launch(self):
        ts = int(time.time())
        nonce = os.urandom(16).hex()
        msg = "v1|%s|%s|%s|%s|%s" % (VER, CH, SIGN, ts, nonce)
        sig = hmac.new(KEY, msg.encode("utf-8"), hashlib.sha256).hexdigest()
        return "version=%s&channel=%s&sign=%s&ts=%s&nonce=%s&sig=%s" % (VER, CH, SIGN, ts, nonce, sig)

    def _get_text(self, url):
        r = self._sess.get(url, headers=HDR, timeout=15)
        if r.status_code < 200 or r.status_code >= 300:
            raise Exception("HTTP %s" % r.status_code)
        return r.text

    def _refresh(self):
        if time.time() < self._cfg_exp:
            return
        ok = False
        for base in [API]:
            try:
                j = _unjson(self._get_text(base + "/app-config/launch/json?" + self._launch()))
                data = j.get("data") if isinstance(j, dict) else {}
                if _int(j.get("code")) != 0 or not isinstance(data, dict) or not data.get("access_granted"):
                    continue
                host = _s(data.get("base_url") or base).strip().rstrip("/")
                for x in (host, base):
                    if x.startswith("http") and x not in self._api_bases:
                        self._api_bases.append(x)
                    if x.startswith("http") and x not in self._vod_bases:
                        self._vod_bases.append(x)
                ok = True
                break
            except Exception:
                continue
        self._cfg_exp = time.time() + (21600 if ok else 300)

    def _api(self, path, params=None):
        self._refresh()
        bases = self._vod_bases if path.startswith("/vod/") else self._api_bases
        last = None
        for base in list(bases) + [API]:
            try:
                url = base.rstrip("/") + path
                if params:
                    url += "?" + urllib.parse.urlencode({k: _s(v) for k, v in params.items()})
                obj = _unjson(self._get_text(url))
                if isinstance(obj, dict):
                    return obj
                return {}
            except Exception as e:
                last = e
        raise Exception("小鹿 API 请求失败: %s" % last)

    def _short(self, x):
        if not isinstance(x, dict):
            return None
        remarks = x.get("vod_remarks") or x.get("overlay_2") or x.get("overlay_3") or ""
        d = {"vod_id": _s(x.get("vod_id") or x.get("id")), "vod_name": _clean(x.get("vod_name") or x.get("title")),
             "vod_pic": _pic(x.get("vod_pic") or x.get("vod_pic_thumb") or x.get("pic")),
             "vod_remarks": _clean(remarks)}
        if not d["vod_id"] or not d["vod_name"]:
            return None
        if x.get("type_name"):
            d["type_name"] = _s(x.get("type_name"))
        return d

    def _short_list(self, arr):
        out, seen = [], set()
        for x in arr or []:
            d = self._short(x)
            if d and d["vod_id"] not in seen:
                seen.add(d["vod_id"])
                out.append(d)
        return out

    def init(self, extend=""):
        self._cfg_exp = 0
        self._cache = {}
        try:
            self._refresh()
        except Exception:
            pass
        return {}

    def homeContent(self, filter=False):
        self._refresh()
        cls, flts = [], {}
        rows = []
        try:
            j = self._api("/filter/nav")
            rows = [x for x in (j.get("list") or j.get("data") or []) if isinstance(x, dict)]
        except Exception:
            pass
        nav = []
        try:
            j = self._api("/tb-home-tag-model/select")
            nav = [x for x in (j.get("list") or j.get("data") or []) if isinstance(x, dict)]
        except Exception:
            pass
        nav.sort(key=lambda x: _int(x.get("position"), 999))
        by_tid = {_s(x.get("type_id")): x for x in rows}
        used = set()
        for x in nav:
            tid, name = _s(x.get("type_id")), _clean(x.get("type_name"))
            if not tid or not name or "主页" in name or _int(x.get("embed_web")) == 1 or tid in used:
                continue
            if rows and tid not in by_tid:
                continue
            cls.append({"type_id": tid, "type_name": _clean(by_tid.get(tid, {}).get("type_name")) or name})
            used.add(tid)
        for x in rows:
            tid, name = _s(x.get("type_id")), _clean(x.get("type_name"))
            if tid and name and tid not in used:
                cls.append({"type_id": tid, "type_name": name})
                used.add(tid)
            ext = x.get("type_extend") if isinstance(x.get("type_extend"), dict) else {}
            fs = []
            for key, label in FLT:
                vals = [v.strip() for v in _s(ext.get(key)).split(",") if v.strip()]
                if vals:
                    fs.append({"key": key, "name": label, "value": [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in vals]})
            if tid and fs:
                flts[tid] = fs
        return {"class": cls, "filters": flts, "list": []}

    def homeVideoContent(self):
        try:
            j = self._api("/film-recommend-model/select")
            arr = j.get("data") if isinstance(j, dict) else []
            if not isinstance(arr, list):
                arr = j.get("list") or []
            if not isinstance(arr, list):
                arr = _arr(arr)
            return {"list": self._short_list(arr)}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        page = max(1, _int(pg, 1))
        ext = extend if isinstance(extend, dict) else {}
        params = {"tid": _s(tid), "pg": str(page)}
        for key in ("class", "area", "lang", "year"):
            v = _s(ext.get(key)).strip()
            if v and v != "全部":
                params[key] = v
        try:
            j = self._api("/filter/qjvideo", params)
            arr = j.get("list") or []
            if not isinstance(arr, list):
                arr = _arr(arr)
            return {"list": self._short_list(arr), "page": _int(j.get("page"), page),
                    "pagecount": _int(j.get("pagecount"), page),
                    "limit": _int(j.get("limit"), 24), "total": _int(j.get("total"), 0)}
        except Exception:
            return {"list": [], "page": page, "pagecount": page, "limit": 24, "total": 0}

    def searchContent(self, key, quick=False, pg=1):
        wd = _s(key).strip()
        page = _int(pg, 1)
        if not wd or page > 1:
            return {"page": 1, "pagecount": 1, "limit": 24, "total": 0, "list": []}
        try:
            j = self._api("/vod/search", {"wd": wd})
            arr = _arr(j.get("data") if isinstance(j, dict) and j.get("data") is not None else j.get("list"))
            lst = self._short_list(arr)
            return {"page": 1, "pagecount": 1, "limit": len(lst) or 24, "total": len(lst), "list": lst}
        except Exception:
            return {"page": 1, "pagecount": 1, "limit": 24, "total": 0, "list": []}

    def _detail_info(self, vid):
        if vid in self._cache:
            return self._cache[vid]
        j = self._api("/vod/play", {"id": vid})
        arr = _arr(j.get("list") if isinstance(j, dict) and j.get("list") is not None else j.get("data"))
        if not arr or not isinstance(arr[0], dict):
            raise Exception("empty detail")
        self._cache[vid] = arr[0]
        return arr[0]

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        out = []
        for vid in ids:
            vid = _s(vid).strip()
            if not vid:
                continue
            try:
                c = self._detail_info(vid)
            except Exception:
                continue
            srcs = _s(c.get("vod_play_from")).split("$$$")
            urls = _s(c.get("vod_play_url")).split("$$$")
            pfrom, purl = [], []
            for idx, name in enumerate(srcs):
                name = _clean(name) or ("线路%d" % (idx + 1))
                seg = urls[idx] if idx < len(urls) else ""
                eps = []
                for ep in seg.split("#"):
                    if not ep:
                        continue
                    if "$" in ep:
                        label, u = ep.split("$", 1)
                        label = _clean(label) or "播放"
                    else:
                        label, u = "播放", ep
                    u = u.strip()
                    if u:
                        eps.append(label + "$" + vid + "@" + u)
                if eps:
                    pfrom.append(name)
                    purl.append("#".join(eps))
            order = sorted(range(len(pfrom)), key=lambda x: 0 if pfrom[x] == "自建4K" else (1 if pfrom[x] == "自建4K3" else 2))
            pfrom = [pfrom[i] for i in order]
            purl = [purl[i] for i in order]
            out.append({
                "vod_id": vid, "vod_name": _clean(c.get("vod_name")), "vod_pic": _pic(c.get("vod_pic") or c.get("vod_pic_thumb")),
                "vod_remarks": _clean(c.get("vod_remarks")), "vod_year": _s(c.get("vod_year")),
                "vod_area": _s(c.get("vod_area")), "vod_class": _s(c.get("vod_class") or c.get("vod_type")),
                "vod_actor": _s(c.get("vod_actor")), "vod_director": _s(c.get("vod_director")),
                "vod_content": _clean(c.get("vod_content") or c.get("vod_blurb")),
                "type_name": _s(c.get("type_name")),
                "vod_play_from": "$$$".join(pfrom), "vod_play_url": "$$$".join(purl),
            })
        return {"list": out}

    def playerContent(self, flag, id, vip=False):
        h = {"User-Agent": UA}
        raw = _s(id)
        if "@" in raw:
            vid, play = raw.split("@", 1)
        else:
            vid, play = "", raw
        play = play.strip()
        if not play:
            return {"parse": 0, "url": "", "header": h}
        if (play.startswith("http://") or play.startswith("https://")) and self.isVideoFormat(play):
            return {"parse": 0, "url": play, "header": h}
        parsers = []
        if vid.isdigit():
            try:
                c = self._detail_info(vid)
                names = _s(c.get("vod_play_from")).split("$$$")
                ps = c.get("play_from_parsers")
                if not isinstance(ps, list):
                    ps = _arr(ps)
                for i, nm in enumerate(names):
                    if _clean(nm) == _clean(flag) and i < len(ps):
                        p = ps[i]
                        parsers = p if isinstance(p, list) else []
                        break
            except Exception:
                pass
        if not parsers:
            return {"parse": 1 if play.startswith("http") else 0, "url": play, "header": h}
        enc = urllib.parse.quote(play, safe="")
        for p in parsers:
            if not isinstance(p, dict) or not p.get("url"):
                continue
            try:
                u = _s(p.get("url"))
                req = u.replace("{url}", enc) if "{url}" in u else u + enc
                if _s(p.get("type") or "json").lower() != "json":
                    return {"parse": 1, "url": req, "header": h}
                hh = p.get("header") or p.get("headers") or {}
                x = None
                for _ in range(2):
                    try:
                        x = _unjson(self._get_text_with(req, hh))
                        break
                    except Exception:
                        time.sleep(0.2)
                if not isinstance(x, dict):
                    continue
                path = _s(p.get("jsonPlayUrl") or "url")
                cur = x
                for k in path.split("."):
                    cur = cur.get(k) if isinstance(cur, dict) else None
                m = _s(cur).strip()
                if not m:
                    continue
                if m.startswith("//"):
                    m = "https:" + m
                elif not m.startswith("http"):
                    m = urllib.parse.urljoin(req, m)
                if m.startswith("http"):
                    return {"parse": 0, "url": m, "header": h}
            except Exception:
                continue
        return {"parse": 1 if play.startswith("http") else 0, "url": play, "header": h}

    def _get_text_with(self, url, headers):
        hh = dict(HDR)
        hh.update(headers or {})
        r = self._sess.get(url, headers=hh, timeout=20)
        return r.text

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
