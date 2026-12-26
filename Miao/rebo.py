# coding=utf-8
# 硕TV py 源 · 热播（v.rbotv.cn，type:3 秒播族）
# 协议要点（从 upstream cat-bundle 的 rebo 模块还原）：
#   所有接口都是 POST multipart/form-data，固定 boundary，带 sign=md5(VER+秒时间戳) 与 timestamp；
#   详情里每条线路给一组 nby 解析前缀，播放在“前缀 + URL 编码后的串”上 GET，返回 JSON 的 url 才是真 m3u8。
import hashlib
import re
import time
from urllib import parse

import requests

BASE = "http://v.rbotv.cn"
BASE_ALT = ["http://v.rbotv.cn", "https://v.rbotv.cn"]
VER = "7gp0bnd2sr85ydii2j32pcypscoc4w6c7g5spl"
BOUNDARY = "5c6034f2-670b-4fc0-87dd-ea23926c731b"
UA_API = "okhttp-okgo/jeasonlzy"
UA_PLAY = ("Mozilla/5.0 (Linux; Android 12; V2055A Build/SP1A.210812.003; wv) "
           "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/118.0.0.0 "
           "Mobile Safari/537.36")
UA = UA_PLAY

# 内容边界：排除动漫；其它分类照站方给的开
BAN_TIDS = ("11",)
BAN_WORDS = ("短剧", "漫剧", "直播", "网盘", "伦理", "写真", "情色", "两性", "成人", "裸", "淫", "色情")


def _sign():
    ts = str(int(time.time()))
    return hashlib.md5((VER + ts).encode()).hexdigest(), ts


def _post(path, fields, timeout=15):
    body = ""
    items = list(fields.items())
    sign, ts = _sign()
    items += [("sign", sign), ("timestamp", ts)]
    for k, v in items:
        body += ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                 % (BOUNDARY, k, "" if v is None else v))
    body += "--%s--\r\n" % BOUNDARY
    h = {"Content-Type": "multipart/form-data; boundary=%s" % BOUNDARY, "User-Agent": UA_API}
    last = None
    for base in BASE_ALT:
        try:
            r = requests.post(base + path, data=body.encode(), headers=h, timeout=timeout)
            if r.status_code >= 400:
                last = r.status_code
                continue
            return r.json() if r.text.strip().startswith("{") else {}
        except Exception as e:
            last = e
    if last is not None:
        raise RuntimeError("热播接口失败 %s" % last)
    return {}


def _clean(s):
    return re.sub(r"<[^>]+>", "", str(s or "")).strip()


def _lst(d, *keys):
    """容错取 data.list"""
    for k in keys:
        v = d.get(k) if isinstance(d, dict) else None
        if isinstance(v, list):
            return v
    return []


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        try:
            d = _post("/v3/type/top_type", {"": " "})
        except Exception:
            return {"class": [], "filters": {}}
        cls, filters = [], {}
        for it in _lst(d.get("data") or {}, "list"):
            tid = str(it.get("type_id") or "").strip()
            name = str(it.get("type_name") or "").strip()
            if not tid or not name:
                continue
            if tid in BAN_TIDS:
                continue
            cls.append({"type_id": tid, "type_name": name})
            fs = []
            for key, label in (("class", "剧情"), ("area", "地区"), ("lang", "语言"), ("year", "时间")):
                vals = [v for v in (it.get(key) or []) if str(v or "").strip() and str(v) != "全部"]
                fs.append({"key": key, "name": label,
                           "value": [{"n": "全部" + label, "v": ""}] +
                                    [{"n": str(v), "v": str(v)} for v in vals]})
            filters[tid] = fs
        return {"class": cls, "filters": filters}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        ex = extend or {}
        try:
            d = _post("/v3/home/type_search", {
                "area": ex.get("area") or "",
                "year": ex.get("year") or "",
                "type_id": str(tid),
                "page": str(max(1, int(pg or 1))),
                "lang": ex.get("lang") or "",
                "class": ex.get("class") or "",
            })
        except Exception:
            return {"list": [], "page": int(pg or 1)}
        out = []
        for it in _lst(d.get("data") or {}, "list"):
            name = str(it.get("vod_name") or "").strip()
            if not name or any(w in name for w in BAN_WORDS):
                continue
            out.append({"vod_id": str(it.get("vod_id")), "vod_name": name,
                        "vod_pic": it.get("vod_pic") or "", "vod_remarks": it.get("vod_remarks") or ""})
        return {"list": out, "page": int(pg or 1), "pagecount": 9999,
                "limit": len(out), "total": 999999}

    def searchContent(self, key, quick, pg="1"):
        try:
            d = _post("/v3/home/search", {"keyword": str(key)})
        except Exception:
            return {"list": []}
        out = []
        for it in _lst(d.get("data") or {}, "list"):
            name = str(it.get("vod_name") or "").strip()
            if not name or any(w in name for w in BAN_WORDS):
                continue
            out.append({"vod_id": str(it.get("vod_id")), "vod_name": name,
                        "vod_pic": it.get("vod_pic") or "", "vod_remarks": it.get("vod_remarks") or ""})
        return {"list": out, "page": 1}

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        d = (_post("/v3/home/vod_details", {"vod_id": vid}) or {}).get("data") or {}
        froms, urls = [], []
        for li, pl in enumerate(d.get("vod_play_list") or []):
            pres = [str(x) for x in (pl.get("parse_urls") or []) if str(x or "").strip()]
            if pres:
                self._PRE_CACHE[li] = pres
            eps = []
            for u in (pl.get("urls") or []):
                nm = str(u.get("name") or "").strip()
                uu = str(u.get("url") or "").strip()
                if not nm or not uu:
                    continue
                # pid = 线路序号 + "~" + URL编码后的串（不能含 # 和 $，壳子按这两个字符切分）；解析前缀由 _PRE_CACHE 取
                eps.append("%s$%d~%s" % (nm, li, parse.quote(uu, safe="")))
            if eps:
                froms.append(_clean(pl.get("title")) or ("线路%d" % (li + 1)))
                urls.append("#".join(eps))
        if not froms:
            return {"list": []}
        return {"list": [{
            "vod_id": vid,
            "vod_name": d.get("vod_name") or ("热播-%s" % vid),
            "vod_pic": d.get("vod_pic") or "",
            "vod_year": d.get("vod_year") or "",
            "vod_area": d.get("vod_area") or "",
            "vod_remarks": _clean(d.get("vod_class"))[:40],
            "vod_actor": _clean(d.get("vod_actor")),
            "vod_director": _clean(d.get("vod_director")),
            "vod_content": _clean(d.get("vod_content")),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def playerContent(self, flag, id, vipFlags):
        h = {"User-Agent": UA_PLAY}
        raw = str(id)
        pres = []
        if "~" in raw:
            li, enc = raw.split("~", 1)
            raw = parse.unquote(enc)
            try:
                pres = self._PRE_CACHE.get(int(li)) or []
            except Exception:
                pres = []
        if raw.startswith("http") and raw.lower().split("?")[0].endswith((".m3u8", ".mp4")):
            return {"parse": 0, "url": raw, "header": h}
        for pre in pres:
            try:
                r = requests.get(pre + parse.quote(raw, safe=""), headers=h, timeout=15)
                if r.status_code >= 400:
                    continue
                j = r.json() if r.text.strip().startswith("{") else {}
                u = str(j.get("url") or "")
                if u.startswith("http") and "错误" not in str(j.get("msg") or ""):
                    return {"parse": 0, "url": u,
                            "header": {"User-Agent": UA_PLAY, "Referer": "http://v.rbotv.cn/"}}
            except Exception:
                continue
        # 兜底：url 参数里可能就带着真地址
        if "url=" in raw:
            try:
                u = parse.unquote(str(parse.parse_qs(parse.urlsplit(raw).query).get("url", [""])[0]))
                if u.startswith("http"):
                    return {"parse": 0, "url": u, "header": h}
            except Exception:
                pass
        return {"parse": 0, "url": "", "header": h}

    # 缓存 detail 里的解析前缀，避免 playerContent 再拉一次详情
    _PRE_CACHE = {}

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
