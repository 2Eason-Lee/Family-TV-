# -*- coding: utf-8 -*-
import base64, json
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "AniCh"
HOSTS = ["https://anich.sends.eu.org", "https://eo.api.anich.sends.eu.org.cdn.cloudflare.net"]
UA = "app.anich Android 1.5.23"
PAGE_SIZE = 30


def _s(v):
    return "" if v is None else str(v).strip()


def _pb(data):
    """Parse protobuf wire format into field -> [values]."""
    if not isinstance(data, (bytes, bytearray)):
        data = bytes(data)
    data = bytes(data)
    out = {}
    n = 0
    L = len(data)

    def varint():
        nonlocal n
        v = 0
        shift = 0
        while True:
            if n >= L:
                raise ValueError("pb truncated")
            b = data[n]
            n += 1
            v |= (b & 127) << shift
            if not (b & 128):
                return v
            shift += 7
            if shift > 63:
                raise ValueError("pb too long")

    while n < L:
        tag = varint()
        field, wt = tag >> 3, tag & 7
        if not field:
            raise ValueError("bad field")
        if wt == 0:
            val = varint()
        elif wt == 2:
            ln = varint()
            val = data[n:n + ln]
            n += ln
        elif wt == 1:
            val = data[n:n + 8]
            n += 8
        elif wt == 5:
            val = data[n:n + 4]
            n += 4
        else:
            raise ValueError("bad wire type")
        out.setdefault(field, []).append(val)
    return out


def _first(m, k):
    a = m.get(k) or []
    return a[0] if a else None


def _utf(m, k):
    v = _first(m, k)
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else ""


def _int(m, k):
    v = _first(m, k)
    return v if isinstance(v, int) else 0


def _items(buf):
    return [_pb(x) for x in (_pb(buf).get(1) or []) if isinstance(x, (bytes, bytearray))]


def _b64d(txt):
    txt = _s(txt)
    return base64.urlsafe_b64decode(txt + "=" * ((4 - len(txt) % 4) % 4))


def _b64e(obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _valid_url(t):
    t = _s(t)
    return t if t.startswith("http://") or t.startswith("https://") else ""


def _card(i, latest=False):
    return {
        "vod_id": str(_int(i, 2 if latest else 1) or ""),
        "vod_name": _utf(i, 7 if latest else 2) or (_utf(i, 8) if latest else ""),
        "vod_pic": _valid_url(_utf(i, 6 if latest else 7)),
        "vod_remarks": ("更新至%d话" % _int(i, 3)) if (latest and _int(i, 3)) else (
            _utf(i, 8) or _utf(i, 5) or (("全%d话" % _int(i, 4)) if _int(i, 4) else "")),
    }


def _cards(buf, latest=False):
    res, seen = [], set()
    for i in _items(buf):
        c = _card(i, latest)
        if c["vod_id"] and c["vod_name"] and c["vod_id"] not in seen:
            seen.add(c["vod_id"])
            res.append(c)
    return res


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self._sess = requests.Session()
        self._idx = 0

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv", ".mpd", ".m4s"))

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        self._idx = 0
        return {}

    def _req(self, path, params=None, binary=False):
        last = None
        for off in range(len(HOSTS)):
            k = (self._idx + off) % len(HOSTS)
            url = HOSTS[k].rstrip("/") + path
            try:
                r = self._sess.get(url, params=params, headers={"User-Agent": UA}, timeout=12)
                if r.status_code != 200:
                    continue
                if binary:
                    data = r.content
                else:
                    data = r.json()
                if isinstance(data, dict) and data.get("error"):
                    continue
                self._idx = k
                return data
            except Exception as e:
                last = e
        raise Exception("AniCh 上游接口不可用: %s" % last)

    def _list(self, kind):
        if kind == "recommend":
            u = self._req("/bangumi/recommend", {"nsfw": "false", "res": "true"})
            arr = []
            for group in (u.get("data") if isinstance(u, dict) else []) or []:
                for x in (group.get("list") if isinstance(group, dict) else []) or []:
                    arr.append({"vod_id": _s(x.get("id")), "vod_name": _s(x.get("title")),
                                "vod_pic": _valid_url(x.get("image")), "vod_remarks": _s(x.get("tagline"))})
            return [x for x in arr if x["vod_id"] and x["vod_name"]]
        if kind == "latest":
            return _cards(self._req("/bangumi/latest", {"nsfw": "false", "res": "true"}, True), True)
        return _cards(self._req("/bangumi/list", {"skip": "0", "res": "true"}, True), False)

    def _page(self, arr, page):
        page = max(1, int(page or 1))
        return {"page": page, "pagecount": max(1, (len(arr) + PAGE_SIZE - 1) // PAGE_SIZE),
                "limit": PAGE_SIZE, "total": len(arr),
                "list": arr[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]}

    def homeContent(self, filter=False):
        cls = [{"type_id": "recommend", "type_name": "推荐"},
               {"type_id": "latest", "type_name": "最近更新"},
               {"type_id": "catalog", "type_name": "最新收录"}]
        try:
            lst = self._list("recommend")[:PAGE_SIZE]
        except Exception:
            lst = []
        return {"class": cls, "filters": {}, "list": lst}

    def homeVideoContent(self):
        try:
            return {"list": self._list("recommend")[:PAGE_SIZE]}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        kind = _s(tid) or "recommend"
        if kind not in ("recommend", "latest", "catalog"):
            kind = "recommend"
        return self._page(self._list(kind), pg)

    def searchContent(self, key, quick=False, pg=1):
        wd = _s(key)
        page = max(1, int(pg or 1))
        if not wd:
            return self._page([], page)
        try:
            data = self._req("/bangumi/search", {"keyword": wd, "skip": "0", "nsfw": "false", "res": "true"}, True)
            return self._page(_cards(data, False), page)
        except Exception:
            return self._page([], page)

    def _play_list(self, vid, sort):
        data = self._req("/vod/%s/%s" % (vid, sort), None, False)
        if not isinstance(data, list) or any((not isinstance(x, int)) or x < 0 or x > 255 for x in data):
            raise Exception("AniCh 播放响应格式异常")
        res = []
        for ep in _items(bytes(data)):
            r = _utf(ep, 1)
            if len(r) < 4:
                continue
            raw = r[:3] + r[4:]
            try:
                url = _valid_url(_b64d(raw).decode("utf-8"))
            except Exception:
                url = ""
            slug = _utf(ep, 5)
            if url and slug:
                res.append({"url": url, "slug": slug, "caption": _utf(ep, 4)})
        return res

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        out = []
        for vid in ids:
            vid = _s(vid)
            if not vid.isdigit() or len(vid) > 12:
                continue
            d = self._req("/bangumi/detail/" + vid)
            if not isinstance(d, dict) or not d.get("title"):
                continue
            raw_eps = self._req("/bangumi/episodes/" + vid, None, True)
            eps_map = {}
            for ep in _items(raw_eps):
                sort = _int(ep, 2)
                if sort <= 0:
                    continue
                name = "第%d集 %s" % (sort, _utf(ep, 8))
                eps_map[sort] = {"sort": sort, "name": name.replace("$", " ").replace("#", " ").strip()}
            eps = [eps_map[k] for k in sorted(eps_map)]
            if not eps:
                continue
            lines = []
            try:
                for x in self._play_list(vid, eps[0]["sort"]):
                    if x["slug"] not in lines:
                        lines.append(x["slug"])
            except Exception:
                pass
            if not lines:
                lines = [""]
            play_from, play_url = [], []
            for slug in lines:
                play_from.append(slug.replace("$", " ").replace("#", " ").strip())
                parts = []
                for ep in eps:
                    token = "anich:" + _b64e({"id": vid, "sort": ep["sort"], "slug": slug})
                    parts.append(ep["name"] + "$" + token)
                play_url.append("#".join(parts))
            year = ""
            ad = _s(d.get("airdate"))
            if len(ad) >= 4 and ad[:4].isdigit():
                year = ad[:4]
            region = d.get("region")
            genres = d.get("genres")
            out.append({
                "vod_id": vid, "vod_name": _s(d.get("title")), "vod_pic": _valid_url(d.get("image")),
                "vod_content": _s(d.get("overview")), "vod_year": year,
                "vod_area": " / ".join(map(_s, region)) if isinstance(region, list) else _s(region),
                "type_name": " / ".join(map(_s, genres)) if isinstance(genres, list) else _s(genres),
                "vod_remarks": ("全%s话" % d.get("episodes_total")) if d.get("episodes_total") else "",
                "vod_play_from": "$$$".join(play_from), "vod_play_url": "$$$".join(play_url),
            })
        return {"list": out}

    def playerContent(self, flag, id, vip=False):
        raw = _s(id)
        if not raw.startswith("anich:"):
            if raw.startswith("http"):
                return {"parse": 0, "url": raw}
            return {"parse": 0, "url": "", "msg": "播放 ID 无效"}
        try:
            o = json.loads(_b64d(raw[6:]).decode("utf-8"))
            vid = _s(o.get("id"))
            sort = int(o.get("sort"))
            slug = _s(o.get("slug"))
            if not vid.isdigit() or sort < 1 or not slug:
                raise Exception("bad id")
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放 ID 无效，请重新打开详情"}
        try:
            arr = self._play_list(vid, sort)
        except Exception as e:
            return {"parse": 0, "url": "", "msg": str(e)}
        cand = []
        seen = set()
        for x in arr:
            if x["slug"] == slug and x["url"] not in seen:
                seen.add(x["url"])
                cand.append(x)
        if not cand:
            return {"parse": 0, "url": "", "msg": "当前集没有所选线路，请切换线路"}
        if len(cand) == 1:
            return {"parse": 0, "url": cand[0]["url"]}
        return {"parse": 0, "url": cand[0]["url"], "msg": "此集有多条地址，已选第一条"}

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
