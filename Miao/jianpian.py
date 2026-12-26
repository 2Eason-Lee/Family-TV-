# -*- coding: utf-8 -*-
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "荐片"
HOST = "https://api.ztcgi.com"
IMG = "https://img.ztfgh.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 9; V2196A Build/PQ3A.190705.08211809; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/91.0.4472.114 Mobile Safari/537.36;webank/h5face;webank/1.0;netType:NETWORK_WIFI;appVersion:416;packageName=com.jp3.xg3",
    "Referer": "https://api.ztcgi.com", "Accept": "application/json"
}


def _s(v):
    return "" if v is None else str(v).strip()


def _pic(v):
    v = _s(v)
    if not v:
        return ""
    if v.startswith("http://") or v.startswith("https://"):
        return v
    if v.startswith("//"):
        return "https:" + v
    return IMG + (v if v.startswith("/") else "/" + v)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self._sess = requests.Session()

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return ".m3u8" in u or ".mp4" in u

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        return {}

    def _get(self, path, params=None):
        r = self._sess.get(HOST + path, params=params, headers=HEADERS, timeout=15)
        j = r.json()
        return j

    def homeContent(self, filter=False):
        return {"class": [{"type_id": "1", "type_name": "电影"}, {"type_id": "2", "type_name": "电视剧"},
                          {"type_id": "3", "type_name": "动漫"}, {"type_id": "4", "type_name": "综艺"}],
                "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        page = max(1, int(pg or 1))
        try:
            j = self._get("/api/crumb/list", {"fcate_pid": _s(tid), "category_id": "", "area": "",
                                               "year": "", "type": "", "sort": "", "page": page})
            data = j.get("data") if isinstance(j, dict) else []
            lst = []
            for x in data if isinstance(data, list) else []:
                i, n = _s(x.get("id")), _s(x.get("title"))
                if i and n:
                    lst.append({"vod_id": i, "vod_name": n, "vod_pic": _pic(x.get("path")),
                                "vod_remarks": _s(x.get("mask"))})
            limit = int(j.get("per_page") or 0) or len(lst) or 20
            nxt = page + 1 if lst else page
            total = int(j.get("total") or 0) or ((page - 1) * limit + len(lst) + (1 if lst else 0))
            return {"page": page, "pagecount": nxt, "limit": limit, "total": total, "list": lst}
        except Exception:
            return {"page": page, "pagecount": 1, "limit": 20, "total": 0, "list": []}

    def searchContent(self, key, quick=False, pg=1):
        page = max(1, int(pg or 1))
        wd = _s(key)
        try:
            j = self._get("/api/v2/search/videoV2", {"key": wd, "category_id": "88", "page": page, "pageSize": 20})
            lst = []
            for x in (j.get("data") if isinstance(j, dict) else []) or []:
                i, n = _s(x.get("id")), _s(x.get("title"))
                if i and n:
                    lst.append({"vod_id": i, "vod_name": n, "vod_pic": _pic(x.get("thumbnail") or x.get("path")),
                                "vod_remarks": _s(x.get("mask"))})
            return {"page": page, "pagecount": page + 1 if lst else page,
                    "limit": 20, "total": int(j.get("total") or 0) if isinstance(j, dict) else len(lst), "list": lst}
        except Exception:
            return {"page": page, "pagecount": 1, "limit": 20, "total": 0, "list": []}

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        out = []
        for vid in ids:
            vid = _s(vid)
            try:
                j = self._get("/api/video/detailv2", {"id": vid})
                o = j.get("data") if isinstance(j, dict) else {}
                if not isinstance(o, dict) or not o:
                    continue
                names, urls = [], []
                for idx, src in enumerate(o.get("source_list_source") or []):
                    if not isinstance(src, dict):
                        continue
                    name = _s(src.get("name") or src.get("source_name") or ("线路%d" % (idx + 1)))
                    if name == "常规线路":
                        continue
                    eps = []
                    for k, ep in enumerate(src.get("source_list") or []):
                        if not isinstance(ep, dict):
                            continue
                        label = _s(ep.get("source_name") or ep.get("name") or ("第%d集" % (k + 1)))
                        url = _s(ep.get("url") or ep.get("play_url"))
                        if url:
                            eps.append(label + "$" + url)
                    if eps:
                        names.append(name.replace("$", " ").replace("#", " ").strip())
                        urls.append("#".join(eps))
                out.append({
                    "vod_id": _s(o.get("id") or vid), "vod_name": _s(o.get("title")),
                    "vod_pic": _pic(o.get("thumbnail") or o.get("path") or o.get("tvimg")),
                    "type_name": "/".join(_s(x.get("name")) for x in (o.get("types") or []) if isinstance(x, dict)),
                    "vod_year": _s(o.get("year")), "vod_area": _s(o.get("area")),
                    "vod_remarks": _s(o.get("mask")),
                    "vod_actor": "/".join(_s(x.get("name")) for x in (o.get("actors") or []) if isinstance(x, dict)),
                    "vod_director": "/".join(_s(x.get("name")) for x in (o.get("directors") or []) if isinstance(x, dict)),
                    "vod_content": _s(o.get("description")),
                    "vod_play_from": "$$$".join(names), "vod_play_url": "$$$".join(urls),
                })
            except Exception:
                continue
        return {"list": out}

    def playerContent(self, flag, id, vip=False):
        u = _s(id)
        if u.startswith("//"):
            u = "https:" + u
        if self.isVideoFormat(u):
            return {"parse": 0, "url": u, "header": HEADERS}
        return {"parse": 1, "url": u}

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
