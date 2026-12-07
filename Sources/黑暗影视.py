# coding=utf-8
# 硕TV py 源 · 黑夜影院 darkvod.com
# macCMS 二次开发（myui 风格），播放页直接带 player_aaaa，encrypt=0 时 url 即真实地址
import re
import json
import ssl
from urllib import request, parse

BASE = "https://darkvod.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "dianying", "type_name": "电影"},
    {"type_id": "lianxuju", "type_name": "连续剧"},
    {"type_id": "dongman", "type_name": "动漫"},
    {"type_id": "zongyi", "type_name": "综艺"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _get(url, ref=None, timeout=18, limit=900000):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    try:
        r = request.urlopen(request.Request(url, headers=h), timeout=timeout, context=CTX)
        return r.read(limit).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _player_url(pg):
    i = pg.find("player_aaaa")
    if i < 0:
        return ""
    s = pg[i + len("player_aaaa"):]
    s = s[s.find("{"):]
    depth = 0
    end = None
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

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + "/video/dianying/", ref=BASE + "/"), "dianying")}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        slug = tid if tid in [c["type_id"] for c in CLASS] else "dianying"
        if pg == 1:
            url = "%s/video/%s/" % (BASE, slug)
        else:
            url = "%s/video/%s/page/%d/" % (BASE, slug, pg)
        items = self._list(_get(url, ref=BASE + "/"), slug)
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html, slug=""):
        out, seen = [], set()
        pat = re.compile(r'<a[^>]+href="/([a-z]+)/(\d+)/"[^>]*(?:title="([^"]*)")?[^>]*>', re.S)
        for m in re.finditer(r'<a[^>]+href="/([a-z]+)/(\d+)/"[^>]*>', html or ""):
            kind, vid = m.group(1), m.group(2)
            if vid in seen:
                continue
            block = (html or "")[m.start():m.end() + 400]
            nm = re.search(r'title="([^"]+)"', block[:m.end() - m.start() + 10])
            if not nm:
                continue
            seen.add(vid)
            pic = re.search(r'(?:data-original|data-src|src)="([^"]+)"', block)
            pic_url = pic.group(1) if pic else ""
            if pic_url.startswith("/"):
                pic_url = BASE + pic_url
            rem = re.search(r'<span class="[^"]*pic-text[^"]*"[^>]*>(.*?)</span>', block, re.S)
            out.append({"vod_id": "%s|%s" % (kind, vid),
                        "vod_name": _clean(nm.group(1)),
                        "vod_pic": pic_url,
                        "vod_remarks": _clean(rem.group(1)) if rem else ""})
        return out

    def detailContent(self, array):
        raw = str(array[0] if isinstance(array, list) else array)
        kind, vid = raw.split("|", 1) if "|" in raw else ("dianying", raw)
        url = "%s/%s/%s/" % (BASE, kind, vid)
        html = _get(url, ref=BASE + "/")
        if not html:
            for k in [c["type_id"] for c in CLASS]:
                html = _get("%s/%s/%s/" % (BASE, k, vid), ref=BASE + "/")
                if html:
                    kind = k
                    break
        if not html:
            return {"list": []}

        name = ""
        m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S) or re.search(r"<title>([^<]+)", html)
        if m:
            name = _clean(m.group(1)).split(" - ")[0]
        for _s in ("在线观看","免费观看","高清在线","在线播放","完整版"):
            name = name.replace(_s, "")
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|src)="(/upload/[^"]+)"', html)
        if m:
            pic = BASE + m.group(1)
        desc = ""
        m = re.search(r'class="[^"]*(?:data-content|desc)[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))[:800]

        sids = {}
        for sid, n in re.findall(r'/dyplay/%s-(\d+)-(\d+)/' % re.escape(vid), html):
            sids.setdefault(int(sid), set()).add(int(n))
        if not sids:
            # 这条记录站上没挂播放源（下架 / 只有预告）。
            # 退一步：按片名在站内搜一遍，取第一个有播放源的同类片
            alt = self._fallback(name, vid)
            if alt:
                return {"list": [alt]}
            return {"list": []}
        froms, urls = [], []
        for sid in sorted(sids.keys()):
            nums = sorted(sids[sid])
            froms.append("线路%d" % sid)
            urls.append("#".join("第%d集$%s|%d|%d" % (n, vid, sid, n) for n in nums))
        return {"list": [{
            "vod_id": raw, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}


    def _fallback(self, name, bad_vid):
        """详情页没有播放源时，按片名搜同站，返回第一个有线路的结果"""
        kw = re.sub(r"(第.+?季|\d{4}|HD|高清|国语|粤语|完结|全集)", "", name or "").strip()
        if not kw:
            return None
        html = _get("%s/tag/?wd=%s" % (BASE, parse.quote(kw)), ref=BASE + "/")
        cands = [x for x in self._list(html) if x["vod_id"].split("|")[-1] != bad_vid][:4]
        for c in cands:
            kind, vid2 = c["vod_id"].split("|", 1)
            t = _get("%s/%s/%s/" % (BASE, kind, vid2), ref=BASE + "/")
            sid2 = {}
            for sid, n in re.findall(r'/dyplay/%s-(\d+)-(\d+)/' % re.escape(vid2), t):
                sid2.setdefault(int(sid), set()).add(int(n))
            if not sid2:
                continue
            nm = ""
            m = re.search(r'<h1[^>]*>(.*?)</h1>', t, re.S)
            if m:
                nm = _clean(m.group(1)).split(" - ")[0]
            froms, urls = [], []
            for sid in sorted(sid2.keys()):
                nums = sorted(sid2[sid])
                froms.append("线路%d" % sid)
                urls.append("#".join("第%d集$%s|%d|%d" % (n, vid2, sid, n) for n in nums))
            pic = c.get("vod_pic", "")
            return {"vod_id": c["vod_id"], "vod_name": nm or c["vod_name"], "vod_pic": pic,
                    "vod_year": "", "vod_area": "", "vod_remarks": c.get("vod_remarks", ""),
                    "vod_content": "（原记录无播放源，已匹配到同名可用条目）",
                    "vod_play_from": "$$$".join(froms),
                    "vod_play_url": "$$$".join(urls)}
        return None

    def searchContent(self, key, quick, pg="1"):
        html = _get("%s/tag/?wd=%s" % (BASE, parse.quote(key)), ref=BASE + "/")
        return {"list": self._list(html), "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("|")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": hdr}
        vid, sid, n = parts
        page = _get("%s/dyplay/%s-%s-%s/" % (BASE, vid, sid, n), ref=BASE + "/")
        return {"parse": 0, "url": _player_url(page), "header": hdr}

    playContent = playerContent
