# -*- coding: utf-8 -*-
import html, re, time
import requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="哔哩"; UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
def _s(v): return "" if v is None else str(v)
def _clean(v): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",_s(v)))).strip()
def _pic(u):
    u=_s(u)
    return ("https:"+u) if u.startswith("//") else u
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self._sess=requests.Session(); self._ready=False
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def _boot(self):
        if self._ready: return
        self._ready=True
        self._sess.headers.update({"User-Agent":UA,"Referer":"https://www.bilibili.com/","Accept":"application/json, text/plain, */*"})
        try: self._sess.get("https://www.bilibili.com/",timeout=15)
        except Exception: pass
    def init(self,extend=""): self._ready=False; self._boot(); return {}
    def _get(self,url,params=None):
        self._boot()
        for i in range(2):
            try:
                r=self._sess.get(url,params=params,timeout=15)
                if r.status_code==412:
                    try: self._sess.get("https://www.bilibili.com/",timeout=15)
                    except Exception: pass
                    time.sleep(0.3); continue
                j=r.json(); return j if isinstance(j,dict) else {}
            except Exception: time.sleep(0.2)
        return {}
    def _card(self,x):
        if not isinstance(x,dict): return None
        bv=_s(x.get("bvid")); title=_clean(x.get("title"))
        if not bv or not title: return None
        return {"vod_id":bv,"vod_name":title,"vod_pic":_pic(x.get("pic")),"vod_remarks":_clean(x.get("owner",{}).get("name")) if isinstance(x.get("owner"),dict) else _s(x.get("duration"))}
    def homeContent(self,filter=False):
        classes=[{"type_id":"hot","type_name":"热门"},{"type_id":"13","type_name":"动画"},{"type_id":"23","type_name":"电影"},{"type_id":"11","type_name":"电视剧"},{"type_id":"177","type_name":"纪录片"},{"type_id":"155","type_name":"综艺"},{"type_id":"167","type_name":"国创"},{"type_id":"3","type_name":"音乐"},{"type_id":"4","type_name":"游戏"},{"type_id":"36","type_name":"知识"},{"type_id":"188","type_name":"科技"}]
        j=self._get("https://api.bilibili.com/x/web-interface/popular",{"ps":20,"pn":1}); d=j.get("data") if isinstance(j.get("data"),dict) else {}
        return {"class":classes,"filters":{},"list":[c for c in (self._card(x) for x in (d.get("list") or [])) if c]}
    def homeVideoContent(self): return {"list":self.homeContent().get("list",[])}
    def _ranking(self,rid):
        j=self._get("https://api.bilibili.com/x/web-interface/ranking/v2",{"rid":rid,"type":"all"}); d=j.get("data") if isinstance(j.get("data"),dict) else {}
        return [c for c in (self._card(x) for x in (d.get("list") or [])) if c]
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); tid=_s(tid or "hot")
        if tid=="hot":
            j=self._get("https://api.bilibili.com/x/web-interface/popular",{"ps":20,"pn":page}); d=j.get("data") if isinstance(j.get("data"),dict) else {}; cards=[c for c in (self._card(x) for x in (d.get("list") or [])) if c]
            return {"page":page,"pagecount":page+1 if len(cards)>=20 else page,"limit":20,"total":0,"list":cards}
        try: rid=int(tid) if str(tid).lstrip("-").isdigit() else 0
        except Exception: rid=0
        allc=self._ranking(rid); start=(page-1)*20
        return {"page":page,"pagecount":max(1,(len(allc)+19)//20),"limit":20,"total":len(allc),"list":allc[start:start+20]}
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd: return {"page":page,"pagecount":1,"list":[]}
        j=self._get("https://api.bilibili.com/x/web-interface/search/type",{"search_type":"video","keyword":wd,"page":page,"page_size":20}); d=j.get("data") if isinstance(j.get("data"),dict) else {}; arr=d.get("result") or []
        cards=[c for c in (self._card(x) for x in arr) if c]; pc=int(d.get("numPages") or 1) if str(d.get("numPages") or "1").isdigit() else 1
        return {"page":page,"pagecount":max(1,pc),"limit":20,"total":int(d.get("numResults") or len(cards)) if str(d.get("numResults") or "0").isdigit() else len(cards),"list":cards}
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            bv=_s(raw); m=re.search(r"BV[0-9A-Za-z]+",bv); bv=m.group(0) if m else bv
            if not bv: continue
            j=self._get("https://api.bilibili.com/x/web-interface/view",{"bvid":bv}); v=j.get("data") if isinstance(j.get("data"),dict) else {}
            pj=self._get("https://api.bilibili.com/x/player/pagelist",{"bvid":bv}); pages=pj.get("data") if isinstance(pj.get("data"),list) else (v.get("pages") if isinstance(v.get("pages"),list) else [])
            eps=[]
            for i,p in enumerate(pages):
                if not isinstance(p,dict): continue
                cid=_s(p.get("cid")); part=_clean(p.get("part")) or ("P%d"%(i+1))
                if cid: eps.append(part.replace("$"," ").replace("#"," ")+"$"+bv+"|"+cid)
            if not eps: continue
            out.append({"vod_id":bv,"vod_name":_clean(v.get("title")) or bv,"vod_pic":_pic(v.get("pic")),"vod_content":_clean(v.get("desc")),"vod_actor":",".join(_clean(o.get("name")) for o in (v.get("owner") and [v.get("owner")] or [])),"vod_year":time.strftime("%Y",time.localtime(int(v.get("pubdate") or 0))) if v.get("pubdate") else "","vod_remarks":_s(v.get("duration")),"vod_play_from":"哔哩","vod_play_url":"#".join(eps)})
        return {"list":out}
    def playerContent(self,flag,id,vip=False):
        p=_s(id).split("|")
        if len(p)<2: return {"parse":0,"url":"","msg":"参数错误"}
        bv,cid=p[0],p[1]
        j=self._get("https://api.bilibili.com/x/player/wbi/playurl",{"bvid":bv,"cid":cid,"qn":64,"fnval":1,"platform":"html5","high_quality":1})
        d=j.get("data") if isinstance(j.get("data"),dict) else {}; durl=d.get("durl") if isinstance(d.get("durl"),list) else []
        u=_s(durl[0].get("url")) if durl and isinstance(durl[0],dict) else ""
        if not u:
            dash=d.get("dash") if isinstance(d.get("dash"),dict) else {}; vids=dash.get("video") if isinstance(dash.get("video"),list) else []
            if vids: u=_s(vids[0].get("baseUrl") or vids[0].get("base_url"))
        if not u: return {"parse":0,"url":"","msg":"播放地址为空"}
        return {"parse":0,"url":u,"header":{"User-Agent":UA,"Referer":"https://www.bilibili.com/"}}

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
