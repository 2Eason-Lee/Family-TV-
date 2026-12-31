# -*- coding: utf-8 -*-
# 网飞猫（ncat21.com）· KKYS 站群 · py 源
# 网页端直读，无需签名/解密：详情页明文含全部线路与剧集，播放页 HTML 明文含 m3u8。
# 搜索需要 /search?k=&t=，t 从首页动态抓取（与关键词无关，缓存 20 分钟）。
# 域名常换：HOSTS 里放候选，探活取第一个可通的；站方发新域时改这里即可。

import re
import time
import requests

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

NAME = "网飞猫"
HOSTS = [
    "https://www.ncat21.com",
    "https://www.ncat1.app",
    "https://ncat21.com",
    "https://ncat1.app",
]
# 站方首页自述的“永久网址”：域名全换时从这里反查当前可用域
BOOT = "https://www.ncat1.app/"
_CUR = {"host": "https://www.ncat21.com"}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
CATS = [("1", "电影"), ("2", "连续剧"), ("3", "动漫"), ("4", "综艺纪录"), ("6", "短剧")]
_LINE_RE = re.compile(r'class="source-item[^"]*".*?source-item-label">([^<]*)</span>'
                      r'(?:.*?source-item-sublabel">([^<]*)</span>)?', re.S)
_EP_BLOCK_RE = re.compile(r'<div class="episode-list"[^>]*>(.*?)</div>', re.S)
_PLAY_RE = re.compile(r'/play/(\d+)-(\d+)-(\d+)\.html')
_M3U8_RE = re.compile(r'https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*')
_CARD_RE = re.compile(r'<a href="/detail/(\d+)\.html" class="(?:v-item|search-result-item)[^"]*"(.*?)</a>', re.S)
_TITLE_RE = re.compile(r'<div class="v-item-title"(?![^>]*display:\s*none)[^>]*>([^<]+)</div>')
_DETAIL_CACHE = {}


def _s(v):
    return "" if v is None else str(v).strip()


def _pic(v):
    v = _s(v)
    if not v or "logo_placeholder" in v:
        return ""
    if v.startswith("http"):
        return v
    if v.startswith("//"):
        return "https:" + v
    return _CUR["host"] + (v if v.startswith("/") else "/" + v)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = NAME
        self.brandName = NAME
        self.s = requests.Session()
        self.s.trust_env = False
        self.host = HOSTS[0]
        self._t = ""
        self._t_ts = 0

    def getName(self):
        return NAME

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return ".m3u8" in u or ".mp4" in u

    def manualVideoCheck(self):
        return False

    def _alive(self, h):
        try:
            r = self.s.get(h.rstrip("/") + "/channel/1.html", headers={"User-Agent": UA},
                           timeout=8, allow_redirects=True)
            return r.status_code == 200 and "detail/" in r.text
        except Exception:
            return False

    def _discover(self):
        """从站方“永久网址”页反查当前可用前端域（换域名自愈）"""
        try:
            r = self.s.get(BOOT, headers={"User-Agent": UA}, timeout=10, allow_redirects=True)
            if r.status_code != 200:
                return ""
            h = r.text
        except Exception:
            return ""
        cands = []
        for m in re.finditer(r'href=["\'](https?://[^"\'/]+)["\']', h):
            u = m.group(1).rstrip("/")
            dom = u.split("//")[-1].lower()
            if "dl." in dom or "vf." in dom:
                continue
            if any(k in dom for k in ("ncat", "kekys", "kekedy")) and u not in cands:
                cands.append(u)
        for c in cands:
            if self._alive(c):
                return c
        return ""

    def init(self, extend=""):
        for h in HOSTS:
            if self._alive(h):
                self.host = h.rstrip("/")
                break
        else:
            d = self._discover()
            if d:
                self.host = d
                if d not in HOSTS:
                    HOSTS.append(d)
        _CUR["host"] = self.host
        return {}

    def _get(self, url, ref=None, timeout=12):
        h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*",
             "Accept-Language": "zh-CN,zh;q=0.9"}
        if ref:
            h["Referer"] = ref
        try:
            r = self.s.get(url, headers=h, timeout=timeout)
            r.encoding = "utf-8"
            return r.text
        except Exception:
            return ""

    # ---------- 搜索签名 t ----------
    def _search_t(self):
        if self._t and time.time() - self._t_ts < 1200:
            return self._t
        h = self._get(self.host + "/")
        m = re.search(r'/search\?k=[^"&]*&(?:amp;)?t=([A-Za-z0-9%+/=_-]+)', h)
        if m:
            self._t = m.group(1)
            self._t_ts = time.time()
        return self._t

    # ---------- 通用 ----------
    def _cards(self, h):
        lst = []
        seen = set()
        for m in _CARD_RE.finditer(h):
            vid, block = m.group(1), m.group(2)
            if vid in seen:
                continue
            tm = _TITLE_RE.search(block)
            name = _s(tm.group(1)) if tm else ""
            if not name:
                tm2 = re.search(r'<img[^>]+title="([^"]+)"', block)
                name = _s(tm2.group(1)) if tm2 else ""
            if not name or "可可影视" in name:
                continue
            seen.add(vid)
            pm = re.search(r'data-original="([^"]+\.(?:jpg|jpeg|png|webp))"', block)
            rm = re.search(r'<div class="v-item-bottom">\s*<span>\s*([^<]*?)\s*</span>', block)
            lst.append({"vod_id": vid, "vod_name": name, "vod_pic": _pic(pm.group(1) if pm else ""),
                        "vod_remarks": _s(rm.group(1)) if rm else ""})
        return lst

    # ---------- 五段 ----------
    def homeContent(self, filter=False):
        return {"class": [{"type_id": t, "type_name": n} for t, n in CATS],
                "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": self._cards(self._get(self.host + "/channel/1.html"))[:20]}

    def categoryContent(self, tid, pg, filter=False, extend=""):
        tid = _s(tid) or "1"
        page = max(1, int(pg or 1))
        if tid == "new":
            h = self._get(self.host + "/label/new.html")
        else:
            h = self._get(self.host + "/channel/%s.html" % tid)
        lst = self._cards(h)
        return {"list": lst, "page": page, "pagecount": 1 if lst else 0,
                "limit": len(lst), "total": len(lst)}

    def detailContent(self, ids):
        vid = _s(ids[0] if isinstance(ids, (list, tuple)) else ids)
        if not vid:
            return {"list": []}
        h = self._get(self.host + "/detail/%s.html" % vid)
        if not h:
            return {"list": []}
        name = ""
        m = re.search(r'<title>([^-<]+)', h)
        if m:
            name = _s(m.group(1))
        if not name:
            m = re.search(r'<h1[^>]*>([^<]+)</h1>', h)
            name = _s(m.group(1)) if m else ""
        pic = ""
        pm = re.search(r'<img[^>]+class="[^"]*detail[^"]*"[^>]+data-original="([^"]+)"', h)
        if not pm:
            pm = re.search(r'<meta property="og:image" content="([^"]+)"', h)
        if pm:
            pic = _pic(pm.group(1))
        desc = ""
        dm = re.search(r'<meta name="description" content="([^"]*)"', h)
        if dm:
            desc = _s(dm.group(1))[:600]

        # 线路名（顺序与 episode-list 一一对应）
        labels = []
        box = h
        bm = h.find('source-list-box-main')
        if bm > 0:
            box = h[bm:h.find('episode-list-box', bm) if h.find('episode-list-box', bm) > 0 else bm + 20000]
        for lm in _LINE_RE.finditer(box):
            a, b = _s(lm.group(1)), _s(lm.group(2) or "")
            labels.append((a + (" " + b if b else "")).strip() or ("线路%d" % (len(labels) + 1)))

        blocks = _EP_BLOCK_RE.findall(h)
        froms, urls = [], []
        for i, blk in enumerate(blocks):
            eps = _PLAY_RE.findall(blk)
            if not eps:
                continue
            names = re.findall(r'<span[^>]*>\s*([^<]*?)\s*</span>', blk)
            items = []
            for j, (v, sid, eid) in enumerate(eps):
                epname = names[j] if j < len(names) and _s(names[j]) else (
                    "正片" if len(eps) == 1 else "第%d集" % (j + 1))
                epname = (epname or "").replace("$", "").replace("#", "")
                items.append("%s$%s-%s-%s" % (epname, v, sid, eid))
            label = labels[i] if i < len(labels) else ("线路%d" % (i + 1))
            if label in froms:
                label = "%s-%d" % (label, i)
            froms.append(label)
            urls.append("#".join(items))
        if not froms:
            return {"list": []}
        # 活线前置：并发探活每条线的第一集，能出地址的排前面；死线保留在末尾（线路齐全）
        try:
            if len(froms) > 1:
                from concurrent.futures import ThreadPoolExecutor

                def _probe(pair):
                    f, u = pair
                    ep = u.split("#")[0].split("$")[-1]
                    try:
                        url = self._play_url(ep)
                    except Exception:
                        url = ""
                    if not url:
                        return f, 2, ""
                    # 有地址再真拉一次，确认能出 m3u8（失败放中间，死线最后）
                    try:
                        r = self.s.get(url, headers={"User-Agent": UA, "Referer": self.host + "/"},
                                       timeout=4, stream=True)
                        head = r.raw.read(200, decode_content=True) if r.status_code in (200, 206) else b""
                        try:
                            r.close()
                        except Exception:
                            pass
                        if r.status_code in (200, 206) and (b"EXTM3U" in head or b"ftyp" in head):
                            return f, 0, url
                        return f, 1, url
                    except Exception:
                        return f, 1, url

                pairs = list(zip(froms, urls))
                with ThreadPoolExecutor(max_workers=12) as ex:
                    res = list(ex.map(_probe, pairs[:10]))
                rank = {f: (i, u) for f, i, u in res}
                pairs.sort(key=lambda p: rank.get(p[0], (1, ""))[0])
                froms = [p[0] for p in pairs]
                urls = [p[1] for p in pairs]
        except Exception:
            pass
        _DETAIL_CACHE[vid] = (time.time(), list(zip(froms, urls)))
        d = {"vod_id": vid, "vod_name": name, "vod_pic": pic, "vod_remarks": "",
             "vod_year": "", "vod_area": "", "vod_actor": "", "vod_director": "",
             "vod_content": desc, "vod_play_from": "$$$".join(froms),
             "vod_play_url": "$$$".join(urls)}
        return {"list": [d]}

    def searchContent(self, key, quick=False, pg=1):
        key = _s(key)
        if not key:
            return {"list": []}
        t = self._search_t()
        from urllib.parse import quote
        url = self.host + "/search?k=" + quote(key) + ("&t=" + t if t else "")
        h = self._get(url, ref=self.host + "/")
        lst = self._cards(h)
        if not lst and t:
            # t 过期时刷新一次
            self._t = ""
            t = self._search_t()
            if t:
                h = self._get(self.host + "/search?k=" + quote(key) + "&t=" + t, ref=self.host + "/")
                lst = self._cards(h)
        return {"list": lst}

    def _play_url(self, ep_id):
        m = re.match(r'^(\d+)-(\d+)-(\d+)$', _s(ep_id))
        if not m:
            return ""
        pg = "%s-%s-%s" % m.groups()
        h = self._get(self.host + "/play/%s.html" % pg,
                      ref=self.host + "/detail/%s.html" % m.group(1))
        mm = _M3U8_RE.search(h or "")
        return mm.group(0) if mm else ""

    def playerContent(self, flag, id, vipFlags=None):
        ep = _s(id).split("$")[0]
        url = self._play_url(ep)
        if not url:
            # 兜底：本线无源时依次试其它线路（同片）
            parts = ep.split("-")
            vid = parts[0] if len(parts) == 3 else ""
            cached = _DETAIL_CACHE.get(vid)
            pairs = cached[1] if cached else []
            if not pairs and vid:
                try:
                    d = self.detailContent([vid]).get("list") or []
                    if d:
                        fs = d[0]["vod_play_from"].split("$$$")
                        us = d[0]["vod_play_url"].split("$$$")
                        pairs = list(zip(fs, us))
                except Exception:
                    pairs = []
            for f, u in list(pairs)[:10]:
                e = u.split("#")[0].split("$")[-1]
                if e == ep:
                    continue
                url = self._play_url(e)
                if url:
                    break
        if not url:
            return {"parse": 0, "playUrl": "", "url": "", "header": ""}
        hdr = {"User-Agent": UA, "Referer": self.host + "/"}
        return {"parse": 0, "playUrl": "", "url": url, "header": hdr}
