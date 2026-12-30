# -*- coding: utf-8 -*-
import base64, json, socket, time
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DX_NAME = "追剧秒播"
DX_CRYPTO = "http://103.36.222.35:9595/wexfnwshinidie/appv7/crypto.php"
DX_KEY = "AppV7Zjdr"
DX_UA = "Dart/3.11 (dart:io)"
DX_FALLBACK_IP = "178.107.143.12"
DX_TOKEN_PREFIX = "DXB64~"


def _s(v):
    return "" if v is None else str(v).strip()


def _pick_url(obj):
    if isinstance(obj, dict):
        for k in ("url", "play_url", "video_url"):
            u = _s(obj.get(k))
            if u.startswith("http"):
                return u
        d = obj.get("data")
        if isinstance(d, str):
            u = d.strip()
            if u.startswith("http"):
                return u
            if u.startswith("{"):
                return _pick_url(json.loads(u))
        if isinstance(d, dict):
            return _pick_url(d)
    elif isinstance(obj, str):
        t = obj.strip()
        if t.startswith("http"):
            return t
        if t.startswith("{"):
            try:
                return _pick_url(json.loads(t))
            except Exception:
                return ""
    return ""


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = DX_NAME
        self.brandName = DX_NAME
        self.brandActor = ""
        self.brandDirector = DX_NAME
        self.lineName = DX_NAME
        self._sess = requests.Session()
        self._cfg = None
        self._nav_cache = None

    def getName(self):
        return DX_NAME

    def isVideoFormat(self, url):
        return bool(url and any(x in str(url).lower() for x in (".m3u8", ".mp4", ".flv", ".mkv")))

    def manualVideoCheck(self):
        return False

    def _headers(self):
        c = self._cfg or {}
        return {
            "user-agent": c.get("user_agent") or DX_UA,
            "version": c.get("version") or "4.5.1",
            "accept-encoding": "gzip",
            "version-number": c.get("version_number") or "4501",
            "content-type": "text/plain",
            "pk-id": c.get("pk_id") or "com.ld.mcy.dk1",
            "build-time": c.get("build_time") or "1796658348939",
            "platform": c.get("platform") or "android",
            "platform-version": c.get("platform_version") or "TP1A.220624.014",
        }

    def _crypto_get_cfg(self):
        last = None
        for _ in range(3):
            try:
                r = self._sess.get(DX_CRYPTO, params={"action": "config", "key": DX_KEY}, timeout=12)
                d = r.json()
                if isinstance(d.get("data"), dict) and d["data"].get("host"):
                    return d["data"]
                last = Exception(str(d)[:120])
            except Exception as e:
                last = e
            time.sleep(0.5)
        raise Exception("V7 config failed: %s" % last)

    def _init_cfg(self):
        if self._cfg and self._cfg.get("host"):
            return self._cfg
        self._cfg = self._crypto_get_cfg()
        return self._cfg

    def _crypto_post(self, action, raw):
        # 中转 103.36.222.35 会间歇 503/timeout，重试 3 次再判失败
        last = None
        for _i in range(3):
            try:
                r = self._sess.post(DX_CRYPTO, params={"action": action},
                                    json={"key": DX_KEY, "raw": raw}, timeout=18)
                if 200 <= r.status_code < 300:
                    return r.json()
                last = Exception("crypto %s http %s" % (action, r.status_code))
            except Exception as _e:
                last = _e
            time.sleep(0.8 + _i * 0.6)
        raise last or Exception("crypto %s failed" % action)

    def _post_logs(self, body):
        cfg = self._init_cfg()
        h = self._headers()
        h["content-length"] = str(len(body.encode("utf-8")))
        base = cfg["host"].rstrip("/")
        urls = [base + "/v7/logs"]
        # DNS 污染/节点超时兜底：直连已知节点并带 Host 头
        try:
            socket.gethostbyname(base.split("//")[-1].split("/")[0].split(":")[0])
        except Exception:
            pass
        if "appp.dsx.ac" in base:
            hh = dict(h)
            hh["host"] = "appp.dsx.ac"
            urls.append("http://%s/ndsx.php/v7/logs" % DX_FALLBACK_IP)
        last = None
        for idx, u in enumerate(urls):
            try:
                r = self._sess.post(u, data=body.encode("utf-8"), headers=(hh if idx and "appp.dsx.ac" in base else h), timeout=12)
                if r.status_code >= 200 and r.status_code < 400:
                    return r.text
                last = Exception("http %s" % r.status_code)
            except Exception as e:
                last = e
        raise last or Exception("logs request failed")

    def _api(self, method, data):
        self._init_cfg()
        payload = {"method": method, "data": data, "csrf": int(time.time() * 1000)}
        enc = self._crypto_post("encrypt", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        body = _s(enc.get("body"))
        if not body:
            raise Exception("encrypt empty")
        txt = self._post_logs(body).strip()
        if not txt:
            return {}
        try:
            return json.loads(txt)
        except Exception:
            pass
        dec = self._crypto_post("decrypt", txt)
        d = dec.get("data")
        if isinstance(d, dict):
            return d
        t = _s(dec.get("text"))
        try:
            return json.loads(t) if t else {}
        except Exception:
            return {}

    def _nav(self):
        if self._nav_cache is not None:
            return self._nav_cache
        r = self._api("nav", {"token": ""})
        arr = r.get("data") if isinstance(r.get("data"), list) else []
        self._nav_cache = arr
        return arr

    def _items(self, arr):
        out = []
        for x in arr or []:
            if not isinstance(x, dict):
                continue
            vid = _s(x.get("vod_id"))
            name = _s(x.get("vod_name"))
            if not vid or not name:
                continue
            out.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": _s(x.get("vod_pic")),
                "vod_remarks": _s(x.get("vod_remarks")),
                "type_name": _s(x.get("type_name")),
                "vod_year": _s(x.get("vod_year")),
                "vod_area": _s(x.get("vod_area")),
            })
        return out

    def _filters(self, nav):
        out = {}
        for c in nav or []:
            tid = _s(c.get("type_id"))
            if not tid:
                continue
            ext = c.get("type_extend") if isinstance(c.get("type_extend"), dict) else {}
            fs = []
            for key, label in (("class", "类型"), ("area", "地区"), ("lang", "语言"), ("year", "年份")):
                vals = [_s(v) for v in _s(ext.get(key)).split(",") if _s(v)]
                if vals:
                    fs.append({"key": label, "name": label, "value": [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in vals]})
            fs.append({"key": "排序", "name": "排序", "value": [{"n": x, "v": x} for x in ("最新", "最热", "评分")]})
            out[tid] = fs
        return out

    def homeContent(self, filter=False):
        try:
            nav = self._nav()
            cls = [{"type_id": _s(x.get("type_id")), "type_name": _s(x.get("type_name"))} for x in nav if _s(x.get("type_id")) and _s(x.get("type_name"))]
            r = {"class": cls}
            if filter:
                r["filters"] = self._filters(nav)
            return r
        except Exception:
            return {"class": []}

    def homeVideoContent(self):
        try:
            nav = self._nav()
            if not nav:
                return {"list": []}
            tid = _s(nav[0].get("type_id")) or "1"
            r = self._api("video_list", {"token": "", "pg": 1, "tid": int(tid) if tid.isdigit() else tid,
                                         "class": "", "area": "", "lang": "", "year": "", "order": "最新"})
            return {"list": self._items(r.get("data"))}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            n = max(1, int(str(pg or "1")))
        except Exception:
            n = 1
        try:
            e = extend if isinstance(extend, dict) else {}
            tidv = int(tid) if str(tid).isdigit() else str(tid or "1")
            r = self._api("video_list", {
                "token": "", "pg": n, "tid": tidv,
                "class": _s(e.get("类型") or e.get("class")),
                "area": _s(e.get("地区") or e.get("area")),
                "lang": _s(e.get("语言") or e.get("lang")),
                "year": _s(e.get("年份") or e.get("year")),
                "order": _s(e.get("排序") or e.get("order")) or "最新",
            })
            items = self._items(r.get("data"))
            try:
                pc = max(n, int(r.get("pagecount") or n))
            except Exception:
                pc = n + 1 if len(items) >= 21 else n
            return {"list": items, "page": n, "pagecount": pc, "limit": 21}
        except Exception:
            return {"list": [], "page": n, "pagecount": n, "limit": 21}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            n = max(1, int(str(pg or "1")))
        except Exception:
            n = 1
        wd = _s(key)
        if not wd:
            return {"list": [], "page": n, "pagecount": n}
        try:
            r = self._api("search", {"token": "", "pg": n, "text": wd})
            items = self._items(r.get("data"))
            try:
                pc = max(n, int(r.get("pagecount") or n))
            except Exception:
                pc = n + 1 if len(items) >= 21 else n
            return {"list": items, "page": n, "pagecount": pc, "limit": 21}
        except Exception:
            return {"list": [], "page": n, "pagecount": n, "limit": 21}

    def _token(self, url, parse_api, extra_api, code, headers):
        obj = {"u": url, "p": _s(parse_api), "e": _s(extra_api), "c": _s(code), "h": headers if isinstance(headers, dict) else {}}
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return DX_TOKEN_PREFIX + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    def detailContent(self, ids):
        try:
            vid = _s(ids[0] if isinstance(ids, (list, tuple)) else ids)
            if not vid:
                return {"list": []}
            cfg = self._init_cfg()
            apk_path = "/data/app/~~mLGfF_Nezy4R4TqUevJVlg==/%s-NlNuzFF6p4657CBJv-ue4Q==/base.apk" % _s(cfg.get("pk_id") or "com.ld.mcy.dk1")
            apk_len = int(cfg.get("apk_length") or 0) if str(cfg.get("apk_length") or "0").isdigit() else 0
            r = self._api("video_detail", {"token": "", "id": int(vid) if vid.isdigit() else vid,
                                           "sign_md5": _s(cfg.get("sign_md5")), "apk_path": apk_path, "apk_length": apk_len})
            data = r.get("data") if isinstance(r.get("data"), dict) else {}
            info = data.get("vod_info") if isinstance(data.get("vod_info"), dict) else {}
            if not info:
                return {"list": []}
            lines = info.get("vod_url_with_player") if isinstance(info.get("vod_url_with_player"), list) else []
            froms = []
            urls = []
            for ln in lines:
                if not isinstance(ln, dict):
                    continue
                lname = _s(ln.get("name")).replace("$$$", "").replace("$", "").replace("#", "")
                if not lname:
                    continue
                code = _s(ln.get("code"))
                parse_api = _s(ln.get("parse_api"))
                extra_api = _s(ln.get("extra_parse_api"))
                headers = ln.get("headers")
                eps = []
                for idx, raw_ep in enumerate(_s(ln.get("url")).split("#")):
                    if not raw_ep:
                        continue
                    if "$" in raw_ep:
                        parts = raw_ep.split("$")
                        epname = parts[0]
                        epurl = "$".join(parts[1:])
                    else:
                        epname = "第%d集" % (idx + 1)
                        epurl = raw_ep
                    epname = (epname or ("第%d集" % (idx + 1))).replace("$", "").replace("#", "")
                    if not epurl:
                        continue
                    eps.append(epname + "$" + self._token(epurl, parse_api, extra_api, code, headers))
                if eps:
                    froms.append(lname)
                    urls.append("#".join(eps))
            _pref = {"粉猪秒播": ["小猪投屏①号"], "柚子秒播": ["独家KF1"]}.get(DX_NAME, [])
            if _pref and froms:
                _pairs = list(enumerate(zip(froms, urls)))
                _pairs.sort(key=lambda t: (_pref.index(t[1][0]) if t[1][0] in _pref else 99, t[0]))
                froms = [p[1][0] for p in _pairs]
                urls = [p[1][1] for p in _pairs]
            d = {
                "vod_id": _s(info.get("vod_id")) or vid,
                "vod_name": _s(info.get("vod_name")),
                "vod_pic": _s(info.get("vod_pic")),
                "vod_remarks": _s(info.get("vod_remarks")),
                "vod_year": _s(info.get("vod_year")),
                "vod_area": _s(info.get("vod_area")),
                "vod_actor": _s(info.get("vod_actor")),
                "vod_director": _s(info.get("vod_director")),
                "vod_content": _s(info.get("vod_content")),
                "vod_play_from": "$$$".join(froms),
                "vod_play_url": "$$$".join(urls),
            }
            return {"list": [d]}
        except Exception:
            return {"list": []}

    def _player_code(self, url, fallback):
        u = _s(url)
        i = u.find("-")
        if i > 0 and "://" not in u[:i]:
            return u[:i]
        low = u.lower()
        if "v.qq.com" in low or "qq.com" in low:
            return "qq"
        if "iqiyi.com" in low or "qiyi.com" in low:
            return "qiyi"
        if "youku.com" in low:
            return "youku"
        if "mgtv.com" in low:
            return "mgtv"
        if "bilibili.com" in low or "b23.tv" in low:
            return "bilibili"
        return _s(fallback) or ""

    def _parse_one(self, api, target):
        api = _s(api)
        if not api.startswith("http"):
            return ""
        r = self._sess.get(api + target, headers={"user-agent": DX_UA}, timeout=15)
        txt = (r.text or "").strip()
        if not txt:
            return ""
        if txt.startswith("{") or txt.startswith("["):
            try:
                u = _pick_url(json.loads(txt))
                if u:
                    return u
            except Exception:
                pass
        if txt.startswith("http"):
            return txt.split()[0]
        # 解析器返回加密串：交给 V7 crypto 服务解密
        try:
            pd = self._crypto_post("parse_decrypt", txt)
            t = _s(pd.get("text"))
            if t.startswith("http"):
                return t.split()[0]
            if t.startswith("{"):
                u = _pick_url(json.loads(t))
                if u:
                    return u
        except Exception:
            pass
        return ""

    def playerContent(self, flag, vid, vip_flags=None):
        header = {"User-Agent": DX_UA}
        raw = _s(vid)
        try:
            if raw.startswith(DX_TOKEN_PREFIX):
                b = raw[len(DX_TOKEN_PREFIX):]
                b += "=" * ((4 - len(b) % 4) % 4)
                obj = json.loads(base64.urlsafe_b64decode(b.encode("ascii")).decode("utf-8", "ignore"))
                url = _s(obj.get("u"))
                parse_api = _s(obj.get("p"))
                extra_api = _s(obj.get("e"))
                code = _s(obj.get("c")) or _s(flag)
                h = obj.get("h")
                if isinstance(h, dict):
                    for k, v in h.items():
                        if _s(k) and _s(v):
                            header[_s(k)] = _s(v)
            else:
                url = raw
                parse_api = ""
                extra_api = ""
                code = _s(flag)
            if not url:
                return {"parse": 1, "playUrl": "", "url": "", "header": header}
            if self.isVideoFormat(url) and url.startswith("http") and not parse_api:
                return {"parse": 0, "playUrl": "", "url": url, "header": header}
            pc = self._player_code(url, code)
            target = url
            try:
                sec = self._api("secret_parse_api_url", {"token": "", "url": url, "player_code": pc})
                if isinstance(sec, dict) and sec.get("code") == 1:
                    s2 = _s(sec.get("data"))
                    if s2:
                        target = s2
            except Exception:
                pass
            if target.startswith("http") and not parse_api and not extra_api:
                return {"parse": 0, "playUrl": "", "url": target, "header": header}
            apis = []
            if parse_api:
                apis.append(parse_api)
            for a in extra_api.replace("\r", "\n").split("\n"):
                a = a.strip()
                if a and a not in apis:
                    apis.append(a)
            for api in apis:
                try:
                    u = self._parse_one(api, target)
                    if u and u.startswith("http"):
                        return {"parse": 0, "playUrl": "", "url": u, "header": header}
                except Exception:
                    continue
            if target.startswith("http"):
                return {"parse": 0, "playUrl": "", "url": target, "header": header}
            return {"parse": 1, "playUrl": "", "url": "", "header": header}
        except Exception:
            return {"parse": 1, "playUrl": "", "url": "", "header": header}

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
