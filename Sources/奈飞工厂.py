# coding=utf-8
# 硕TV py 源 · 奈飞工厂 netflixgc.com
# 站点是 macCMS + dsn2 主题：
#   列表        POST /index.php/ds_api/vod   （GET 会被主题作者挡掉，必须 POST）
#   详情        GET  /voddetail/{id}.html
#   播放        GET  /vodplay/{id}-{sid}-{n}.html  -> var player_aaaa
#   播放地址    player_aaaa.url，encrypt=2 时 = base64(urllib 编码过的 url)
#   搜索        GET  /vodsearch/{kw}-------------.html
import re
import json
import ssl
import base64
from urllib import request, parse

BASE = "https://www.netflixgc.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "连续剧"},
    {"type_id": "3", "type_name": "动漫"},
    {"type_id": "23", "type_name": "综艺"},
    {"type_id": "24", "type_name": "纪录片"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def _req(url, data=None, ref=None, timeout=18, limit=900000):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9",
         "X-Requested-With": "XMLHttpRequest"}
    if ref:
        h["Referer"] = ref
    body = None
    if data is not None:
        body = parse.urlencode(data).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
    try:
        r = request.urlopen(request.Request(url, data=body, headers=h), timeout=timeout, context=CTX)
        return r.read(limit).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    if isinstance(s, (list, tuple)):
        s = s[0] if s else ""
    if not isinstance(s, str):
        s = "" if s is None else str(s)
    return re.sub(r"<[^>]+>", "", s).strip()


def _decode_player(pg):
    """从播放页取 player_aaaa 并解出真实地址"""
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
    raw = s[:end]
    try:
        j = json.loads(raw)
    except Exception:
        # 该站把 player_aaaa 塞进另一层 JSON 字符串里，引号是转义过的
        try:
            j = json.loads(raw.replace('\\"', '"').replace('\\/', '/'))
        except Exception:
            return ""
    u = j.get("url") or ""
    enc = j.get("encrypt")
    if not u:
        return ""
    if enc in (1, 2):
        # encrypt=2: base64(百分号编码的url)；encrypt=1 时通常是直接百分号编码
        if enc == 2:
            try:
                u = base64.b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", "ignore")
            except Exception:
                pass
        for _ in range(3):
            nu = parse.unquote(u)
            if nu == u:
                break
            u = nu
    return u


_WSY_NODES = ("v12", "v11", "v9")


def _probe_m3u8(u, timeout=6):
    try:
        req = request.Request(u, headers={"User-Agent": UA, "Range": "bytes=0-15"})
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        op = request.build_opener(request.ProxyHandler({}), request.HTTPSHandler(context=ctx))
        r = op.open(req, timeout=timeout)
        return getattr(r, "status", 200) in (200, 206) and r.read(16).startswith(b"#EXT")
    except Exception:
        return False


def _hls_fix(u, timeout=6):
    """wsyzym3u8 各节点 503 交替出现，探不通就换同路径的其它节点"""
    u = str(u or "")
    if not u.startswith("https://"):
        return u
    host = parse.urlsplit(u).netloc
    m = re.match(r"^(v\d+)\.(wsyzym3u8\.com)$", host)
    if not m:
        return u
    if _probe_m3u8(u, timeout):
        return u
    rest = u.split("://", 1)[1].split("/", 1)[1]
    for c in _WSY_NODES:
        cand = "https://%s.%s/%s" % (c, m.group(2), rest)
        if _probe_m3u8(cand, 4):
            return cand
    return u


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        # 注意：这里必须直接返回列表，不能把 list 再丢给 _list（否则 re.findall 收到 list 会抛
        # TypeError: expected string or bytes-like object, got 'list'）
        return {"list": self.categoryContent("1", 1, False, {}).get("list", [])}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        data = {
            "type": str(tid), "class": "", "area": "", "year": "", "lang": "",
            "version": "", "state": "", "letter": "", "time": "", "level": "0",
            "weekday": "", "by": "time", "page": str(pg), "limit": "40",
        }
        txt = _req(BASE + "/index.php/ds_api/vod", data=data,
                   ref="%s/vodshow/%s-----------.html" % (BASE, tid))
        items = []
        try:
            j = json.loads(txt)
            for v in (j.get("list") or []):
                items.append({
                    "vod_id": str(v.get("vod_id")),
                    "vod_name": _clean(v.get("vod_name")),
                    "vod_pic": v.get("vod_pic") or "",
                    "vod_remarks": _clean(v.get("vod_remarks")),
                })
            pc = int(j.get("pagecount") or 1)
        except Exception:
            pc = pg
        return {"list": items, "page": pg, "pagecount": pc,
                "limit": 40, "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        for m in re.finditer(r'<a[^>]+href="/voddetail/(\d+)\.html"[^>]*>(.*?)</a>', html or "", re.S):
            vid, inner = m.group(1), m.group(2)
            if vid in seen:
                continue
            nm = (re.search(r'<h[23][^>]*>(.*?)</h[23]>', inner, re.S)
                  or re.search(r'title="([^"]+)"', inner)
                  or re.search(r'alt="([^"]+)"', inner))
            if not nm:
                continue
            seen.add(vid)
            # 封面常在链接的兄弟节点里，取链接前后一段窗口找
            win = (html or "")[max(0, m.start() - 700):m.end() + 400]
            pic = re.search(r'(?:data-src|data-original|src)="((?:https?:)?//[^"]+)"', win)
            rem = re.search(r'<span class="slide-info-remarks[^"]*"[^>]*>(.*?)</span>', win, re.S)
            out.append({"vod_id": vid, "vod_name": _clean(nm.group(1)),
                        "vod_pic": pic.group(1) if pic else "",
                        "vod_remarks": _clean(rem.group(1)) if rem else ""})
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        url = "%s/voddetail/%s.html" % (BASE, vid)
        html = _req(url, ref=BASE + "/")
        if not html:
            return {"list": []}
        # 该站把播放链接写成 \/vodplay\/... 这种转义形式，先还原再解析
        html = html.replace("\\/", "/")

        name = ""
        m = re.search(r"<title>([^<-]+)", html)
        if m:
            name = m.group(1).strip().split("_")[0]
        pic = ""
        m = re.search(r'<img[^>]+src="(https?://img[^"]+)"', html)
        if m:
            pic = m.group(1)
        desc = ""
        m = re.search(r'data-blurb="([^"]+)"', html) or re.search(r'"vod_blurb"\s*:\s*"([^"]+)"', html)
        if m:
            desc = m.group(1)

        # 按 sid 归集剧集
        eps = {}
        for sid, n in re.findall(r'/vodplay/%s-(\d+)-(\d+)\.html' % re.escape(vid), html):
            eps.setdefault(sid, set()).add(int(n))
        if not eps:
            return {"list": []}
        sids = sorted(eps.keys(), key=lambda x: int(x))
        # 该站有「解析型」线路（蓝光-1/NBY 等），播放页只给 NBY-xxxx 的加密 token，
        # 真正地址要靠站方 mplayer.nfgc.net 解析，壳子拿不到直链。
        # 这里逐条探第一集：解不出 http 地址的线路直接不暴露，避免用户点进去播不了。
        if len(sids) > 1:
            good, probe_fail = [], False
            for sid in sids:
                n0 = sorted(eps[sid])[0]
                pg = _req("%s/vodplay/%s-%s-%s.html" % (BASE, vid, sid, n0),
                          ref="%s/voddetail/%s.html" % (BASE, vid))
                if not pg:
                    probe_fail = True
                    continue
                if str(_decode_player(pg)).startswith("http"):
                    good.append(sid)
            if probe_fail:
                good = sids          # 站点整体抖动时不做过滤
            if good:
                sids = good
        if not sids:
            alt = self._fallback(name, vid)
            if alt:
                return {"list": [alt]}
            return {"list": []}
        froms, urls = [], []
        for sid in sids:
            nums = sorted(eps[sid])
            froms.append("线路%s" % sid)
            urls.append("#".join(
                "第%d集$%s|%s|%d" % (n, vid, sid, n) for n in nums))
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}


    def _fallback(self, name, bad_vid):
        """本片在站上没有播放源时，按片名搜同类条目，取第一个能播的"""
        kw = re.sub(r"(第.+?季|\d{4}|高清|国语|粤语|全集)", "", name or "").strip()
        if not kw:
            return None
        html = _req("%s/vodsearch/%s-------------.html" % (BASE, parse.quote(kw)),
                    ref=BASE + "/")
        cands = [x for x in self._list(html) if x["vod_id"] != bad_vid][:4]
        for c in cands:
            vid2 = c["vod_id"]
            t = _req("%s/voddetail/%s.html" % (BASE, vid2), ref=BASE + "/")
            e2 = {}
            for sid, n in re.findall(r'/vodplay/%s-(\d+)-(\d+)\.html' % re.escape(vid2), t):
                e2.setdefault(sid, set()).add(int(n))
            if not e2:
                continue
            froms, urls = [], []
            for sid in sorted(e2.keys(), key=lambda x: int(x)):
                nums = sorted(e2[sid])
                froms.append("线路%s" % sid)
                urls.append("#".join("第%d集$%s|%s|%d" % (n, vid2, sid, n) for n in nums))
            return {"vod_id": vid2, "vod_name": c["vod_name"], "vod_pic": c.get("vod_pic", ""),
                    "vod_year": "", "vod_area": "", "vod_remarks": c.get("vod_remarks", ""),
                    "vod_content": "（原条目无播放源，已匹配到同名可用条目）",
                    "vod_play_from": "$$$".join(froms),
                    "vod_play_url": "$$$".join(urls)}
        return None

    def searchContent(self, key, quick, pg="1"):
        url = "%s/vodsearch/%s-------------.html" % (BASE, parse.quote(key))
        return {"list": self._list(_req(url, ref=BASE + "/")), "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        if isinstance(id, (list, tuple)):
            id = id[0] if id else ""
        parts = str(id).split("|")
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": hdr}
        vid, sid, n = parts
        url = "%s/vodplay/%s-%s-%s.html" % (BASE, vid, sid, n)
        pg = _req(url, ref="%s/voddetail/%s.html" % (BASE, vid))
        real = _decode_player(pg)
        return {"parse": 0, "url": _hls_fix(real), "header": hdr}

    playContent = playerContent
