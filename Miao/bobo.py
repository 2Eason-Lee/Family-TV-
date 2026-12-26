# -*- coding: utf-8 -*-
import re, urllib.parse
import requests
from bs4 import BeautifulSoup
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="波波"
HOST="https://vip.wwgz.cn:5200/"
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 15_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Mobile/15E148 Safari/604.1"
def _s(v): return "" if v is None else str(v)
def _abs(u):
    u=_s(u)
    if not u: return ""
    return u if u.startswith("http") else urllib.parse.urljoin(HOST,u.lstrip("/"))
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self._sess=requests.Session()
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""): return {}
    def _get(self,url):
        try:
            r=self._sess.get(url,headers={"User-Agent":UA},timeout=15)
            r.encoding=r.apparent_encoding or "utf-8"
            return r.text if r.status_code<400 else ""
        except Exception: return ""
    def _soup(self,url): return BeautifulSoup(self._get(url),"html.parser")
    def homeContent(self,filter=False):
        soup=self._soup(HOST); out=[]; seen=set()
        for ul in soup.select("ul.resize_list"):
            box=ul.select("li:nth-child(2)") or ul.select("li:nth-child(1)")
            for y in box:
                a=y.find("a"); title=_s(a.get("title")) if a else ""
                href=_s(a.get("href")) if a else ""
                img=a.find("img") if a else None
                if title and href and href not in seen:
                    seen.add(href); out.append({"vod_id":href,"vod_name":title,"vod_pic":_abs(img.get("src") if img else ""),"vod_remarks":""})
        cls=[{"type_id":"1","type_name":"电影"},{"type_id":"2","type_name":"电视剧"},{"type_id":"3","type_name":"综艺"},{"type_id":"4","type_name":"动漫"},{"type_id":"26","type_name":"短剧"}]
        return {"class":cls,"filters":{},"list":out}
    def homeVideoContent(self): return {"list":self.homeContent().get("list",[])}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); cid=_s(tid or "1"); ext=extend if isinstance(extend,dict) else {}
        by=_s(ext.get("by")); year=_s(ext.get("year")); area=_s(ext.get("area"))
        url="%sindex.php?m=vod-list-id-%s-pg-%d-order--by-%s-class-0-year-%s-letter--area-%s-lang-.html"%(HOST,cid,page,by,year,area)
        soup=self._soup(url); out=[]
        for li in soup.select("section.mod-bd.clearfix > div > ul > li"):
            a=li.find("a"); title=_s(a.get("title")) if a else ""; href=_s(a.get("href")) if a else ""
            img=li.select_one("img")
            if title and href: out.append({"vod_id":href,"vod_name":title,"vod_pic":_abs(img.get("src") if img else ""),"vod_remarks":""})
        return {"page":page,"pagecount":page if len(out)<24 else page+1,"limit":24,"total":999999,"list":out}
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd: return {"page":page,"pagecount":1,"list":[]}
        url=HOST+"vod-search-pg-%d-wd-%s.html"%(page,urllib.parse.quote(wd))
        soup=self._soup(url); out=[]
        for li in soup.select(".ulPicTxt.clearfix > li"):
            tit=li.select_one("div.txt.txtHeight > span.sTit"); a=li.select_one("div.pic > a")
            if tit and a:
                img=a.find("img")
                out.append({"vod_id":_s(a.get("href")),"vod_name":tit.get_text(strip=True),"vod_pic":_abs(img.get("src") if img else ""),"vod_remarks":""})
        return {"page":page,"pagecount":1,"limit":24,"total":len(out),"list":out}
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            vid=_s(raw)
            if not vid: continue
            url=_abs(vid); soup=self._soup(url)
            h1=soup.select_one("section.page-bd > h1 > a"); name=h1.get_text(strip=True) if h1 else ""
            p=soup.select_one("section.mod > div.mod-bd > div > article > p")
            n={"vod_id":vid,"vod_name":name,"vod_pic":"","vod_content":p.get_text(strip=True) if p else "","vod_director":"","vod_actor":""}
            a=soup.select_one(".numList ul li a")
            if a and a.get("href"):
                ptext=self._get(_abs(a.get("href")))
                mm=re.search(r"mac_url='([^']*)'",ptext); fm=re.search(r"mac_from='([^']*)'",ptext)
                if mm:
                    mu=mm.group(1)
                    mu="$$$".join("#".join(x for x in seg.split("#") if "$" in x) for seg in mu.split("$$$"))
                    n["vod_play_from"]=fm.group(1) if fm else "波波"
                    n["vod_play_url"]=mu
            if "vod_play_url" not in n: n["vod_play_from"]="波波"; n["vod_play_url"]=""
            out.append(n)
        return {"list":out}
    def playerContent(self,flag,id,vip=False):
        o=_s(id).strip()
        if o.startswith("http"):
            return {"parse":0,"url":o,"header":{"User-Agent":UA},"format":"application/vnd.apple.mpegurl" if ".m3u8" in o.lower() else ""}
        return {"parse":0,"url":"","msg":"播放地址为空"}

# ===== 隐藏短剧分类标签（2026-12-26 用户要求：所有源不显示短剧标签）=====
try:
    _HIDE_WORDS = ("短剧", "短剧片", "热门短剧", "红果短剧")

    def _hide_home(self, filter):
        r = _ORIG_HOME(self, filter) or {}
        try:
            cls = r.get("class") or []
            keep = [c for c in cls
                    if not any(w in str(c.get("type_name") or "") for w in _HIDE_WORDS)]
            r["class"] = keep
            f = r.get("filters")
            if isinstance(f, dict) and f:
                ids = set(str(c.get("type_id")) for c in keep)
                r["filters"] = {k: v for k, v in f.items() if str(k) in ids}
        except Exception:
            pass
        return r

    _ORIG_HOME = Spider.homeContent
    Spider.homeContent = _hide_home
except Exception:
    pass
