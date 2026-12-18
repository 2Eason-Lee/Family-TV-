# coding=utf-8
# 七五网（pkavi.com）py 源 —— 苹果CMS v10，播放页 player_aaaa 直出 m3u8
# 特点：分类/详情走 HTML，列表可走 /index.php/ajax/data 的 JSON 接口（更快更稳）
# 注意：站点已关闭搜索（/vs/ 走“系统安全验证”、ajax suggest 403），所以 searchContent 返回空
import re
import json
import ssl
from urllib import request, parse

BASE = "https://www.pkavi.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

PATH_CAT = "/vt/%s.html"           # 分类首页（分类 id 用站点导航里的数字，如 1=电影 2=剧集）
PATH_DETAIL = "/mv/%s.html"        # 详情
PATH_PLAY = "/py/%s-%s-%s.html"    # 播放：id-线路-集数
PATH_DATA = "/index.php/ajax/data?mid=1&tid=%s&limit=20&page=%d"   # JSON 列表接口

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _get(url, ref=None, timeout=18, limit=1200000):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    try:
        r = request.urlopen(request.Request(url, headers=h), timeout=timeout, context=CTX)
        return r.read(limit).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _player_url(pg):
    """解 player_aaaa：encrypt=0 直出；1=百分号编码；2=base64(百分号编码)"""
    i = pg.find("player_aaaa")
    if i < 0:
        return ""
    s = pg[i + len("player_aaaa"):]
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
        j = json.loads(s[:end])
    except Exception:
        return ""
    u = j.get("url") or ""
    if not u:
        return ""
    enc = j.get("encrypt")
    if enc in (1, 2):
        u = parse.unquote(u)
        if enc == 2:
            import base64
            try:
                u = base64.b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", "ignore")
            except Exception:
                pass
        u = parse.unquote(u)
    return u


class Spider(object):
    def init(self, extend=""):
        pass

    # ---------- 分类 ----------
    def _classes(self):
        html = _get(BASE + "/", ref=BASE + "/")
        out = []
        for tid, nm in re.findall(r'href="/vt/(\d+)\.html"[^>]*>(?:<[^>]+>)*([^<]{2,8})<', html):
            nm = _clean(nm)
            if not nm or nm in ("更多", "短剧"):   # 短剧不在本包口味内，直接不显示
                continue
            if not any(c["type_id"] == tid for c in out):
                out.append({"type_id": tid, "type_name": nm})
        return out[:10] or [{"type_id": "1", "type_name": "电影"},
                            {"type_id": "2", "type_name": "剧集"},
                            {"type_id": "3", "type_name": "综艺"},
                            {"type_id": "4", "type_name": "动漫"}]

    def homeContent(self, filter):
        return {"class": self._classes(), "filters": {}}

    def homeVideoContent(self):
        return {"list": self._json_list("1", 1) or self._html_list(_get(BASE + "/", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        items = self._json_list(str(tid), pg)
        if not items:
            items = self._html_list(_get(BASE + PATH_CAT % tid, ref=BASE + "/"))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _json_list(self, tid, pg):
        txt = _get(BASE + PATH_DATA % (tid, pg), ref=BASE + "/")
        try:
            j = json.loads(txt)
        except Exception:
            return []
        out, seen = [], set()
        for it in (j.get("list") or []):
            vid = str(it.get("vod_id") or "")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            pic = it.get("vod_pic") or ""
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = BASE + pic
            out.append({"vod_id": vid, "vod_name": it.get("vod_name") or "",
                        "vod_pic": pic, "vod_remarks": _clean(it.get("vod_remarks"))})
        return out

    def _html_list(self, html):
        out, seen = [], set()
        for m in re.finditer(r'href="/mv/(\d+)\.html"', html or ""):
            vid = m.group(1)
            if vid in seen:
                continue
            block = (html or "")[m.start():m.start() + 500]
            nm = re.search(r'<h[23][^>]*>\s*<a[^>]*>([^<]+)</a>', block) or \
                re.search(r'title="([^"]+)"', block) or \
                re.search(r'alt="([^"]+)"', block)
            if not nm:
                continue
            seen.add(vid)
            pic = re.search(r'(?:data-original|data-src|src)="([^"]+)"', block)
            pic_url = pic.group(1) if pic else ""
            if pic_url.startswith("//"):
                pic_url = "https:" + pic_url
            elif pic_url.startswith("/"):
                pic_url = BASE + pic_url
            out.append({"vod_id": vid, "vod_name": _clean(nm.group(1)),
                        "vod_pic": pic_url, "vod_remarks": ""})
        return out

    # ---------- 详情 ----------
    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        html = _get(BASE + PATH_DETAIL % vid, ref=BASE + "/")
        if not html:
            return {"list": []}
        name, year = "", ""
        m = re.search(r"<h1>([\s\S]{0,100}?)</h1>", html)
        if m:
            name = _clean(m.group(1))
            my = re.search(r"\((\d{4})\)", name)
            if my:
                year = my.group(1)
            name = re.sub(r"\(\d{4}\)", "", name).strip()
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', html)
        if m:
            pic = m.group(1)
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = BASE + pic
        desc = ""
        m = re.search(r'<div[^>]+class="[^"]*(?:desc|content|introduce)[^"]*"[^>]*>([\s\S]{10,2000}?)</div>', html)
        if m:
            desc = _clean(m.group(1))[:800]

        # 线路 -> 集数
        eps = {}
        for sid, nid, label in re.findall(
                r'<a[^>]+href="/py/%s-(\d+)-(\d+)\.html"[^>]*>([\s\S]{0,40}?)</a>' % re.escape(vid), html):
            eps.setdefault(int(sid), {})[int(nid)] = _clean(label) or ("第%s集" % nid)
        if not eps:
            return {"list": []}
        froms, urls = [], []
        for sid in sorted(eps.keys()):
            froms.append("线路%d" % sid)
            urls.append("#".join("%s$%s-%d-%d" % (eps[sid][n], vid, sid, n)
                                 for n in sorted(eps[sid].keys())))
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": year, "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    # ---------- 搜索：站点已关闭（有安全验证），返回空 ----------
    def searchContent(self, key, quick, pg="1"):
        return {"list": [], "page": int(pg or 1)}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("-")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": hdr}
        pg = _get(BASE + PATH_PLAY % tuple(parts), ref=BASE + "/")
        return {"parse": 0, "url": _player_url(pg), "header": hdr}

    playContent = playerContent
