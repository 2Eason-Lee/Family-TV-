# -*- coding: utf-8 -*-
import hashlib, hmac, json, os, re, time, uuid
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "片帝4K"
HOST = "https://dongpian18.com"
SKEY = "8b9a908a05eac640e1ee06f52acaa741bfe4ba9e004eeffdbeb635e532e06666"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
CLIENT = {
    "x-ai-movie-client-name": "movie-search-frontend",
    "x-ai-movie-client-version": "1.0.0",
    "x-ai-movie-build-version": "dongpiandi-v2026.10.04.1-episode-resume-efd9a7f2e87e-web",
    "x-ai-movie-protocol-version": "2026-07-05.library-v2.playback-v1",
}
KINDS = [("all", "全部"), ("movie", "电影"), ("series", "剧集"), ("short_drama", "短剧"), ("anime", "动漫"), ("variety", "综艺")]
WINDOWS = [("", "全部"), ("day", "日榜"), ("week", "周榜"), ("month", "月榜"), ("total", "总榜")]


def _s(v):
    return "" if v is None else str(v)


def _int(v, d=0):
    try:
        return int(str(v).strip())
    except Exception:
        return d


def _clean(v):
    v = _s(v).replace("\u00a0", " ")
    v = re.sub(r"<[^>]+>", "", v)
    v = re.sub(r"\s+", " ", v).replace("$", " ").replace("#", " ")
    return v.strip()


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self._sess = requests.Session()
        self._cookies = {}
        self._logged = False

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv", ".mpd"))

    def manualVideoCheck(self):
        return False

    def _headers(self, method, path, is_json=False):
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        msg = "%s\n%s\n%s\n%s" % (method, path, ts, nonce)
        sig = hmac.new(SKEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
        h = dict(CLIENT)
        h.update({"User-Agent": UA, "Accept": "application/json",
                  "x-ai-movie-timestamp": ts, "x-ai-movie-nonce": nonce, "x-ai-movie-signature": sig})
        if self._cookies:
            h["Cookie"] = "; ".join("%s=%s" % kv for kv in self._cookies.items())
        if is_json:
            h["Content-Type"] = "application/json"
        return h

    def _absorb(self, r):
        try:
            sc = r.headers.get("set-cookie")
            if sc:
                for v in sc.split(", "):
                    part = v.split(";")[0]
                    if "=" in part:
                        k, val = part.split("=", 1)
                        self._cookies[k.strip()] = val.strip()
        except Exception:
            pass

    def _raw(self, method, path, payload=None):
        url = HOST + path
        try:
            if method == "POST":
                h = self._headers(method, path, True)
                r = self._sess.post(url, data=json.dumps(payload or {}).encode("utf-8"), headers=h, timeout=20)
            else:
                h = self._headers(method, path, False)
                r = self._sess.get(url, headers=h, timeout=20)
            self._absorb(r)
            txt = r.text
            try:
                j = json.loads(txt) if txt else {}
            except Exception:
                j = {}
            return r.status_code, j
        except Exception:
            return 0, {}

    def _call(self, method, path, payload=None):
        for _ in range(2):
            st, j = self._raw(method, path, payload)
            if 200 <= st < 400:
                return j if isinstance(j, dict) else {}
            time.sleep(0.4)
        return {}

    def _get(self, path):
        return self._call("GET", path)

    def _post(self, path, payload=None):
        return self._call("POST", path, payload or {})

    def init(self, extend=""):
        self._cookies = {}
        self._logged = False
        return {}

    def _card(self, x):
        if not isinstance(x, dict) or not x.get("id"):
            return None
        pic = _s(x.get("poster_url") or x.get("backdrop_url") or "")
        if pic.startswith("//"):
            pic = "https:" + pic
        return {"vod_id": _s(x.get("id")), "vod_name": _clean(x.get("title") or x.get("normalized_title")),
                "vod_pic": pic, "vod_remarks": _clean(x.get("remarks") or x.get("badge") or ""),
                "vod_year": _s(x.get("year") or ""), "vod_area": _clean(x.get("area") or "")}

    def _cards(self, arr):
        out, seen = [], set()
        for x in arr or []:
            c = self._card(x)
            if c and c["vod_name"] and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                out.append(c)
        return out

    def homeContent(self, filter=False):
        cls = [{"type_id": k, "type_name": n} for k, n in KINDS]
        fs = [{"key": "window", "name": "榜单", "value": [{"n": n, "v": v} for v, n in WINDOWS]}]
        return {"class": cls, "filters": {k: [dict(fs[0])] for k, _ in KINDS}, "list": []}

    def homeVideoContent(self):
        try:
            j = self._get("/v1/feed/home?scope=public&mode=preview&sections=3&cards=12")
            secs = j.get("sections") if isinstance(j.get("sections"), list) else []
            first = []
            for sec in secs:
                cards = self._cards(sec.get("cards") if isinstance(sec, dict) else [])
                if sec.get("id") == "feed_sec_everyone_watching" or sec.get("type") == "trend":
                    if cards:
                        return {"list": cards}
                if not first and cards:
                    first = cards
            if not first:
                for sec in secs:
                    cards = self._cards(sec.get("cards") if isinstance(sec, dict) else [])
                    if cards:
                        first = cards
                        break
            return {"list": first}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        ext = extend if isinstance(extend, dict) else {}
        window = _s(ext.get("window") or "day") or "day"
        page = max(1, _int(pg, 1))
        path = "/v1/browse/catalog?sort=trending&window=%s&page=%d&limit=20" % (window, page)
        if tid and tid != "all":
            path += "&kind=" + tid
        try:
            j = self._get(path)
            cards = self._cards(j.get("cards") if isinstance(j.get("cards"), list) else [])
            pgobj = j.get("pagination") if isinstance(j.get("pagination"), dict) else {}
            more = bool(pgobj.get("has_more"))
            total = int(pgobj.get("total") or 0) if pgobj.get("total") else page * 20 + (20 if more else 0)
            pc = (total + 19) // 20 if total > 0 else (page + 1 if more else page)
            return {"page": page, "pagecount": pc, "limit": 20, "total": total, "list": cards}
        except Exception:
            return {"page": page, "pagecount": page, "limit": 20, "total": 0, "list": []}

    def searchContent(self, key, quick=False, pg=1):
        wd = _s(key)
        page = max(1, _int(pg, 1))
        if not wd:
            return {"list": [], "page": page}
        try:
            j = self._get("/v1/browse/catalog?q=%s&page=%d&limit=20" % (requests.utils.quote(wd), page))
            cards = self._cards(j.get("cards") if isinstance(j.get("cards"), list) else [])
            return {"list": cards, "page": page, "pagecount": page + 1 if len(cards) >= 20 else page,
                    "limit": 20, "total": int(j.get("pagination", {}).get("total") or len(cards)) if isinstance(j.get("pagination"), dict) else len(cards)}
        except Exception:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}

    def _all_eps(self, cid, eps):
        eps = list(eps or [])
        off = len(eps)
        for _ in range(20):
            j = self._get("/v1/catalog/%s/episodes?limit=48&offset=%d" % (cid, off))
            arr = j.get("episodes") if isinstance(j.get("episodes"), list) else []
            if not arr:
                break
            eps.extend(arr)
            p = j.get("episode_pagination") if isinstance(j.get("episode_pagination"), dict) else {}
            if not p.get("has_more"):
                break
            off += len(arr)
        return eps

    def _ensure_login(self):
        if self._logged:
            return True
        h = os.urandom(16).hex()
        aid = "web_%s-%s-%s-%s-%s" % (h[:8], h[8:12], h[12:16], h[16:20], h[20:32])
        st, j = self._raw("POST", "/v1/users/anonymous", {"anonymous_id": aid})
        if 200 <= st < 300 and not (isinstance(j, dict) and j.get("error")):
            self._logged = True
            return True
        return False

    def _resolve_line(self, ticket, retried=False):
        if not ticket:
            return {}
        st, j = self._raw("POST", "/v1/playback/resolve-line?view=compact", {"ticket": ticket})
        if isinstance(j, dict) and j.get("code") == "playback_user_session_required" and not retried:
            self._logged = False
            self._cookies = {}
            if self._ensure_login():
                st, j = self._raw("POST", "/v1/playback/resolve-line?view=compact", {"ticket": ticket})
        return ((j.get("line") if isinstance(j, dict) else {}) or {})

    def _official(self, ln):
        if not isinstance(ln, dict):
            return False
        label = _s(ln.get("label") or ln.get("label") or "")
        prov = _s(ln.get("provider") or ln.get("provider_id") or "").lower()
        return "官方" in label or prov.startswith("official") or prov.startswith("bytevod")

    def _short_name(self, label):
        label = _s(label)
        if "官方" in label:
            base = label.split("·")[0].strip()
            segs = base.split("-")
            for seg in reversed(segs):
                if "官方" in seg:
                    name = seg.strip()
                    if "4K" in base.upper() and not name.upper().startswith("4K"):
                        name = "4K" + name
                    return name
        return label

    def _lines(self, token):
        self._ensure_login()
        j = self._get("/v1/playback/resolve/%s?view=compact" % requests.utils.quote(token, safe=""))
        arr = [x for x in (j.get("line_options") if isinstance(j.get("line_options"), list) else []) if isinstance(x, dict) and x.get("url")]
        off = [x for x in arr if self._official(x)]
        lines = off if off else arr
        indexed = list(enumerate(lines))
        indexed.sort(key=lambda z: (0 if "4K" in _s(z[1].get("label") or "").upper() else 1, z[0]))
        out, seen = [], set()
        for _, x in indexed:
            lid = _s(x.get("id") or "")
            if not lid:
                continue
            label = self._short_name(x.get("label") or x.get("play_from") or x.get("provider_id") or "线路")
            if label in seen:
                base, n = label, 2
                while base + str(n) in seen:
                    n += 1
                label = base + str(n)
            seen.add(label)
            uk = _s(x.get("url_kind") or "")
            ru = bool(x.get("resolve_required"))
            ur = _s(x.get("url") or "")
            out.append({"id": lid, "label": label, "provider": _s(x.get("provider_id") or ""), "url": ur,
                        "urlKind": uk, "resolveRequired": ru, "selected": bool(x.get("selected")),
                        "direct": uk == "m3u8" and not ru and ur.startswith("http")})
        return out

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        vid = _s(ids[0] if ids else "").strip()
        if not vid:
            return {"list": []}
        try:
            j = self._get("/v1/catalog/" + requests.utils.quote(vid, safe=""))
            a = j.get("card") if isinstance(j.get("card"), dict) else j
            if not isinstance(a, dict) or not a:
                return {"list": []}
            eps = a.get("episodes") if isinstance(a.get("episodes"), list) else []
            total = _int(a.get("episode_count"), 0)
            if total > len(eps):
                eps = self._all_eps(vid, eps)
            parsed = []
            for idx, it in enumerate(eps):
                if not isinstance(it, dict):
                    continue
                name = _clean(it.get("title") or it.get("display_name") or "")
                if not name:
                    name = "第%s集" % _s(it.get("number") or (idx + 1))
                tk = _s(it.get("token") or "")
                if tk:
                    parsed.append({"name": name, "token": tk})
            pic = _s(a.get("poster_url") or a.get("backdrop_url") or "")
            if pic.startswith("//"):
                pic = "https:" + pic
            o = {
                "vod_id": vid, "vod_name": _clean(a.get("title") or a.get("normalized_title")),
                "vod_pic": pic,
                "type_name": "/".join(_s(x) for x in (a.get("genres") or [])[:3]) if isinstance(a.get("genres"), list) else "",
                "vod_year": _s(a.get("year") or ""), "vod_area": _clean(a.get("area") or ""),
                "vod_remarks": _clean(a.get("update_status") or a.get("episode_progress_text") or ""),
                "vod_actor": _clean(", ".join(_s(x) for x in (a.get("actors") or [])) if isinstance(a.get("actors"), list) else _s(a.get("actors"))),
                "vod_director": _clean(", ".join(_s(x) for x in (a.get("directors") or [])) if isinstance(a.get("directors"), list) else _s(a.get("directors"))),
                "vod_content": _clean(a.get("description") or a.get("summary") or ""),
                "vod_play_from": "片帝4K", "vod_play_url": "#".join(x["name"] + "$" + x["token"] for x in parsed),
            }
            if not parsed:
                o["vod_play_from"] = "网页"
                o["vod_play_url"] = "正片$" + HOST + "/v1/catalog/" + vid
            else:
                lines = self._lines(parsed[0]["token"])
                if lines:
                    o["vod_play_from"] = "$$$".join(x["label"] for x in lines)
                    o["vod_play_url"] = "$$$".join(
                        "#".join(x["name"] + "$" + x["token"] + "@@" + L["id"] for x in parsed) for L in lines)
            return {"list": [o]}
        except Exception:
            return {"list": []}

    def playerContent(self, flag, id, vip=False):
        raw = _s(id).strip()
        token, line_id = raw, ""
        if "@@" in raw:
            token, line_id = raw.split("@@", 1)
        try:
            lines = self._lines(token)
            if not lines:
                return {"parse": 1, "playUrl": "", "url": "", "header": ""}
            target = None
            if line_id:
                for L in lines:
                    if L["id"] == line_id:
                        target = L
                        break
            if not target and flag and flag != "片帝4K":
                for L in lines:
                    if L["label"] == flag or L["provider"] == flag or self._short_name(L["label"]) == flag:
                        target = L
                        break
            url = ""
            if target:
                if target["direct"]:
                    url = target["url"]
                else:
                    tk = target["url"].replace("resolve://", "").strip()
                    if tk:
                        url = _s(self._resolve_line(tk).get("url"))
            if not url:
                off = [L for L in lines if self._official(L)]
                pool = off + [L for L in lines if L not in off]
                sel = [L for L in pool if L["selected"]]
                cand = sel if sel else pool
                for L in cand:
                    tk = _s(L["url"]).replace("resolve://", "").strip()
                    if not tk:
                        continue
                    u = _s(self._resolve_line(tk).get("url"))
                    if u.startswith("http"):
                        url = u
                        break
                if not url:
                    for L in pool:
                        if L["direct"]:
                            url = L["url"]
                            break
            if url.startswith("http"):
                return {"parse": 0, "playUrl": "", "url": url, "header": {"User-Agent": UA}}
        except Exception:
            pass
        return {"parse": 1, "playUrl": "", "url": "", "header": ""}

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
