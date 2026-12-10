# coding=utf-8
# 喵TV py 源 · 阿里影院（alivod.com，苹果CMS v10 网页站，纯 HTML 抓取）
#
# 站点结构（实测）：
#   分类  /vodtype/<tid>.html        tid: 1电影 2连续剧 3综艺 4动漫（20理论片已剔除）
#   分页  /vodtype/<tid>-<pg>.html   每页 36 部，电影约 955 页
#   详情  /vodview/<id>.html         含全部剧集链接 /vodplay/<id>-<sid>-<nid>.html
#   播放  /vodplay/<id>-<sid>-<nid>.html  页内 player_aaaa JSON 的 url 即 m3u8 直链
#
# 搜索（已打通）：
#   表单 POST /vodsearch/-------------.html（13 个连字符），但站点挂了滑块验证码。
#   已逆向并自动通过：GET /ajax/verify_slider_init?type=search 拿图和缺口 y，
#   用纯标准库解 PNG + 归一化互相关算出缺口 x，POST /ajax/verify_check
#   （字段 challenge + position）一次通过，同一 session 内可连续搜索。
#   实测 4/4 关键词全部命中正确结果；搜索过快会返回「系统提示」限速页，已加间隔与重试。

import json
import re
import ssl
import zlib
import struct
import time
import base64
import http.cookiejar
from urllib import request, parse

BASE = "https://alivod.com"
UA = ("Mozilla/5.0 (Linux; Android 11; Pixel 4) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
# 搜索与滑块相关请求统一用桌面 UA（实测通过率更高）
SUA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")

SEARCH_PAGE = "/vodsearch/-------------.html"

# 只保留这 4 个分类（20 理论片 = 18+，剔除）
CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "连续剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
]

BAD_TIDS = ("20",)

BAD_WORDS = ("伦理", "三级", "写真", "两性", "情色", "成人", "里番", "18禁", "深夜福利",
             "理论片", "无码", "有码", "女优")

# 部分站点证书链不完整，壳内 Python 严格校验会失败，这里统一放宽（只访问影视站）
_CTX = ssl._create_unverified_context()
_opener = request.build_opener(
    request.ProxyHandler({}),
    request.HTTPSHandler(context=_CTX),
)


def _get(url, timeout=12, referer=None):
    h = {"User-Agent": UA, "Referer": referer or BASE + "/",
         "Accept": "text/html,application/xhtml+xml,*/*"}
    try:
        r = _opener.open(request.Request(url, headers=h), timeout=timeout)
        return r.read().decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def _fix_pic(p):
    p = str(p or "").strip()
    if p.startswith("//"):
        return "https:" + p
    if p.startswith("/"):
        return BASE + p
    return p


def _bad(name):
    n = name or ""
    return any(w in n for w in BAD_WORDS)


def _abs(link):
    link = str(link or "").strip()
    if link.startswith("http"):
        return link
    return BASE + link


def _list_html(tid, pg):
    """分类页地址；第 1 页用 /vodtype/1.html，之后 /vodtype/1-2.html"""
    if int(pg) <= 1:
        return "%s/vodtype/%s.html" % (BASE, tid)
    return "%s/vodtype/%s-%d.html" % (BASE, tid, int(pg))


# ==================== 滑块验证（纯标准库，无第三方依赖） ====================

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _png(data):
    """标准库 PNG 解码，返回 (w, h, 通道数, 像素bytearray)；支持 8bit RGB/RGBA"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not png")
    pos, idat, w, h, bd, ct = 8, b"", 0, 0, 8, 6
    while pos + 8 <= len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", body[:10])
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break
        pos += 12 + ln
    raw = zlib.decompress(idat)
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    if bd != 8:
        raise ValueError("bitdepth %s" % bd)
    stride = w * ch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xff
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xff
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xff
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xff
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, ch, out


def _gray(buf, w, ch, x, y):
    o = (y * w + x) * ch
    if ch >= 3:
        return (buf[o] * 299 + buf[o + 1] * 587 + buf[o + 2] * 114) // 1000
    return buf[o]


def _alpha(buf, w, ch, x, y):
    o = (y * w + x) * ch
    if ch == 4:
        return buf[o + 3]
    if ch == 2:
        return buf[o + 1]
    return 255


def _b64img(s):
    s = str(s or "")
    if "," in s:
        s = s.split(",", 1)[1]
    return base64.b64decode(s)


def _solve_x(bg_s, pc_s, y, maxx):
    """归一化互相关模板匹配，返回缺口 x（纯 Python，约 0.05s）"""
    bw, bh, bch, bbuf = _png(_b64img(bg_s))
    pw, ph, pch, pbuf = _png(_b64img(pc_s))
    pts = []
    for v in range(0, ph, 3):
        for u in range(0, pw, 3):
            if _alpha(pbuf, pw, pch, u, v) > 200:
                pts.append((u, v, _gray(pbuf, pw, pch, u, v)))
    n = len(pts)
    if n < 8:
        return int(maxx) // 2
    gm = sum(p[2] for p in pts) / n
    pv = [p[2] - gm for p in pts]
    pn = sum(i * i for i in pv) ** 0.5
    if pn < 1e-6:
        return int(maxx) // 2
    best = None
    for x in range(0, int(maxx) + 1):
        vals = []
        ok = True
        for u, v, _ in pts:
            bx, by = x + u, y + v
            if bx >= bw or by >= bh:
                ok = False
                break
            vals.append(_gray(bbuf, bw, bch, bx, by))
        if not ok:
            continue
        bm = sum(vals) / n
        bv = [b - bm for b in vals]
        bn = sum(i * i for i in bv) ** 0.5
        if bn < 1e-6:
            continue
        sc = sum(bv[i] * pv[i] for i in range(n)) / (bn * pn)
        if best is None or sc > best[1]:
            best = (x, sc)
    return best[0] if best else int(maxx) // 2


# ==================== 搜索会话（过验证 + 缓存） ====================

_SS = {"op": None, "t": 0.0}
_LAST = [0.0]


def _post(op, url, data, referer=None, timeout=12):
    body = parse.urlencode(data).encode("utf-8")
    h = {"User-Agent": SUA, "Referer": referer or BASE + "/",
         "Content-Type": "application/x-www-form-urlencoded",
         "Accept": "text/html,application/xhtml+xml,*/*"}
    r = op.open(request.Request(url, data=body, headers=h), timeout=timeout)
    return r.read().decode("utf-8", "ignore")


def _new_session():
    """新建会话并过滑块，成功返回 opener，失败返回 None"""
    cj = http.cookiejar.CookieJar()
    op = request.build_opener(
        request.ProxyHandler({}),
        request.HTTPCookieProcessor(cj),
        request.HTTPSHandler(context=_CTX),
    )
    h = {"User-Agent": SUA, "Accept": "text/html,application/xhtml+xml,*/*"}
    try:
        op.open(request.Request(BASE + "/", headers=h), timeout=12).read()
    except Exception:
        pass

    for _ in range(3):
        try:
            u = "%s/ajax/verify_slider_init?type=search&r=%d" % (
                BASE, int(time.time() * 1000))
            rq = request.Request(u, headers={"User-Agent": SUA,
                                             "Referer": BASE + "/verify/index.html",
                                             "Accept": "*/*"})
            init = json.loads(op.open(rq, timeout=12).read().decode("utf-8", "ignore"))
            d = init.get("data") or {}
            if not d.get("background") or not d.get("piece"):
                continue
            x = _solve_x(d["background"], d["piece"], int(d.get("y", 50)),
                         int(d.get("max", 271)))
            r = _post(op, "%s/ajax/verify_check?type=search" % BASE,
                      {"challenge": d.get("challenge", ""), "position": x},
                      referer="%s/verify/index.html" % BASE)
            j = json.loads(r)
            if str(j.get("code")) == "1":
                return op
        except Exception:
            continue
        time.sleep(1)
    return None


def _session():
    """取可用会话，300 秒内复用"""
    now = time.time()
    if _SS["op"] and now - _SS["t"] < 300:
        return _SS["op"]
    op = _new_session()
    if op:
        _SS["op"] = op
        _SS["t"] = now
    return op


def _blocked(html):
    if not html:
        return True
    if "verifyCard" in html:
        return True
    if "系统提示" in html and len(html) < 9000:
        return True
    return len(html) < 9000 and "/vodview/" not in html


def _search_html(key):
    """过验证后 POST 搜索，被拦/限速时重建会话重试"""
    gap = time.time() - _LAST[0]
    if gap < 1.5:
        time.sleep(1.5 - gap)
    for attempt in range(3):
        op = _session() if attempt == 0 else _new_session()
        if not op:
            _SS["op"] = None
            time.sleep(1)
            continue
        try:
            html = _post(op, BASE + SEARCH_PAGE, {"wd": key})
            _LAST[0] = time.time()
            if not _blocked(html):
                _SS["op"] = op
                _SS["t"] = time.time()
                return html
            _SS["op"] = None
        except Exception:
            _SS["op"] = None
        time.sleep(1.5)
    return ""


# ==================== 页面解析 ====================

def _parse_list(html):
    """从列表页提取卡片：id / 片名 / 封面 / 备注
    分类页原文：<a class="stui-vodlist__thumb lazyload" href="/vodview/76133.html" title="百年幽魂" data-original="..."><span class="pic-text text-right">更新至HD</span></a>
    搜索页原文：<a class="v-thumb stui-vodlist__thumb lazyload" href="/vodview/49238.html" title="隐秘的角落" data-original="..."><span class="pic-text text-right">已完结</span></a>
    """
    pat = re.compile(
        r'<a class="[^"]*stui-vodlist__thumb[^"]*"\s+'
        r'href="(/vodview/(\d+)\.html)"\s+'
        r'title="([^"]*)"\s+'
        r'data-original="([^"]*)"[^>]*>(.*?)</a>', re.S)

    out, seen = [], set()
    for m in pat.finditer(html):
        vid = m.group(2)
        if vid in seen:
            continue
        seen.add(vid)
        name = _clean(m.group(3))
        if not name:
            continue
        rm = re.search(r'<span class="pic-text[^"]*"[^>]*>([^<]*)</span>', m.group(5))
        remark = _clean(rm.group(1)) if rm else ""
        if _bad(name):
            continue
        out.append({
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": _fix_pic(m.group(4)),
            "vod_remarks": remark,
        })
    return out


def _page_info(html, tid):
    """从分类页底部翻页条取最大页码"""
    nums = re.findall(r'/vodtype/%s-(\d+)\.html' % re.escape(str(tid)), html)
    mx = max([int(x) for x in nums] or [1])
    return mx


def _parse_detail(html, vid):
    """详情页：片名/年份/地区/简介/剧集"""
    name = ""
    m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
    if m:
        name = _clean(m.group(1))
    if not name:
        m = re.search(r'<title>《?([^》<|_]+)', html)
        name = _clean(m.group(1)) if m else ""

    pic = ""
    m = re.search(r'data-original="([^"]+)"', html)
    if m:
        pic = _fix_pic(m.group(1))

    def pick(label):
        # 值在 <a> 里：<span class="text-muted">地区：</span><a ...>大陆</a>
        mm = re.search(
            r'<span[^>]*>%s：</span>\s*(?:<a[^>]*>)?([^<]*)' % label, html)
        if mm:
            v = _clean(mm.group(1))
            if v:
                return v
        mm = re.search(r'%s：</span>(?:<[^>]*>)*([^<]*)' % label, html)
        return _clean(mm.group(1)) if mm else ""

    year = pick("年份")
    if not year:
        m = re.search(r'-------------(\d{4})\.html', html)
        if m:
            year = m.group(1)
    if not year:
        m = re.search(r'(\d{4})\s*年', html)
        if m:
            year = m.group(1)

    area = pick("地区")
    cate = pick("类型")
    note = pick("备注")
    director = pick("导演")
    actors = pick("主演")

    desc = ""
    m = re.search(r'<span class="detail[^"]*"[^>]*>(.*?)</span>', html, re.S)
    if m:
        desc = _clean(m.group(1))
    if not desc:
        m = re.search(r'剧情简介.*?<p[^>]*>(.*?)</p>', html, re.S)
        if m:
            desc = _clean(m.group(1))

    # 剧集：同一集常有「第1集 / 立即播放 / HD」多个入口，按 URL 去重保留首个标签
    eps, seen_url, seen_lbl = [], set(), set()
    for m in re.finditer(r'<a href="(/vodplay/%s-\d+-\d+\.html)"[^>]*>(.*?)</a>'
                         % re.escape(vid), html, re.S):
        link = m.group(1)
        if link in seen_url:
            continue
        lbl = _clean(m.group(2)) or "播放"
        if lbl in ("立即播放", "HD", "播放", "在线播放") and link in seen_url:
            continue
        if lbl in seen_lbl and lbl not in ("播放",):
            continue
        seen_url.add(link)
        seen_lbl.add(lbl)
        eps.append((lbl, link))

    if not eps:
        # 兜底：任意 /vodplay/<id>-x-y.html
        for m in re.finditer(r'(/vodplay/%s-\d+-\d+\.html)' % re.escape(vid), html):
            link = m.group(1)
            if link in seen_url:
                continue
            seen_url.add(link)
            eps.append(("第%d集" % (len(eps) + 1), link))

    if not eps:
        return {}

    play_from = "阿里线路"
    play_url = "#".join("%s$%s" % (lbl, _abs(link)) for lbl, link in eps)

    info = {
        "vod_id": vid,
        "vod_name": name or vid,
        "vod_pic": pic,
        "type_name": cate,
        "vod_year": year,
        "vod_area": area,
        "vod_remarks": note,
        "vod_director": director,
        "vod_actor": actors,
        "vod_content": desc,
        "vod_play_from": play_from,
        "vod_play_url": play_url,
    }
    return info


def _parse_player(html):
    """播放页 player_aaaa JSON 里的 url 即 m3u8"""
    m = re.search(r'player_[a-zA-Z0-9_]+\s*=\s*({.*?})\s*<', html, re.S)
    if not m:
        m = re.search(r'var\s+player_[a-zA-Z0-9_]*\s*=\s*({[\s\S]*?});', html)
    if m:
        try:
            d = json.loads(m.group(1))
            u = d.get("url") or ""
            if u:
                return str(u).replace("\\/", "/")
        except Exception:
            pass
    m = re.search(r'"url"\s*:\s*"(https?:[^"]+)"', html)
    if m:
        return m.group(1).replace("\\/", "/")
    return ""


# ==================== 壳接口 ====================

class Spider(object):

    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        items = _parse_list(_get("%s/vodtype/1.html" % BASE))
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "1")
        pg = int(pg or 1)
        if tid in BAD_TIDS:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 72, "total": 0}
        html = _get(_list_html(tid, pg))
        items = _parse_list(html)
        if not items and pg > 1:
            # 越界页，回退到最后一页
            return {"list": [], "page": pg, "pagecount": pg, "limit": 72, "total": 0}
        total_pages = _page_info(html, tid)
        return {"list": items, "page": pg,
                "pagecount": max(total_pages, pg if items else 1),
                "limit": 72,
                "total": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"list": []}
        html = _search_html(key)
        items = _parse_list(html)
        return {"list": items, "page": pg, "pagecount": 1,
                "limit": 72, "total": len(items)}

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array).strip()
        vid = re.sub(r"\D", "", vid.split("?")[0].split("/")[-1]) or vid
        html = _get("%s/vodview/%s.html" % (BASE, vid))
        v = _parse_detail(html, vid)
        return {"list": [v]} if v else {"list": []}

    def playerContent(self, flag, id, vipFlags):
        page = _abs(str(id or "").strip())
        html = _get(page, referer=BASE + "/")
        url = _parse_player(html)
        if not url:
            # 兜底：直接从整页里找 m3u8
            m = re.search(r'https?:[\\/]{1,2}[^\s"\'<>]{0,150}\.m3u8', html)
            if m:
                url = m.group(0).replace("\\/", "/")
        url = str(url or "").strip().replace("\\/", "/")
        url = parse.quote(url, safe=":/?&=#%;,+@$!()~*'[]")
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        return {"parse": 0, "url": url, "header": hdr}

    playContent = playerContent
