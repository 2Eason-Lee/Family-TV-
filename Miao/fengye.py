# -*- coding: utf-8 -*-
import html, json, re, urllib.parse
import requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="枫叶"
HOSTS=["https://www.maihaolian.com","http://www.maihaolian.com","https://maihaolian.com","http://maihaolian.com"]
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
PLAYER={"JD4K":"https://fgsrg.hzqingshan.com/player/","JD2K":"https://fgsrg.hzqingshan.com/player/","co":"https://zzrs.mfdyvip.com/player/","BBA":"https://zzrs.mfdyvip.com/player/","YYNB":"https://zzrs.mfdyvip.com/player/","youku":"https://zzrs.mfdyvip.com/player/","qq":"https://zzrs.mfdyvip.com/player/","bilibili":"https://zzrs.mfdyvip.com/player/","qiyi":"https://zzrs.mfdyvip.com/player/"}
ALLOWED={"1","2","3","4","5","6"}
def _s(v): return "" if v is None else str(v)
def _clean(v): return html.unescape(re.sub(r"<[^>]+>"," ",_s(v))).replace("&nbsp;"," ").replace("\xa0"," ").strip()
def _pic(u,base):
    u=_s(u).replace("\\","").replace("&amp;","&").strip()
    if not u: return ""
    if u.startswith("//"): u="https:"+u
    elif not re.match(r"^https?://",u,re.I): u=base.rstrip("/")+"/"+u.lstrip("/")
    m=re.match(r"^https?://([^/]+)(/.*)$",u)
    if m and "hzqingshan.com" in m.group(1): return "https://gimg0.baidu.com/gimg/app=2001&n=0&g=0n&fmt=jpeg&src="+m.group(1)+m.group(2)
    return u
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self.host=""; self._sess=requests.Session()
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4"))
    def manualVideoCheck(self): return False
    def init(self,extend=""):
        self.host=""; self._pick_host(); return {}
    def _pick_host(self):
        if self.host: return self.host
        for h in HOSTS:
            t=self._raw_get(h+"/")
            if "枫叶影院" in t or len(t)>5000:
                self.host=h.rstrip("/"); return self.host
        return ""
    def _solve_cookie(self,text,host):
        m=re.search(r'var\s+t\s*=\s*"([0-9a-fA-F]{16,})"',text)
        if m:
            dom=urllib.parse.urlsplit(host).hostname or ""
            self._sess.cookies.set("pddf_t",m.group(1),domain=dom,path="/")
            return True
        return False
    def _raw_get(self,url,referer=None):
        try:
            h={"User-Agent":UA,"Referer":referer or (url.rstrip("/")+"/"),"Connection":"close"}
            r=self._sess.get(url,headers=h,timeout=15); r.encoding=r.apparent_encoding or "utf-8"; t=r.text
            if r.status_code<400 and len(t)<5000 and 'pddf_t' in t and self._solve_cookie(t,url):
                r=self._sess.get(url,headers=h,timeout=15); r.encoding=r.apparent_encoding or "utf-8"; t=r.text
            if "系统安全验证" in t: return ""
            return t if r.status_code<400 else ""
        except Exception: return ""
    def _get(self,path):
        base=self._pick_host()
        if not base: return ""
        if re.match(r"^https?://",path,re.I): return self._raw_get(path)
        t=self._raw_get(base+"/"+path.lstrip("/"),base+"/")
        if len(t)<200: t=self._raw_get(base+"/"+path.lstrip("/"),base+"/")
        return t
    def _json(self,path):
        try: return json.loads(self._get(path))
        except Exception: return {}
    def _parse_cards(self,text):
        out=[]; seen=set()
        for m in re.finditer(r'<a[^>]+href="(/detail/(\d+)\.html)"[^>]*>(.*?)</a>',text,re.S|re.I):
            href,vid,inner=m.group(1),m.group(2),m.group(3)
            if vid in seen: continue
            nm=re.search(r'alt="([^"]+)"',inner,re.I) or re.search(r'<span[^>]*>([^<]+)</span>',inner,re.I)
            name=_clean(nm.group(1) if nm else inner).replace(" ","")
            if not name or len(name)>100: continue
            pm=re.search(r'data-src="([^"]+)"',inner,re.I) or re.search(r'src="([^"]+)"',inner,re.I) or re.search(r'background-image:\s*url\(([^)]+)\)',inner,re.I)
            remarks=_clean(inner).replace(name,"").strip("| ")[:20]; seen.add(vid)
            out.append({"vod_id":vid,"vod_name":name[:50],"vod_pic":_pic(pm.group(1) if pm else "",self.host or HOSTS[0]),"vod_remarks":remarks})
        return out
    def homeContent(self,filter=False):
        self._pick_host()
        classes=[{"type_id":"1","type_name":"电影"},{"type_id":"2","type_name":"电视剧"},{"type_id":"3","type_name":"综艺"},{"type_id":"4","type_name":"动漫"},{"type_id":"5","type_name":"热门短剧"},{"type_id":"qq","type_name":"腾讯SVIP"},{"type_id":"youku","type_name":"优酷SVIP"},{"type_id":"bli","type_name":"B站SVIP"},{"type_id":"duanju","type_name":"红果短剧"}]
        txt=self._get("/"); return {"class":classes,"filters":{},"list":self._parse_cards(txt)[:24]}
    def homeVideoContent(self): return {"list":self._parse_cards(self._get("/"))}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); tid=_s(tid or "1")
        if re.match(r"^\d+$",tid):
            j=self._json("/index.php/ajax/data?mid=1&tid=%s&page=%d&limit=24"%(urllib.parse.quote(tid),page))
            if isinstance(j,dict) and j.get("code")==1 and isinstance(j.get("list"),list):
                out=[{"vod_id":_s(x.get("vod_id")),"vod_name":_s(x.get("vod_name")),"vod_pic":_pic(x.get("vod_pic"),self.host or HOSTS[0]),"vod_remarks":_s(x.get("vod_remarks"))} for x in j["list"] if isinstance(x,dict) and x.get("vod_id") and x.get("vod_name")]
                try: pc=max(int(j.get("pagecount") or page),page)
                except Exception: pc=page
                return {"page":page,"pagecount":pc,"limit":24,"total":int(j.get("total") or len(out)),"list":out}
        base=("/type/%s"%tid) if re.match(r"^\d+$",tid) else ("/label/%s"%tid)
        path=base+".html" if page==1 else base+"/page/%d.html"%page
        txt=self._get(path); cards=self._parse_cards(txt); pcs=[page]+[int(x) for x in re.findall(r'/(?:type|label)/[^/]+/page/(\d+)\.html',txt)]
        return {"page":page,"pagecount":max(pcs),"limit":max(len(cards),20),"total":len(cards),"list":cards}
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd or page>1: return {"page":page,"pagecount":1,"limit":20,"total":0,"list":[]}
        j=self._json("/index.php/ajax/suggest?mid=1&wd="+urllib.parse.quote(wd)); out=[]
        if isinstance(j,dict) and isinstance(j.get("list"),list):
            for x in j["list"]:
                if not isinstance(x,dict) or not x.get("id") or not x.get("name"): continue
                out.append({"vod_id":_s(x.get("id")),"vod_name":_s(x.get("name")),"vod_pic":_pic(x.get("pic"),self.host or HOSTS[0]),"vod_remarks":""})
        return {"page":page,"pagecount":1,"limit":20,"total":len(out),"list":out}
    def _field(self,text,label):
        m=re.search(r'<strong class="r6">%s[:：]?</strong>([^<]*)<'%re.escape(label),text,re.I); return _clean(m.group(1) if m else "")
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            vid=re.search(r"(\d+)",_s(raw)); vid=vid.group(1) if vid else ""
            if not vid: continue
            txt=self._get("/detail/%s.html"%vid)
            if not txt: continue
            nm=re.search(r'<h1[^>]*>(.*?)</h1>',txt,re.S|re.I); name=_clean(nm.group(1)) if nm else ""
            if not name:
                m=re.search(r'class="slide-info-title"[^>]*>(.*?)<',txt,re.S) or re.search(r'<img[^>]+alt="[^"]*《([^》]+)》',txt)
                name=_clean(m.group(1)) if m else ""
            pm=re.search(r'<img[^>]+(?:data-src|src)="([^"]+)"',txt,re.I)
            cm=re.search(r'id="height_limit"[^>]*>(.*?)</',txt,re.S); content=_clean(cm.group(1)) if cm else ""
            content=re.sub(r"^简介[:：]?\s*","",content)[:500]
            groups={}
            for m in re.finditer(r'href="(/play/%s-(\d+)-(\d+)\.html)"[^>]*>([^<]+)</a>'%vid,txt,re.I):
                href,src,nid,label=m.group(1),m.group(2),int(m.group(3)),_clean(m.group(4)); groups.setdefault(src,[]).append((nid,label,href))
            lines=[]; urls=[]; used={}
            for m in re.finditer(r'aria-label="(\d+)\s*/\s*\d+"[^>]*>(.*?)</a>',txt,re.S|re.I):
                src=m.group(1)
                if src not in ALLOWED or src not in groups: continue
                eps=sorted(groups[src],key=lambda x:x[0]); label=_clean(m.group(2)); label=re.sub(r"\s*\(\d+\)$","",label) or ("线路"+src)
                n=used.get(label,0)+1; used[label]=n; ln=label if n==1 else "%s-%d"%(label,n)
                lines.append(ln); urls.append("#".join((e[1] or str(e[0]))+"$"+e[2] for e in eps))
            out.append({"vod_id":vid,"vod_name":name,"vod_pic":_pic(pm.group(1) if pm else "",self.host or HOSTS[0]),"type_name":self._field(txt,"类型"),"vod_actor":self._field(txt,"演员"),"vod_director":self._field(txt,"导演"),"vod_year":self._field(txt,"年份"),"vod_remarks":self._field(txt,"连载"),"vod_content":content,"vod_play_from":"$$$".join(lines),"vod_play_url":"$$$".join(urls)})
        return {"list":out}
    def _player_from_page(self,txt):
        m=re.search(r'player_aaaa=(\{.*?\})\s*</script>',txt,re.S)
        if not m: return ""
        try:
            o=json.loads(m.group(1)); u=urllib.parse.unquote(_s(o.get("url")))
            if re.match(r"^https?://",u,re.I): return u
            base=PLAYER.get(_s(o.get("from")))
            if u and base:
                pg=self._raw_get(base+"?url="+urllib.parse.quote(u,safe=""),base)
                tok=re.search(r'data-te="([^"]+)"',pg)
                if tok:
                    try:
                        r=self._sess.post(base+"mplayer.php",data={"url":u,"token":tok.group(1)},headers={"User-Agent":UA,"Referer":base,"Content-Type":"application/x-www-form-urlencoded"},timeout=15)
                        j=r.json()
                        if j.get("code")==200 and j.get("url"): return urllib.parse.unquote(_s(j.get("url")))
                    except Exception: pass
        except Exception: pass
        return ""
    def playerContent(self,flag,id,vip=False):
        uid=_s(id).strip()
        if re.match(r"^https?://",uid,re.I) and re.search(r"\.(m3u8|mp4)(\?|$)",uid,re.I): return {"parse":0,"url":uid,"header":{"User-Agent":UA}}
        if not uid.startswith("/"): uid="/"+uid
        txt=self._get(uid); u=self._player_from_page(txt)
        if not u:
            m=re.match(r"^/play/(\d+)-(\d+)-(\d+)\.html$",uid)
            if m:
                for s in sorted(ALLOWED):
                    if s==m.group(2): continue
                    t2=self._get("/play/%s-%s-%s.html"%(m.group(1),s,m.group(3))); u=self._player_from_page(t2)
                    if u: break
        if not u:
            m=re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)',txt,re.I); u=m.group(1) if m else ""
        return {"parse":0,"url":u,"header":{"User-Agent":UA,"Referer":(self.host or HOSTS[0])+"/"}}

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
