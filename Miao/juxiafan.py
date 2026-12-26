# -*- coding: utf-8 -*-
import base64, json, time, urllib.parse
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "剧下饭"
HOSTS = ["http://manian.juxiafan.com", "http://195.225.24.128:6213", "http://jugaoqing.com",
         "http://jumianfei.com", "http://juyongjiu.com", "http://kuailezhuiju2.com",
         "http://zhuiju666.com", "http://194.147.100.155:7744"]
KEY = "kZ6fT8oF6oM8eX6lF7eH2rJ3pW7gW0kC"
UA = "okhttp/4.12.0"
LIVE_ID = "22023"
try:
    from Crypto.Cipher import AES
except Exception:
    AES = None


def _s(v):
    return "" if v is None else str(v).strip()


def _ecb_b64(text):
    data = text.encode("utf-8")
    if AES is not None:
        pad = 16 - len(data) % 16
        data += bytes([pad]) * pad
        return base64.b64encode(AES.new(KEY.encode(), AES.MODE_ECB).encrypt(data)).decode()
    return ""


def _sign(payload, form=False):
    p = dict(payload or {})
    p["timestamp"] = str(int(time.time()))
    keys = sorted(p.keys())
    plain = "&".join("%s=%s" % (k, urllib.parse.quote(_s(p[k]), safe="") if form else _s(p[k]))
                     for k in keys)
    sig = _ecb_b64(plain)
    if form:
        return plain + "&datasign=" + urllib.parse.quote_plus(sig)
    out = {k: p[k] for k in keys}
    out["datasign"] = sig
    return out


def _b64url(obj):
    txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(txt).decode().rstrip("=")


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self._sess = requests.Session()
        self._host = HOSTS[0]

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return any(x in u for x in (".m3u8", ".mp4", ".mkv", ".flv", ".mpd"))

    def manualVideoCheck(self):
        return False

    def _call(self, path, data=None, form=False, method="post"):
        base_list = [self._host] + [h for h in HOSTS if h != self._host]
        last = None
        for host in base_list:
            try:
                headers = {"User-Agent": UA}
                if data is None:
                    headers["Content-Type"] = ""
                    r = self._sess.get(host + path, headers=headers, timeout=6)
                elif form:
                    body = _sign(data, True)
                    headers["Content-Type"] = "application/x-www-form-urlencoded"
                    r = self._sess.post(host + path, data=body.encode("utf-8"), headers=headers, timeout=6)
                elif method == "get":
                    r = self._sess.get(host + path, headers=headers, timeout=6)
                else:
                    body = _sign(data, False)
                    headers["Content-Type"] = "application/json;charset=UTF-8"
                    r = self._sess.post(host + path, json=body, headers=headers, timeout=6)
                obj = r.json()
                if not isinstance(obj, dict) or "code" not in obj:
                    last = Exception("bad response")
                    continue
                if int(obj.get("code")) != 200:
                    raise Exception("upstream reject: %s" % obj.get("message", obj.get("msg", "")))
                self._host = host
                return obj.get("data")
            except Exception as e:
                last = e
        raise Exception("剧下饭上游暂不可用: %s" % last)

    def _item(self, i):
        return {"vod_id": _s(i.get("id")), "vod_name": _s(i.get("name")),
                "vod_pic": _s(i.get("videoPic")), "vod_remarks": _s(i.get("remarks"))}

    def _page(self, data, page, sort=False):
        arr = [self._item(i) for i in (data.get("list") if isinstance(data, dict) else []) or [] if i.get("id")]
        if sort:
            arr.sort(key=lambda x: int(x["vod_id"]) if x["vod_id"].isdigit() else 0, reverse=True)
        return {"page": page, "pagecount": max(page, int(data.get("totalPage") or 1) if isinstance(data, dict) else page),
                "limit": int(data.get("limit") or 40) if isinstance(data, dict) else len(arr),
                "total": int(data.get("totalCount") or len(arr)) if isinstance(data, dict) else len(arr),
                "list": arr}

    def init(self, extend=""):
        return {}

    def homeContent(self, filter=False):
        data = self._call("/api/v1/video/classifies")
        cls = []
        for x in data or []:
            if isinstance(x, dict) and x.get("id") and x.get("name"):
                cls.append({"type_id": _s(x.get("id")), "type_name": _s(x.get("name"))})
        cls.sort(key=lambda x: int(x["type_id"]) if x["type_id"].isdigit() else 0)
        if not any(x["type_id"] == LIVE_ID for x in cls):
            cls.append({"type_id": LIVE_ID, "type_name": "直播"})
        return {"class": cls, "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        page = int(pg or 1)
        tid = _s(tid)
        if tid == LIVE_ID:
            data = self._call("/api/v1/video/liveVideo", None, method="get")
            out = self._page(data, 1)
            out["pagecount"] = 1
            out["limit"] = len(out["list"])
            out["total"] = len(out["list"])
            return out
        data = self._call("/api/v1/video/index", {"typeId": int(tid), "pageNum": page})
        out = self._page(data, page)
        if len(out["list"]) < 10:
            alt = self._call("/api/v1/video/search", {"typeId": int(tid), "pageNum": page, "keyword": ""})
            out = self._page(alt, page, True)
        return out

    def searchContent(self, key, quick=False, pg=1):
        page = int(pg or 1)
        wd = _s(key).strip().strip('"').strip("'")
        if not wd:
            return self._page({}, page)
        data = self._call("/api/v1/video/search", {"keyword": wd, "pageNum": page})
        return self._page(data, page, True)

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        vid = _s(ids[0] if ids else "")
        if not vid.isdigit():
            return {"list": []}
        d = self._call("/api/v1/video/videoDetails", {"id": vid}, form=True)
        if not isinstance(d, dict) or not d.get("id"):
            return {"list": []}
        names, urls = [], []
        counts = {}
        for src in d.get("playerSource") or []:
            name = _s(src.get("sourceName") or "剧下饭").replace("$", "_").replace("#", "_") or "剧下饭"
            counts[name] = counts.get(name, 0) + 1
            if counts[name] > 1:
                name = name + str(counts[name])
            eps = []
            for idx, ep in enumerate(src.get("episodes") or []):
                code = _s(ep.get("playerCode"))
                if not code:
                    continue
                label = _s(ep.get("episodeName")).replace("$", "_").replace("#", "_") or ("第%d集" % (idx + 1))
                token = _b64url({"code": code, "source": _s(src.get("sourceCode")), "parseUrl": _s(src.get("parseUrl"))})
                eps.append(label + "$" + token)
            if eps:
                names.append(name)
                urls.append("#".join(eps))
        return {"list": [{
            "vod_id": _s(d.get("id") or vid), "vod_name": _s(d.get("name")),
            "vod_pic": _s(d.get("videoPic")), "vod_actor": _s(d.get("actor")),
            "vod_director": _s(d.get("director")), "vod_remarks": _s(d.get("remarks")),
            "vod_content": _s(d.get("content")), "vod_year": _s(d.get("year")),
            "vod_area": _s(d.get("area")), "vod_play_from": "$$$".join(names),
            "vod_play_url": "$$$".join(urls)
        }]}

    def playerContent(self, flag, id, vip=False):
        raw = _s(id)
        headers = {"User-Agent": UA}
        if raw.startswith("http"):
            return {"parse": 0 if self.isVideoFormat(raw) else 1, "url": raw, "header": headers}
        try:
            pad = "=" * ((4 - len(raw) % 4) % 4)
            a = json.loads(base64.urlsafe_b64decode(raw + pad).decode("utf-8"))
        except Exception:
            return {"parse": 0, "url": "", "msg": "无效播放 ID"}
        code = _s(a.get("code"))
        if not code:
            return {"parse": 0, "url": "", "msg": "缺少播放 ID"}
        if a.get("source") == "huya":
            headers["Referer"] = "https://www.huya.com/"
        pu = _s(a.get("parseUrl"))
        if pu.startswith("http"):
            try:
                r = self._sess.get(pu + code, headers=headers, timeout=12)
                obj = r.json()
                u = _s(obj.get("url"))
                if u.startswith("http"):
                    hh = dict(headers)
                    hh.update(obj.get("header") or obj.get("headers") or {})
                    return {"parse": 0, "url": u, "header": hh}
            except Exception:
                pass
        src = _s(a.get("source"))
        if src and not code.startswith("http"):
            try:
                d = self._call("/api/v1/player/analysisUrl", {"from": src, "code": code}, form=True)
                u = _s(d.get("url")) if isinstance(d, dict) else _s(d)
                if u.startswith("http"):
                    hh = dict(headers)
                    if isinstance(d, dict):
                        hh.update(d.get("header") or d.get("headers") or {})
                    return {"parse": 0, "url": u, "header": hh}
            except Exception:
                pass
        if code.startswith("http"):
            return {"parse": 0 if self.isVideoFormat(code) else 1, "url": code, "header": headers}
        return {"parse": 0, "url": "", "msg": "当前线路解析失败，请选择其他线路"}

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
