# -*- coding: utf-8 -*-
import base64, hashlib, hmac, json, os, re, time, urllib.parse, zlib
import requests
from Crypto.Cipher import AES
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="咕噜"; BASE="http://103.45.132.22:19987/app/bn"; UA="Dalvik/2.1.0 (Linux; U; Android 11; Pixel 4)"
P=0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff; A=P-3
N=0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
G=(0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
APP_VERSIONS=[("2.3.0","230"),("2.4.0","240"),("2.8.0","280")]; APP_VER=("2.3.0","230")
CATEGORIES=[("1","推荐"),("2","电影"),("3","剧集"),("5","短剧"),("6","动漫"),("7","综艺")]
CHANNEL_CONF={"1":("48",[("48","今日最受欢迎")]),"2":("2",[("2","全部"),("50","今日热门"),("79","海外上升榜"),("65","豆瓣Top250")]),"3":("3",[("3","全部"),("55","今日热门"),("67","美剧人气榜"),("68","韩剧热播榜"),("69","日剧热度榜")]),"5":("61",[("61","今日热门")]),"6":("59",[("59","今日热门"),("72","日漫人气榜"),("73","少儿必看榜")]),"7":("57",[("57","今日热门"),("75","海外综艺榜")])}
LEGACY_MAP={"movie":"2","tv":"3","variety":"7","anime":"6","short":"5","doc":"6","cn":"3","hk":"3","tw":"3","us":"3","kr":"3","jp":"3","th":"3","uk":"3","ru":"3","c1":"2","c2":"3","c3":"7","c4":"6","c5":"5"}
LINE_NAMES={"dyttm3u8":"电影天堂","bfzym3u8":"暴风资源","lzm3u8":"量子资源","ffm3u8":"非凡资源","qq":"腾讯视频","qiyi":"爱奇艺","youku":"优酷","mgtv":"芒果TV","newxfyun":"咕噜4K","xfyun":"咕噜4K二线","CO4K":"咖啡4K超清","jplink":"金牌极速","rose":"玫瑰4K","NBY":"蚂蚁资源","qsvip":"旋风VIP","qingshan":"青山资源","JD4K":"鲸宝4K","iyf4k":"爱壹帆4K","pylg":"片源LG","covip":"咖啡VIP","bilibili":"哔哩哔哩"}
CIPHER_API={"CO4K_":"咖啡4K","rose_":"咖啡4K","NBY-":"蚂蚁","qsvip-":"熊出没","qingshan-":"熊出没","JP-":"旋风金牌","xfy-":"新咕噜4K","JD-":"鲸澜解析"}
FLAG_API={"咕噜4K":"新咕噜4K","咕噜4K二线":"咕噜4K总接口","玫瑰4K":"咖啡4K","咖啡4K":"咖啡4K","咖啡4K超清":"咖啡4K","金牌极速":"旋风金牌","蚂蚁资源":"蚂蚁","旋风VIP":"熊出没","青山资源":"熊出没","鲸宝4K":"鲸澜解析"}
API_FALLBACK={"咖啡4K":"https://co4k.1ljx.com:32010/api/?key=6db7285d-c228-4cee-918e-67a01ef7c3f8&url=","蚂蚁":"https://api.nbyjson.top:7788/api/?key=8LJohkjTZHC2F9ct48&url=","熊出没":"https://jf.hxx2023.cc/api?key=Uw5rZokFSAywqcLN&url=","旋风金牌":"http://111.170.58.215:4470/api.php?id=","咕噜金牌":"http://111.170.58.215:4470/api.php?id=","鲸澜解析":"https://jiexi.jdyx.pro/api/?key=8a94da668d980bae94fbc8dd3fd115ce&url=","咕噜4K总接口":"https://xfyvideochandi.online/p.php?id=","新咕噜4K":"http://172.247.189.48:7788/dsxt/api.php?user=xt&key=969632c8da19b3ef8c56e5b51011d5e0&j=19227eae77225a30&url=","咕噜4K":"http://172.247.189.48:7788/dsxt/api.php?user=xt&key=e1234a9df0358c6d78f20721a1b7b055&j=b8582063bca37121&url="}
PREF_AIDS={"qsvip-":[8,7],"qingshan-":[8,7],"covip":[8,7],"co4k_":[8,7],"rose_":[8,7]}
NAME_AIDS={"熊出没":[8,7],"咖啡4K":[8,7],"新咕噜4K":[4,3,2],"蚂蚁":[19,1],"鲸澜解析":[13],"旋风金牌":[12,8],"tocyyds":[2],"pylg":[1],"片源LG":[1],"vod_1080":[10,11]}
PARSE_FIRST={"qsvip-","qingshan-","covip-","co4k_","rose_"}
def _s(v): return "" if v is None else str(v)
def _pct(s): return urllib.parse.quote(_s(s),safe="-_.~")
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
def _pbv(n):
    n=max(0,int(n or 0)); out=bytearray()
    while True:
        b=n&127; n//=128
        if n: b|=128
        out.append(b)
        if not n: return bytes(out)
def _pbf(f,w,payload):
    tag=_pbv(f*8+w)
    if w==0: return tag+_pbv(payload)
    b=payload if isinstance(payload,(bytes,bytearray)) else str(payload).encode("utf-8"); return tag+_pbv(len(b))+bytes(b)
def _pbvar(f,v): return _pbf(f,0,v)
def _pbb(f,b): return _pbf(f,2,b or b"")
def _pbs(f,s): return _pbf(f,2,str(s or "").encode("utf-8"))
def _pbreadvarint(b,i):
    r=0; sh=0
    while i<len(b):
        x=b[i]; i+=1; r+=(x&127)*(1<<sh)
        if not (x&128): return r,i
        sh+=7
        if sh>56: break
    return r,i
def _pbdec(b):
    out=[]; i=0
    while i<len(b):
        tag,i=_pbreadvarint(b,i); f=tag//8; w=tag&7
        if f<=0: break
        if w==0:
            v,i=_pbreadvarint(b,i); out.append((f,0,v))
        elif w==2:
            ln,i=_pbreadvarint(b,i); out.append((f,2,b[i:i+ln])); i+=ln
        elif w==5: out.append((f,5,b[i:i+4])); i+=4
        elif w==1: out.append((f,1,b[i:i+8])); i+=8
        else: break
    return out
def _gf_mul(x,y):
    z=0; R=0xe1000000000000000000000000000000
    for i in range(128):
        if (x>>(127-i))&1: z^=y
        y=(y>>1)^R if y&1 else y>>1
    return z
def _gcm_enc(key,nonce,data):
    try:
        c=AES.new(key,AES.MODE_GCM,nonce=nonce); ct,tag=c.encrypt_and_digest(data); return nonce+ct+tag
    except Exception:
        ecb=AES.new(key,AES.MODE_ECB); H=int.from_bytes(ecb.encrypt(b"\0"*16),"big"); ctr=int.from_bytes(nonce+b"\x00\x00\x00\x02","big"); out=bytearray()
        for off in range(0,len(data),16):
            ks=ecb.encrypt(ctr.to_bytes(16,"big")); blk=data[off:off+16]; out.extend(bytes(a^b for a,b in zip(blk,ks))); ctr=(ctr&~0xffffffff)|((ctr+1)&0xffffffff)
        ct=bytes(out); y=0; d=ct+b"\0"*(-len(ct)%16)+((0<<64)|(len(ct)*8)).to_bytes(16,"big")
        for i in range(0,len(d),16): y=_gf_mul(y^int.from_bytes(d[i:i+16],"big"),H)
        e0=ecb.encrypt(nonce+b"\x00\x00\x00\x01"); tag=bytes(a^b for a,b in zip(e0,y.to_bytes(16,"big"))); return nonce+ct+tag
def _gcm_dec(key,nonce,ct,tag):
    try: return AES.new(key,AES.MODE_GCM,nonce=nonce).decrypt_and_verify(ct,tag)
    except Exception:
        try:
            ecb=AES.new(key,AES.MODE_ECB); H=int.from_bytes(ecb.encrypt(b"\0"*16),"big"); ctr=int.from_bytes(nonce+b"\x00\x00\x00\x02","big"); out=bytearray()
            for off in range(0,len(ct),16):
                ks=ecb.encrypt(ctr.to_bytes(16,"big")); out.extend(bytes(a^b for a,b in zip(ct[off:off+16],ks))); ctr=(ctr&~0xffffffff)|((ctr+1)&0xffffffff)
            y=0; d=ct+b"\0"*(-len(ct)%16)+((0<<64)|(len(ct)*8)).to_bytes(16,"big")
            for i in range(0,len(d),16): y=_gf_mul(y^int.from_bytes(d[i:i+16],"big"),H)
            t=ecb.encrypt(nonce+b"\x00\x00\x00\x01")
            if bytes(a^b for a,b in zip(t,y.to_bytes(16,"big")))==tag: return bytes(out)
        except Exception: pass
        return None
def _deflate_raw(data):
    co=zlib.compressobj(9,zlib.DEFLATED,-15); return co.compress(data)+co.flush()
def _inflate_raw(data):
    de=zlib.decompressobj(-15); return de.decompress(data)+de.flush()
def _deflate(data): return zlib.compress(data)
def _inflate(data): return zlib.decompress(data)
def _unpad(b):
    if not b: return b
    p=b[-1]; return b[:-p] if 1<=p<=16 else b
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self.ses=requests.Session(); self.sid=""; self.key=None; self.booted=False; self.aid=os.urandom(8).hex(); self.last61=0; self.apis={}; self.api_ids={}; self.ver=APP_VERSIONS[0]; self.hint={}; self.fail={}
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""): self.sid=""; self.key=None; self.booted=False; self.apis={}; self.api_ids={}; self.hint={}; self.fail={}; return {}
    def _post(self,body,sid="",hkey=""):
        h={"Content-Type":"application/x-protobuf","User-Agent":UA,"X-Player-Page-Protection":"1"}
        if sid: h["X-Session-Id"]=str(sid)
        if hkey: h["X-Handshake-Key"]=hkey
        r=self.ses.post(BASE+"/v2",data=body,headers=h,timeout=25)
        if r.status_code>=400: raise Exception("HTTP %d"%r.status_code)
        return r.content
    def _handshake(self):
        try:
            priv=int.from_bytes(os.urandom(32),"big")%(N-1)+1; pub=_ec_mul(priv,G); pub65=b"\x04"+pub[0].to_bytes(32,"big")+pub[1].to_bytes(32,"big")
            inner=_pbvar(1,1)+_pbvar(2,1)+_pbvar(3,1); outer=_pbb(1,pub65)+_pbs(2,"1.0.0")+_pbb(3,inner)
            hexkey=os.urandom(16).hex(); k=hexkey.encode(); iv=os.urandom(16); ct=AES.new(k,AES.MODE_CBC,iv).encrypt(__import__('Crypto.Util.Padding',fromlist=['pad']).pad(_deflate(outer),16))
            resp=self._post(base64.b64encode(iv+ct),"",hexkey)
            raw=base64.b64decode(resp.decode("utf-8","ignore").strip())
            pt=_unpad(AES.new(k,AES.MODE_CBC,raw[:16]).decrypt(raw[16:])); data=_inflate(pt)
            sid=None; sp=None
            for f,w,v in _pbdec(data):
                if f==1 and w==2 and sid is None: sid=v
                elif f==2 and w==2 and sp is None: sp=v
            if not sid or not sp: return False
            x=int.from_bytes(sp[1:33],"big"); y=int.from_bytes(sp[33:65],"big"); sec=_ec_mul(priv,(x,y))
            if not sec: return False
            shared=sec[0].to_bytes(32,"big"); prk=hmac.new(sid,shared,hashlib.sha256).digest(); okm=b""; t=b""
            for i in range(1,5):
                t=hmac.new(prk,t+b"v2-session"+bytes([i]),hashlib.sha256).digest(); okm+=t
            self.sid=sid.decode("utf-8","ignore"); self.key=okm[:32]; self.booted=False; return True
        except Exception: return False
    def _api(self,service,method,body=b""):
        if not self.key: return None
        if method==61:
            wait=2.8-(time.time()-self.last61)
            if wait>0 and self.last61>0: time.sleep(wait)
            self.last61=time.time()
        ts=int(time.time()*1000); aid=self.aid.encode("utf-8") if isinstance(self.aid,str) else self.aid
        inner=_pbvar(1,ts)+_pbvar(2,service)+_pbvar(3,method)+_pbb(4,aid)+_pbb(5,b"")+_pbb(6,body or b"")+_pbvar(7,ts)
        try:
            comp=_deflate_raw(inner); blob=_gcm_enc(self.key,os.urandom(12),comp); outer=_pbvar(1,ts)+_pbb(2,blob); resp=self._post(outer,self.sid,"")
        except Exception: return None
        enc=None
        for f,w,v in _pbdec(resp):
            if f==2 and w==2 and enc is None: enc=v
        if not enc or len(enc)<28: return None
        pt=_gcm_dec(self.key,enc[:12],enc[12:-16],enc[-16:])
        if pt is None: return None
        try: data=_inflate_raw(pt)
        except Exception: return None
        code=None; msg=None; payload=None
        for f,w,v in _pbdec(data):
            if f==2 and w==0 and code is None: code=v
            elif f==3 and w==2 and msg is None: msg=v
            elif f==4 and w==2 and payload is None: payload=v
        return {"code":code,"msg":msg,"payload":payload}
    def _m66(self,cat_id,page): return _pbvar(1,cat_id)+_pbvar(2,page if page and page>0 else 1)
    def _do_boot(self):
        aid=self.aid; vn,vc=self.ver; devinfo=_pbs(1,"咕噜咕噜")+_pbs(2,vn)+_pbs(3,"com.jymqfh.xee")+_pbs(4,aid)+_pbs(5,vc)
        devstate=_pbs(1,aid)+_pbvar(2,0)+_pbs(3,"11")+_pbs(4,"Pixel 4")+_pbs(5,"google/redfin/redfin:11/RQ3A.211001.001")+_pbs(6,"google")+_pbs(7,"redfin")+_pbvar(8,0)+_pbs(9,"unknown")+_pbs(10,"unknown")+_pbvar(11,0)+_pbvar(12,30)
        body=_pbs(1,"v1")+_pbs(2,"Android 11")+_pbs(3,"gulu")+_pbb(4,devinfo)+_pbb(5,devstate)
        r=self._api(1,0,body); self.booted=bool(r)
        if r and r.get("payload"):
            try:
                self.apis={}; self.api_ids={}
                for f,w,v in _pbdec(r["payload"]):
                    if f==7 and w==2:
                        i=None; nm=None; url=None
                        for sf,sw,sv in _pbdec(v):
                            if sf==1 and sw==0: i=sv
                            elif sf==2 and sw==2: nm=sv.decode("utf-8","ignore")
                            elif sf==3 and sw==2: url=sv.decode("utf-8","ignore")
                        if nm and url:
                            self.apis[nm]=url
                            if i is not None: self.api_ids[nm]=i
            except Exception: pass
        return self.booted
    def _ensure(self):
        if self.key is not None and self.booted: return True
        if self.key is None:
            ok=False
            for _ in range(2):
                if self._handshake(): ok=True; break
                time.sleep(0.3)
            if not ok: return False
        for v in APP_VERSIONS:
            self.ver=v; self.booted=False
            try:
                if not self._do_boot(): continue
                r=self._api(3,66,self._m66(48,1)); p=(r or {}).get("payload") or b""
                if len(p)>100:
                    global APP_VER; APP_VER=v; return True
            except Exception: pass
        self.booted=False; return False
    def _parse_item(self,buf):
        d={}
        for f,w,v in _pbdec(buf):
            if w==0:
                if f==1: d["id"]=v
                elif f==2: d["year"]=v
                elif f==4: d["type"]=v
            elif w==2:
                if f==3: d["name"]=v.decode("utf-8","ignore")
                elif f==6: d["pic"]=v.decode("utf-8","ignore")
                elif f==9: d["remarkAlt"]=v.decode("utf-8","ignore")
                elif f==11: d["remark"]=v.decode("utf-8","ignore")
        return d
    def _vodlist(self,payload):
        items=[]
        if not payload: return items
        for f,w,v in _pbdec(payload):
            if w!=2 or not v or len(v)<30: continue
            try: sub=_pbdec(v)
            except Exception: continue
            f66=[x for x in sub if x[0]==66 and x[1]==2]
            if f66:
                for _,wv,vv in f66:
                    if wv!=2: continue
                    d=self._parse_item(vv)
                    if d.get("id") and d.get("name"): items.append(d)
                continue
            if any(x[0]==2 and x[1]==0 for x in sub):
                d=self._parse_item(v)
                if d.get("id") and d.get("name"): items.append(d)
                continue
            for ff,ww,vv in sub:
                if ff==3 and ww==2 and vv and len(vv)>30:
                    d=self._parse_item(vv)
                    if d.get("id") and d.get("name"): items.append(d)
        return items
    def _card(self,d):
        return {"vod_id":_s(d.get("id")),"vod_name":_s(d.get("name")),"vod_pic":_s(d.get("pic")),"vod_remarks":_s(d.get("remark") or d.get("remarkAlt") or "")}
    def _cat(self,feed,page):
        payload=b""; items=[]
        for i in range(2):
            r=self._api(3,66,self._m66(feed,page)); payload=(r or {}).get("payload") or b""
            if len(payload)>100: items=self._vodlist(payload); break
            if i==0: time.sleep(1.5)
        per=pc=total=0
        try:
            for f,w,v in _pbdec(payload):
                if f==65 and w==2:
                    meta={}
                    for sf,sw,sv in _pbdec(v):
                        if sw==0: meta[sf]=sv
                    per=int(meta.get(2) or 0); pc=int(meta.get(3) or 0); total=int(meta.get(4) or 0); break
        except Exception: pass
        return {"items":items,"per":per,"pagecount":pc,"total":total,"page":page}
    def _search(self,kw,page):
        body=_pbs(1,kw)+_pbvar(2,page)+_pbb(5,_pbvar(1,1)); r=self._api(3,61,body); payload=(r or {}).get("payload") or b""
        if len(payload)<200:
            time.sleep(5.5); r=self._api(3,61,body); payload=(r or {}).get("payload") or b""
        if len(payload)<200: return None
        items=[d for d in self._vodlist(payload) if d.get("name")]; per=pc=total=0
        try:
            for f,w,v in _pbdec(payload):
                if f==2 and w==2:
                    meta={}
                    for sf,sw,sv in _pbdec(v):
                        if sw==0: meta[sf]=sv
                    per=int(meta.get(2) or 0); pc=int(meta.get(3) or 0); total=int(meta.get(4) or 0); break
        except Exception: pass
        return {"items":items,"per":per,"pagecount":pc,"total":total,"page":page}
    def _cipher_prefix(self,u):
        for p in CIPHER_API:
            if _s(u).startswith(p): return p
        return None
    def _pref_key(self,cid):
        p=self._cipher_prefix(cid)
        if p: return p.lower()
        m=re.match(r"^([A-Za-z][A-Za-z0-9]{1,9})[-_]",_s(cid)); return (m.group(1).lower()+"-") if m else ""
    def _m69(self,aid,cid):
        try:
            r=self._api(3,69,_pbvar(1,aid)+_pbs(2,cid)); p=(r or {}).get("payload") or b""
            if not p: return ""
            for f,w,v in _pbdec(p):
                if f==2 and w==2:
                    u=v.decode("utf-8","ignore").replace("\\/","/"); return u if u.startswith("http") else ""
        except Exception: return ""
        return ""
    def _alive(self,url):
        try:
            r=self.ses.get(url,headers={"User-Agent":UA},timeout=4,stream=True); ok=r.status_code in (200,206)
            try: chunk=next(r.iter_content(16),b"")
            except Exception: chunk=b""
            finally:
                try: r.close()
                except Exception: pass
            return ok
        except Exception: return False
    def _server_parse(self,cid,flag,max_try=8,skip=False):
        if not self._ensure(): return ""
        pre=self._pref_key(cid) or _s(cid)[:12]; now=time.time(); lst=[]
        def push(a):
            if a is not None and a not in lst: lst.append(a)
        h=self.hint.get(pre)
        if h and now-h[1]<216000: push(h[0])
        for a in PREF_AIDS.get(pre) or PREF_AIDS.get(pre.rstrip("-")) or []: push(a)
        nm=FLAG_API.get(flag) or CIPHER_API.get(self._cipher_prefix(cid)) or _s(flag)
        for a in NAME_AIDS.get(nm,[]): push(a)
        for a in (8,7,4,3,2,1): push(a)
        for k,a in self.api_ids.items(): push(a)
        fallback=""; tries=0
        for aid in lst:
            if tries>=max_try: break
            fk=pre+"|"+_s(aid); st=self.fail.get(fk)
            if st and now-st<600: continue
            tries+=1; u=self._m69(aid,cid)
            if not u: self.fail[fk]=time.time(); continue
            self.hint[pre]=(aid,time.time())
            if h and h[0]==aid: return u
            if skip or self._alive(u): return u
            if fallback: return u
            fallback=u
        return fallback
    def _feed(self,feed):
        if not self._ensure(): return []
        try:
            r=self._cat(feed,1); return [self._card(x) for x in (r.get("items") or [])[:24] if x.get("id") and x.get("name")]
        except Exception: return []
    def homeContent(self,filter=False):
        classes=[{"type_id":a,"type_name":b} for a,b in CATEGORIES]; filters={}
        for t,_ in CATEGORIES:
            o=CHANNEL_CONF.get(t)
            if o and len(o[1])>1: filters[t]=[{"key":"by","name":"榜单","value":[{"n":n,"v":v} for v,n in o[1]]}]
        self._ensure()
        lst=[]
        for f in (48,2,3):
            try: lst=self._feed(f)
            except Exception: lst=[]
            if lst: break
        return {"class":classes,"filters":filters,"list":lst}
    def homeVideoContent(self):
        self._ensure(); lst=[]
        for f in (48,2,3):
            lst=self._feed(f)
            if lst: break
        return {"list":lst}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)) if str(pg or "1").isdigit() else 1; key=_s(tid); ext=extend if isinstance(extend,dict) else (json.loads(extend) if isinstance(extend,str) and extend.strip().startswith("{") else {})
        conf=CHANNEL_CONF.get(key); feed=0
        if conf:
            by=_s(ext.get("by") or ext.get("sort")); feed=int(by) if by and any(p[0]==by for p in conf[1]) else int(conf[0])
        elif key in LEGACY_MAP: feed=int(CHANNEL_CONF[LEGACY_MAP[key]][0])
        elif key.isdigit(): feed=int(key)
        if not feed: return {"list":[],"page":page,"pagecount":1,"total":0}
        if not self._ensure(): return {"list":[],"page":page,"pagecount":1,"total":0}
        r=self._cat(feed,page); lst=[self._card(x) for x in r["items"]]; pc=r["pagecount"] or (page+1 if len(lst)>=2 else page)
        return {"list":lst,"page":page,"pagecount":pc or 1,"limit":r["per"] or max(len(lst),1),"total":r["total"] or len(lst)}
    def searchContent(self,key,quick=False,pg=1):
        page=max(1,int(pg or 1)) if str(pg or "1").isdigit() else 1; kw=_s(key).strip()
        if not kw or not self._ensure(): return {"list":[],"page":page,"pagecount":1,"total":0}
        r=self._search(kw,page)
        if not r: return {"list":[],"page":page,"pagecount":1,"total":0}
        lst=[self._card(x) for x in r["items"]]; pc=r["pagecount"] or (page+1 if len(lst)>=20 else page)
        return {"list":lst,"page":page,"pagecount":pc or 1,"limit":r["per"] or max(len(lst),20),"total":r["total"] or len(lst)}
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        if not ids or not self._ensure(): return {"list":[]}
        for raw in ids:
            m=re.search(r"(\d{1,12})",_s(raw))
            if not m: continue
            vid=m.group(1); r=self._api(3,62,_pbvar(1,int(vid))+_pbs(4,"APP_PLATFORM_ANDROID_TV")+_pbvar(5,0)); p=(r or {}).get("payload") or b""
            if not p: continue
            vod={"vod_id":vid,"vod_name":"","vod_pic":"","vod_actor":"","vod_director":"","vod_area":"","vod_year":"","vod_content":"","vod_remarks":"","type_name":""}
            genres=[]; actors=[]; directors=[]; sources=[]
            for f,w,v in _pbdec(p):
                if w==0: continue
                sv=v.decode("utf-8","ignore")
                if f==5: vod["vod_name"]=sv
                elif f==13: vod["vod_pic"]=sv
                elif f==17: actors.append(sv)
                elif f==18: directors.append(sv)
                elif f==12: genres.append(sv)
                elif f==21: vod["vod_content"]=sv
                elif f==22: vod["vod_remarks"]=sv
                elif f==28: vod["vod_area"]=sv
                elif f==30: vod["vod_year"]=sv
                elif f==75 and w==2:
                    src=""; eps=[]
                    for sf,sw,sv2 in _pbdec(v):
                        if sf==1 and sw==2: src=sv2.decode("utf-8","ignore")
                        elif sf==2 and sw==2 and len(sv2)>10:
                            idx=None; url=None; enm=None
                            for ef,ew,ev in _pbdec(sv2):
                                if ef==1 and ew==0: idx=ev
                                elif ef==3 and ew==2: url=ev
                                elif ef==4 and ew==2: enm=ev
                            if url:
                                u=url.decode("utf-8","ignore"); nm=enm.decode("utf-8","ignore") if enm else (("第%d集"%idx) if idx is not None else ""); eps.append((nm,u))
                    if eps: sources.append((src,eps))
            vod["vod_actor"]="、".join(actors[:12]); vod["vod_director"]="、".join(directors); vod["type_name"]="/".join([g for g in genres if g][:4])
            flags=[]; seen=set()
            for src,eps in sources:
                keep=[]; unknown=None
                for nm,u in eps:
                    if u.startswith("http") or self._cipher_prefix(u): keep.append((nm,u))
                    else: unknown=u
                if not keep and unknown:
                    if re.match(r"^(tmdb|douban|pan\d)",src,re.I) or re.match(r"^(tmdb|douban)",LINE_NAMES.get(src,""),re.I): continue
                    keep.extend(eps)
                if not keep: continue
                fname=LINE_NAMES.get(src,src)
                if fname in seen: fname+="2"
                seen.add(fname); flags.append((fname,"#".join(nm+"$"+u for nm,u in keep)))
            if flags:
                vod["vod_play_from"]="$$$".join(x[0] for x in flags); vod["vod_play_url"]="$$$".join(x[1] for x in flags)
            out.append(vod)
        return {"list":out}
    def playerContent(self,flag,id,vip=False):
        hdr={"User-Agent":UA}; cid=_s(id).strip()
        if not cid: return {"parse":0,"url":"","header":hdr}
        if re.match(r"^https?://",cid,re.I):
            return {"parse":0 if (".m3u8" in cid or "m.php" in cid) else 1,"url":cid,"header":hdr}
        if re.match(r"^(CO4K_|rose_)",cid) and "+" in cid and "%2B" not in cid: cid=cid.replace(" ","+")
        if not self._ensure(): return {"parse":0,"url":"","header":hdr}
        cp=self._cipher_prefix(cid) or ""; api_name=FLAG_API.get(flag) or CIPHER_API.get(cp); tmpl=self.apis.get(api_name) or API_FALLBACK.get(api_name)
        if self._pref_key(cid) in PARSE_FIRST:
            u=self._server_parse(cid,flag)
            if u: return {"parse":0,"url":u,"header":hdr}
        if not tmpl:
            u=self._server_parse(cid,flag); return {"parse":0,"url":u or "","header":hdr}
        for _ in range(2):
            try:
                r=self.ses.get(tmpl+_pct(cid),headers={"User-Agent":UA},timeout=20); txt=r.text; got=""
                try: got=_s((json.loads(txt) or {}).get("url")).strip()
                except Exception:
                    mm=re.search(r'"url"\s*:\s*"([^"]+)"',txt); got=mm.group(1) if mm else ""
                if got: return {"parse":0,"url":got.replace("\\/","/"),"header":hdr}
            except Exception: pass
            time.sleep(0.6)
        u=self._server_parse(cid,flag); return {"parse":0,"url":u or "","header":hdr}


# ---- 补丁: 播放地址里的中文/空格自动百分号编码，避免播放器解不动 ----
def _enc_url(u):
    try:
        return urllib.parse.quote(str(u), safe=":/?&=%#[]@!$'()*+,;~-._")
    except Exception:
        return u


_orig_playerContent = Spider.playerContent


def _playerContent(self, flag, id, vip=False):
    r = _orig_playerContent(self, flag, id, vip)
    if isinstance(r, dict) and r.get('url'):
        r['url'] = _enc_url(r['url'])
    return r


Spider.playerContent = _playerContent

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
