# coding=utf-8
# 独播库 dbku.tv —— myui 主题 macCMS，播放页用 player_data（encrypt=2）
# 分类：/vodtype/{tid}.html   详情：/voddetail/{id}.html   播放：/vodplay/{id}-{sid}-{n}.html
# 注意：站点对无 Cookie 的请求会返回空页面，必须用带 CookieJar 的 opener
import re
import json
import ssl
import base64
import http.cookiejar
from urllib import request, parse

BASE = "https://www.dbku.tv"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "13", "type_name": "陆剧"},
    {"type_id": "14", "type_name": "台剧泰剧"},
    {"type_id": "15", "type_name": "韩剧日剧"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
CJ = http.cookiejar.CookieJar()
OP = request.build_opener(request.HTTPSHandler(context=CTX), request.HTTPCookieProcessor(CJ))


def _get(url, ref=None, timeout=18):
    h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*",
         "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    try:
        r = OP.open(request.Request(url, headers=h), timeout=timeout)
        return r.read(700000).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _pic(p, ref):
    if not p:
        return ""
    if p.startswith("//"):
        return "https:" + p
    if p.startswith("/"):
        return BASE + p
    return p


def _parse_list(html):
    out, seen = [], set()
    for m in re.finditer(r'<a[^>]+href="/voddetail/(\d+)\.html"[^>]*>(.*?)</a>', html or "", re.S):
        vid = m.group(1)
        if vid in seen:
            continue
        block = (html or "")[m.start():m.start() + 900]
        nm = (re.search(r'title="([^"]+)"', block)
              or re.search(r'alt="([^"]+)"', block))
        if not nm:
            continue
        name = _clean(nm.group(1))
        if not name:
            continue
        seen.add(vid)
        pic = re.search(r'(?:data-original|data-src|src)="([^"]+)"', block)
        rem = re.search(r'<span class="[^"]*(?:pic-text|remarks)[^"]*"[^>]*>(.*?)</span>', block, re.S)
        out.append({"vod_id": vid, "vod_name": name,
                    "vod_pic": _pic(pic.group(1) if pic else "", BASE),
                    "vod_remarks": _clean(rem.group(1)) if rem else ""})
    return out


def _player_url(pg):
    """player_data: {"encrypt":2,"url":base64} → 真实 m3u8"""
    i = pg.find("var player_data")
    if i < 0:
        i = pg.find("player_data")
    if i < 0:
        return ""
    s = pg[i:]
    s = s[s.find("{"):]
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
        j = json.loads(s[:end].replace("'", '"'))
    except Exception:
        m = re.search(r'"url":"([^"]+)"', s[:end])
        j = {"url": m.group(1)} if m else {}
    u = j.get("url") or ""
    if not u:
        return ""
    enc = j.get("encrypt")
    if enc in (1, 2):
        if enc == 2:
            try:
                u = base64.b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", "ignore")
            except Exception:
                return ""
        u = parse.unquote(u)
    return u


class Spider(object):
    def init(self, extend=""):
        _get(BASE + "/", ref=BASE + "/")

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": _parse_list(_get(BASE + "/", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        html = _get("%s/vodtype/%s.html" % (BASE, tid), ref=BASE + "/")
        items = _parse_list(html)
        return {"list": items, "page": pg,
                "pagecount": 1, "limit": len(items), "total": len(items)}

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        html = _get("%s/voddetail/%s.html" % (BASE, vid), ref=BASE + "/")
        if not html:
            return {"list": []}
        name = ""
        m = re.search(r"<title>([^<]+)", html)
        if m:
            name = m.group(1).strip().split("_")[0]
            for _s in ("线上看", "在线观看", "免费观看", "高清在线"):
                name = name.replace(_s, "")
            name = name.split(" - ")[0].split("-独播库")[0].strip(" -")
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', html)
        if m:
            pic = _pic(m.group(1), BASE)
        desc = ""
        m = re.search(r'class="[^"]*(?:desc|content|blurb)[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))[:600]

        sids = {}
        for sid, n in re.findall(r"/vodplay/%s-(\d+)-(\d+)\.html" % re.escape(vid), html):
            sids.setdefault(int(sid), set()).add(int(n))
        if not sids:
            return {"list": []}
        froms, urls = [], []
        for sid in sorted(sids.keys()):
            nums = sorted(sids[sid])
            froms.append("独播线路%d" % sid)
            urls.append("#".join("第%d集$%s-%d-%d" % (n, vid, sid, n) for n in nums))
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        """站点搜索接口被关（suggest 返回空、vodsearch 无结果），
        改为扫描 4 个主分类页做本地匹配，够壳子用就好"""
        out, seen = [], set()
        for tid in ("1", "2", "3", "4", "13", "14", "15"):
            for it in _parse_list(_get("%s/vodtype/%s.html" % (BASE, tid), ref=BASE + "/")):
                if key in it["vod_name"] and it["vod_id"] not in seen:
                    seen.add(it["vod_id"])
                    out.append(it)
        return {"list": out, "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("-")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": hdr}
        pg = _get(BASE + "/vodplay/%s-%s-%s.html" % tuple(parts),
                  ref="%s/voddetail/%s.html" % (BASE, parts[0]))
        u = _player_url(pg)
        if u and not u.startswith("http"):
            u = _pic(u, BASE)
        return {"parse": 0, "url": u, "header": hdr}

    playContent = playerContent
