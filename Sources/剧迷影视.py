# coding=utf-8
# 影视源：剧迷（Gimy 劇迷 变体站 gimytv.biz）
# 结构：macCMS 改版主题；分类 /vodtype/{tid}.html，详情 /voddetail/{id}.html，
#      播放 /video/{id}-{n}.html（player_aaaa encrypt=0 直出 m3u8）
import re
import json
import ssl
from urllib import request, parse

BASE = "https://gimytv.biz"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

PATH_CAT = "/vodtype/%s.html"
PATH_CAT_PG = "/vodtype/%s-%d.html"
PATH_DETAIL = "/voddetail/%s.html"
PATH_PLAY = "/video/%s-%s.html"
PATH_SEARCH = "/vodsearch/%s-------------.html"

FALLBACK_CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "13", "type_name": "陆剧"},
    {"type_id": "15", "type_name": "韩剧"},
    {"type_id": "16", "type_name": "美剧"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _get(url, ref=None, timeout=18, limit=1200000):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    for _ in range(2):
        try:
            r = request.urlopen(request.Request(url, headers=h), timeout=timeout, context=CTX)
            return r.read(limit).decode("utf-8", "ignore")
        except Exception:
            continue
    return ""


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _player_url(pg):
    i = pg.find("player_aaaa")
    if i < 0:
        return ""
    s = pg[i + len("player_aaaa"):]
    s = s[s.find("{"):] if "{" in s else s
    depth, end = 0, None
    for k, ch in enumerate(s):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = k + 1
                break
    if not end:
        return ""
    try:
        j = json.loads(s[:end])
    except Exception:
        return ""
    u = j.get("url") or ""
    enc = j.get("encrypt")
    if u and enc in (1, 2):
        u = parse.unquote(u)
        if enc == 2:
            import base64
            try:
                u = base64.b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", "ignore")
            except Exception:
                pass
        u = parse.unquote(u)
    return u if u.startswith("http") else ""


class Spider(object):
    def init(self, extend=""):
        pass

    def _classes(self):
        html = _get(BASE + "/", ref=BASE + "/")
        out = []
        for tid, nm in re.findall(r'href="/vodtype/(\d+)\.html"[^>]*>\s*([^<]{2,8})\s*<', html):
            nm = _clean(nm)
            if not nm or "更多" in nm or "短劇" in nm:
                continue
            if not any(c["type_id"] == tid for c in out):
                out.append({"type_id": tid, "type_name": nm})
        return out[:12] or FALLBACK_CLASS

    def homeContent(self, filter):
        return {"class": self._classes(), "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + PATH_CAT % "1", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = BASE + (PATH_CAT % tid if pg <= 1 else PATH_CAT_PG % (tid, pg))
        items = self._list(_get(url, ref=BASE + "/"))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="/voddetail/(\d+)\.html"[^>]*title="([^"]*)"', html or ""):
            vid, nm = m.group(1), _clean(m.group(2))
            if vid in seen or not nm:
                continue
            seen.add(vid)
            block = (html or "")[max(0, m.start() - 400):m.start() + 600]
            pic = re.search(r'data-original="([^"]+)"', block) or re.search(r'data-src="([^"]+)"', block)
            pic_url = pic.group(1) if pic else ""
            if pic_url.startswith("//"):
                pic_url = "https:" + pic_url
            elif pic_url.startswith("/"):
                pic_url = BASE + pic_url
            rem = re.search(r'<span class="note[^"]*"[^>]*>(.*?)</span>', block, re.S)
            out.append({"vod_id": vid, "vod_name": nm, "vod_pic": pic_url,
                        "vod_remarks": _clean(rem.group(1)) if rem else ""})
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        html = _get(BASE + PATH_DETAIL % vid, ref=BASE + "/")
        if not html:
            return {"list": []}
        name = ""
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        if m:
            name = m.group(1).split("|")[0].split("線上看")[0].strip()
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', html)
        if m:
            pic = m.group(1)
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = BASE + pic
        desc = ""
        m = re.search(r'class="[^"]*(?:desc|detail-content|blurb)[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))[:800]

        # 每个 sid 的选集都指向 /video/{id}-{n}.html#sid=N（sid 只在前端生效）
        nums = set(int(n) for n in re.findall(r'/video/%s-(\d+)\.html' % re.escape(vid), html))
        if not nums:
            return {"list": []}
        eps = sorted(nums)
        urls = "#".join("第%d集$%s-%d" % (n, vid, n) for n in eps)
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "剧迷",
            "vod_play_url": urls,
        }]}

    def searchContent(self, key, quick, pg="1"):
        return {"list": self._list(_get(BASE + PATH_SEARCH % parse.quote(key), ref=BASE + "/")),
                "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("-")
        if len(parts) != 2:
            return {"parse": 0, "url": "", "header": hdr}
        pg = _get(BASE + PATH_PLAY % tuple(parts), ref=BASE + "/")
        return {"parse": 0, "url": _player_url(pg), "header": hdr}

    playContent = playerContent
