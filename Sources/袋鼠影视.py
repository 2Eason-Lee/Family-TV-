# coding=utf-8
# 硕TV py 源 · 袋鼠影视（dsystv.com）
import re
import ssl
import json
from urllib import request, parse

BASE = "https://dsystv.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "41", "type_name": "动画片"},
    {"type_id": "34", "type_name": "国产动漫"},
    {"type_id": "35", "type_name": "日韩动漫"},
    {"type_id": "36", "type_name": "欧美动漫"},
    
]


def _get(url, ref=None, timeout=16):
    h = {"User-Agent": UA, "Accept": "text/html,*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with request.urlopen(request.Request(url, headers=h), timeout=timeout, context=ctx) as r:
            raw = r.read()
            m = re.search(r"charset=([a-zA-Z0-9-]+)", r.headers.get("Content-Type", ""))
            enc = m.group(1) if m else "utf-8"
            try:
                return raw.decode(enc, "ignore")
            except Exception:
                return raw.decode("utf-8", "ignore")
    except Exception:
        return ""


def _alive(url, timeout=6):
    """轻量探活：能拿到 #EXTM3U 或视频流就算这条线路是活的"""
    if not url or not url.startswith("http"):
        return False
    h = {"User-Agent": UA, "Referer": BASE + "/", "Range": "bytes=0-200"}
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with request.urlopen(request.Request(url, headers=h), timeout=timeout, context=ctx) as r:
            head = r.read(200)
            return head.startswith(b"#EXTM3U") or head.startswith(b"#EXT") or b"ftyp" in head[:40]
    except Exception:
        return False


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._parse_list(_get(BASE + "/frim/index1.html", ref=BASE))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = ("%s/frim/index%s.html" % (BASE, tid) if pg == 1
               else "%s/frim/index%s-%d.html" % (BASE, tid, pg))
        # 站点偶发抽风/首连超时，单次抓空会误判成整页无片，重试一次再下结论
        items = self._parse_list(_get(url, ref=BASE))
        if not items:
            items = self._parse_list(_get(url, ref=BASE))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _parse_list(self, html):
        out = []
        seen = set()
        pat = re.compile(
            r'<a class="videopic[^"]*" href="/movie/index(\d+)\.html" title="([^"]*)"[^>]*>(.*?)</a>',
            re.S)
        for vid, title, inner in pat.findall(html or ""):
            if vid in seen:
                continue
            seen.add(vid)
            m = re.search(r'(?:data-original|src)="(http[^"]+)"', inner)
            out.append({"vod_id": vid, "vod_name": title,
                        "vod_pic": m.group(1) if m else "", "vod_remarks": ""})
        if not out:
            for vid, title in re.findall(
                    r'href="/movie/index(\d+)\.html"[^>]*title="([^"]*)"', html or ""):
                if vid in seen:
                    continue
                seen.add(vid)
                out.append({"vod_id": vid, "vod_name": title,
                            "vod_pic": "", "vod_remarks": ""})
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        url = "%s/movie/index%s.html" % (BASE, vid)
        html = _get(url, ref=BASE)
        hs = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        name = _clean(hs[0]) if hs else ""
        m = re.search(r"<title>《(.*?)》", html)
        if m and not name:
            name = m.group(1)
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|src)="(http[^"]+)"', html)
        if m:
            pic = m.group(1)
        desc = ""
        m = re.search(r'<div class="[^"]*note[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))[:400]

        sids = {}
        pat = re.compile(r'href="/play/%s-(\d+)-(\d+)\.html"[^>]*>(.*?)</a>' % re.escape(vid), re.S)
        for sid, nid, txt in pat.findall(html):
            sids.setdefault(sid, []).append(
                (int(nid), _clean(txt) or ("第%d集" % (int(nid) + 1)),
                 "/play/%s-%s-%s.html" % (vid, sid, nid)))
        if not sids:
            return {"list": []}

        # 多线路探活：把当前网络下拿不到流的线路排到后面（不删除，
        # 因为换网络/换 CDN 后它可能又活过来），这样壳子默认选中的就是活线路
        order = sorted(sids.keys(), key=lambda x: int(x))
        if len(order) > 1:
            # 并发探活，避免线路多时"一条条等超时"把详情拖过壳子的请求超时
            def _probe_line(sid):
                eps = sorted(sids[sid], key=lambda x: x[0])
                try:
                    pg = _get(BASE + eps[0][2], ref=BASE, timeout=8)
                    m3 = re.search(r'(https?://[^\"\'<> ]+\.m3u8[^\"\'<> ]*)', pg)
                    return sid, (_alive(m3.group(1), timeout=4) if m3 else False)
                except Exception:
                    return sid, False
            try:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=4) as ex:
                    res = dict(ex.map(_probe_line, order))
                order = ([x for x in order if res.get(x)]
                         + [x for x in order if not res.get(x)])
            except Exception:
                pass

        froms, urls = [], []
        for sid in order:
            eps = sorted(sids[sid], key=lambda x: x[0])
            froms.append("袋鼠线路%s" % sid)
            urls.append("#".join("%s$%s" % (e[1], e[2]) for e in eps))

        return {"list": [{
            "vod_id": vid, "vod_name": name or ("袋鼠-%s" % vid), "vod_pic": pic,
            "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        html = _get("%s/search.php?searchword=%s" % (BASE, parse.quote(key)), ref=BASE)
        return {"list": self._parse_list(html), "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        url = id if id.startswith("http") else BASE + id
        html = _get(url, ref=BASE)
        m = re.search(r'(https?://[^"\'<> ]+\.m3u8[^"\'<> ]*)', html)
        if m:
            return {"parse": 0, "url": m.group(1),
                    "header": {"User-Agent": UA, "Referer": BASE}}
        return {"parse": 0, "url": "", "header": {"User-Agent": UA, "Referer": BASE}}

    playContent = playerContent
