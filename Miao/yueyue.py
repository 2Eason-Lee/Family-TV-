# -*- coding: utf-8 -*-
import base64, hashlib, json, random, time, urllib.parse
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="悦悦"; HOST="https://u.yyxdmn.com/api"
VKEY=b"aZ9$kU5%qI7=yC2=zH2#gM0@pX7^wF3a"; VIV=b"hY2&tN3]kF7,dL7="
SIGN_PREFIX="zD9[bM4~sF4~uY2)"; WSKEY="IysJHCZ2Z7HBEoPPKC8nXIibjGHkKNrc"
DEVICE="0123456789abcdef"; APPID="xiaocao"; CHANNEL="bpsp_sp02"; PKG="com.hjmore.oeqvv"
def _s(v): return "" if v is None else str(v)
def _clean(v): return _s(v).replace("$"," ").replace("#"," ").strip()
def _badci(seed="10"):
    t=int(time.time()*1000); n=(t%1000)*1000; o=random.randint(1,2047483647)+100000000; c=random.randint(7000,14999); l=n+c; sec=t//1000
    raw="%s-%d-%d-%d-%d-%d-%d-%d"%(seed,o,sec,n,sec,l,sec,l+c)
    return hashlib.md5(raw.encode()).hexdigest()
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self.token=""; self.deviceId="".join(random.choice(DEVICE) for _ in range(16))
        self.appId=APPID; self.channel=CHANNEL; self.badci=""; self._sess=requests.Session(); self._inited=False
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""):
        self.badci=_badci("10"); return {}
    def _headers(self,token=""):
        t=str(int(time.time()*1000)); sign=hashlib.md5((SIGN_PREFIX+self.deviceId+t).encode()).hexdigest().upper()
        return {"User-Agent":"okhttp/4.9.0","sys_platform":"2","device_id":self.deviceId,"sysrelease":"14","sign":sign,"cur_time":t,"channel_code":self.channel,"mobmodel":"Pixel 7","version":"45000","token":token if token is not None else self.token,"log-header":"I am the log request header.","mob_mfr":"Google","package_name":PKG,"app_id":self.appId,"Content-Type":"application/x-www-form-urlencoded"}
    def _post(self,path,data=None,skip_init=False):
        if not skip_init and not self._inited: self._init_session()
        try:
            r=self._sess.post(HOST+path,data=urllib.parse.urlencode({k:_s(v) for k,v in (data or {}).items()}),headers=self._headers(self.token),timeout=15)
            if r.status_code>=400: return {}
            raw=r.content; dec=AES.new(VKEY,AES.MODE_CBC,VIV).decrypt(base64.b64decode(raw))
            return json.loads(unpad(dec,AES.block_size).decode("utf-8"))
        except Exception: return {}
    def _init_session(self):
        self._inited=True; self.badci=self.badci or _badci("10")
        try:
            j=self._post("/new_public/init_v2",{},skip_init=True)
            r=j.get("result") if isinstance(j.get("result"),dict) else {}
            u=r.get("user_info") if isinstance(r.get("user_info"),dict) else {}; c=r.get("public_conf") if isinstance(r.get("public_conf"),dict) else {}
            for v in (u.get("token"),u.get("vod_token"),c.get("vod_token"),c.get("token"),r.get("vod_token"),r.get("token"),j.get("vod_token"),j.get("token")):
                if _s(v).strip(): self.token=_s(v).strip(); break
            self.appId=_s(u.get("app_id") or self.appId); self.channel=_s(u.get("channel_code") or self.channel)
        except Exception: pass
    def _result(self,j):
        return j.get("result") if isinstance(j,dict) and isinstance(j.get("result"),dict) else j.get("result") if isinstance(j,dict) and isinstance(j.get("result"),list) else {}
    def _arr(self,j): return j if isinstance(j,list) else []
    def _card(self,x):
        if not isinstance(x,dict): return None
        i=_s(x.get("id")); n=_s(x.get("vod_name") or x.get("name"))
        if not i or not n: return None
        return {"vod_id":i,"vod_name":n,"vod_pic":_s(x.get("vod_pic") or x.get("pic")),"vod_remarks":_s(x.get("remarks"))}
    def homeContent(self,filter=False):
        j=self._post("/new_type/list_v2",{}); arr=self._arr(self._result(j)); classes=[]; filters={}
        for c in arr:
            if not isinstance(c,dict): continue
            cid=_s(c.get("id")); name=_s(c.get("name"))
            if not cid or not name: continue
            classes.append({"type_id":cid,"type_name":name}); fl=[]
            for m in self._arr(c.get("msg")):
                if not isinstance(m,dict): continue
                key={"类型":"class","地区":"area","年份":"year","排序":"sort"}.get(_s(m.get("name")))
                if not key: continue
                vals=[{"n":_s(v),"v":_s(v)} for v in self._arr(m.get("data")) if _s(v) and _s(v) not in ("全部","排序")]
                if vals: fl.append({"key":key,"name":_s(m.get("name")),"value":vals})
            if fl: filters[cid]=fl
        return {"class":classes,"filters":filters,"list":[]}
    def homeVideoContent(self): return {"list":[]}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        page=max(1,int(pg or 1)); ext=extend if isinstance(extend,dict) else {}
        j=self._post("/new_search/screen_v2",{"area":ext.get("area",""),"sort":ext.get("sort",""),"type":ext.get("class",""),"year":ext.get("year",""),"pn":str(page),"type_id":ext.get("cateId",_s(tid))})
        arr=self._arr(self._result(j)); cards=[c for c in (self._card(x) for x in arr) if c]
        return {"page":page,"pagecount":page+1,"limit":20,"total":0,"list":cards}
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd: return {"page":page,"pagecount":1,"list":[]}
        j=self._post("/new_search/result_v2",{"kw":wd,"pn":str(page)}); arr=self._arr(self._result(j)); cards=[c for c in (self._card(x) for x in arr) if c]
        return {"page":page,"pagecount":page+1,"limit":20,"total":0,"list":cards}
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            vid=_s(raw)
            if not vid: continue
            j=self._post("/new_video/result_v2",{"sig":"","nc_token":"","code":"","phone":"","session_id":"","vod_id":vid})
            o=self._result(j) if isinstance(self._result(j),dict) else {}
            if not o: continue
            eps=[]
            for e in self._arr(o.get("vod_collection")):
                if not isinstance(e,dict): continue
                title=_s(e.get("title")).strip(); cid=_s(e.get("id")).strip()
                if title and cid:
                    eps.append(_clean(title)+"$"+cid+"|||"+_s(e.get("vod_token"))+"|||"+_s(e.get("cur_time"))+"|||"+vid)
            out.append({"vod_id":vid,"vod_name":_s(o.get("vod_name")),"vod_pic":_s(o.get("vod_pic")),"vod_year":_s(o.get("vod_year")),"vod_area":_s(o.get("vod_area")),"vod_content":_s(o.get("vod_blurb")),"vod_actor":_s(o.get("vod_actor")),"vod_director":_s(o.get("vod_director")),"vod_play_from":"悦悦","vod_play_url":"#".join(eps)})
        return {"list":out}
    def _play_url(self,c):
        for k in ("out_vod_url","vod_url","tc_vod_url","url","play_url","proxy"):
            v=_s(c.get(k)).strip()
            if v: return v
        return ""
    def _sign_url(self,url,ck):
        u=urllib.parse.urlsplit(url); path=u.path or "/"; q=urllib.parse.parse_qs(ck.lstrip("?"),keep_blank_values=True)
        pairs=[]
        for k,v in urlparse_parse_qsl(ck.lstrip("?")):
            if k.lower() in ("wssecret","wstime"): continue
            pairs.append((k,v))
        if not pairs: pairs=[("Time",format(int(time.time()),"x"))]
        ws=format(int(time.time()),"x"); secret=hashlib.md5((WSKEY+path+ws).encode()).hexdigest()
        qs="&".join(urllib.parse.quote(k,safe="")+"="+urllib.parse.quote(v,safe="") for k,v in pairs)+"&wsSecret="+secret+"&wsTime="+ws
        return u.scheme+"://"+u.netloc+path+"?"+qs
    def _normalize_ck(self,ck):
        t=_s(ck).strip()
        if not t: return ""
        if t.startswith("k=") or t.startswith("?k=") or t.startswith("Time="): return t
        for dec in (lambda x: base64.urlsafe_b64decode(x+"="*(-len(x)%4)).decode("utf-8","ignore"), lambda x: base64.b64decode(x+"="*(-len(x)%4)).decode("utf-8","ignore")):
            try:
                s=dec(t)
                if "=" in s and all(9<=ord(ch)<=126 or ch in "\r\n" for ch in s): return s
            except Exception: pass
        return t if "=" in t else ""
    def playerContent(self,flag,id,vip=False):
        p=_s(id).split("|||")
        if len(p)<4: return {"parse":0,"url":"","msg":"播放参数错误"}
        j=self._post("/new_video/collection_v2",{"sig":"","nc_token":"","code":"","phone":"","session_id":"","vod_id":p[3],"collection_id":p[0],"vod_token":p[1],"cur_time":p[2]})
        c=self._result(j) if isinstance(self._result(j),dict) else {}
        url=self._play_url(c); ck=_s(c.get("ck") or c.get("cookie") or c.get("token") or self.token).strip()
        if not url or "check_page" in _s(c.get("check_page_url")):
            j2=self._post("/new_video/result_v2",{"sig":"","nc_token":"","code":"","phone":"","session_id":"","vod_id":p[3]}); o=self._result(j2) if isinstance(self._result(j2),dict) else {}
            for e in self._arr(o.get("vod_collection")):
                if isinstance(e,dict) and _s(e.get("id") or e.get("collection_id"))==p[0]:
                    p2=[p[0],_s(e.get("vod_token")),_s(e.get("cur_time") or int(time.time())),p[3]]
                    j3=self._post("/new_video/collection_v2",{"sig":"","nc_token":"","code":"","phone":"","session_id":"","vod_id":p2[3],"collection_id":p2[0],"vod_token":p2[1],"cur_time":p2[2]})
                    c2=self._result(j3) if isinstance(self._result(j3),dict) else {}; url=self._play_url(c2) or url; ck=_s(c2.get("ck") or c2.get("cookie") or c2.get("token") or ck).strip(); break
        if not url: return {"parse":0,"url":"","msg":"播放地址为空"}
        u=url
        if ".m3u8" in u.lower() and "proxy?do=" not in u:
            ckn=self._normalize_ck(ck)
            if ckn: u=self._sign_url(u,ckn)
        return {"parse":0,"url":u,"header":{"User-Agent":"Mozi","Accept":"*/*","Badci":self.badci or _badci("10")}}
def urlparse_parse_qsl(q):
    out=[]
    for part in q.split("&"):
        if "=" in part:
            k,v=part.split("=",1); out.append((k,v))
    return out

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
