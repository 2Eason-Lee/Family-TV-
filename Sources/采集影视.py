# coding=utf-8
# 硕TV py 源 · 采集影视（www.mdzyapi.com 苹果CMS 采集接口，非网页采集）
# 库量 93,104 条 / 4,656 页；支持按分类翻页、关键词搜索；vod_play_url 直出 m3u8，无需登录与令牌
#
# 说明：这是聚合采集站，同一部片常有多条线路（modujx13/16 等），
# 播放地址是明文 m3u8，播放器直接吃，不需要二次解析。

import json
import re
from urllib import request, parse

BASE = "https://www.mdzyapi.com"
API = BASE + "/api.php/provide/vod/"
UA = ("Mozilla/5.0 (Linux; Android 11; Pixel 4) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

# 分类表（t=38 短剧、t=6 里番动漫 按需求剔除）
CLASS = [
    {"type_id": "1", "type_name": "国产动漫"},
    {"type_id": "2", "type_name": "日韩动漫"},
    {"type_id": "3", "type_name": "欧美动漫"},
    {"type_id": "4", "type_name": "港台动漫"},
    {"type_id": "5", "type_name": "动漫电影"},
    {"type_id": "10", "type_name": "动作片"},
    {"type_id": "11", "type_name": "喜剧片"},
    {"type_id": "12", "type_name": "爱情片"},
    {"type_id": "13", "type_name": "科幻片"},
    {"type_id": "14", "type_name": "恐怖片"},
    {"type_id": "15", "type_name": "剧情片"},
    {"type_id": "16", "type_name": "战争片"},
    {"type_id": "17", "type_name": "惊悚片"},
    {"type_id": "18", "type_name": "家庭片"},
    {"type_id": "19", "type_name": "古装片"},
    {"type_id": "20", "type_name": "历史片"},
    {"type_id": "21", "type_name": "悬疑片"},
    {"type_id": "22", "type_name": "犯罪片"},
    {"type_id": "23", "type_name": "灾难片"},
    {"type_id": "24", "type_name": "记录片"},
    {"type_id": "39", "type_name": "伦理片"},
    {"type_id": "26", "type_name": "国产剧"},
    {"type_id": "27", "type_name": "香港剧"},
    {"type_id": "28", "type_name": "韩国剧"},
    {"type_id": "29", "type_name": "欧美剧"},
    {"type_id": "30", "type_name": "台湾剧"},
    {"type_id": "31", "type_name": "日本剧"},
    {"type_id": "32", "type_name": "海外剧"},
    {"type_id": "33", "type_name": "泰国剧"},
    {"type_id": "34", "type_name": "大陆综艺"},
    {"type_id": "35", "type_name": "港台综艺"},
    {"type_id": "36", "type_name": "日韩综艺"},
    {"type_id": "37", "type_name": "欧美综艺"},
]


def _get(params, timeout=18):
    url = API + "?" + parse.urlencode(params)
    h = {"User-Agent": UA, "Accept": "application/json,*/*"}
    try:
        r = request.urlopen(request.Request(url, headers=h), timeout=timeout)
        return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return {}


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def _fix_pic(p):
    p = str(p or "").strip()
    if p.startswith("//"):
        return "https:" + p
    if p.startswith("/"):
        return BASE + p
    return p


def _item(v):
    return {
        "vod_id": str(v.get("vod_id") or ""),
        "vod_name": _clean(v.get("vod_name")),
        "vod_pic": _fix_pic(v.get("vod_pic")),
        "vod_remarks": _clean(v.get("vod_remarks")),
    }


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        d = _get({"ac": "list", "t": "15", "pg": "1"})
        return {"list": [_item(v) for v in (d.get("list") or [])]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        tid = str(tid or "15")
        d = _get({"ac": "list", "t": tid, "pg": str(pg)})
        items = [_item(v) for v in (d.get("list") or [])]
        total_pages = int(d.get("pagecount") or 0)
        return {"list": items, "page": pg,
                "pagecount": total_pages or (pg + 1 if items else pg),
                "limit": int(d.get("limit") or 20),
                "total": int(d.get("total") or 0)}

    def searchContent(self, key, quick, pg="1"):
        d = _get({"ac": "detail", "wd": key, "pg": str(int(pg or 1))})
        return {"list": [_item(v) for v in (d.get("list") or [])]}

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array).strip()
        d = _get({"ac": "detail", "ids": vid})
        lst = d.get("list") or []
        if not lst:
            return {"list": []}
        v = lst[0]

        # 苹果CMS 标准：vod_play_from / vod_play_url 都是 $$$ 分线路
        froms = [x.strip() for x in str(v.get("vod_play_from") or "").split("$$$") if x.strip()]
        urls = [x for x in str(v.get("vod_play_url") or "").split("$$$")]
        if not froms or not urls:
            return {"list": []}
        # 丢掉没有有效地址的线路
        keep_from, keep_url = [], []
        for i, f in enumerate(froms):
            u = urls[i] if i < len(urls) else ""
            if "$" in u and "http" in u:
                keep_from.append(f)
                keep_url.append(u)
        if not keep_from:
            return {"list": []}

        return {"list": [{
            "vod_id": str(v.get("vod_id")),
            "vod_name": _clean(v.get("vod_name")),
            "vod_pic": _fix_pic(v.get("vod_pic")),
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
        # 采集站给的就是 m3u8 直链，播放器直接吃
        url = str(id or "").strip()
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        return {"parse": 0, "url": url, "header": hdr}

    playContent = playerContent
