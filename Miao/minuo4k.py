# -*- coding: utf-8 -*-
import base64, hashlib, hmac, json, os, time, urllib.parse
import requests
from Crypto.Cipher import AES
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="米诺4K"; HOST="http://43.248.128.122:578"; UA="okhttp/4.12.0"; APPVER="1.0.13"; VCODE="13"
VERIFY="9D3F7BAD0E160DD63437A1D3267AE87C426700E376D505809E1055BBA42C15E9"
INFO_SIGN="bwv/apisec/ecdh-signkey/v1"; INFO_BODY="bwv/apisec/ecdh-bodykey/v1"
P=0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff; A=P-3
N=0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
G=(0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
def _s(v): return "" if v is None else str(v).strip()
def _b64u_dec(s):
    s=_s(s).replace("-","+").replace("_","/"); s+="="*(-len(s)%4)
    try: return base64.b64decode(s)
    except Exception: return b""
def _pct(s):
    return urllib.parse.quote(_s(s),safe="-_.~")
def _ec_add(p1,p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1,y1=p1; x2,y2=p2
    if x1==x2 and (y1+y2)%P==0: return None
    if x1==x2: lam=((3*x1*x1+A)*pow(2*y1,P-2,P))%P
    else: lam=((y2-y1)*pow((x2-x1)%P,P-2,P))%P
    x3=(lam*lam-x1-x2)%P; return (x3,(lam*(x1-x3)-y1)%P)
def _ec_mul(k,pt):
    r=None
    while k:
        if k&1: r=_ec_add(r,pt)
        pt=_ec_add(pt,pt); k>>=1
    return r
def _hkdf(ikm,salt,info):
    prk=hmac.new(salt,ikm,hashlib.sha256).digest(); return hmac.new(prk,info+b'\x01',hashlib.sha256).digest()
def _gf_mul(x,y):
    z=0; R=0xe1000000000000000000000000000000
    for i in range(128):
        if (x>>(127-i))&1: z^=y
        if y&1: y=(y>>1)^R
        else: y>>=1
    return z
def _gcm_dec(key,nonce,ct,tag):
    try:
        c=AES.new(key,AES.MODE_GCM,nonce=nonce); return c.decrypt_and_verify(ct,tag)
    except Exception:
        try:
            H=int.from_bytes(AES.new(key,AES.MODE_ECB).encrypt(b'\0'*16),'big'); ctr=int.from_bytes(nonce+b'\x00\x00\x00\x02','big')
            out=bytearray(); ecb=AES.new(key,AES.MODE_ECB)
            for off in range(0,len(ct),16):
                ks=ecb.encrypt(ctr.to_bytes(16,'big')); blk=ct[off:off+16]
                out.extend(bytes(a^b for a,b in zip(blk,ks))); ctr=(ctr&~0xffffffff)|((ctr+1)&0xffffffff)
            y=0; data=ct+b'\0'*(-len(ct)%16)+((0<<64)|(len(ct)*8)).to_bytes(16,'big')
            for i in range(0,len(data),16): y=_gf_mul(y^int.from_bytes(data[i:i+16],'big'),H)
            t=AES.new(key,AES.MODE_ECB).encrypt(nonce+b'\x00\x00\x00\x01')
            if bytes(a^b for a,b in zip(t,y.to_bytes(16,'big')))==tag: return bytes(out)
        except Exception: pass
        return None
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self.host=HOST; self.dev=os.urandom(16).hex(); self.sid=""; self.sk=None; self.bk=None; self.exp=0; self._sess=requests.Session()
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""):
        if isinstance(extend,str) and extend.strip().startswith("{"):
            try: extend=json.loads(extend)
            except Exception: extend={}
        if isinstance(extend,dict):
            if _s(extend.get("base")).startswith("http"): self.host=_s(extend.get("base")).rstrip("/")
            if _s(extend.get("device_id")): self.dev=_s(extend.get("device_id"))
        return {}
    def _handshake(self):
        try:
            priv=int.from_bytes(os.urandom(32),'big')%(N-1)+1; pub=_ec_mul(priv,G)
            pubb=b'\x04'+pub[0].to_bytes(32,'big')+pub[1].to_bytes(32,'big')
            body={"platform":"android","version":APPVER,"device_id":self.dev,"client_pub":base64.b64encode(pubb).decode(),"device_brand":"Xiaomi","device_manufacturer":"Xiaomi","device_model":"MI 8","sig_src":"java","so_version":13}
            r=self._sess.post(self.host+"/api/v1/security/init",data=json.dumps(body,separators=(',',':')),headers={"User-Agent":UA,"Content-Type":"application/json"},timeout=20)
            j=r.json() if r.status_code<400 else {}; d=j.get("data") if isinstance(j.get("data"),dict) else {}
            sid=_s(d.get("session_id")); sp=_b64u_dec(d.get("server_pub"))
            if not sid or len(sp)!=65 or sp[0]!=4: return False
            x=int.from_bytes(sp[1:33],'big'); y=int.from_bytes(sp[33:],'big'); sec=_ec_mul(priv,(x,y))
            if not sec: return False
            raw=sec[0].to_bytes(32,'big'); self.sid=sid
            self.sk=_hkdf(raw,sid.encode(),INFO_SIGN.encode()); self.bk=_hkdf(raw,sid.encode(),INFO_BODY.encode())
            try: exp=int(d.get("expires_in") or 600)
            except Exception: exp=600
            exp=max(60,exp-60); self.exp=time.time()+exp; return True
        except Exception: return False
    def _ensure(self):
        if self.sid and self.sk and self.bk and time.time()<self.exp: return True
        return self._handshake()
    def _api(self,path,query="",method="GET",body=None):
        last={}
        for attempt in range(2):
            if not self._ensure(): return {}
            try:
                ts=str(int(time.time())); nonce=os.urandom(16).hex(); raw=(body or "").encode("utf-8") if method=="POST" else b""
                bh=hashlib.sha256(raw).hexdigest(); parts=[p for p in query.split("&") if p]
                parts.sort(key=lambda p:p.split("=")[0]); canon="&".join(parts)
                msg="\n".join([method,path,canon,bh,ts,nonce,self.dev,self.sid,APPVER])
                sig=hmac.new(self.sk,msg.encode(),hashlib.sha256).hexdigest()
                h={"User-Agent":UA,"X-Session-Id":self.sid,"X-Device-Id":self.dev,"X-Version-Code":VCODE,"X-Device-Risk":"5","app-os":"android","app-api-verify-sign":VERIFY,"X-App-Version":APPVER,"X-Timestamp":ts,"X-Nonce":nonce,"X-Sign":sig,"X-Body-Sha256":bh}
                if raw: h["Content-Type"]="application/json; charset=utf-8"
                url=self.host+path+("?"+canon if canon else "")
                if method=="POST": r=self._sess.post(url,data=raw,headers=h,timeout=20)
                else: r=self._sess.get(url,headers=h,timeout=20)
                if r.status_code>=400: return last
                try: v=r.json()
                except Exception: return last
                last=v
                code=v.get("code"); code=int(code) if str(code).lstrip("-").isdigit() else -1
                if code in (4600,4601,401) and attempt==0: self.exp=0; continue
                if code==4805 and attempt==0: self.dev=os.urandom(16).hex(); self.exp=0; continue
                d=v.get("data")
                if isinstance(d,dict) and str(d.get("enc"))=="1" and d.get("payload") and self.bk:
                    kb=_b64u_dec(d.get("payload"))
                    if len(kb)>28:
                        pt=_gcm_dec(self.bk,kb[:12],kb[12:-16],kb[-16:])
                        if pt:
                            try: v["data"]=json.loads(pt.decode("utf-8"))
                            except Exception: pass
                return v
            except Exception: return last
        return last
    def _card(self,x):
        if not isinstance(x,dict): return None
        i=_s(x.get("vod_id")); n=_s(x.get("vod_name"))
        if not i or not n: return None
        pic=_s(x.get("vod_pic")); pic=("https:"+pic) if pic.startswith("//") else pic
        rm=_s(x.get("vod_remarks")) or "·".join(v for v in (_s(x.get("vod_year")),_s(x.get("vod_area"))) if v) or (("评分"+_s(x.get("vod_score"))) if _s(x.get("vod_score")) else "")
        return {"vod_id":i,"vod_name":n,"vod_pic":pic,"vod_remarks":rm}
    def _list(self,arr): return [c for c in (self._card(x) for x in (arr if isinstance(arr,list) else [])) if c]
    def _filters(self):
        return [{"key":"sort","name":"排序","value":[{"n":"默认","v":""},{"n":"最热","v":"hits"},{"n":"评分","v":"score"}]},
                {"key":"area","name":"地区","value":[{"n":"全部","v":""},{"n":"内地","v":"内地"},{"n":"中国香港","v":"中国香港"},{"n":"中国台湾","v":"中国台湾"},{"n":"美国","v":"美国"},{"n":"韩国","v":"韩国"},{"n":"日本","v":"日本"},{"n":"英国","v":"英国"},{"n":"法国","v":"法国"},{"n":"泰国","v":"泰国"},{"n":"印度","v":"印度"}]},
                {"key":"year","name":"年份","value":[{"n":"全部","v":""}]+[{"n":str(y),"v":str(y)} for y in range(2026,2009,-1)]},
                {"key":"lang","name":"语言","value":[{"n":"全部","v":""},{"n":"国语","v":"国语"},{"n":"英语","v":"英语"},{"n":"日语","v":"日语"},{"n":"韩语","v":"韩语"},{"n":"粤语","v":"粤语"}]}]
    def _feed(self,tid):
        j=self._api("/api/v1/category/videos","page=1&page_size=20&type_id="+_pct(tid)); d=j.get("data") if isinstance(j.get("data"),dict) else {}; return self._list(d.get("videos"))
    def homeContent(self,filter=False):
        cls=[{"type_id":str(i),"type_name":n} for i,n in ((1,"电影"),(2,"连续剧"),(3,"综艺"),(4,"动漫"),(20,"短剧"),(21,"少儿"),(22,"漫剧"),(23,"纪录片"))]
        fl=self._filters(); lst=[]
        for t in ("2","1","3"):
            lst=self._feed(t)
            if lst: break
        return {"class":cls,"filters":{c["type_id"]:fl for c in cls},"list":lst}
    def homeVideoContent(self):
        for t in ("2","1","3"):
            lst=self._feed(t)
            if lst: return {"list":lst}
        return {"list":[]}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); ext=extend if isinstance(extend,dict) else {}
        q="type_id="+_pct(_s(tid))+"&page=%d&page_size=20"%page
        for k in ("sort","area","year","lang","class"):
            v=_s(ext.get(k))
            if v and v!="全部": q+="&"+k+"="+_pct(v)
        j=self._api("/api/v1/category/videos",q); d=j.get("data") if isinstance(j.get("data"),dict) else {}; pgd=d.get("pagination") if isinstance(d.get("pagination"),dict) else {}; cards=self._list(d.get("videos"))
        pc=int(pgd.get("total_pages") or 0) if str(pgd.get("total_pages") or "0").isdigit() else 0
        if pc<=0: pc=page+1 if cards else page
        total=int(pgd.get("total") or 0) if str(pgd.get("total") or "0").isdigit() else 0
        return {"page":page,"pagecount":pc,"limit":20,"total":total,"list":cards}
    def searchContent(self,key,quick=False,pg=1):
        page=max(1,int(pg or 1)); wd=_s(key)
        if not wd: return {"page":page,"pagecount":1,"list":[]}
        j=self._api("/api/v1/search","page=%d&wd=%s"%(page,_pct(wd))); d=j.get("data") if isinstance(j.get("data"),dict) else {}; out={"page":page,"list":self._list(d.get("hits"))}
        tp=d.get("total_pages")
        if str(tp or "").isdigit() and int(tp)>0: out["pagecount"]=int(tp)
        return out
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            vid=_s(raw)
            if not vid: continue
            j=self._api("/api/v1/video/detail","id="+_pct(vid)); data=j.get("data") if isinstance(j.get("data"),dict) else {}; i=data.get("vod_info") if isinstance(data.get("vod_info"),dict) else {}
            if not i: continue
            lines=[]; urls=[]
            for l in i.get("vod_url_with_player") or []:
                if not isinstance(l,dict): continue
                u=_s(l.get("code")); name=_s(l.get("name")) or u; d=_s(l.get("url"))
                if not d: continue
                seen=set(); eps=[]
                for h in d.split("#"):
                    h=_s(h)
                    if not h or "$" not in h: continue
                    idx=h.find("$"); ep=h[:idx].strip(); val=h[idx+1:].strip()
                    if not ep or not val or val in seen: continue
                    seen.add(val); eps.append(ep.replace("$"," ")+"$"+u+"|"+val)
                if eps: lines.append(name.replace("$"," ").replace("#"," ")); urls.append("#".join(eps))
            if not lines: continue
            y=_s(i.get("vod_year"))[:4]; rm=_s(i.get("vod_remarks")) or (("评分"+_s(i.get("vod_score"))) if _s(i.get("vod_score")) else "")
            out.append({"vod_id":_s(i.get("vod_id")) or vid,"vod_name":_s(i.get("vod_name")),"vod_pic":("https:"+_s(i.get("vod_pic"))) if _s(i.get("vod_pic")).startswith("//") else _s(i.get("vod_pic")),"type_name":_s(i.get("vod_class")) or _s(data.get("type_name")),"vod_year":y,"vod_area":_s(i.get("vod_area")),"vod_director":_s(i.get("vod_director")),"vod_actor":_s(i.get("vod_actor")),"vod_remarks":rm,"vod_content":_s(i.get("vod_content")) or _s(i.get("vod_blurb")),"vod_play_from":"$$$".join(lines),"vod_play_url":"$$$".join(urls)})
        return {"list":out}
    def _ticket(self,tok):
        j=self._api("/api/v1/vod/ticket","","POST",json.dumps({"token":tok},separators=(',',':'),ensure_ascii=False)); d=j.get("data") if isinstance(j.get("data"),dict) else {}
        return _s(d.get("ticket")) if str(j.get("code"))=="1" else ""
    def _resolve(self,ticket):
        e=_s(ticket).split(".")[0]
        try: r=(json.loads(_b64u_dec(e).decode("utf-8","ignore")) or {}).get("data") or {}
        except Exception: r={}
        n=_s(r.get("url")); pa=_s(r.get("parse_api")).replace("\\u00026","&").replace("\x02","").replace("\\u0002","")
        if not n: return "",""
        urls=[]
        if pa:
            if pa.startswith("/"): pa=self.host+pa
            if "{md5}" in pa:
                urls.append(pa.replace("{md5}",hashlib.md5(n.encode()).hexdigest())); urls.append(pa.replace("{md5}",_pct(n)))
            else: urls.append(pa+_pct(n))
        for s in urls:
            for _ in range(2):
                try:
                    rr=self._sess.get(s,headers={"User-Agent":UA},timeout=25); p=(rr.text or "").strip()
                except Exception: continue
                if not p: continue
                if p.startswith("{"):
                    try:
                        d=json.loads(p); h=d.get("url")
                        if not h and isinstance(d.get("data"),dict): h=d["data"].get("url")
                        if isinstance(h,dict): h=h.get("url")
                        h=_s(h)
                        if h.startswith("http"): return h,s
                    except Exception: pass
                elif p.startswith("http"): return p.split("\n")[0].strip(),s
        return "",urls[0] if urls else ""
    def playerContent(self,flag,id,vip=False):
        e=_s(id)
        if "|" in e: e=e[e.find("|")+1:].strip()
        if not e: return {"parse":1,"url":"","header":{"User-Agent":UA}}
        t=self._ticket(e)
        if t:
            u,pa=self._resolve(t)
            if u.startswith("http"): return {"parse":0,"url":u,"header":{"User-Agent":UA}}
            if pa.startswith("http"): return {"parse":1,"url":pa,"header":{"User-Agent":UA}}
        return {"parse":1,"url":e,"header":{"User-Agent":UA}}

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
