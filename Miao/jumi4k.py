# -*- coding: utf-8 -*-
import base64, hashlib, json, random, re, time, urllib.parse
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="剧迷4K"; COS="http://2025-1329689796.cos.ap-guangzhou.myqcloud.com/kanke/app1.json"; APPID="10000"
UA={"User-Agent":"Dalvik/2.1.0","Connection":"Keep-Alive"}
CLS=[("tvplay","电视剧"),("movie","电影"),("tvshow","综艺"),("comic","动漫"),("oumeiju","海外剧"),("hanguoju","4K"),("movie_4k","少儿"),("movie_ZB","短剧")]
def _s(v): return "" if v is None else str(v)
def _clean(v): return _s(v).replace("$"," ").replace("#"," ").strip()
def _rc4(key,data):
    k=key.encode() if isinstance(key,str) else key; d=data.encode() if isinstance(data,str) else data
    S=list(range(256)); j=0
    for i in range(256): j=(j+S[i]+k[i%len(k)])&255; S[i],S[j]=S[j],S[i]
    out=bytearray(); i=j=0
    for ch in d: i=(i+1)&255; j=(j+S[i])&255; S[i],S[j]=S[j],S[i]; out.append(ch^S[(S[i]+S[j])&255])
    return bytes(out)
def _jl(t,e): return _rc4(e,t).hex()
def _ju(t,key):
    try: return _rc4(key,bytes.fromhex(_s(t).strip())).decode("utf-8","ignore")
    except Exception: return ""
def _dbl(t): return base64.b64decode(base64.b64decode(_s(t)[16:])).decode("utf-8","ignore")
def _aes(t,key,iv):
    raw=base64.b64decode(base64.b64decode(t).decode()); return unpad(AES.new(key.encode()[:32],AES.MODE_CBC,iv.encode()[:16]).decrypt(raw),16).decode("utf-8","ignore")
def _quote(t): return urllib.parse.quote(_s(t),safe="-_.!~*'()")
def _https(u): u=_s(u); return "https://"+u[7:] if u.startswith("http://") else u
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self._sess=requests.Session(); self.cos=COS; self.user=""; self.pwd=""; self.mark=""; self._reset()
    def _reset(self):
        self.pgUrl=""; self.yryUrl=""; self.base=""; self.client=""; self.auth=""; self.pgKey=""; self.yryKey=""; self.token=""; self.clientMode=1; self.loginMode=4; self.ready=False; self.exp=0
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv",".mkv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""):
        e=extend
        if isinstance(e,str) and e.strip():
            try: e=json.loads(e)
            except Exception: e={"CosUrl":e}
        if isinstance(e,dict):
            cu=_s(e.get("CosUrl")).strip()
            if cu and cu!=self.cos: self.cos=cu; self._reset()
            if _s(e.get("username")): self.user=_s(e.get("username"))
            if _s(e.get("password")): self.pwd=_s(e.get("password"))
            if _s(e.get("markcode")): self.mark=_s(e.get("markcode"))
        return {}
    def _http(self,url,data=None,timeout=12):
        h=dict(UA)
        if self.auth: h["Authorization"]=self.auth
        try:
            if data is not None: r=self._sess.post(url,data=data,headers=h,timeout=timeout)
            else: r=self._sess.get(url,headers=h,timeout=timeout)
            return r.text if r.status_code<400 else ""
        except Exception: return ""
    def _boot(self):
        if self.ready and time.time()<self.exp: return True
        try:
            j=json.loads(self._http(self.cos,timeout=12)); n0=j["msg"]["notice"]; master=_dbl(n0.get("content")); self.auth=_dbl(n0.get("type",""))
            e=hashlib.md5(b"No00000").hexdigest(); n=hashlib.md5(b"No00000SmtEk1").hexdigest(); ts=str(int(time.time()))
            rr=json.loads(self._http(master+"?app="+APPID,{"t":ts,"key":_jl(e,n)},12)); S=rr.get("data") or {}
            k=_ju(S.get("Maink",""),n); self.pgKey=_ju(S.get("pg",""),k); self.yryKey=_ju(S.get("yry",""),k)
            U=_ju(S.get("MT",""),k); O=base64.b64encode((U+_s(S.get("pgUrl"))[:14]).encode()).decode(); x=base64.b64encode((U+_s(S.get("yryUrl"))[:2]).encode()).decode()
            while len(x)<16: x+=" "
            self.pgUrl=_aes(_s(S.get("pgUrl"))[32:],O,x).rstrip("/"); self.yryUrl=_aes(_s(S.get("yryUrl"))[16:],O,x).rstrip("/")
            self.base=_ju(S.get("HOST",""),self.pgKey); self.client=_ju(S.get("newClient",""),self.pgKey); self.loginMode=int(S.get("Login") or 4)
            self.token=""; self.ready=bool(self.pgUrl and self.pgKey and self.yryKey); self.exp=time.time()+2160 if self.ready else 0
            return self.ready
        except Exception: return False
    def _ensure(self): return self.ready and time.time()<self.exp or self._boot()
    def _sig(self):
        tt=str(int(time.time())); return "key=%s&tt=%s"%(_jl(tt,tt),tt)
    def _api_url(self,p): return self.pgUrl+"/api.php/"+self.base+"/"+p+("&" if "?" in p else "?")+self._sig()
    def _dec(self,txt,key=None,plain=True):
        s=_s(txt).strip()
        try:
            o=json.loads(_ju(s,key or self.pgKey))
            if isinstance(o,(dict,list)): return o
        except Exception: pass
        if plain:
            try:
                o=json.loads(s)
                if isinstance(o,(dict,list)): return o
            except Exception: pass
        return []
    def _api(self,p,key=None):
        if not self._ensure(): return []
        return self._dec(self._http(self._api_url(p)),key or self.pgKey)
    def _login(self):
        if self.token: return True
        try:
            if not (self.user and self.pwd and self.mark):
                c="".join(random.choice("0123456789") for _ in range(9)) if self.loginMode not in (2,3) else "".join(random.choice("0123456789abcdef") for _ in range(16 if self.loginMode==2 else 12))
                self.user=self.pwd=self.mark=c
                try:
                    ip=_s(self._http(self.yryUrl+"/ip.json",timeout=10)).strip(); tt=str(int(time.time()))
                    rg="user=%s&password=%s&markcode=%s&t=%s&name=xiaomi&phone=xiaomi"%(self.user,self.pwd,self.mark,tt)
                    self._http("http://"+ip+"/api.php?app=%s&act=user_reg"%APPID,{"data":_jl(rg,self.yryKey),"sign":hashlib.md5((rg+"&"+self.pgKey).encode()).hexdigest()},10)
                except Exception: pass
            tt=str(int(time.time())); lg="account=%s&password=%s&markcode=%s&t=%s"%(self.user,self.pwd,self.mark,tt)
            r=json.loads(self._http(self.yryUrl+"/api.php?app=%s&act=user_logon"%APPID,{"data":_jl(lg,self.yryKey),"sign":hashlib.md5((lg+"&"+self.pgKey).encode()).hexdigest()},10))
            info=self._dec((r or {}).get("msg",""),self.yryKey); self.token=_s(info.get("token")) if isinstance(info,dict) else ""
        except Exception: self.token=""
        return bool(self.token)
    def _motion(self):
        if not self._login(): return False
        try:
            n="token=%s&t=%s"%(self.token,int(time.time()))
            r=json.loads(self._http(self.yryUrl+"/api.php?app=%s&act=motion"%APPID,{"data":_jl(n,self.pgKey),"sign":hashlib.md5((n+"&"+self.pgKey).encode()).hexdigest()},10))
            info=self._dec((r or {}).get("msg",""),self.yryKey)
            if isinstance(info,dict): self.clientMode=int(info.get("Clientmode") or self.clientMode)
            return True
        except Exception: return False
    def _ids(self,raw):
        s=_s(raw); m=re.search(r"ids=([\d,]+)",s)
        if m: return m.group(1).split(",")
        t=s.split("?").pop().split("/")[0].strip(); return [t] if t.isdigit() else []
    def _items(self,data):
        groups={}; order=[]
        for a in (data if isinstance(data,list) else []):
            if not isinstance(a,dict): continue
            name=_s(a.get("tjinfo") or a.get("title")).strip(); raw=_s(a.get("tjurl") or a.get("nextlink")).strip()
            if not raw and a.get("id"): raw="?ac=detail&ids="+_s(a["id"])
            ids=self._ids(raw)
            if not name or not ids: continue
            if name in groups:
                for i in ids:
                    if i not in groups[name][1]: groups[name][1].append(i)
            else: groups[name]=[a,ids]; order.append(name)
        out=[]
        for name in order:
            a,ids=groups[name]; pic=_s(a.get("tjpicurl") or a.get("pic")); pic=_https(pic)
            out.append({"vod_id":",".join(ids),"vod_name":name,"vod_pic":pic,"vod_remarks":_s(a.get("state")),"vod_year":_s(a.get("pubtime"))[:4]})
        return out
    def _feed(self):
        r=self._items((self._api("top/") or {}).get("data") if isinstance(self._api("top/"),dict) else [])
        if len(r)<12:
            seen=set(_s(x["vod_id"]) for x in r)
            for tid_name in CLS[:4]:
                tid=tid_name[0]; d=self._api("vod/?ac=list&class="+_quote(tid)+"&page=1"); arr=self._items(d.get("data") if isinstance(d,dict) else [])
                for x in arr[:6]:
                    if x["vod_id"] not in seen: seen.add(x["vod_id"]); r.append(x)
        return r[:24]
    def homeContent(self,filter=False):
        cls=[{"type_id":t,"type_name":n} for t,n in CLS]; lst=self._feed(); return {"class":cls,"filters":{},"list":lst}
    def homeVideoContent(self): return {"list":self._feed()}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); tid=_s(tid or "tvplay")
        if tid=="home": return {"list":self._feed(),"page":1,"pagecount":1}
        d=self._api("vod/?ac=list&class="+_quote(tid)+"&page=%d"%page); arr=self._items(d.get("data") if isinstance(d,dict) else []); pc=int(d.get("totalpage") or page) if isinstance(d,dict) and str(d.get("totalpage") or "").isdigit() else page
        if not arr: pc=page
        return {"list":arr,"page":page,"pagecount":pc,"limit":20,"total":0}
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd: return {"page":page,"pagecount":page,"list":[]}
        d=self._api("So/?ac=list&zm="+_quote(wd)+"&page=%d"%page); arr=self._items(d.get("data") if isinstance(d,dict) else []); pc=int(d.get("totalpage") or 0) if isinstance(d,dict) and str(d.get("totalpage") or "").isdigit() else 0
        if pc<=0: pc=page+1 if len(arr)>=10 else page
        return {"list":arr,"page":page,"pagecount":pc,"limit":20,"total":0}
    def _one(self,vid):
        d=self._api("vod/?ac=detail&ids="+vid); base=d[0] if isinstance(d,list) and d and isinstance(d[0],dict) else (d if isinstance(d,dict) else {})
        if not base or not base.get("title"): return None,[]
        players=self._dec(base.get("player"),self.pgKey)
        if not isinstance(players,list): players=[]
        show={}
        for p in players:
            if isinstance(p,dict) and p.get("from") and p.get("show") and p.get("from")!=p.get("show"): show[_s(p.get("from"))]=_s(p.get("show"))
        lines=[]; vl=base.get("videolist") if isinstance(base.get("videolist"),dict) else {}
        for line,eps in vl.items():
            if not isinstance(eps,list) or not eps: continue
            urls=[]
            for ep in eps:
                if not isinstance(ep,dict): continue
                en=_clean(ep.get("title"))
                if not en: continue
                pid=urllib.parse.quote(_s(base.get("title"))+"-"+en,safe="-_.!~*'()").replace("%20","+")
                urls.append(en+"$"+pid+"@"+_s(ep.get("url")))
            if urls: lines.append([show.get(line) or _s(line), "#".join(urls)])
        arr=lambda v: ",".join(_s(x) for x in v) if isinstance(v,list) else _s(v or "")
        return {"vod_name":_s(base.get("title")),"vod_pic":_https(base.get("img_url")),"vod_remarks":_s(base.get("trunk")),"vod_year":_s(base.get("pubtime"))[:4],"vod_area":arr(base.get("area")),"vod_actor":arr(base.get("actor")),"vod_director":arr(base.get("director")),"vod_content":_s(base.get("intro"))},lines
    def detailContent(self,array):
        raw=_s((array if isinstance(array,(list,tuple)) else [array])[0] if (array if isinstance(array,(list,tuple)) else [array]) else "")
        ids=[]
        for part in raw.split(","):
            m=re.search(r"ids=(\d+)",part)
            if m: ids.append(m.group(1))
            else:
                s=part.split("?").pop().split("/")[0].strip()
                if s.isdigit(): ids.append(s)
        if not ids: return {"list":[]}
        if not self._ensure() or not self._motion(): return {"list":[]}
        cache={}; first=self._one(ids[0]); cache[ids[0]]=first
        if len(ids)==1 and first[0]:
            title=_s(first[0]["vod_name"]).strip()
            if title:
                s=self.searchContent(title,False,1)
                for it in s.get("list",[]):
                    if _s(it.get("vod_name"))==title:
                        for x in _s(it.get("vod_id")).split(","):
                            if x.isdigit() and x not in ids: ids.append(x)
        base=None; froms=[]; urls=[]; seen=set()
        for vid in ids:
            vod,lines=cache[vid] if vid in cache else self._one(vid)
            if not vod: continue
            if base is None: base=dict(vod); base["vod_id"]=ids[0]
            for name,u in lines:
                name=_s(name).strip()
                if not name or name in seen: continue
                seen.add(name); froms.append(name); urls.append(u)
        if not base or not froms: return {"list":[]}
        pairs=list(zip(froms,urls)); pairs.sort(key=lambda p:(0 if any(k in p[0].lower() for k in ("4k","2160","meilinvps")) else 1))
        base["vod_play_from"]="$$$".join(p[0] for p in pairs); base["vod_play_url"]="$$$".join(p[1] for p in pairs)
        return {"list":[base]}
    def playerContent(self,flag,id,vip=False):
        c=_s(id); at=c.find("@"); series=c[:at] if at>-1 else ""; url=c[at+1:] if at>-1 else c
        if not c: return {"parse":1,"url":""}
        if not self._ensure() or not self._login(): return {"parse":1,"url":c}
        f="&account=%s&password=%s&series=%s&edition=1.0"%(_quote(self.user),_quote(self.pwd),_quote(series))
        if _s(self.client).startswith("http"):
            for k in (1,2,3):
                try:
                    target=self.client+("/?url=" if k==1 else "%d/?url="%k)+url
                    if self.clientMode==1: body=self._http(target,{"app":APPID,"key":_jl(f,self.yryKey)},12)
                    else: body=self._http(target+"&app=%s%s"%(APPID,f),timeout=12)
                    a=self._dec(body,self.pgKey); a=a if isinstance(a,dict) else {}
                    if not a:
                        try: a=json.loads(_rc4(self.pgKey,bytes.fromhex(_s(body).strip())).decode("utf-8","ignore"))
                        except Exception: a={}
                    u=_s(a.get("url"))
                    if u.startswith("http"): return {"parse":0,"url":u,"header":{"User-Agent":_s(a.get("UserAgent")) or "Mozilla/5.0"}}
                except Exception: pass
        dec=_ju(url,self.pgKey)
        if dec:
            if re.match(r"^https?://",dec) and re.search(r"\.(mp4|m3u8|flv|mkv|ts|mov|mpd)(\?|$)",dec,re.I): return {"parse":0,"url":dec,"header":{"User-Agent":"Windows"}}
            if re.search(r"(?:www\.iqiyi|v\.qq|v\.youku|www\.mgtv|www\.bilibili)\.com",dec): return {"parse":1,"url":dec,"header":{}}
        return {"parse":1,"url":c,"header":{}}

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
