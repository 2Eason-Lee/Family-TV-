# -*- coding: utf-8 -*-
import base64, hashlib, json, os, re, time
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object): pass
NAME="瓜子"; WEB="https://haiwaiapi.1fc8ab0.com/Pc"; ORIGIN="https://gz360.tv"; APP="https://sdapi.wjwyms.com"
WUA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
AH={"User-Agent":"okhttp/3.12.0","Content-Type":"application/x-www-form-urlencoded","Cache-Control":"no-cache","Referer":APP,"code":"GZ0313","lang":"zh_cn","Version":"2610029","PackageName":"com.j4e93118ac.a7852b1227.zcb468d62120261202","Ver":"3.0.6.4","api-ver":"3.0.6.4"}
TAIL="*&zvdvdvddbfikkkumtmdwqppp?|4Y!s!2br"
N_PUB=0xd4339fbfcbcb0fb1691dd7f4504bae17db9f44530c455c51391e503ae4caabc673ecd09aa8491a23483cb9421c2f44e95a0fa4f04501ca318d8e019e929d079426c0a14c414847da94930aecdff31550cc63b2fe894ba39efe3b9c9722464e05660e1079e4469f5ec0f44906158ff4175ecc51e9ec11e44da42f9db20000f8c9
N_PRV=0x7ba84aad62e2d734268d34f5a336c4e1074578918dc6e6f195de86ac51b18a6c5f32c301e81a49869713a2e02acb0005a6988a7ad50105b5f062c614d7036beb8f175663e608c0b2e2b63cbdd9621676cc523d3ce8353a67efe85c1756537fdbd46d0337713dc142d14b070a653df08ff702235bec0a6de08f64794aa900f58d
D_PRV=0x247fb80b1574ff305570b881087bd200d9b497b1deb726d387f8f6a74635b135eba3800bc006824d47aa7418d688b4a8f653700c7172abccd7f74fa03716bb73912a71657d1669555ebf1585f073719a359d778d757153eed436c9a87fa1db5d731faf44c48625dd6dff99396c377dc00bd87480db94c020fb088a299e4a71d
E_PRV=65537
SORTS=["d_id","d_addtime","d_score"]
def _s(v): return "" if v is None else str(v)
def _norm(v):
    v=_s(v).lower()
    for ch in " \u3000\u00a0\u00b7-\u2014_:：,，。.！!？?、（）()【】[]《》<>\"'“”‘’": v=v.replace(ch,"")
    return v
def _rsa_pub(data):
    k=(N_PUB.bit_length()+7)//8; ps=[]; need=k-3-len(data)
    while len(ps)<need:
        b=os.urandom(need-len(ps)); ps.extend(x for x in b if x!=0)
    block=b"\x00\x02"+bytes(ps[:need])+b"\x00"+data
    return pow(int.from_bytes(block,"big"),65537,N_PUB).to_bytes(k,"big")
def _rsa_priv(data):
    k=(N_PRV.bit_length()+7)//8; out=b""
    for off in range(0,len(data),k):
        c=int.from_bytes(data[off:off+k],"big"); m=pow(c,D_PRV,N_PRV).to_bytes(k,"big"); pos=m.find(b"\x00",2); out+=m[pos+1:]
    return out
class Spider(BaseSpider):
    def __init__(self):
        try: super(Spider,self).__init__()
        except Exception: pass
        self.siteName=NAME; self.brandName=NAME; self._backed=False; self.cookies=requests.Session()
    def getName(self): return NAME
    def isVideoFormat(self,url): return any(x in _s(url).lower() for x in (".m3u8",".mp4",".flv"))
    def manualVideoCheck(self): return False
    def init(self,extend=""): self.token=""; self.tokenAt=0; self.registered=False; self.appAt=0; self.vurl={}; return {}
    def _web(self,path,payload):
        try:
            r=self.cookies.post(WEB+path,json=payload,headers={"User-Agent":WUA,"Referer":ORIGIN+"/","Origin":ORIGIN,"Content-Type":"application/json"},timeout=15)
            j=r.json(); d=j.get("data") if isinstance(j,dict) else None
            return d if isinstance(d,dict) else {}
        except Exception: return {}
    def _sign(self,payload,token):
        key=os.urandom(8).hex(); iv=os.urandom(8).hex(); raw=json.dumps(payload,separators=(',',':'),ensure_ascii=False).encode("utf-8")
        rk=AES.new(key.encode(),AES.MODE_CBC,iv.encode()).encrypt(pad(raw,16)).hex().upper()
        keys=base64.b64encode(_rsa_pub(json.dumps({"key":key,"iv":iv},separators=(',',':')).encode())).decode()
        stamp=str(int(time.time()))
        s="token_id=,token=%s,phone_type=1,request_key=%s,app_id=1,time=%s,keys=%s%s"%(token or "",rk,stamp,keys,TAIL)
        return {"token":token or "","token_id":"","phone_type":"1","time":stamp,"phone_model":"xiaomi-mi6","keys":keys,"request_key":rk,"signature":hashlib.md5(s.encode()).hexdigest().upper(),"app_id":"1","ad_version":"1"}
    def _app_post(self,path,payload,token):
        gap=time.time()-getattr(self,"appAt",0)
        if 0<gap<0.6: time.sleep(0.6-gap)
        self.appAt=time.time(); form=self._sign(payload or {},token or "")
        try:
            r=self.cookies.post(APP+"/App"+path,data=form,headers=AH,timeout=15); body=r.json()
        except Exception: return None
        if not isinstance(body,dict): return None
        try: code=int(body.get("code") or 0)
        except Exception: code=0
        if code in (401,403): return None
        if code!=200: return None
        try:
            d=body.get("data") if isinstance(body.get("data"),dict) else {}; kb=base64.b64decode(_s(d.get("keys")))
            raw=_rsa_priv(kb); pair=json.loads(raw.decode("utf-8")); key=_s(pair.get("key")); iv=_s(pair.get("iv"))
            blob=bytes.fromhex(_s(d.get("response_key"))); pt=unpad(AES.new(key.encode(),AES.MODE_CBC,iv.encode()).decrypt(blob),16)
            return json.loads(pt.decode("utf-8"))
        except Exception: return None
    def _bearer(self,force=False):
        if not force and getattr(self,"token","") and time.time()-self.tokenAt<1800: return self.token
        before=getattr(self,"token",""); self.token=""; self.tokenAt=0
        if "deviceKey" not in self.__dict__: self.deviceKey=os.urandom(16).hex(); self.oldKey=os.urandom(16).hex()
        body={"new_key":self.deviceKey,"old_key":self.oldKey,"phone_type":1,"code":""}; data=None
        if before:
            try: data=self._app_post("/Authentication/Authenticator/refresh",{},before)
            except Exception: pass
        if not data and not getattr(self,"registered",False):
            try: data=self._app_post("/Authentication/Device/signUp",body,"")
            except Exception: pass
        if not data:
            try: data=self._app_post("/Authentication/Device/signIn",body,"")
            except Exception: pass
        if not data and getattr(self,"registered",False):
            try: data=self._app_post("/Authentication/Device/signUp",body,"")
            except Exception: pass
        tok=_s((data or {}).get("token")).strip()
        if not tok: return ""
        self.registered=True; self.token=tok; self.tokenAt=time.time(); return tok
    def _app(self,path,payload):
        tok=self._bearer(False)
        if tok:
            d=self._app_post(path,payload,tok)
            if d is not None: return d
        tok=self._bearer(True)
        return self._app_post(path,payload,tok) if tok else None
    def _group(self,key,label,options):
        if isinstance(options,dict): options=list(options.values())
        if not isinstance(options,list): return None
        vals=[]; seen=set(); names=set()
        for o in options:
            if not isinstance(o,dict): continue
            name=_s(o.get("name")).strip(); raw=_s(o.get("value")).strip()
            if not name: continue
            val="" if raw=="0" else raw
            if val in seen or name in names: continue
            seen.add(val); names.add(name); vals.append({"n":"全部" if val=="" else name,"v":val})
        if key!="sort" and "" not in seen: vals.insert(0,{"n":"全部","v":""})
        return {"key":key,"name":label,"value":vals} if len(vals)>1 else None
    def _cond(self):
        return self._web("/Search/GetCondition",{})
    def _classes(self):
        data=self._cond(); cols=data.get("column") if isinstance(data.get("column"),list) else []; classes=[]; filters={}
        for col in cols:
            if not isinstance(col,dict): continue
            tid=_s(col.get("value")).strip(); name=_s(col.get("name")).strip()
            if not re.match(r"^\d+$",tid) or tid in ("0","75") or not name: continue
            classes.append({"type_id":tid,"type_name":name}); gs=[]
            for key,label,opts in (("class","剧情",col.get("class")),("area","地区",data.get("area")),("year","年份",data.get("year")),("sort","排序",data.get("sort"))):
                g=self._group(key,label,opts)
                if g: gs.append(g)
            if gs: filters[tid]=gs
        if not classes: classes=[{"type_id":a,"type_name":b} for a,b in (("1","电影"),("2","连续剧"),("3","综艺"),("4","动漫"),("64","短剧"),("74","AI漫剧"))]
        return classes,filters
    def _remark(self,row):
        r=_s(row.get("vod_remarks")).strip()
        if r: return r
        cont=_s(row.get("vod_continu")).strip()
        if cont and not cont.isdigit(): return cont
        tid=int(row.get("t_id") or row.get("d_type") or 0) if str(row.get("t_id") or row.get("d_type") or "0").isdigit() else 0
        if tid==1: return "电影"
        c=int(cont) if cont.isdigit() else 0
        if c>0:
            if row.get("is_end") is True: return "全%d集"%c
            return ("更新至%d期"%c) if tid==3 else ("更新至%d集"%c)
        return _s(row.get("vod_title")).strip()
    def _card(self,row):
        pic=_s(row.get("vod_pic") or row.get("pic")).strip()
        if pic.startswith("//"): pic="https:"+pic
        return {"vod_id":_s(row.get("vod_id")).strip(),"vod_name":_s(row.get("vod_name")),"vod_pic":pic,"vod_remarks":self._remark(row),"vod_year":_s(row.get("vod_year"))}
    def _list(self,tid,pg,ext):
        ext=ext if isinstance(ext,dict) else {}; page=max(1,int(pg or 1)); sort=_s(ext.get("sort")).strip(); sort=sort if sort in SORTS else "d_id"
        payload={"tid":_s(tid).strip() or "0","class":_s(ext.get("class")).strip() or "0","area":_s(ext.get("area")).strip() or "0","year":_s(ext.get("year")).strip() or "0","sort":sort,"keywords":"","page":page,"pageSize":20}
        d=self._web("/Search/GetConditionList",payload); rows=d.get("list") if isinstance(d.get("list"),list) else []; items=[]; seen=set()
        for row in rows:
            if not isinstance(row,dict): continue
            i=_s(row.get("vod_id")).strip()
            if i and i not in seen: seen.add(i); items.append(self._card(row))
        total=int(d.get("total") or 0) if str(d.get("total") or "0").isdigit() else 0; size=int(d.get("pageSize") or 20) if str(d.get("pageSize") or "20").isdigit() else 20
        pc=(total+size-1)//size if total>0 else page
        return {"page":page,"pagecount":max(pc,1),"limit":size,"total":total or len(items),"list":items}
    def homeContent(self,filter=False):
        classes,filters=self._classes(); lst=self._list(classes[0]["type_id"],1,{}).get("list",[]) if classes else []
        return {"class":classes,"filters":filters,"list":lst}
    def homeVideoContent(self):
        classes,_=self._classes(); return {"list":self._list(classes[0]["type_id"],1,{}).get("list",[]) if classes else []}
    def categoryContent(self,tid,pg,filter=False,extend=""):
        ext=extend if isinstance(extend,dict) else (json.loads(extend) if isinstance(extend,str) and extend.strip().startswith("{") else {})
        return self._list(_s(tid) or "1",pg,ext)
    def searchContent(self,key,quick=False,pg=1):
        wd=_s(key).strip(); page=max(1,int(pg or 1))
        if not wd: return {"page":1,"pagecount":1,"limit":20,"total":0,"list":[]}
        rows=[]; p=1
        while p<=min(4,max(2,page)):
            d=self._web("/Search/GetConditionList",{"tid":"0","class":"0","area":"0","year":"0","sort":"d_id","keywords":wd,"page":p,"pageSize":20}); batch=d.get("list") if isinstance(d.get("list"),list) else []; rows+=batch; total=int(d.get("total") or 0) if str(d.get("total") or "0").isdigit() else 0
            if not batch or len(rows)>=total: break
            p+=1
        needle=_norm(wd); scored=[]
        for i,row in enumerate(rows):
            if not isinstance(row,dict): continue
            hay=_norm(_s(row.get("vod_name")))
            if not hay or needle not in hay: continue
            level=0 if hay==needle else (1 if hay.startswith(needle) else 2)
            scored.append((level,len(hay)-len(needle),i,row))
        scored.sort(key=lambda x:(x[0],x[1],x[2])); ranked=[]; seen=set()
        for x in scored:
            vid=_s(x[3].get("vod_id")).strip()
            if vid and vid not in seen: seen.add(vid); ranked.append(x[3])
        start=(page-1)*20; items=[self._card(x) for x in ranked[start:start+20]]; total=len(ranked)
        return {"page":page,"pagecount":max(1,(total+19)//20) if total else 1,"limit":20,"total":total,"list":items}
    def _eps(self,urls,vid):
        if not isinstance(urls,list): return ""
        rows=[]; seen=set()
        for row in urls:
            if not isinstance(row,dict) or row.get("isApp"): continue
            v=_s(row.get("vurl_id")).strip()
            if not v.isdigit() or v in seen: continue
            seen.add(v); rows.append((int(row.get("sort") or 0),row,v,_s(row.get("resolution")).strip()))
        rows.sort(key=lambda x:x[0]); parts=[]
        for i,(_,row,v,res) in enumerate(rows):
            name=_s(row.get("name")).strip() or str(i+1); name=name.replace("$","＄").replace("#","＃")
            parts.append(name+"$"+vid+":"+v+":"+(res or "1080"))
        return "#".join(parts)
    def detailContent(self,array):
        ids=array if isinstance(array,(list,tuple)) else [array]; out=[]
        for raw in ids:
            vid=_s(raw).strip()
            if not vid.isdigit(): continue
            d=self._web("/Resource/GetVodInfo",{"vod_id":int(vid)}); info=d.get("vodInfo") if isinstance(d.get("vodInfo"),dict) else {}
            if not info: continue
            pl=self._web("/Resource/GetOnePlayList",{"vod_id":int(vid),"page":1,"pageSize":0}); urls=pl.get("urls") if isinstance(pl.get("urls"),list) else []
            eps=self._eps(urls,vid); pic=_s(info.get("pic") or info.get("vod_pic")).strip(); pic=("https:"+pic) if pic.startswith("//") else pic
            out.append({"vod_id":_s(info.get("vod_id")).strip(),"vod_name":_s(info.get("vod_name")),"vod_pic":pic,"vod_remarks":self._remark(info),"vod_year":_s(info.get("vod_year")),"vod_area":_s(info.get("vod_area")),"vod_actor":_s(info.get("vod_actor")),"vod_director":_s(info.get("vod_director") or info.get("vod_directed")),"vod_content":_s(info.get("vod_use_content") or info.get("vod_content")),"vod_play_from":"瓜子" if eps else "","vod_play_url":eps})
        return {"list":out}
    def playerContent(self,flag,id,vip=False):
        raw=_s(id).split("$")[-1]; p=raw.split(":"); vod=p[0] if len(p)>0 else ""; vurl=p[1] if len(p)>1 else ""; res=p[2] if len(p)>2 else "1080"
        if not vod.isdigit() or not vurl.isdigit(): return {"parse":1,"url":"","header":""}
        data=self._app("/Resource/VurlDetail/showOne",{"vod_d_id":int(vod),"vurl_id":int(vurl),"domain_type":"8","resolution":res or "1080","type":"play"})
        u=_s((data or {}).get("url") or (data or {}).get("play_url") or (data or {}).get("m3u8_url")).strip()
        if not u.startswith("http"): return {"parse":1,"url":_s(id),"header":"","msg":"瓜子未返回可播放地址"}
        return {"parse":0,"url":u,"header":{"User-Agent":"okhttp/3.12.0"}}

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
