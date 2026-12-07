# coding=utf-8
# 硕TV py 源 · 桃子影视（taozi007.com）
import re
import ssl
from urllib import request, parse

BASE = "https://www.taozi007.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# 桃子影视的分类是 /type/{md5}.html，md5 固定，这里硬编码导航
CLASS = []  # 首次访问时从首页解析填充
_FILTERS = {}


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


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


class Spider(object):
    def init(self, extend=""):
        if CLASS:
            return
        html = _get(BASE + "/", ref=BASE)
        for tid, name in re.findall(
                r'href="/type/([a-f0-9]{32})\.html"[^>]*>([^<]{1,12})', html or ""):
            nm = _clean(name)
            if nm and all(c["type_id"] != tid for c in CLASS):
                CLASS.append({"type_id": tid, "type_name": nm})

    def homeContent(self, filter):
        self.init()
        return {"class": CLASS or [{"type_id": "all", "type_name": "全部"}],
                "filters": _FILTERS}

    def homeVideoContent(self):
        return {"list": self._parse_list(_get(BASE + "/", ref=BASE))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if tid == "all":
            html = _get(BASE + ("/" if pg == 1 else "/?page=%d" % pg), ref=BASE)
        else:
            html = _get("%s/type/%s.html" % (BASE, tid), ref=BASE)
        items = self._parse_list(html)
        return {"list": items, "page": pg,
                "pagecount": 1 if tid != "all" else (9999 if items else pg),
                "limit": len(items), "total": 99999}

    def _parse_list(self, html):
        out, seen = [], set()
        pat = re.compile(
            r'<a class="card[^"]*" href="/video/([a-f0-9]{16,64})\.html"[^>]*>(.*?)</a>',
            re.S)
        for vid, inner in pat.findall(html or ""):
            if vid in seen:
                continue
            seen.add(vid)
            m = re.search(r'(?:data-original|src)="(https?://[^"]+\.(?:jpg|png|webp|jpeg))"', inner)
            pic = m.group(1) if m else ""
            m = re.search(r'<div class="card-heading"><strong>(.*?)</strong>', inner, re.S)
            name = _clean(m.group(1)) if m else ""
            if not name:
                m = re.search(r'<div class="caption">(.*?)</div>', inner, re.S)
                name = _clean(m.group(1)) if m else ""
            if not name:
                m = re.search(r'alt="([^"]+)"', inner)
                name = m.group(1) if m else vid[:8]
            out.append({"vod_id": vid, "vod_name": name, "vod_pic": pic,
                        "vod_remarks": ""})
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        url = "%s/video/%s.html" % (BASE, vid)
        html = _get(url, ref=BASE)
        hs = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        name = _clean(hs[0]) if hs else ""
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|src)="(https?://[^"]+\.(?:jpg|png|webp|jpeg))"', html)
        if m:
            pic = m.group(1)

        # video_data = ["正片$/videov/embed/xxx.m3u8", ...]
        eps = []
        m = re.search(r"video_data\s*=\s*\[(.*?)\]", html, re.S)
        if m:
            for it in re.findall(r'"([^"]+)"', m.group(1)):
                nm, _, path = it.partition("$")
                if ".m3u8" in path:
                    eps.append((_clean(nm) or ("第%d集" % (len(eps) + 1)), path))
        if not eps:
            return {"list": []}

        play_url = "#".join("%s$%s" % (n, p) for n, p in eps)
        return {"list": [{
            "vod_id": vid, "vod_name": name or ("桃子-%s" % vid[:8]), "vod_pic": pic,
            "vod_remarks": "", "vod_content": "",
            "vod_play_from": "桃子线路",
            "vod_play_url": play_url,
        }]}

    def searchContent(self, key, quick, pg="1"):
        html = _get("%s/search/?wd=%s&page=%s" % (BASE, parse.quote(key), pg or "1"), ref=BASE)
        return {"list": self._parse_list(html), "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        url = id if id.startswith("http") else BASE + id
        return {"parse": 0, "url": url,
                "header": {"User-Agent": UA, "Referer": BASE + "/"}}

    playContent = playerContent
