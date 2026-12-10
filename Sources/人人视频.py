# coding=utf-8
# 影视源：人人视频（网页版域名 rrtenn.com，站内自称「天天影院」）
# 结构：标准 macCMS，/index.php/vod/... 路径，播放页 player_aaaa 直出 m3u8
import re
import json
import time
import base64
import ssl
import http.cookiejar
from urllib import request, parse

BASE = "https://rrtenn.com"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

PATH_CAT = "/index.php/vod/type/id/%s.html"
PATH_CAT_PG = "/index.php/vod/type/id/%s/page/%d.html"
PATH_DETAIL = "/index.php/vod/detail/id/%s.html"
PATH_PLAY = "/index.php/vod/play/id/%s/sid/%s/nid/%s.html"
PATH_SEARCH = "/index.php/vod/search.html?wd=%s"

# 站内分类（已排除 35=短剧，按用户要求不收录短剧）
FALLBACK_CLASS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "20", "type_name": "综艺"},
    {"type_id": "25", "type_name": "动漫"},
    {"type_id": "4", "type_name": "4K电影"},
    {"type_id": "3", "type_name": "爱情片"},
    {"type_id": "21", "type_name": "喜剧片"},
    {"type_id": "22", "type_name": "科幻片"},
    {"type_id": "23", "type_name": "恐怖片"},
    {"type_id": "46", "type_name": "动作片"},
    {"type_id": "53", "type_name": "灾难片"},
    {"type_id": "54", "type_name": "悬疑片"},
    {"type_id": "55", "type_name": "犯罪片"},
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 带 cookie 的持久会话，用于通过站方 WebShield 校验
_COOKIES = http.cookiejar.CookieJar()
_OPEN = request.build_opener(request.HTTPCookieProcessor(_COOKIES),
                             request.HTTPSHandler(context=CTX))


def _get(url, ref=None, timeout=16, limit=900000):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9"}
    if ref:
        h["Referer"] = ref
    txt = ""
    for _ in range(2):
        try:
            r = _OPEN.open(request.Request(url, headers=h), timeout=timeout)
            txt = r.read(limit).decode("utf-8", "ignore")
            break
        except Exception:
            continue
    # 站方 WebShield 人机校验页：带着同一 cookie 会话再请求一次即可放行
    for _ in range(3):
        if "WebShieldDRSessionVerify" not in txt:
            break
        m = re.search(r'self\.location="([^"]+)"', txt)
        nxt = parse.urljoin(url, m.group(1)) if m else url
        time.sleep(1.2)
        try:
            r = _OPEN.open(request.Request(nxt, headers=h), timeout=timeout)
            txt = r.read(limit).decode("utf-8", "ignore")
        except Exception:
            break
    return txt


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _player_url(pg):
    """解 player_aaaa：encrypt 0 直出 / 1 百分号编码 / 2 base64(百分号编码)"""
    i = pg.find("player_aaaa")
    if i < 0:
        return ""
    s = pg[i + len("player_aaaa"):]
    s = s[s.find("{"):] if "{" in s else s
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
    enc = j.get("encrypt")
    if u and enc in (1, 2):
        u = parse.unquote(u)
        if enc == 2:
            try:
                u = base64.b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", "ignore")
            except Exception:
                pass
        u = parse.unquote(u)
    return u if u.startswith("http") else ""


class Spider(object):
    def init(self, extend=""):
        pass

    def _classes(self):
        html = _get(BASE + "/", ref=BASE + "/")
        out = []
        for tid, nm in re.findall(r'href="/index\.php/vod/type/id/(\d+)\.html"[^>]*>([^<]{2,10})<', html):
            if tid == "35":           # 短剧不收录
                continue
            if not any(c["type_id"] == tid for c in out):
                out.append({"type_id": tid, "type_name": _clean(nm)})
        return out[:12] or FALLBACK_CLASS

    def homeContent(self, filter):
        return {"class": self._classes(), "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + PATH_CAT % "1", ref=BASE + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = BASE + (PATH_CAT % tid if pg <= 1 else PATH_CAT_PG % (tid, pg))
        items = self._list(_get(url, ref=BASE + "/"))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        for m in re.finditer(r'href="/index\.php/vod/detail/id/(\d+)\.html"[^>]*>(.*?)</a>', html or "", re.S):
            vid = m.group(1)
            if vid in seen:
                continue
            block = (html or "")[m.start():m.start() + 900]
            nm = (re.search(r'title="([^"]+)"', block)
                  or re.search(r'alt="([^"]+)"', block)
                  or re.search(r'<h[23][^>]*>([^<]+)</h[23]>', block))
            if not nm:
                continue
            seen.add(vid)
            pic = re.search(r'(?:data-original|data-src|src)="([^"]+)"', block)
            pic_url = pic.group(1) if pic else ""
            if pic_url.startswith("//"):
                pic_url = "https:" + pic_url
            elif pic_url.startswith("/"):
                pic_url = BASE + pic_url
            rem = re.search(r'<span class="[^"]*(?:pic-text|remarks|note)[^"]*"[^>]*>(.*?)</span>', block, re.S)
            out.append({"vod_id": vid, "vod_name": _clean(nm.group(1)),
                        "vod_pic": pic_url,
                        "vod_remarks": _clean(rem.group(1)) if rem else ""})
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        html = _get(BASE + PATH_DETAIL % vid, ref=BASE + "/")
        if not html:
            return {"list": []}
        name = ""
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        if m:
            name = m.group(1).strip().split("_")[0].split(" - ")[0]
            for _s in ("在线观看", "免费观看", "高清在线", "在线播放", "完整版", "線上看", "免费"):
                name = name.replace(_s, "")
            name = name.strip()
        pic = ""
        m = re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]+)"', html)
        if m:
            pic = m.group(1)
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = BASE + pic
        desc = ""
        m = (re.search(r'<span class="[^"]*(?:detail-content|desc|content)[^"]*"[^>]*>(.*?)</span>', html, re.S)
             or re.search(r'class="[^"]*(?:desc|blurb)[^"]*"[^>]*>(.*?)</div>', html, re.S))
        if m:
            desc = _clean(m.group(1))[:800]

        sids = {}
        for sid, n in re.findall(r'/index\.php/vod/play/id/%s/sid/(\d+)/nid/(\d+)\.html' % re.escape(vid), html):
            sids.setdefault(int(sid), set()).add(int(n))
        if not sids:
            return {"list": []}
        froms, urls = [], []
        for sid in sorted(sids.keys()):
            nums = sorted(sids[sid])
            froms.append("线路%d" % sid)
            urls.append("#".join("第%d集$%s-%d-%d" % (n, vid, sid, n) for n in nums))
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        return {"list": self._list(_get(BASE + PATH_SEARCH % parse.quote(key), ref=BASE + "/")),
                "page": int(pg or 1)}

    def playerContent(self, flag, id, vipFlags):
        hdr = {"User-Agent": UA, "Referer": BASE + "/"}
        parts = str(id).split("-")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": hdr}
        pg = _get(BASE + PATH_PLAY % tuple(parts), ref=BASE + "/")
        return {"parse": 0, "url": _player_url(pg), "header": hdr}

    playContent = playerContent

# ===== 18+ 内容全局过滤（打包脚本注入，请勿删除） =====
import functools as _ft

BAD_WORDS = (
    "伦理", "三级", "写真", "两性", "情色", "成人", "里番", "18禁", "深夜福利",
    "迷奸", "强奸", "迷药", "露点", "艳照", "裸体", "裸照", "做爱", "性爱", "性交",
    "交尾", "偷拍", "自拍", "自慰", "乱伦", "淫", "色情", "黄色", "成人片", "无码",
    "有码", "h动画", "肉番", "黄片", "a片", "av女", "av片", "女优", "痴汉", "痴女",
    "调教", "援交", "巨乳", "爆乳", "美乳", "巨根", "人妻", "寝取", "肉棒", "口交",
    "肛交", "春药", "淫乱", "淫荡", "放荡", "欲求不满", "爱欲", "官能", "乳首", "侵犯",
    "发情", "肉欲", "私处", "秘处", "蜜穴", "蜜壶", "白浊", "潮吹", "中出", "颜射",
    "催乳", "授乳", "情夫", "情妇", "通奸", "卖淫", "嫖", "色欲", "轮奸", "媚药",
)
BAD_CLS = BAD_WORDS + ("情欲", "禁忌", "成人小说", "写真集", "福利", "私房", "艳", "裸", "偷拍", "自拍", "约会")


def _is_bad(n):
    s = (n or "").lower()
    for w in BAD_WORDS:
        if w.lower() in s:
            return True
    return False


def _is_bad_cls(n):
    s = (n or "").lower()
    for w in BAD_CLS:
        if w.lower() in s:
            return True
    return False


BAD_TIDS = globals().get("BAD_TIDS", ())
_BAD_TID_SET = set(str(t) for t in BAD_TIDS) if isinstance(BAD_TIDS, (tuple, list, set, frozenset)) else set()


def _is_bad_tid(t):
    return bool(_BAD_TID_SET) and str(t or "") in _BAD_TID_SET


def _scrub_list(obj):
    if isinstance(obj, dict) and isinstance(obj.get("list"), list):
        obj["list"] = [x for x in obj["list"]
                       if isinstance(x, dict) and not _is_bad(x.get("vod_name"))
                       and not _is_bad_tid(x.get("type_id"))]
    return obj


def _scrub_cls(obj):
    if isinstance(obj, dict) and isinstance(obj.get("class"), list):
        obj["class"] = [c for c in obj["class"]
                        if isinstance(c, dict) and not _is_bad_cls(c.get("type_name"))]
    return obj


def _guard(fn, do_cls=False):
    @_ft.wraps(fn)
    def g(self, *a, **k):
        r = fn(self, *a, **k)
        try:
            _scrub_list(r)
            if do_cls:
                _scrub_cls(r)
        except Exception:
            pass
        return r
    return g


for _m, _dc in (("homeContent", True), ("homeVideoContent", False),
                ("categoryContent", False), ("searchContent", False),
                ("detailContent", False)):
    _f = getattr(Spider, _m, None)
    if callable(_f):
        setattr(Spider, _m, _guard(_f, _dc))
