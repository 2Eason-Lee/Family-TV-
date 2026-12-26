# -*- coding: utf-8 -*-
"""电影（dyttzyw CMS）转 py 源：补浏览器 UA/Referer，并给不稳定的视频 CDN 做重试。"""
import json
import re
import time
from urllib.parse import urlparse

import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "电影"
API = "http://dyttzyw.com/api.php/provide/vod/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
API_HEADERS = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}


def _s(v):
    return "" if v is None else str(v)


def _clean(v):
    return " ".join(re.sub(r"<[^>]+>", " ", _s(v)).split())


def _pic(v):
    v = _s(v).strip()
    if v.startswith("//"):
        return "https:" + v
    return v.replace("http://", "https://", 1) if v.startswith("http://") else v


def _referer_for(url):
    """不同播放 CDN 用各自的站点根做 Referer；拿不准就退回 dytt-film。"""
    host = (urlparse(_s(url)).hostname or "").lower()
    if "dyttai" in host:
        return "https://www.dyttai.com/"
    if "dyttplay" in host:
        return "https://www.dyttplay1.com/"
    if "dytt-film" in host:
        return "https://www.dytt-film.com/"
    return "https://www.dytt-film.com/"


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self.sess = requests.Session()

    def getName(self):
        return NAME

    def init(self, extend=""):
        return {}

    def isVideoFormat(self, url):
        u = _s(url).lower().split("?")[0]
        return u.endswith(".m3u8") or u.endswith(".mp4") or u.endswith(".flv")

    def manualVideoCheck(self):
        return False

    def _api(self, params):
        p = dict(params or {})
        p.setdefault("ac", "list")
        for attempt in range(2):
            try:
                r = self.sess.get(API, params=p, headers=API_HEADERS, timeout=12)
                if r.status_code == 200:
                    j = r.json()
                    if isinstance(j, dict):
                        return j
            except Exception:
                if attempt == 0:
                    time.sleep(0.4)
        return {}

    def _card(self, v):
        if not isinstance(v, dict):
            return None
        vid = _s(v.get("vod_id"))
        name = _s(v.get("vod_name")).strip()
        if not vid or not name:
            return None
        return {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": _pic(v.get("vod_pic")),
            "vod_remarks": _s(v.get("vod_remarks")),
            "vod_year": _s(v.get("vod_year")),
            "type_name": _s(v.get("type_name")),
        }

    def _list(self, j):
        arr = j.get("list") if isinstance(j.get("list"), list) else []
        return [c for c in (self._card(x) for x in arr) if c]

    def homeContent(self, filter=False):
        j = self._api({"ac": "list"})
        classes = []
        for c in (j.get("class") or []):
            if not isinstance(c, dict):
                continue
            tid = _s(c.get("type_id"))
            name = _s(c.get("type_name"))
            # 顶级分类（电影片/连续剧/综艺片/动漫片）本身没有直挂影片，点进去是空的；
            # 只展示有片子的二级分类，并去掉短剧。
            if not tid or not name or _s(c.get("type_pid")) == "0" or tid == "36":
                continue
            classes.append({"type_id": tid, "type_name": name})
        return {"class": classes, "filters": {}, "list": self._list(j)}

    def homeVideoContent(self):
        return {"list": self._list(self._api({"ac": "videolist", "pg": 1}))}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        page = max(1, int(pg or 1))
        j = self._api({"ac": "videolist", "t": _s(tid), "pg": page})
        cards = self._list(j)
        try:
            pagecount = int(j.get("pagecount") or page)
        except Exception:
            pagecount = page
        try:
            total = int(j.get("total") or len(cards))
        except Exception:
            total = len(cards)
        return {"page": page, "pagecount": max(page, pagecount), "limit": max(len(cards), 1),
                "total": total, "list": cards}

    def searchContent(self, key, quick=False, pg=1):
        page = max(1, int(pg or 1))
        wd = _s(key).strip()
        if not wd:
            return {"page": page, "pagecount": 1, "limit": 1, "total": 0, "list": []}
        j = self._api({"ac": "videolist", "wd": wd, "pg": page})
        cards = self._list(j)
        return {"page": page, "pagecount": max(page, int(j.get("pagecount") or page)),
                "limit": max(len(cards), 1), "total": int(j.get("total") or len(cards)), "list": cards}

    def _pick_m3u8_urls(self, v):
        """优先取 dyttm3u8 线路（直出 m3u8），其他线路只作兜底。"""
        froms = _s(v.get("vod_play_from")).split("$$$")
        groups = _s(v.get("vod_play_url")).split("$$$")
        chosen = None
        for i, g in enumerate(groups):
            label = froms[i] if i < len(froms) else ""
            if "m3u8" in label.lower() or ".m3u8" in g.lower():
                chosen = g
                if "dyttm3u8" in label.lower():
                    break
        if chosen is None:
            chosen = groups[0] if groups else ""
        eps = []
        for line in chosen.split("#"):
            line = line.strip()
            if not line:
                continue
            if "$" in line:
                name, url = line.split("$", 1)
            else:
                name, url = "正片", line
            url = url.strip()
            if url.startswith("//"):
                url = "https:" + url
            if not url.startswith("http"):
                continue
            eps.append((name.strip() or "正片", url))
        return eps

    def detailContent(self, array):
        ids = array if isinstance(array, (list, tuple)) else [array]
        ids = [_s(x).strip() for x in ids if _s(x).strip()]
        if not ids:
            return {"list": []}
        j = self._api({"ac": "detail", "ids": ",".join(ids)})
        out = []
        for v in (j.get("list") or []):
            if not isinstance(v, dict):
                continue
            vid = _s(v.get("vod_id"))
            eps = self._pick_m3u8_urls(v)
            if not vid or not eps:
                continue
            play_url = "#".join("%s$%s" % (n.replace("$", " "), u) for n, u in eps)
            out.append({
                "vod_id": vid,
                "vod_name": _s(v.get("vod_name")),
                "vod_pic": _pic(v.get("vod_pic")),
                "vod_year": _s(v.get("vod_year")),
                "vod_area": _s(v.get("vod_area")),
                "vod_lang": _s(v.get("vod_lang")),
                "vod_remarks": _s(v.get("vod_remarks")),
                "vod_actor": _s(v.get("vod_actor")),
                "vod_director": _s(v.get("vod_director")),
                "vod_content": _clean(v.get("vod_content") or v.get("vod_blurb")),
                "vod_play_from": "电影",
                "vod_play_url": play_url,
            })
        return {"list": out}

    def _probe(self, url, referer):
        """最多探 4 次；只确认 stream 可拉，失败也把地址交给播放器自己重试。"""
        headers = {"User-Agent": UA, "Referer": referer, "Accept": "*/*"}
        # 最多花约 5 秒：这个 CDN 偶发 503/超时，探不到也把地址交播放器重试，别卡住起播。
        for i in range(2):
            try:
                r = self.sess.get(url, headers=headers, timeout=(2.0, 2.5))
                body = r.text[:200] if r.content else ""
                if r.status_code == 200 and ("#EXTM3U" in body or "#EXTINF" in body):
                    return True
            except Exception:
                pass
            if i == 0:
                time.sleep(0.2)
        return False

    def playerContent(self, flag, id, vip=False):
        url = _s(id).strip()
        if not url.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址为空"}
        ref = _referer_for(url)
        self._probe(url, ref)
        return {
            "parse": 0,
            "url": url,
            "header": json.dumps({"User-Agent": UA, "Referer": ref}, ensure_ascii=False),
        }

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
