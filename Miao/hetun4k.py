# -*- coding: utf-8 -*-
import base64, json, os, random, re, string, time
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HT_APP="河豚"; HT_UA="okhttp/3.12.1"; HT_PKG="com.djlxxl.xcydzkj"; HT_VER="7.0.0.2"; HT_DKEY="ed5fdsgucxumegqa"
HT_BOOT="https://az1-1456692500.cos.ap-guangzhou.myqcloud.com/az1.txt"
HT_PUB="MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpWQ5uOy9PR0QTrsioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB"
HT_SAFE="V04XQZNYRWN6T0JODZFIAG5CTZB3PT0="; HT_IV="OC1A06E197EF10CF3F6058CA7A803B5E"
HT_RSA_N="abf12cd9863632fabb326b52b4f6df1dd8ae74a56168064814a8ca4a3a25bedc811529de1e4ddbe0f5148e8d0f36932a4be91f419ec9ab4b557cb383d50f08d06d4b588533cf0bd1f3d7aa98eeba43ea6d1ddafaf4f7f529590e6e3b2f4f474413aec8a8bde67e0c87bd8dcdc2fb3042bbf919498fd1f2cb702688a2b648b783"
SBOX = (
0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16)
RCON = [0x00,0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]

def _xt(a):
    a <<= 1
    return (a ^ 0x11b) if (a & 0x100) else a

def _expand(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [[key[4*i], key[4*i+1], key[4*i+2], key[4*i+3]] for i in range(nk)]
    for i in range(nk, 4*(nr+1)):
        t = w[i-1][:]
        if i % nk == 0:
            t = [SBOX[t[1]] ^ RCON[i//nk], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
        elif nk > 6 and i % nk == 4:
            t = [SBOX[t[0]], SBOX[t[1]], SBOX[t[2]], SBOX[t[3]]]
        w.append([w[i-nk][j] ^ t[j] for j in range(4)])
    return w, nr

def _enc_block(block, w, nr):
    s = [block[i] ^ w[i//4][i%4] for i in range(16)]
    for rnd in range(1, nr+1):
        s = [SBOX[x] for x in s]
        s = [s[4*((c+r)%4)+r] for c in range(4) for r in range(4)]
        if rnd != nr:
            out = [0]*16
            for c in range(4):
                i = 4*c; a0,a1,a2,a3 = s[i],s[i+1],s[i+2],s[i+3]
                out[i]   = _xt(a0) ^ _xt(a1) ^ a1 ^ a2 ^ a3
                out[i+1] = a0 ^ _xt(a1) ^ _xt(a2) ^ a2 ^ a3
                out[i+2] = a0 ^ a1 ^ _xt(a2) ^ _xt(a3) ^ a3
                out[i+3] = _xt(a0) ^ a0 ^ a1 ^ a2 ^ _xt(a3)
            s = out
        rk = w[4*rnd:4*rnd+4]
        s = [s[i] ^ rk[i//4][i%4] for i in range(16)]
    return bytes(s)

def _pad(data):
    n = 16 - len(data) % 16
    return data + bytes([n])*n

def _aes_ecb_b64(plain, key):
    if isinstance(key, str): key = key.encode()
    if isinstance(plain, str): plain = plain.encode()
    w, nr = _expand(key)
    d = _pad(plain)
    out = b''.join(_enc_block(d[i:i+16], w, nr) for i in range(0, len(d), 16))
    return base64.b64encode(out).decode()

def _aes_cbc_hex(plain, key, iv=None):
    if isinstance(key, str): key = key.encode()
    if isinstance(plain, str): plain = plain.encode()
    if iv is None: iv = key[:16]
    if isinstance(iv, str): iv = iv.encode()
    w, nr = _expand(key)
    d = _pad(plain)
    prev = list(iv); out = bytearray()
    for i in range(0, len(d), 16):
        blk = [d[i+j] ^ prev[j] for j in range(16)]
        e = _enc_block(blk, w, nr)
        out.extend(e); prev = list(e)
    return out.hex()

def _rsa_pkcs1_b64(text, n_hex, e=65537):
    if isinstance(text, str): text = text.encode()
    n = int(n_hex, 16) if isinstance(n_hex, str) else n_hex
    k = (n.bit_length()+7)//8
    ps = bytearray()
    while len(ps) < k - len(text) - 3:
        b = os.urandom(1)[0]
        if b: ps.append(b)
    em = b'\x00\x02' + bytes(ps) + b'\x00' + text
    return base64.b64encode(pow(int.from_bytes(em, 'big'), e, n).to_bytes(k, 'big')).decode()

def _der_ints(data):
    out=[]; i=0; n=len(data)
    while i<n:
        tag=data[i]; i+=1
        if i>=n: break
        b=data[i]; i+=1
        if b&128:
            k=b&127; l=int.from_bytes(data[i:i+k],'big'); i+=k
        else: l=b
        if i+l>n: break
        val=data[i:i+l]
        if tag==2: out.append(int.from_bytes(val,'big'))
        elif tag==0x30: out+=_der_ints(val)
        elif tag==3: out+=_der_ints(val[1:])
        i+=l
    return out

def _rsa_spki_b64(text, spki_b64):
    ints=_der_ints(base64.b64decode(spki_b64))
    return _rsa_pkcs1_b64(text, ints[0], ints[1])


MEDIA_RE=re.compile(r"\.(?:mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(?:\?.*)?$", re.I)

def varint(n):
    n=int(n); out=bytearray()
    while True:
        b=n & 127; n >>= 7
        if n: out.append(b|128)
        else: out.append(b); return bytes(out)

def p_int(no,v): return varint(no<<3)+varint(v)
def p_bytes(no,v):
    if not isinstance(v,(bytes,bytearray)): v=str('' if v is None else v).encode()
    return varint((no<<3)|2)+varint(len(v))+bytes(v)

def parse_pb(data):
    out={}; i=0; n=len(data)
    try:
        while i<n:
            tag,i=read_varint(data,i); no=tag>>3; wt=tag&7
            if wt==0: val,i=read_varint(data,i)
            elif wt==2:
                l,i=read_varint(data,i); val=data[i:i+l]; i+=l
            elif wt==1: val=data[i:i+8]; i+=8
            elif wt==5: val=data[i:i+4]; i+=4
            else: break
            out.setdefault(no,[]).append(val)
    except Exception: pass
    return out

def read_varint(d,i):
    n=0; r=1
    while i<len(d):
        b=d[i]; n+=(b&127)*r
        if not b&128: return n,i+1
        r*=128; i+=1
    raise ValueError('varint')

def one(f,no,default=None):
    a=f.get(no) if f else None
    return a[0] if a else default

def s_of(v):
    if v is None: return ''
    if isinstance(v,(bytes,bytearray)): return v.decode('utf-8','ignore')
    return str(v)

def rand_str(n):
    s=''.join(random.choice(string.ascii_letters+string.digits) for _ in range(n))
    return (s+'A'*40)[:n-1]+'='

def aes_ecb_b64(plain,key):
    return _aes_ecb_b64(plain, key)

def aes_cbc_hex(plain,key):
    return _aes_cbc_hex(plain, key, key[:16])

def rsa_b64(text, b64key=None):
    if b64key:
        return _rsa_spki_b64(text, b64key)
    return _rsa_pkcs1_b64(text, HT_RSA_N, 65537)

def headers(proto=False, use_pub=False, dyn=''):
    n=str(int(time.time()*1000)); r=rand_str(16); i=(''.join(random.choice('0123456789ABCDEF') for _ in range(32)))
    s=HT_VER.replace('.','')
    a={"country":"CN","vName":HT_VER,"cpuId":"MT6893Z%2FCZA","young":0,"facturer":"Xiaomi","pkg":HT_PKG,"uuid":i,"resolution":"1080x2272","mac":"02%3A00%3A00%3A00%3A00%3A00","abid":"397","model":"M2012K11AC","plat":"android","udid":i,"dpi":"440","net":"1","lang":"zh","brand":"Xiaomi","density":"2.75","appName":HT_APP,"cpu":"arm64-v8a","chid":"10000","carrier":"%E8%81%94%E9%80%9A","_vOsCode":30,"vOs":"11","v":1,"tenantId":"","vApp":s,"device":0,"androidID":i.lower()[:16]}
    a["sig"]=rsa_b64(n+r+s,HT_PUB if (use_pub or not dyn) else dyn)
    a["random_str"]=r; a["timestamp"]=int(n)
    o=aes_ecb_b64(n+r,HT_IV)
    a["sig2"]=o[:8]; a["sig3"]=o[8:]
    c=aes_cbc_hex(json.dumps(a,separators=(',',':'),ensure_ascii=False),HT_DKEY)
    return {"User-Agent":HT_UA,"Accept":"application/x-protobuf" if proto else "application/json","Content-Type":"application/x-protobuf" if proto else "application/json; charset=utf-8","publicParams":'{"paramsData":"'+c+'"}'}

def secure(params):
    e=str(int(time.time()*1000)); n=rand_str(8); r=rand_str(20)
    kv='&'.join('%s=%s'%(k,params[k]) for k in params if params[k] is not None and str(params[k])!='')
    s=n+aes_ecb_b64(kv+e,HT_SAFE)
    return p_bytes(1,s[:20])+p_bytes(2,s[20:])+p_bytes(3,r)+p_int(4,int(e))+p_bytes(5,n)

class Hetun:
    def __init__(self): self.host=''; self.dyn=''; self.ts=0; self.s=requests.Session()
    def req(self,url,data=None,hdrs=None,timeout=18):
        try:
            r=self.s.post(url,data=data,headers=hdrs,timeout=timeout,verify=False) if data is not None else self.s.get(url,headers=hdrs,timeout=timeout,verify=False)
            return r.content or b''
        except Exception as ex:
            return b''
    def ensure(self):
        if self.host: return True
        if self.host and time.time()*1000-self.ts<6e5: return True
        b=self.req(HT_BOOT,None,{"User-Agent":HT_UA},10)
        try: e=json.loads(b.decode()).get('domain','').rstrip('/')
        except Exception: e=''
        if not e: return False
        self.host=e
        try:
            n=int(time.time()*1000); r=rand_str(16)
            body=p_int(1,n)+p_bytes(2,rsa_b64(str(n)+r))+p_bytes(3,rand_str(16))+p_bytes(4,r)+p_bytes(5,rand_str(16))
            resp=self.req(e+"/api/v5/find/app/zone",body,headers(True,True))
            a=parse_pb(one(parse_pb(resp),3,b'') or b'')
            self.dyn=''.join(s_of(one(a,k)) for k in (2,3,4,5))
        except Exception: self.dyn=''
        self.ts=time.time()*1000
        return True
    def api(self,path,params,retry=True):
        if not self.ensure(): return {}
        body=secure(params)
        resp=self.req(self.host+path,body,headers(True,False,self.dyn))
        r=parse_pb(resp); msg=s_of(one(r,2)); data=parse_pb(one(r,3,b'') or b'')
        if data: return data
        if retry and any(x in msg for x in ('RSA','签名','过期')):
            self.host=''; self.dyn=''; self.ts=0
            return self.api(path,params,False)
        return {}
    def jget(self,path):
        if not self.ensure(): return {}
        b=self.req(self.host+path,None,headers(False))
        try: return json.loads(b.decode()) or {}
        except Exception: return {}

def ht_cover(buf):
    if not isinstance(buf,(bytes,bytearray)) or not buf: return ''
    e=parse_pb(buf)
    for n in (2,1):
        r=s_of(one(e,n))
        if r.startswith('http') and '$' not in r and len(r)<300 and (re.search(r'\.(?:jpe?g|png|webp|gif|bmp|avif)(?:\?|$)',r,re.I) or 'img' in r): return r
    return ''

def ht_vod(buf):
    e=parse_pb(buf); name=s_of(one(e,5))
    if not name: return None
    r=s_of(one(e,15)).split(',')
    return {'vod_id':s_of(one(e,3)),'vod_name':name,'vod_pic':ht_cover(one(e,2)),'vod_remarks':s_of(one(e,13)),'vod_year':s_of(one(e,14)),'vod_area':s_of(one(e,1)),'type_name':r[-1]}

def ht_items(fields):
    out=[]; seen=set()
    for r in (fields.get(1) if fields else []) or []:
        v=ht_vod(r)
        if v and v['vod_id'] and v['vod_id'] not in seen:
            seen.add(v['vod_id']); out.append(v)
    return out

def _extract(h, q):
    r=h.api('/api/proto/v5/drama/search',{"searchKeys":q,"page":"1","pagesize":"21"})
    return ht_items(r)


try:
    from base.spider import Spider as _Base
except Exception:
    class _Base(object): pass


class Spider(_Base):
    def __init__(self):
        self._h = Hetun()
        self._pick = {}

    def getName(self): return '河豚4K'

    def _filters(self, cls):
        def opt(vals):
            return [{'n':'全部','v':''}]+[{'n':str(v),'v':str(v)} for v in vals]
        years=[str(y) for y in range(2026,2014,-1)]
        sort=opt(['最新','最热','评分']); area=opt(['内地','香港','台湾','美国','韩国','日本','泰国','印度','法国','英国','德国','其他'])
        year=opt(years); lang=opt(['国语','英语','日语','韩语','粤语','法语']); typ=opt(['动作','喜剧','爱情','科幻','恐怖','剧情','战争','犯罪','悬疑','动画','纪录片','伦理','冒险','奇幻'])
        out={}
        for c in cls:
            tid=str(c.get('type_id',''))
            if tid=='29': out[tid]=[]
            elif tid in ('27','28'): out[tid]=[{'key':'排序','name':'排序','value':sort},{'key':'地区','name':'地区','value':area},{'key':'年份','name':'年份','value':year},{'key':'类型','name':'类型','value':typ}]
            else: out[tid]=[{'key':'排序','name':'排序','value':sort},{'key':'地区','name':'地区','value':area},{'key':'年份','name':'年份','value':year},{'key':'语言','name':'语言','value':lang},{'key':'类型','name':'类型','value':typ}]
        return out

    def _home(self):
        t=[]
        try:
            d=self._h.jget('/api/v3/drama/getCategory?orderBy=type_id')
            for n in d.get('data') or []:
                if n and n.get('id') and n.get('name')!='公告':
                    t.append({'type_id':str(n['id']),'type_name':str(n['name'])})
        except Exception: pass
        if not t:
            t=[{'type_id':'21','type_name':'电影'},{'type_id':'22','type_name':'剧集'},{'type_id':'25','type_name':'动漫'},{'type_id':'26','type_name':'综艺'},{'type_id':'27','type_name':'短剧'},{'type_id':'28','type_name':'漫剧'},{'type_id':'30','type_name':'纪录片'}]
        return t

    def homeContent(self, filter=False):
        cls=self._home()
        r={'class':cls}
        if filter: r['filters']=self._filters(cls)
        return r

    def homeVideoContent(self):
        r=self._h.api('/api/proto/v5/drama/category',{'pagesize':'21','typeId1':'21','page':'1','vodOrderBy':'最热','vodArea':'','vodLang':'','vodClass':'','vodYear':''})
        return {'list':ht_items(r)}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try: n=max(1,int(str(pg or '1')))
        except Exception: n=1
        e=extend if isinstance(extend,dict) else {}
        r=self._h.api('/api/proto/v5/drama/category',{'pagesize':'21','typeId1':str(tid or '21'),'page':str(n),'vodOrderBy':str(e.get('排序') or '最新'),'vodArea':str(e.get('地区') or ''),'vodLang':str(e.get('语言') or ''),'vodClass':str(e.get('类型') or ''),'vodYear':str(e.get('年份') or '')})
        items=ht_items(r); more=len(items)>=21
        return {'list':items,'page':n,'pagecount':n+1 if more else n,'limit':21,'total':(n*21 if more else (n-1)*21+len(items))}

    def searchContent(self, key, quick=False, pg='1'):
        try: n=max(1,int(str(pg or '1')))
        except Exception: n=1
        wd=str(key or '').strip()
        if not wd: return {'list':[],'page':n,'pagecount':n}
        r=self._h.api('/api/proto/v5/drama/search',{'searchKeys':wd,'page':str(n),'pagesize':'21'})
        items=ht_items(r); more=len(items)>=21
        return {'list':items,'page':n,'pagecount':n+1 if more else n}

    def detailContent(self, ids):
        try:
            vid=str(ids[0] if isinstance(ids,(list,tuple)) else ids).strip()
            i=self._h.api('/api/proto/v5/drama/getDetail',{'id':vid})
            if not i or not i.keys(): return {'list':[]}
            groups={}; order=[]
            for c in i.get(29,[]) or []:
                try: l=parse_pb(c)
                except Exception: continue
                d=s_of(one(l,4))
                if not d: continue
                f=s_of(one(l,3)) or s_of(one(l,2)) or '第1集'
                p=s_of(one(l,9)); h=s_of(one(l,10)) or p or '未知'
                g=(h+' ('+p+')') if (p and h!=p) else h
                g=g.replace('$','').replace('#',''); f=f.replace('$','').replace('#','')
                if MEDIA_RE.search(d): y=d
                else: y=base64.urlsafe_b64encode((p+'\n'+d).encode()).decode().rstrip('=')
                if g not in groups:
                    groups[g]=[]; order.append(g)
                groups[g].append(f+'$'+y)
            if not order:
                return {'list':[{'vod_id':vid,'vod_name':s_of(one(i,9)),'vod_pic':ht_cover(one(i,2)),'vod_actor':s_of(one(i,25)),'vod_director':s_of(one(i,12)),'vod_area':s_of(one(i,1)),'vod_year':s_of(one(i,18)),'vod_remarks':s_of(one(i,26)),'vod_content':s_of(one(i,6)),'vod_play_from':'','vod_play_url':''}]}
            def rank(u):
                m=u.lower()
                return 0 if '4k' in m else (1 if '蓝光' in u else (2 if ('超清' in u or '高清' in u) else 3))
            order2=sorted(order,key=lambda u:(rank(u),order.index(u)))
            return {'list':[{'vod_id':vid,'vod_name':s_of(one(i,9)),'vod_pic':ht_cover(one(i,2)),'vod_actor':s_of(one(i,25)),'vod_director':s_of(one(i,12)),'vod_area':s_of(one(i,1)),'vod_year':s_of(one(i,18)),'vod_remarks':s_of(one(i,26)),'vod_content':s_of(one(i,6)),'vod_play_from':'$$$'.join(order2),'vod_play_url':'$$$'.join('#'.join(groups[u]) for u in order2)}]}
        except Exception:
            return {'list':[]}

    def playerContent(self, flag, vid, vip_flags=None):
        header={'User-Agent':HT_UA}
        try:
            raw=str(vid or '').strip()
            if MEDIA_RE.search(raw):
                return {'parse':0,'playUrl':'','url':raw,'header':header}
            raw=raw.replace('-','+').replace('_','/')
            raw=raw+'='*((4-len(raw)%4)%4)
            s=base64.b64decode(raw).decode('utf-8','ignore')
            if '\n' not in s:
                return {'parse':1,'playUrl':'','url':'','header':header}
            src,path=s.split('\n',1)
            o=self._h.api('/api/proto/v5/videoUsableUrl',{'vodPlayFrom':src,'playUrl':path})
            url=s_of(one(o,1))
            if not url or not url.startswith('http'):
                return {'parse':1,'playUrl':'','url':'','header':header}
            for u in o.get(6,[]) or []:
                try:
                    m=parse_pb(u); k=s_of(one(m,1)); v=s_of(one(m,2))
                    if k and k.lower() not in ('user-agent','host','content-length','accept-encoding'): header[k]=v
                except Exception: pass
            return {'parse':0,'playUrl':'','url':url,'header':header}
        except Exception:
            return {'parse':1,'playUrl':'','url':'','header':header}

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
