# coding=utf-8
# 影视源：剧迷备用（Gimy TV 另一变体 gimytw.cc）
# 结构：/movie/ /drama/ /anime/ /variety/ 四个频道（?page=N 分页）
#      详情 /voddetail2/{id}.html；播放 /eps/{id}-{后缀}.html → iframe /_watch/{wid} → m3u8
import re
import ssl
from urllib import request, parse

BASE = "https://gimytw.cc"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

CHANNEL = {"movie": "电影", "drama": "电视剧", "anime": "动漫", "variety": "综艺"}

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


def _watch_url(eps_slug):
    """eps 页里的 iframe 指向 /_watch/{id}，真正的 m3u8 在那儿"""
    page = _get("%s/eps/%s.html" % (BASE, eps_slug), ref=BASE + "/")
    m = re.search(r'<iframe[^>]+src="([^"]+)"', page)
    if not m:
        return ""
    u = m.group(1)
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/"):
        u = BASE + u
    return _get(u, ref="%s/eps/%s.html" % (BASE, eps_slug))


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": [{"type_id": k, "type_name": v} for k, v in CHANNEL.items()],
                "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + "/movie/", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        key = tid if tid in CHANNEL else "movie"
        url = "%s/%s/" % (BASE, key) if pg <= 1 else "%s/%s/?page=%d" % (BASE, key, pg)
        items = self._list(_get(url, ref=BASE + "/"))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="/voddetail2/(\d+)\.html"[^>]+title="([^"]*)"', html or ""):
            vid, nm = m.group(1), _clean(m.group(2))
            if vid in seen or not nm:
                continue
            seen.add(vid)
            block = (html or "")[max(0, m.start() - 200):m.start() + 500]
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
        html = _get("%s/voddetail2/%s.html" % (BASE, vid), ref=BASE + "/")
        if not html:
            return {"list": []}
        name = ""
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        if m:
            name = re.split(r"\s-\s", m.group(1).strip())[0].strip()
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', html)
        if m:
            pic = m.group(1)
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = BASE + pic
        desc = ""
        m = re.search(r'name="description"\s+content="([^"]*)"', html)
        if m:
            desc = _clean(m.group(1))[:800]

        eps = re.findall(r'/eps/(%s-[^"#]+?)\.html' % re.escape(vid), html)
        if not eps:
            eps = re.findall(r'/eps/([^"#]+?)\.html', html)
        if not eps:
            return {"list": []}
        uniq = []
        for e in eps:
            if e not in uniq:
                uniq.append(e)

        def label(e):
            tail = e.rsplit("-", 1)[-1]
            if tail.isdigit():
                return "第%s集" % tail
            t = tail.replace("zhong-zi", "中字").replace("qiang-xian-ban", "抢先版")
            return t or "正片"

        urls = "#".join("%s$%s" % (label(e), e) for e in uniq)
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "剧迷",
            "vod_play_url": urls,
        }]}

    def searchContent(self, key, quick, pg="1"):
        return {"list": self._list(_get("%s/search?q=%s" % (BASE, parse.quote(key)), ref=BASE + "/")),
                "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        page = _watch_url(str(id))
        m = re.findall(r'https?://[^"\'<> ]+\.m3u8[^"\'<> ]*', page)
        return {"parse": 0, "url": m[0] if m else "", "header": hdr}

    playContent = playerContent
