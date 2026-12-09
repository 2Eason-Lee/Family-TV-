# -*- coding: utf-8 -*-
# 非凡资源（ffzyapi）采集源
# 接口：https://api.ffzyapi.com/api.php/provide/vod/
# 特性：父类 tid（1/2/3/4）返回空，只有叶子分类有效，所以「电影」入口用不带 t 的全站最新代替
# 线路：接口同时给 feifan（share 中间页）和 ffm3u8（m3u8 直链），只暴露直链那条

import sys
import json
import re
import time
import urllib.parse
import urllib.request

sys.path.append('..')
from base.spider import Spider

BASE = "https://api.ffzyapi.com/api.php/provide/vod/"
UA = "okhttp/3.12.1"

# 壳里可能挂着系统代理/VPN，直连才不被代理搅和
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# tid, 名称（已剔除短剧 36 / 伦理片 34，父类 1-4 无效不进表）
CATS = [
    ("0", "最新上线"),
    ("6", "动作片"), ("7", "喜剧片"), ("8", "爱情片"), ("9", "科幻片"),
    ("10", "恐怖片"), ("11", "剧情片"), ("12", "战争片"),
    ("13", "国产剧"), ("14", "香港剧"), ("15", "韩国剧"), ("16", "欧美剧"),
    ("21", "台湾剧"), ("22", "日本剧"), ("23", "海外剧"), ("24", "泰国剧"),
    ("20", "纪录片"),
    ("25", "大陆综艺"), ("26", "港台综艺"), ("27", "日韩综艺"), ("28", "欧美综艺"),
    ("29", "国产动漫"), ("30", "日韩动漫"), ("31", "欧美动漫"), ("32", "港台动漫"), ("33", "海外动漫"),
]

BAN = ("短剧", "伦理")


# 18+ 分类 tid（搜索入口按 tid 二次拦截）: 34 伦理片
BAD_TIDS = ("34",)

class Spider(Spider):
    timeout = 15

    def getName(self):
        return "非凡影视"

    def init(self, extend=""):
        self.timeout = 15
        return self

    def _api(self, params):
        url = BASE + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        })
        with _opener.open(req, timeout=self.timeout) as r:
            body = r.read()
        try:
            return json.loads(body.decode('utf-8', 'ignore'))
        except Exception:
            raise Exception("接口返回不是 JSON（%d 字节）" % len(body))

    def _vod(self, v, detail=False):
        name = v.get('vod_name') or ''
        if any(b in name for b in BAN):
            return None
        o = {
            "vod_id": str(v.get('vod_id')),
            "vod_name": name,
            "vod_pic": v.get('vod_pic') or "",
            "vod_remarks": v.get('vod_remarks') or "",
            "vod_year": str(v.get('vod_year') or ""),
            "vod_area": v.get('vod_area') or "",
            "type_name": v.get('type_name') or "",
        }
        if detail:
            o["vod_actor"] = v.get('vod_actor') or ""
            o["vod_director"] = v.get('vod_director') or ""
            o["vod_content"] = re.sub(r'<[^>]+>', '', v.get('vod_content') or '')[:600]
            o["vod_play_from"] = "非凡"
            o["vod_play_url"] = self._play(v)
        return o

    def _play(self, v):
        """只取 ffm3u8 那条直链线路"""
        frm = (v.get('vod_play_from') or '').split('$$$')
        raw = (v.get('vod_play_url') or '').split('$$$')
        pick = None
        for i, f in enumerate(frm):
            if 'm3u8' in f.lower() and i < len(raw) and '.m3u8' in raw[i]:
                pick = raw[i]
                break
        if pick is None and raw:
            pick = raw[-1]
        return pick or ""

    def homeContent(self, filter):
        cats = [{"type_id": k, "type_name": n} for k, n in CATS]
        try:
            d = self._api({"ac": "detail", "pg": "1"})
            lst = [x for x in (self._vod(v) for v in d.get('list', [])) if x]
        except Exception as e:
            print("[非凡] 首页失败:", e)
            lst = []
        return {"class": cats, "filters": {}, "list": lst}

    def homeVideoContent(self):
        try:
            d = self._api({"ac": "detail", "pg": "1"})
            return {"list": [x for x in (self._vod(v) for v in d.get('list', [])) if x]}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        p = {"ac": "detail", "pg": str(int(pg or 1))}
        if str(tid) not in ("0", "", "None"):
            p["t"] = str(tid)
        d = self._api(p)
        lst = [x for x in (self._vod(v) for v in d.get('list', [])) if x]
        pc = int(d.get('pagecount') or 1)
        return {"list": lst, "page": int(pg or 1), "pagecount": pc, "limit": len(lst), "total": pc * 20}

    def detailContent(self, ids):
        d = self._api({"ac": "detail", "ids": str(ids[0])})
        lst = d.get('list') or []
        if not lst:
            return {"list": []}
        v = self._vod(lst[0], detail=True)
        return {"list": [v] if v else []}

    def searchContent(self, key, quick, pg="1"):
        try:
            d = self._api({"ac": "detail", "wd": key, "pg": str(int(pg or 1))})
        except Exception:
            d = self._api({"ac": "list", "wd": key})
        lst = [x for x in (self._vod(v) for v in d.get('list', [])) if x]
        return {"list": lst, "page": int(pg or 1), "pagecount": int(d.get('pagecount') or 1), "limit": len(lst), "total": len(lst)}

    def playerContent(self, flag, id, vipFlags):
        url = id
        header = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120 Mobile"}
        # 万一拿到的是 share 中间页，尝试在页面里捞出 m3u8
        if 'm3u8' not in url and 'http' in url:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": header["User-Agent"]})
                html = _opener.open(req, timeout=12).read().decode('utf-8', 'ignore')
                m = re.search(r'(https?://[^"\'<> ]{10,150}\.m3u8)', html)
                if m:
                    url = m.group(1)
            except Exception:
                pass
        return {"parse": 0, "playUrl": "", "url": url, "header": header}

    def localProxy(self, param):
        return None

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
