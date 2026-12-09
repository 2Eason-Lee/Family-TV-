# coding=utf-8
# 硕TV py 源 · 无极影视（api.wujinapi.com 苹果CMS 采集接口）
# 库量 126,935 条；分类必须用叶子 tid（父类 1/2/3/4 返回空），接口只认 ac=detail&t=；
# vod_play_url 直接给明文 m3u8（线路名 wjm3u8），播放器直接吃，不需要解析。
#
# 已剔除：短剧类（41 短剧 / 62 擦边短剧 / 63 漫剧 / 54-59 短剧族）、
# 47 港台三级 / 51 两性课堂 / 52 写真热舞、17 公告 / 18 头条（无影片）、
# 38/39/45 体育赛事（无片源）。保留儿童儿歌，符合"不要短剧、要儿童动画"的要求。

import json
import re
from urllib import request, parse

BASE = "https://api.wujinapi.com"
API = BASE + "/api.php/provide/vod/"
UA = ("Mozilla/5.0 (Linux; Android 11; Pixel 4) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

CLASS = [
    {"type_id": "6", "type_name": "动作片"},
    {"type_id": "7", "type_name": "喜剧片"},
    {"type_id": "8", "type_name": "爱情片"},
    {"type_id": "9", "type_name": "科幻片"},
    {"type_id": "10", "type_name": "恐怖片"},
    {"type_id": "11", "type_name": "剧情片"},
    {"type_id": "12", "type_name": "战争片"},
    {"type_id": "20", "type_name": "伦理片"},
    {"type_id": "21", "type_name": "纪录片"},
    {"type_id": "32", "type_name": "悬疑片"},
    {"type_id": "33", "type_name": "动画片"},
    {"type_id": "34", "type_name": "犯罪片"},
    {"type_id": "35", "type_name": "奇幻片"},
    {"type_id": "36", "type_name": "邵氏电影"},
    {"type_id": "60", "type_name": "Netflix电影"},
    {"type_id": "13", "type_name": "国产剧"},
    {"type_id": "14", "type_name": "香港剧"},
    {"type_id": "15", "type_name": "台湾剧"},
    {"type_id": "16", "type_name": "美国剧"},
    {"type_id": "22", "type_name": "韩国剧"},
    {"type_id": "23", "type_name": "日本剧"},
    {"type_id": "24", "type_name": "海外剧"},
    {"type_id": "37", "type_name": "泰剧"},
    {"type_id": "61", "type_name": "Netflix自制剧"},
    {"type_id": "25", "type_name": "大陆综艺"},
    {"type_id": "26", "type_name": "日韩综艺"},
    {"type_id": "27", "type_name": "港台综艺"},
    {"type_id": "28", "type_name": "欧美综艺"},
    {"type_id": "44", "type_name": "演唱会"},
    {"type_id": "29", "type_name": "国产动漫"},
    {"type_id": "30", "type_name": "日韩动漫"},
    {"type_id": "31", "type_name": "欧美动漫"},
    {"type_id": "42", "type_name": "港台动漫"},
    {"type_id": "43", "type_name": "海外动漫"},
    {"type_id": "40", "type_name": "影视解说"},
    {"type_id": "64", "type_name": "儿童儿歌"},
]


def _get(params, timeout=20, retry=2):
    url = API + "?" + parse.urlencode(params)
    h = {"User-Agent": UA, "Accept": "application/json,*/*", "Connection": "keep-alive"}
    last = {}
    for _ in range(retry + 1):
        try:
            r = request.urlopen(request.Request(url, headers=h), timeout=timeout)
            txt = r.read().decode("utf-8", "ignore")
            d = json.loads(txt)
            if isinstance(d, dict):
                return d
        except Exception:
            continue
    return last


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
        items = []
        for t in ("11", "6", "29", "13"):
            d = _get({"ac": "detail", "t": t, "pg": "1"})
            items = [_item(v) for v in (d.get("list") or [])]
            if items:
                break
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        tid = str(tid or "1")
        d = _get({"ac": "detail", "t": tid, "pg": str(pg)})
        if not (d.get("list")):
            d = _get({"ac": "detail", "t": tid, "pg": str(pg)}, retry=2)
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

        froms = [x.strip() for x in str(v.get("vod_play_from") or "").split("$$$") if x.strip()]
        urls = [x for x in str(v.get("vod_play_url") or "").split("$$$")]
        if not froms or not urls:
            return {"list": []}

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
        url = str(id or "").strip()
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        return {"parse": 0, "url": url, "header": hdr}

    playContent = playerContent
