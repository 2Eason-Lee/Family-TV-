# coding=utf-8
# 硕TV py 源 · 柠檬影视（m.ydfdj.com）
# 适配 TVBox 系 py 源（Spider 类），无第三方依赖
import re
import ssl
from urllib import request, parse

BASE = "https://m.ydfdj.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "24", "type_name": "动画片"},
    {"type_id": "29", "type_name": "国产动漫"},
    {"type_id": "30", "type_name": "日韩动漫"},
    {"type_id": "31", "type_name": "欧美动漫"},
]


def _get(url, ref=None, timeout=16):
    h = {"User-Agent": UA, "Accept": "text/html,*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    # 站点是手机域名，网络抖动时容易超时，重试两次 + 备域名兜底
    for attempt in range(3):
        u = url
        if attempt == 2:
            u = url.replace("https://m.ydfdj.com", "https://www.ydfdj.com")
        try:
            with request.urlopen(request.Request(u, headers=h), timeout=timeout, context=ctx) as r:
                raw = r.read()
                charset = "utf-8"
                ct = r.headers.get("Content-Type", "")
                m = re.search(r"charset=([a-zA-Z0-9-]+)", ct)
                if m:
                    charset = m.group(1)
                try:
                    return raw.decode(charset, "ignore")
                except Exception:
                    return raw.decode("utf-8", "ignore")
        except Exception:
            continue
    return ""


# ---- ppqrrs 系列 CDN 的 443 端口会间歇返回 503，探一下不通就回退 http ----
def _probe(u, timeout=10):
    try:
        req = request.Request(u, headers={"User-Agent": UA, "Range": "bytes=0-15"})
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        op = request.build_opener(request.ProxyHandler({}), request.HTTPSHandler(context=ctx))
        r = op.open(req, timeout=timeout)
        head = r.read(16)
        return getattr(r, "status", 200) in (200, 206) and head.startswith(b"#EXT")
    except Exception:
        return False


_HTTP_PREFER_HOSTS = (".ppqrrs.com", ".gghhij.com")


def _cdn_fix(u):
    # ppqrrs / gghhij 系列 443 端口长期 503、80 端口正常，优先给 http，探不通再退回原址
    if u.startswith("https://") and any(h in u for h in _HTTP_PREFER_HOSTS):
        alt = "http://" + u[len("https://"):]
        if _probe(alt):
            return alt
        if _probe(u):
            return u
        return alt
    return u


MAX_ITER = 10000


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._parse_list(_get(BASE + "/type/1.html"), 1)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = "%s/type/%s.html" % (BASE, tid) if pg == 1 else "%s/type/%s-%d.html" % (BASE, tid, pg)
        items = self._parse_list(_get(url, ref=BASE), pg, tid)
        return {
            "list": items,
            "page": pg,
            "pagecount": 1 if items else pg,
            "limit": len(items),
            "total": 99999,
        }

    def _parse_list(self, html, pg=1, tid=""):
        """把页面上所有带标题的 /det/ 卡片都收进来（原来只认一种属性顺序，漏掉大半）"""
        out, seen = [], set()
        for m in re.finditer(r'<a\s[^>]*href="/det/(\d+)\.html"[^>]*>', html or ""):
            vid = m.group(1)
            if vid in seen:
                continue
            tag = m.group(0)
            t = re.search(r'title="([^"]*)"', tag)
            if not t or not t.group(1).strip():
                continue
            seen.add(vid)
            pic = re.search(r'(?:data-original|data-src|src)="([^"]+)"', tag)
            pic_url = pic.group(1) if pic else ""
            if pic_url.startswith("//"):
                pic_url = "https:" + pic_url
            elif pic_url.startswith("/"):
                pic_url = BASE + pic_url
            # 卡片尾部常跟 <span class="pic-text">更新至X集</span>
            tail = (html or "")[m.end():m.end() + 400]
            rem = re.search(r'<span class="[^"]*(?:pic-text|text-muted pull-right)[^"]*"[^>]*>(.*?)</span>', tail, re.S)
            out.append({
                "vod_id": vid,
                "vod_name": _clean(t.group(1)),
                "vod_pic": pic_url,
                "vod_remarks": _clean(rem.group(1)) if rem else "",
            })
        return out

    def detailContent(self, array):
        vid = array[0] if isinstance(array, list) else array
        vid = str(vid)
        url = "%s/det/%s.html" % (BASE, vid)
        html = _get(url, ref=BASE)
        name = _clean(re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)[0]) if re.findall(
            r"<h1[^>]*>(.*?)</h1>", html, re.S) else ""
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|src)="(http[^"]+)"', html)
        if m:
            pic = m.group(1)
        desc = ""
        m = re.search(r'<div class="stui-content__desc[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if m:
            desc = _clean(m.group(1))

        # 按线路分组：/play/{id}/{sid}-{nid}.html
        sids = {}
        pat = re.compile(r'href="/play/%s/(\d+)-(\d+)\.html"[^>]*>(.*?)</a>' % re.escape(vid), re.S)
        for sid, nid, txt in pat.findall(html):
            label = _clean(txt) or ("第%d集" % (int(nid) + 1))
            sids.setdefault(sid, []).append((int(nid), label, "/play/%s/%s-%s.html" % (vid, sid, nid)))
        if not sids:
            return {"list": []}

        froms, urls = [], []
        for sid in sorted(sids.keys(), key=lambda x: int(x)):
            eps = sorted(sids[sid], key=lambda x: x[0])
            froms.append("柠檬线路%s" % sid)
            urls.append("#".join("%s$%s" % (e[1], e[2]) for e in eps))

        return {"list": [{
            "vod_id": vid,
            "vod_name": name or ("柠檬-%s" % vid),
            "vod_pic": pic,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        k = parse.quote(key)
        html = _get("%s/search/%s-------------.html" % (BASE, k), ref=BASE)
        return {"list": self._parse_list(html), "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        url = id if id.startswith("http") else BASE + id
        html = _get(url, ref=BASE)
        i = html.find("var player_aaaa=")
        if i >= 0:
            s = html[i + len("var player_aaaa="):]
            import json as _json
            try:
                j, _ = _json.JSONDecoder().raw_decode(s)
                u = j.get("url", "")
                if u:
                    return {"parse": 0, "url": _cdn_fix(u),
                            "header": {"User-Agent": UA, "Referer": BASE}}
            except Exception:
                pass
        m = re.search(r'(https?://[^"\'<> ]+\.m3u8)', html)
        if m:
            return {"parse": 0, "url": _cdn_fix(m.group(1)),
                    "header": {"User-Agent": UA, "Referer": BASE}}
        return {"parse": 0, "url": "", "header": {"User-Agent": UA, "Referer": BASE}}

    # 兼容另一套命名
    playContent = playerContent
