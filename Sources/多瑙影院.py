# coding=utf-8
# 硕TV py 源 · 多瑙影院 dnvod.org
# 列表/详情是服务端渲染，播放走 JSON：GET /vod_plays/{vod}/{ep}  -> video_plays[].play_data
import re
import json
import ssl
from urllib import request, parse

BASE = "https://dnvod.org"
# 站点常年换域名，这里列出见过的入口；当前域名挂了会自动往后试
DOMAINS = ["https://dnvod.org", "https://www.duonaovod.org", "https://www.duonaovod.com"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "movie", "type_name": "电影"},
    {"type_id": "tv", "type_name": "电视剧"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _raw(url, ref, timeout, limit):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9",
         "X-Requested-With": "XMLHttpRequest"}
    if ref:
        h["Referer"] = ref
    try:
        r = request.urlopen(request.Request(url, headers=h), timeout=timeout, context=CTX)
        return r.read(limit).decode("utf-8", "ignore")
    except Exception:
        return ""


def _switch():
    """当前域名打不开时，依次试备域名，成功就把全局 BASE 换过去"""
    global BASE
    for d in DOMAINS:
        if d == BASE:
            continue
        t = _raw(d + "/", d + "/", 14, 300000)
        if t and len(t) > 5000:
            BASE = d
            return True
    return False


def _get(url, ref=None, timeout=18, limit=900000):
    t = _raw(url, ref, timeout, limit)
    if t:
        return t
    old = BASE
    if _switch():
        return _raw(url.replace(old, BASE, 1), ref, timeout, limit) or ""
    return ""


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + "/movie/list/", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        kind = "tv" if str(tid) == "tv" else "movie"
        url = "%s/%s/list/?page=%d" % (BASE, kind, pg)
        items = self._list(_get(url, ref=BASE + "/"))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        pat = re.compile(
            r'<a href="/?(movie|tv)/detail/(\d+)"[^>]*>(.*?)</a>', re.S)
        for kind, vid, inner in pat.findall(html or ""):
            if vid in seen:
                continue
            nm = re.search(r'class="text-left text-truncate text-dark"[^>]*>(.*?)</div>', inner, re.S)
            if not nm:
                continue
            seen.add(vid)
            pic = re.search(r'<img[^>]+src="([^"]+)"', inner)
            if pic and pic.group(1).startswith("/"):
                pic_url = BASE + pic.group(1)
            else:
                pic_url = pic.group(1) if pic else ""
            yr = re.search(r'class="small text-truncate cate"[^>]*>(.*?)</div>', inner, re.S)
            out.append({"vod_id": "%s|%s" % (kind, vid),
                        "vod_name": _clean(nm.group(1)),
                        "vod_pic": pic_url,
                        "vod_remarks": _clean(yr.group(1)) if yr else ""})
        return out

    def detailContent(self, array):
        raw = str(array[0] if isinstance(array, list) else array)
        if "|" in raw:
            kind, vid = raw.split("|", 1)
        else:
            kind, vid = "", raw
        # 同一 id 可能挂在 /movie/ /tv/ /show/ 三种详情路径下，逐个试
        cands = []
        if kind:
            cands.append(kind)
        for k in ("show", "tv", "movie", "doc", "anime"):
            if k not in cands:
                cands.append(k)
        html = ""
        for k in cands:
            t = _get("%s/%s/detail/%s" % (BASE, k, vid), ref=BASE + "/")
            if t and ("/play/%s-" % vid) in t:
                html, kind = t, k
                break
            if t and not html:
                html, kind = t, k
        if not html:
            return {"list": []}

        name = ""
        m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S) or re.search(r"<title>([^<]+)", html)
        if m:
            name = _clean(m.group(1)).split(" - ")[0]
        pic = ""
        m = re.search(r'<img[^>]+src="(/vod-img[^"]+)"', html)
        if m:
            pic = BASE + m.group(1)
        desc = ""
        m = re.search(r'class="[^"]*description[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))[:800]

        # 集标识可能是 ep26 / 20261101 / m（m 多为预告片）
        eps, teasers = [], []
        for m0 in re.finditer(r'href="/play/%s-([a-z0-9]+)(?:#[^"]*)?"' % re.escape(vid), html):
            ep = m0.group(1)
            tail = html[m0.start():m0.start() + 260]
            if "预告" in tail or "花絮" in tail:
                if ep not in teasers:
                    teasers.append(ep)
                continue
            if ep not in eps:
                eps.append(ep)
        # 按集号排序：ep1..epN 或日期串
        def keyf(x):
            m2 = re.match(r"ep(\d+)$", x)
            return (0, int(m2.group(1))) if m2 else (1, x)
        eps = sorted(set(eps), key=keyf)
        teaser_only = False
        if not eps and teasers:
            # 新片常只有预告片，直接返回预告，避免壳子里点进去一片空白
            eps = [teasers[0]]
            teaser_only = True
        if not eps:
            return {"list": []}

        def label(x):
            if teaser_only:
                return "预告片"
            m2 = re.match(r"ep(\d+)$", x)
            return "第%s集" % m2.group(1) if m2 else x

        # 该站一集里常有十几条 play_data（不同 CDN 镜像），全部展开成独立线路
        first = eps[0]
        txt = _get("%s/vod_plays/%s/%s" % (BASE, parse.quote(vid), parse.quote(first)),
                   ref="%s/play/%s-%s" % (BASE, vid, first))
        nline = 1
        try:
            nline = max(1, len(json.loads(txt).get("video_plays") or []))
        except Exception:
            nline = 1
        nline = min(nline, 12)  # 多的截到 12 条，避免壳子里线路爆炸
        froms, groups = [], []
        for k in range(nline):
            froms.append("多瑙线路%d" % (k + 1))
            groups.append("#".join("%s$%s|%s|%d" % (label(e), vid, e, k) for e in eps))
        return {"list": [{
            "vod_id": raw, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(groups),
        }]}

    def searchContent(self, key, quick, pg="1"):
        # 2026-12 站方搜索表单参数由 wd 改为 q，且结果页卡片布局与列表页不同
        html = _get("%s/search?q=%s" % (BASE, parse.quote(key)), ref=BASE + "/")
        return {"list": self._slist(html), "page": int(pg or 1)}

    def _slist(self, html):
        out, seen = [], set()
        pat = re.compile(
            r'<a href="/(movie|tv|show|doc|anime)/detail/(\d+)"[^>]*>\s*'
            r'<div class="text-left text-truncate text-dark"[^>]*>(.*?)</div>\s*'
            r'<div class="text-left text-truncate text-secondary small"[^>]*>(.*?)</div>', re.S)
        for kind, vid, nm, meta in pat.findall(html or ""):
            if vid in seen:
                continue
            seen.add(vid)
            out.append({"vod_id": "%s|%s" % (kind, vid), "vod_name": _clean(nm),
                        "vod_pic": "", "vod_remarks": _clean(meta)})
        return out

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("|")
        if len(parts) < 2:
            return {"parse": 0, "url": "", "header": hdr}
        vid, ep = parts[0], parts[1]
        idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        url = "%s/vod_plays/%s/%s" % (BASE, parse.quote(vid), parse.quote(ep))
        txt = _get(url, ref="%s/play/%s-%s" % (BASE, vid, ep))
        try:
            lst = [v.get("play_data") for v in (json.loads(txt).get("video_plays") or [])
                   if v.get("play_data")]
            if lst:
                return {"parse": 0, "url": lst[idx] if idx < len(lst) else lst[0], "header": hdr}
        except Exception:
            pass
        return {"parse": 0, "url": "", "header": hdr}

    playContent = playerContent
