# coding=utf-8
# 硕TV py 源 · 聚合影视（采集 + 无极 双片库合并）
#
# 两个后端都是苹果CMS 采集接口，各自直出明文 m3u8：
#   m = 采集影视  https://www.mdzyapi.com    93,104 条 / 42 类（分类用 ac=list&t=）
#   w = 无极影视  https://api.wujinapi.com  126,935 条（分类用 ac=detail&t=，父类返回空）
#
# 同一部片两边都有时会把两条线路都摆出来，一条 CDN 不通可换另一条；
# 单个后端整站挂掉会自动退化到剩下的那个。
# 已剔除短剧、里番、AI漫剧、短片、体育。

import json
import re
from urllib import request, parse

UA = ("Mozilla/5.0 (Linux; Android 11; Pixel 4) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

SRC = {"m": "https://www.mdzyapi.com", "w": "https://api.wujinapi.com"}
API = {k: v + "/api.php/provide/vod/" for k, v in SRC.items()}

BAN = {"短剧", "里番动漫", "AI漫剧", "短片", "体育", "足球",
       "港台三级", "两性课堂", "写真热舞", "公告", "头条", "资讯",
       "女频恋爱", "反转爽剧", "脑洞悬疑", "年代穿越", "古装仙侠", "现代都市",
       "有声动漫", "预告片", "体育赛事", "篮球"}

_BOOT = {"cls": None, "map": None}


def _get(pk, params, timeout=16, retry=1):
    url = API[pk] + "?" + parse.urlencode(params)
    h = {"User-Agent": UA, "Accept": "application/json,*/*", "Connection": "keep-alive"}
    for _ in range(retry + 1):
        try:
            r = request.urlopen(request.Request(url, headers=h), timeout=timeout)
            d = json.loads(r.read().decode("utf-8", "ignore"))
            if isinstance(d, dict):
                return d
        except Exception:
            continue
    return {}


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def _fix_pic(p, pk):
    p = str(p or "").strip()
    if p.startswith("//"):
        return "https:" + p
    if p.startswith("/"):
        return SRC[pk] + p
    return p


def _item(v, pk):
    return {
        "vod_id": "%s:%s" % (pk, v.get("vod_id")),
        "vod_name": _clean(v.get("vod_name")),
        "vod_pic": _fix_pic(v.get("vod_pic"), pk),
        "vod_remarks": _clean(v.get("vod_remarks")),
    }


def _boot():
    if _BOOT["cls"] is not None:
        return _BOOT["cls"], _BOOT["map"]

    md = _get("m", {"ac": "list"})
    wd = _get("w", {"ac": "list"})
    m_list = md.get("class") or []
    wmap = {str(c.get("type_name")): str(c.get("type_id")) for c in (wd.get("class") or [])}

    cls, mp = [], {}
    if m_list:
        for c in m_list:
            name = str(c.get("type_name"))
            if name in BAN:
                continue
            mid = str(c.get("type_id"))
            wid = wmap.get(name, "")
            key = "m" + mid + ("_w" + wid if wid else "")
            mp[key] = (mid, wid)
            cls.append({"type_id": key, "type_name": name})
    else:
        for c in (wd.get("class") or []):
            name = str(c.get("type_name"))
            if name in BAN:
                continue
            wid = str(c.get("type_id"))
            key = "m0_w" + wid
            mp[key] = ("", wid)
            cls.append({"type_id": key, "type_name": name})

    _BOOT["cls"], _BOOT["map"] = cls, mp
    return cls, mp


def _split_tid(tid):
    mid, wid = "", ""
    for part in str(tid or "").split("_"):
        if part.startswith("m"):
            mid = part[1:]
        elif part.startswith("w"):
            wid = part[1:]
    return mid, wid


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        cls, _ = _boot()
        return {"class": cls, "filters": {}}

    def homeVideoContent(self):
        out = []
        for pk, params in (("m", {"ac": "list", "t": "10", "pg": "1"}),
                           ("w", {"ac": "detail", "t": "11", "pg": "1"})):
            d = _get(pk, params)
            for v in (d.get("list") or [])[:10]:
                it = _item(v, pk)
                if it["vod_name"]:
                    out.append(it)
        return {"list": out[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        _, mp = _boot()
        mid, wid = mp.get(str(tid)) or _split_tid(tid)

        items, seen, pages, total = [], set(), [], 0
        jobs = []
        if mid:
            jobs.append(("m", {"ac": "list", "t": mid, "pg": str(pg)}))
        if wid:
            jobs.append(("w", {"ac": "detail", "t": wid, "pg": str(pg)}))
        for pk, params in jobs:
            d = _get(pk, params)
            for v in (d.get("list") or []):
                it = _item(v, pk)
                nm = it["vod_name"].replace(" ", "")
                if not nm or nm in seen:
                    continue
                seen.add(nm)
                items.append(it)
            pcn = int(d.get("pagecount") or 0)
            if pcn:
                pages.append(pcn)
            total = max(total, int(d.get("total") or 0))

        pc = max(pages) if pages else (pg + 1 if items else pg)
        return {"list": items, "page": pg, "pagecount": pc, "limit": 20, "total": total}

    def searchContent(self, key, quick, pg="1"):
        pg = str(int(pg or 1))
        items, seen = [], set()
        for pk in ("m", "w"):
            d = _get(pk, {"ac": "detail", "wd": key, "pg": pg})
            for v in (d.get("list") or []):
                it = _item(v, pk)
                nm = it["vod_name"].replace(" ", "")
                if not nm or nm in seen:
                    continue
                seen.add(nm)
                items.append(it)
        return {"list": items}

    def detailContent(self, array):
        raw = str(array[0] if isinstance(array, list) else array).strip()
        pk, _, vid = raw.partition(":")
        if pk not in SRC:
            pk, vid = "m", raw
        v = None
        if vid:
            d = _get(pk, {"ac": "detail", "ids": vid})
            lst = d.get("list") or []
            if lst:
                v = lst[0]
        if v is None:
            return {"list": []}

        froms = [x.strip() for x in str(v.get("vod_play_from") or "").split("$$$") if x.strip()]
        urls = [x for x in str(v.get("vod_play_url") or "").split("$$$")]
        if not froms or not urls:
            return {"list": []}

        tag = "采集" if pk == "m" else "无极"
        keep_from, keep_url = [], []
        for i, f in enumerate(froms):
            u = urls[i] if i < len(urls) else ""
            if "$" in u and "http" in u:
                keep_from.append("%s·%s" % (tag, f))
                keep_url.append(u)
        if not keep_from:
            return {"list": []}

        return {"list": [{
            "vod_id": "%s:%s" % (pk, v.get("vod_id")),
            "vod_name": _clean(v.get("vod_name")),
            "vod_pic": _fix_pic(v.get("vod_pic"), pk),
            "vod_year": str(v.get("vod_year") or ""),
            "vod_area": _clean(v.get("vod_area")),
            "vod_remarks": _clean(v.get("vod_remarks")),
            "vod_actor": _clean(v.get("vod_actor")),
            "vod_director": _clean(v.get("vod_director")),
            "vod_content": _clean(v.get("vod_content") or v.get("vod_blurb")),
            "vod_play_from": "$$$".join(keep_from),
            "vod_play_url": "$$$".join(keep_url),
        }]}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        ref = SRC["m"] if "modujx" in url else SRC["w"]
        return {"parse": 0, "url": url,
                "header": {"User-Agent": UA, "Referer": ref + "/"}}

    playContent = playerContent
