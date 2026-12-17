# coding=utf-8
# 硕TV py 源 · 极速追剧（jisuzhuiju.com）
# 这家有干净的 JSON 解析接口 /api/play-url，取链最稳
import re
import json
import ssl
import time
from urllib import request, parse

BASE = "https://jisuzhuiju.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

CLASS = [
    {"type_id": "1", "type_name": "电视剧"},
    {"type_id": "2", "type_name": "电影"},
    {"type_id": "3", "type_name": "动漫"},
    {"type_id": "4", "type_name": "综艺"},
]


def _get(url, ref=None, timeout=16):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9",
         "X-Requested-With": "XMLHttpRequest"}
    if ref:
        h["Referer"] = ref
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with request.urlopen(request.Request(url, headers=h), timeout=timeout, context=ctx) as r:
            return r.read(500000).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


class Spider(object):
    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        return {"class": CLASS, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._list(_get(BASE + "/filter?channel=2&sort=hot&page=1", ref=BASE))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = "%s/filter?channel=%s&sort=hot&page=%d" % (BASE, tid, pg)
        items = self._list(_get(url, ref=BASE))
        return {"list": items, "page": pg,
                "pagecount": 9999 if items else pg,
                "limit": len(items), "total": 99999}

    def _list(self, html):
        out, seen = [], set()
        pat = re.compile(r'<a href="/detail/(\d+)\.html"[^>]*>(.*?)</a>', re.S)
        for vid, inner in pat.findall(html or ""):
            if vid in seen:
                continue
            m = re.search(r'<p class="vod-title[^"]*"[^>]*>(.*?)</p>', inner, re.S)
            if not m:
                continue
            seen.add(vid)
            m2 = re.search(r'src="([^"]+)"', inner)
            m3 = re.search(r'<span class="vod-badge[^"]*"[^>]*>(.*?)</span>', inner, re.S)
            out.append({
                "vod_id": vid,
                "vod_name": _clean(m.group(1)),
                "vod_pic": m2.group(1) if m2 else "",
                "vod_remarks": _clean(m3.group(1)) if m3 else "",
            })
        return out

    def detailContent(self, array):
        vid = str(array[0] if isinstance(array, list) else array)
        url = "%s/detail/%s.html" % (BASE, vid)
        html = _get(url, ref=BASE)

        name = ""
        m = re.search(r"<title>《([^》]+)》", html)
        if m:
            name = m.group(1)
        if not name:
            m = re.search(r'"name"\s*:\s*"([^"]+)"', html)
            name = m.group(1) if m else ("极速-%s" % vid)
        pic = ""
        m = re.search(r'class="detail-poster-wrapper"[^>]*>\s*<img[^>]+src="([^"]+)"', html, re.S)
        if not m:
            m = re.search(r'<img[^>]+src="(https?://vcover[^"]+)"', html)
        if m:
            pic = m.group(1)
        desc = ""
        m = re.search(r'"description"\s*:\s*"([^"]+)"', html)
        if m:
            desc = m.group(1)

        # 线路名（按钮顺序）
        labels = [_clean(x) for x in re.findall(
            r'class="source-tab[^"]*"[^>]*data-target="source-\d+">(.*?)</button>', html, re.S)]
        # 每个 source 面板的剧集
        panels = re.findall(r'id="source-(\d+)"(.*?)(?=id="source-\d+"|</body>)', html, re.S)
        froms, urls = [], []
        for idx, (pn, bodyx) in enumerate(panels):
            eps = re.findall(r'/vodplay/%s-([a-z0-9]+)-(\d+)\.html' % re.escape(vid), bodyx)
            if not eps:
                continue
            # 同一面板内按 n 去重排序
            seen = {}
            for fr, n in eps:
                seen.setdefault(int(n), fr)
            nums = sorted(seen.keys())
            frm = seen[nums[0]]
            label = labels[idx] if idx < len(labels) else ("线路%s" % pn)
            froms.append(label)
            urls.append("#".join(
                "第%d集$%s|%s|%d" % (n, vid, frm, n) for n in nums))

        if not froms:
            return {"list": []}
        return {"list": [{
            "vod_id": vid, "vod_name": name, "vod_pic": pic,
            "vod_year": "", "vod_area": "", "vod_remarks": "", "vod_content": desc,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        # 2026-12 站方搜索参数由 wd 改为 keyword（站点结构化数据里 urlTemplate 用的就是 keyword），
        # 结果页是独立版式（search-item-title），不能复用列表页解析
        html = _get("%s/search?keyword=%s" % (BASE, parse.quote(key)), ref=BASE)
        return {"list": self._slist(html), "page": int(pg or 1)}

    def _slist(self, html):
        out, seen = [], set()
        pat = re.compile(r'href="/detail/(\d+)\.html" class="search-item-title[^"]*"[^>]*>(.*?)</a>', re.S)
        for m in pat.finditer(html or ""):
            vid, nm = m.group(1), _clean(m.group(2))
            if vid in seen or not nm:
                continue
            seen.add(vid)
            blk = (html or "")[max(0, m.start() - 900):m.start() + 100]
            pic = re.search(r'<img[^>]+src="([^"]+)"', blk)
            out.append({"vod_id": vid, "vod_name": nm,
                        "vod_pic": pic.group(1) if pic else "", "vod_remarks": ""})
        return out

    def playerContent(self, flag, id, vipFlags):
        # id 形如 "565|qq|1"
        parts = str(id).split("|")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "header": {"User-Agent": UA, "Referer": BASE}}
        vod, frm, idx = parts
        api = ("%s/api/play-url?vodId=%s&playFrom=%s&index=%s"
               % (BASE, parse.quote(vod), parse.quote(frm), parse.quote(idx)))
        # 站方这个接口会随机吐空（同一请求连发三次可能只有一次给地址），
        # 单次取空就判死会让用户看到“无法播放”，所以重试两轮再放弃
        ref = "%s/vodplay/%s-%s-%s.html" % (BASE, vod, frm, idx)
        for _try in range(3):
            txt = _get(api, ref=ref)
            try:
                j = json.loads(txt)
                if j.get("code") == 200 and j.get("url"):
                    return {"parse": 0, "url": j["url"],
                            "header": {"User-Agent": UA, "Referer": BASE + "/"}}
            except Exception:
                pass
            if _try < 2:
                # 站方是 429 限流（无 Retry-After），隔两秒再试让配额窗口翻页
                time.sleep(2)
        return {"parse": 0, "url": "",
                "header": {"User-Agent": UA, "Referer": BASE + "/"}}

    playContent = playerContent
