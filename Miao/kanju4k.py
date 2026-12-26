# -*- coding: utf-8 -*-
import base64, hashlib, hmac, json, os, time, urllib.parse
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "看剧4K"
HOST = "https://kanju76.com"
SKEY = "557d0e4ae929f438da6bd84412374e6086b8af09b3fed54bf22601d5bf8c54a0"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"


def _s(v):
    return "" if v is None else str(v)


def _int(v, d=0):
    try:
        return int(str(v).strip())
    except Exception:
        return d


def _clean(v):
    return _s(v).replace("$", " ").replace("#", " ").strip()


def _b64url_url(url):
    return base64.urlsafe_b64encode(_s(url).encode("utf-8")).decode().rstrip("=")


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
        return any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv", ".mpd"))

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        return {}

    def _req(self, method, path, payload=None):
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        msg = "%s\n%s\n%s\n%s" % (method, path, ts, nonce)
        sig = hmac.new(SKEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
        h = {"User-Agent": UA, "x-ai-movie-timestamp": ts, "x-ai-movie-nonce": nonce,
             "x-ai-movie-signature": sig, "x-ai-movie-client-name": "dianyingtiantang-frontend",
             "x-ai-movie-client-version": "1.0.0", "content-type": "application/json"}
        try:
            if method == "POST":
                r = self._sess.post(HOST + path, data=json.dumps(payload or {}).encode("utf-8"), headers=h, timeout=20)
            else:
                r = self._sess.get(HOST + path, headers=h, timeout=15)
            return r.json()
        except Exception:
            return {}

    def _card(self, x):
        if not isinstance(x, dict) or not x.get("id"):
            return None
        return {"vod_id": _s(x.get("id")), "vod_name": _s(x.get("title") or x.get("normalized_title")),
                "vod_pic": _s(x.get("poster_url") or ""), "vod_year": _s(x.get("year") or ""),
                "vod_area": _s(x.get("area") or "")}

    def _cards(self, arr, seen=None):
        out, seen = [], seen or set()
        for x in arr or []:
            c = self._card(x)
            if c and c["vod_name"] and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                out.append(c)
        return out

    def _page(self, j):
        cards = self._cards(j.get("cards") if isinstance(j.get("cards"), list) else [])
        pg = j.get("pagination") if isinstance(j.get("pagination"), dict) else {}
        page = _int(pg.get("page"), 1) or 1
        total, limit = _int(pg.get("total"), 0), _int(pg.get("limit"), 0)
        pc = max(1, (total + limit - 1) // limit) if total and limit else max(page, _int(pg.get("page"), 1))
        return {"page": page, "pagecount": pc, "limit": limit or 20, "total": total or len(cards), "cards": cards}

    def _home_feed(self):
        j = self._req("GET", "/v1/feed/home?scope=public&mode=preview&sections=3&cards=12")
        arr = []
        for sec in j.get("sections") or []:
            if isinstance(sec, dict):
                arr.extend(sec.get("cards") or [])
        out, seen = [], set()
        for x in arr:
            if not isinstance(x, dict) or not x.get("id") or x.get("id") in seen:
                continue
            seen.add(x.get("id"))
            c = self._card(x)
            if c and c["vod_name"]:
                out.append(c)
        return out[:24]

    def homeContent(self, filter=False):
        cls = [("recommend", "AI推荐"), ("guoman", "国漫"), ("riman", "日漫"), ("movie", "电影"),
               ("series", "电视剧"), ("variety", "综艺"), ("short_drama", "短剧")]
        try:
            lst = self._home_feed()
        except Exception:
            lst = []
        return {"class": [{"type_id": a, "type_name": b} for a, b in cls], "filters": {}, "list": lst}

    def homeVideoContent(self):
        try:
            return {"list": self._home_feed()}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        tid = _s(tid) or "movie"
        page = max(1, _int(pg, 1))
        try:
            if tid == "recommend":
                arr = self._home_feed()
                return {"page": page, "pagecount": max(1, (len(arr) + 19) // 20),
                        "limit": 20, "total": len(arr), "list": arr[(page - 1) * 20: page * 20]}
            if tid in ("guoman", "riman"):
                area = "中国大陆" if tid == "guoman" else "日本"
                items, seen = [], set()
                pc = page
                for p in range(1, min(40, page * 6) + 1):
                    j = self._req("GET", "/v1/browse/catalog?kind=anime&sort=updated_desc&page=%d" % p)
                    pj = self._page(j)
                    pc = max(pc, pj["pagecount"])
                    for x in j.get("cards") or []:
                        if not isinstance(x, dict) or not x.get("id"):
                            continue
                        if _s(x.get("area")) == area and x.get("title") not in seen:
                            seen.add(x.get("title"))
                            items.append(x)
                    if len(items) >= (page + 1) * 20 or p >= pj["pagecount"]:
                        break
                cards = self._cards(items)
                return {"page": page, "pagecount": max(page, (len(cards) + 19) // 20),
                        "limit": 20, "total": len(cards), "list": cards[(page - 1) * 20: page * 20]}
            q = "sort=updated_desc" if tid == "updates" else "kind=%s&sort=updated_desc" % urllib.parse.quote(tid)
            j = self._req("GET", "/v1/browse/catalog?%s&page=%d" % (q, page))
            pj = self._page(j)
            return {"page": page, "pagecount": pj["pagecount"], "limit": 20,
                    "total": pj["total"], "list": pj["cards"]}
        except Exception:
            return {"page": page, "pagecount": page, "limit": 20, "total": 0, "list": []}

    def searchContent(self, key, quick=False, pg=1):
        wd = _s(key)
        page = max(1, _int(pg, 1))
        if not wd:
            return {"list": [], "page": page}
        j = self._req("GET", "/v1/browse/catalog?q=%s&page=%d&limit=20" % (urllib.parse.quote(wd), page))
        cards = self._cards(j.get("cards") if isinstance(j.get("cards"), list) else [])
        return {"list": cards, "page": page, "pagecount": page + 1 if len(cards) >= 20 else page,
                "limit": 20, "total": len(cards)}

    def _qrank(self, q):
        return {"4K": 40, "1080P": 30, "720P": 20, "480P": 8, "SD": 6}.get(q, 10)

    def _lines(self, token):
        j = self._req("GET", "/v1/playback/resolve/" + urllib.parse.quote(token, safe=""))
        arr = [x for x in (j.get("line_options") if isinstance(j.get("line_options"), list) else [])
               if isinstance(x, dict) and x.get("url")]
        lines = []
        for x in arr:
            prov = _s(x.get("provider_name") or x.get("display_label") or "线路")
            q = "4K" if "4k" in prov.lower() else ("1080P" if "1080" in prov else ("720P" if "720" in prov else ""))
            lines.append({"url": _s(x.get("url")), "provider": prov, "q": q,
                          "rank": self._qrank(q), "weight": _int(x.get("preference_weight"), 0),
                          "direct": _s(x.get("resolve_mode")) == "direct"})
        lines.sort(key=lambda x: (x["rank"], x["weight"]), reverse=True)
        seen = set()
        for L in lines:
            base = L["provider"]
            if L["q"] and L["q"].lower() not in base.lower():
                base += "·" + L["q"]
            label, n = base, 2
            while label in seen:
                label = "%s(%d)" % (base, n)
                n += 1
            seen.add(label)
            L["label"] = label
        return lines

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        vid = _s(ids[0] if ids else "")
        if not vid:
            return {"list": []}
        j = self._req("GET", "/v1/catalog/" + urllib.parse.quote(vid, safe=""))
        if not isinstance(j, dict) or not j:
            return {"list": []}
        eps = j.get("episodes") if isinstance(j.get("episodes"), list) else []
        n = {"vod_id": vid, "vod_name": _s(j.get("title")), "vod_pic": _s(j.get("poster_url")),
             "vod_remarks": _s(j.get("remarks")), "vod_year": _s(j.get("year")),
             "vod_area": _s(j.get("area")),
             "type_name": ",".join(_s(x) for x in (j.get("genres") or [])[:3]) if isinstance(j.get("genres"), list) else "",
             "vod_actor": ",".join(_s(x) for x in (j.get("actors") or [])[:8]) if isinstance(j.get("actors"), list) else "",
             "vod_director": ",".join(_s(x) for x in (j.get("directors") or [])) if isinstance(j.get("directors"), list) else "",
             "vod_content": _s(j.get("description"))}
        if not eps:
            n.update({"vod_play_from": "看剧AI", "vod_play_url": ""})
            return {"list": [n]}
        segs = []
        for idx, e in enumerate(eps):
            if not isinstance(e, dict):
                continue
            title = _clean(e.get("title") or e.get("display_name") or ("第%s集" % _s(e.get("number") or idx + 1)))
            tok = _s(e.get("token"))
            if tok:
                segs.append(title + "$" + tok)
        if not segs:
            n.update({"vod_play_from": "看剧AI", "vod_play_url": ""})
            return {"list": [n]}
        lines = []
        try:
            lines = self._lines(segs[0].split("$", 1)[1])
        except Exception:
            pass
        if not lines:
            n.update({"vod_play_from": "看剧AI", "vod_play_url": "#".join(segs)})
        else:
            n.update({"vod_play_from": "$$$".join(x["label"] for x in lines),
                      "vod_play_url": "$$$".join("#".join(segs) for _ in lines)})
        return {"list": [n]}

    def playerContent(self, flag, id, vip=False):
        token = _s(id)
        if not token:
            return {"parse": 0, "url": "", "msg": "缺少集数token"}
        try:
            j = self._req("GET", "/v1/playback/resolve/" + urllib.parse.quote(token, safe=""))
            arr = [x for x in (j.get("line_options") if isinstance(j.get("line_options"), list) else [])
                   if isinstance(x, dict) and x.get("url")]
            target = None
            key = _s(flag).split("·")[0]
            if key:
                for x in arr:
                    if _s(x.get("provider_name") or x.get("display_label") or "") == key:
                        target = x
                        break
            if not target:
                for x in arr:
                    if _s(x.get("resolve_mode")) == "direct" and x.get("resolved") and _s(x.get("url_kind")) == "m3u8":
                        target = x
                        break
            if not target:
                for x in arr:
                    if x.get("resolved"):
                        target = x
                        break
            if not target and arr:
                target = arr[0]
            if not target or not target.get("url"):
                return {"parse": 0, "url": "", "msg": "无可用播放线路"}
            url = _s(target.get("url"))
            if url.startswith("resolve://"):
                r = self._req("POST", "/v1/playback/resolve-line?view=compact",
                              {"ticket": url[10:].strip()})
                line = r.get("line") if isinstance(r, dict) and isinstance(r.get("line"), dict) else {}
                if _s(line.get("url")).startswith("http"):
                    url = _s(line.get("url"))
        except Exception:
            url = ""
        if url.startswith("http"):
            return {"parse": 0 if self.isVideoFormat(url) else 1, "url": url, "header": {"User-Agent": UA}}
        return {"parse": 0, "url": "", "msg": "当前线路解析失败"}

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
