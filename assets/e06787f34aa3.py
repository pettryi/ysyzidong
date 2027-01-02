
import string
import math
import base64,binascii,hashlib,hmac,json,os,random,re,sys,threading,time,uuid
import urllib.parse
import html as _html
try:
 import requests
 _SESSION=requests.Session()
 _SESSION.headers.update({"User-Agent":("Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) " "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 " "Mobile/15E148 Safari/604.1 NOX/1.0 Mobile/15E148"),})
except Exception:
 requests=None
 _SESSION=None
APP_VERSION="5.8.0"
APP_PACKAGE="com.recall.app"
APP_VERSION_CODE="58"
DEVICE_ID="758c5f90907b7eba"
APP_SIGNATURE=("EB:19:FD:A7:8F:67:99:CD:6C:F0:6F:A4:72:3F:7A:C7:E9:2E:95:79:6F:5B:" "60:EA:CD:D8:05:CF:3E:06:D9:71")
NOX_UA=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 " "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1 NOX/1.0 Mobile/15E148")
RSA_PUBLIC_BODY=("MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAq2wG1LBwIQFUdi4z0i0F" "mKpSXtLpfDc5igDLLlfgu6wPWnWkbJbrV+RCcQe/Uud2DzAiLoxXfc82F0Y216bI" "078x9c7cqqKibyTig9P36sOe25Zaz+dNg0CfvaANFryz+A51nNamJltY3Ipq2bmR" "feKvV8aYc0A8RKvY1rWV5G/9xjKEK4nW6xKG95tCKg8AZDglog3Bn3SnwBJfsKuT" "wpRSOun1qqTNKCj2yUZfM/eNuaLSXWrgo83BscV8vF06MuaC23EMOdwL4WZDBLfv" "x+V4MdjA5i/wFsMFGeNgw99MhQdiepb7N/8CV9+cEUiNxPRJKyOFeDARqaO85YGO" "pwIDAQAB")
RSA_PUBLIC_PEM=("-----BEGIN PUBLIC KEY-----\n"+"\n".join(RSA_PUBLIC_BODY[i:i+64]for i in range(0,len(RSA_PUBLIC_BODY),64))+"\n-----END PUBLIC KEY-----\n")
def _rsa_public_pems():
 return[RSA_PUBLIC_PEM]
_SBOX=bytes.fromhex("637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0" "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275" "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf" "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2" "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb" "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08" "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e" "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16")
_RCON=[0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36,0x6c,0xd8]
def _xtime(a):
 return((a<<1)^0x1b)&0xff if a&0x80 else(a<<1)&0xff
def _mul(a,b):
 r=0
 for _ in range(8):
  if b&1:
   r^=a
  b>>=1
  a=_xtime(a)
 return r
def _expand_key(key):
 nk=len(key)//4
 nr=nk+6
 w=[list(key[4*i:4*i+4])for i in range(nk)]
 for i in range(nk,4*(nr+1)):
  t=list(w[i-1])
  if i%nk==0:
   t=t[1:]+t[:1]
   t=[_SBOX[x]for x in t]
   t[0]^=_RCON[i//nk-1]
  elif nk>6 and i%nk==4:
   t=[_SBOX[x]for x in t]
  w.append([w[i-nk][j]^t[j]for j in range(4)])
 return w,nr
def _aes_encrypt_block(block,w,nr):
 s=list(block)
 def ark(rnd):
  for c in range(4):
   for r in range(4):
    s[r+4*c]^=w[rnd*4+c][r]
 ark(0)
 for rnd in range(1,nr+1):
  for i in range(16):
   s[i]=_SBOX[s[i]]
  for r in range(1,4):
   row=[s[r+4*c]for c in range(4)]
   row=row[r:]+row[:r]
   for c in range(4):
    s[r+4*c]=row[c]
  if rnd!=nr:
   for c in range(4):
    a=s[4*c:4*c+4]
    s[4*c+0]=_mul(a[0],2)^_mul(a[1],3)^a[2]^a[3]
    s[4*c+1]=a[0]^_mul(a[1],2)^_mul(a[2],3)^a[3]
    s[4*c+2]=a[0]^a[1]^_mul(a[2],2)^_mul(a[3],3)
    s[4*c+3]=_mul(a[0],3)^a[1]^a[2]^_mul(a[3],2)
  ark(rnd)
 return bytes(s)
def _gf_mul(x,y):
 R=0xe1<<120
 z=0
 v=y
 for i in range(128):
  if(x>>(127-i))&1:
   z^=v
  if v&1:
   v=(v>>1)^R
  else:
   v>>=1
 return z
def _ghash(h,data):
 y=0
 for i in range(0,len(data),16):
  blk=data[i:i+16].ljust(16,b"\x00")
  y=_gf_mul(y^int.from_bytes(blk,"big"),h)
 return y.to_bytes(16,"big")
def aes_gcm_encrypt(key,plaintext,aad=b"",iv=None):
 if len(key)not in(16,24,32):
  raise ValueError("bad key length")
 if iv is None:
  iv=os.urandom(12)
 w,nr=_expand_key(key)
 h=int.from_bytes(_aes_encrypt_block(b"\x00"*16,w,nr),"big")
 j0=iv+b"\x00\x00\x00\x01"
 ctr=int.from_bytes(j0,"big")
 ct=bytearray()
 for i in range(0,len(plaintext),16):
  ctr=(ctr&~0xffffffff)|((ctr+1)&0xffffffff)
  ks=_aes_encrypt_block(ctr.to_bytes(16,"big"),w,nr)
  ct+=bytes(a^b for a,b in zip(plaintext[i:i+16],ks))
 ct=bytes(ct)
 aad_p=aad+b"\x00"*((-len(aad))%16)
 ct_p=ct+b"\x00"*((-len(ct))%16)
 s=_ghash(h,aad_p+ct_p+(len(aad)*8).to_bytes(8,"big")+(len(ct)*8).to_bytes(8,"big"))
 tag=bytes(a^b for a,b in zip(s,_aes_encrypt_block(j0,w,nr)))
 return iv+ct+tag
def aes_gcm_decrypt(key,blob):
 if len(blob)<28:
  raise ValueError("too short")
 iv,ct,tag=blob[:12],blob[12:-16],blob[-16:]
 w,nr=_expand_key(key)
 h=int.from_bytes(_aes_encrypt_block(b"\x00"*16,w,nr),"big")
 j0=iv+b"\x00\x00\x00\x01"
 aad=b""
 s=_ghash(h,aad+ct+b"\x00"*((-len(ct))%16)+(0).to_bytes(8,"big")+(len(ct)*8).to_bytes(8,"big"))
 exp=bytes(a^b for a,b in zip(s,_aes_encrypt_block(j0,w,nr)))
 if not hmac.compare_digest(exp,tag):
  raise ValueError("gcm tag mismatch")
 ctr=int.from_bytes(j0,"big")
 pt=bytearray()
 for i in range(0,len(ct),16):
  ctr=(ctr&~0xffffffff)|((ctr+1)&0xffffffff)
  ks=_aes_encrypt_block(ctr.to_bytes(16,"big"),w,nr)
  pt+=bytes(a^b for a,b in zip(ct[i:i+16],ks))
 return bytes(pt)
def _mgf1(seed,length):
 out=b""
 c=0
 while len(out)<length:
  out+=hashlib.sha256(seed+c.to_bytes(4,"big")).digest()
  c+=1
 return out[:length]
def _der_len(buf,i):
 n=buf[i]
 i+=1
 if n<0x80:
  return n,i
 k=n&0x7f
 v=int.from_bytes(buf[i:i+k],"big")
 return v,i+k
def _rsa_pub_from_pem(pem):
 body="".join(l.strip()for l in pem.splitlines()if "-----" not in l)
 der=base64.b64decode(body)
 _,i=_der_len(der,1)
 assert der[i]==0x30,"expect AlgorithmIdentifier"
 alen,i=_der_len(der,i+1)
 i+=alen
 assert der[i]==0x03,"expect BIT STRING"
 blen,i=_der_len(der,i+1)
 i+=1
 assert der[i]==0x30,"expect RSAPublicKey SEQUENCE"
 rlen,i=_der_len(der,i+1)
 assert der[i]==0x02,"expect INTEGER n"
 nlen,i=_der_len(der,i+1)
 n=int.from_bytes(der[i:i+nlen],"big")
 i+=nlen
 assert der[i]==0x02,"expect INTEGER e"
 elen,i=_der_len(der,i+1)
 e=int.from_bytes(der[i:i+elen],"big")
 return n,e
RSA_PUBLIC_PEMS=_rsa_public_pems()
_RSA_KEYS=[_rsa_pub_from_pem(p)for p in RSA_PUBLIC_PEMS]
_RSA_N,_RSA_E=_RSA_KEYS[0]
def rsa_oaep_encrypt(msg,idx=0):
 n,e=_RSA_KEYS[idx]
 hlen=32
 k=(n.bit_length()+7)//8
 if len(msg)>k-2*hlen-2:
  raise ValueError("message too long")
 lhash=hashlib.sha256(b"").digest()
 ps=b"\x00"*(k-len(msg)-2*hlen-2)
 db=lhash+ps+b"\x01"+msg
 seed=os.urandom(hlen)
 masked_db=bytes(a^b for a,b in zip(db,_mgf1(seed,k-hlen-1)))
 masked_seed=bytes(a^b for a,b in zip(seed,_mgf1(masked_db,hlen)))
 em=b"\x00"+masked_seed+masked_db
 return pow(int.from_bytes(em,"big"),e,n).to_bytes(k,"big")
def b64e(b):
 return base64.b64encode(b).decode()
def b64d(s):
 if isinstance(s,str):
  s=s.encode()
 return base64.b64decode(s)
def rand_b64(nbytes):
 return b64e(os.urandom(nbytes))
def hmac_sha256_hex(key_b64,data):
 key=b64d(key_b64)
 if isinstance(data,str):
  data=data.encode("utf-8")
 return hmac.new(key,data,hashlib.sha256).hexdigest()
def build_envelope(aes_key_b64,hmac_key_b64,descriptor):
 plain=json.dumps(descriptor,separators=(",",":"),ensure_ascii=False).encode("utf-8")
 c=b64e(aes_gcm_encrypt(b64d(aes_key_b64),plain))
 n=rand_b64(16)
 t=str(int(time.time()*1000))
 s=hmac_sha256_hex(hmac_key_b64,c+t+n)
 return{"c":c,"s":s,"n":n,"t":t}
def evp_bytes_to_key(password,salt,keylen=32,ivlen=16,md="md5"):
 d=b""
 prev=b""
 while len(d)<keylen+ivlen:
  prev=hashlib.new(md,prev+password+salt).digest()
  d+=prev
 return d[:keylen],d[keylen:keylen+ivlen]
def pbkdf2_key_iv(password,salt,iterations=1000,keylen=32,ivlen=16,md="sha1"):
 dk=hashlib.pbkdf2_hmac(md,password,salt,iterations,keylen+ivlen)
 return dk[:keylen],dk[keylen:keylen+ivlen]
def _looks_like_plain(pt):
 if len(pt)<8:
  return False
 try:
  t=pt.decode("utf-8")
 except Exception:
  return False
 t=t.strip()
 return t.startswith("{")and t.endswith("}")or t.startswith("[")and t.endswith("]")
RESOURCE_BASE="http://110.42.52.180:6688/app"
RELAY_BASE="http://110.42.52.180:8167"
AES_KEY=""
HMAC_KEY=""
def _http_get(url,timeout=15):
 try:
  if _SESSION is not None:
   r=_SESSION.get(url,headers={"User-Agent":NOX_UA},timeout=timeout)
   if r.status_code==200:
    return r.text
   return None
  import urllib.request
  req=urllib.request.Request(url,headers={"User-Agent":NOX_UA})
  with urllib.request.urlopen(req,timeout=timeout)as resp:
   if resp.getcode()==200:
    return resp.read().decode("utf-8","replace")
 except Exception:
  pass
 return None
CHALLENGE_RESPONSE_MODE=os.environ.get("NOX_CR_MODE","native")
CR_HMAC_KEY=(b"5f555918ec7d1f2c93e98bbfc2b65208f8a8b69168e2d7f2528f591c7901ac32")
def make_challenge_response(temp_key,temp_key_b64,challenge,device_id,mode=None):
 mode=mode or CHALLENGE_RESPONSE_MODE
 ch=challenge.encode("utf-8")
 did=device_id.encode("utf-8")
 if mode=="native":
  return hmac.new(CR_HMAC_KEY,ch+b"|"+did,hashlib.sha256).hexdigest()
 if mode=="hmac_device_id":
  return hmac.new(did,ch,hashlib.sha256).hexdigest()
 if mode=="hmac_temp_key":
  return hmac.new(temp_key,ch,hashlib.sha256).hexdigest()
 if mode=="hmac_challenge_device":
  return hmac.new(ch,did,hashlib.sha256).hexdigest()
 if mode=="hmac_challenge_temp_key":
  return hmac.new(ch,temp_key,hashlib.sha256).hexdigest()
 if mode=="sha_challenge_device":
  return hashlib.sha256(ch+did).hexdigest()
 if mode=="sha_device_challenge":
  return hashlib.sha256(did+ch).hexdigest()
 if mode=="hmac_device_id_temp_key":
  return hmac.new(did,temp_key+ch,hashlib.sha256).hexdigest()
 if mode=="hmac_temp_key_device":
  return hmac.new(temp_key,did+ch,hashlib.sha256).hexdigest()
 if mode=="hmac_signature_challenge":
  return hmac.new(bytes.fromhex(APP_SIGNATURE.replace(":","").lower()),ch,hashlib.sha256).hexdigest()
 raise ValueError("unknown challenge_response mode: %s"%mode)
class NoXClient(object):
 def __init__(self,base=None,device_id=None):
  self.base=(base or RELAY_BASE or "").rstrip("/")
  self.device_id=device_id or DEVICE_ID
  self.aes_key=AES_KEY
  self.hmac_key=HMAC_KEY
  self.expires_at=0
  self._token=""
  self._key_idx=0
  self._lock=threading.RLock()
  self._last_req=0.0
  self.MIN_INTERVAL=float(os.environ.get("NOX_MIN_INTERVAL","1.2"))
 def _throttle(self):
  wait=self.MIN_INTERVAL-(time.time()-self._last_req)
  if wait>0:
   time.sleep(wait)
  self._last_req=time.time()
 def _http(self,method,url,data=None,headers=None,timeout=12):
  h=dict(headers or{})
  h.setdefault("User-Agent",NOX_UA)
  h.setdefault("Accept","*/*")
  if _SESSION is not None:
   try:
    if method=="GET":
     r=_SESSION.get(url,headers=h,timeout=timeout)
    else:
     r=_SESSION.post(url,data=data,headers=h,timeout=timeout)
    return r.status_code,r.content
   except Exception as e:
    last=e
  else:
   last=RuntimeError("requests 不可用")
  try:
   import urllib.request
   req=urllib.request.Request(url,data=data,headers=h,method=method)
   with urllib.request.urlopen(req,timeout=timeout)as resp:
    return resp.getcode(),resp.read()
  except Exception as e:
   raise RuntimeError("HTTP %s %s 失败: %s"%(method,url,e))from last
 def _post(self,path,body_bytes,headers=None):
  if not self.base:
   raise RuntimeError("RELAY_BASE 未配置")
  url=self.base+path
  h={"Content-Type":"application/octet-stream"}
  if headers:
   h.update(headers)
  return self._http("POST",url,body_bytes,h,20)
 def _req_headers(self,env,trace=None):
  ts=env["t"]
  trace=trace or env["n"]
  token=hmac_sha256_hex(self.hmac_key,env["c"]+ts+trace)
  return{"X-Req-Id":self.device_id,"X-Req-Ts":ts,"X-Req-Trace":trace,"X-Req-Token":token,}
 def _app_headers(self):
  h={"x-device-id":self.device_id,"x-app-package":APP_PACKAGE,"x-app-signature":APP_SIGNATURE,"x-app-version-code":APP_VERSION_CODE,"x-app-version-name":APP_VERSION,"Content-Type":"application/json","Accept":"*/*",}
  if ACCESS_TOKEN:
   h["Authorization"]="Bearer "+ACCESS_TOKEN
  return h
 def fetch_challenge(self):
  code,body=self._get("/api/captcha/rotate/init",timeout=10)
  if code!=200:
   return None
  try:
   j=json.loads(body.decode("utf-8"))
  except Exception:
   return None
  d=j.get("data")or{}
  if isinstance(d,dict):
   return d.get("id")or d.get("challenge")
  return None
 def _get(self,path,timeout=12):
  url=self.base+path
  try:
   return self._http("GET",url,None,self._app_headers(),timeout)
  except Exception as e:
   return-1,str(e).encode()
 def handshake(self,challenge=None,challenge_response=None):
  if challenge is None:
   challenge=self.fetch_challenge()
  if not challenge:
   raise RuntimeError("取不到 captcha challenge (/api/captcha/rotate/init)")
  temp_key=os.urandom(32)
  tk_b64=base64.b64encode(temp_key).decode()
  if challenge_response is None:
   challenge_response=make_challenge_response(temp_key,tk_b64,challenge,self.device_id)
  plain=json.dumps({"temp_key":tk_b64,"device_id":self.device_id,"challenge":challenge,"challenge_response":challenge_response,},separators=(",",":")).encode("utf-8")
  blob=aes_gcm_encrypt(temp_key,plain)
  rsa_part=b64e(rsa_oaep_encrypt(temp_key))
  body=json.dumps({"data":rsa_part+"|"+b64e(blob)},separators=(",",":")).encode("utf-8")
  code,resp=self._post("/api/sync/preferences",body,self._app_headers())
  try:
   j=json.loads(resp.decode("utf-8"))
  except Exception:
   if code!=200:
    raise RuntimeError("handshake http %s"%code)
   raise RuntimeError("handshake: 非 JSON 响应 %r"%resp[:120])
  if j.get("code")!=0:
   raise RuntimeError("handshake 被拒: http=%s code=%s msg=%s (4006=结构/长度错, 4007=字段校验失败)"%(code,j.get("code"),j.get("msg")))
  raw=j.get("data")
  if isinstance(raw,str):
   raw=b64d(raw)
  plain_out=aes_gcm_decrypt(temp_key,raw)
  cfg=json.loads(plain_out.decode("utf-8"))
  self.aes_key=cfg.get("aes_key")or self.aes_key
  self.hmac_key=cfg.get("hmac_key")or self.hmac_key
  self.expires_at=cfg.get("expires_at")or 0
  AES_KEY=self.aes_key
  HMAC_KEY=self.hmac_key
  try:
   _save_session()
  except Exception:
   pass
  return cfg
 BUSINESS_MODE=os.environ.get("NOX_CALL_MODE","sync_push")
 def _send(self,payload,path):
  env=build_envelope(self.aes_key,self.hmac_key,payload)
  body_bytes=json.dumps({"bundle":env["c"]},separators=(",",":")).encode("utf-8")
  h=self._app_headers()
  h.update(self._req_headers(env))
  if self.BUSINESS_MODE=="direct":
   return self._post(path,body_bytes,h)
  return self._post("/api/sync/push",body_bytes,h)
 def call(self,method,path,query=None,body=None,headers=None):
  with self._lock:
   self._throttle()
   return self._call_locked(method,path,query,body,headers)
 def _call_locked(self,method,path,query=None,body=None,headers=None):
  if not self.aes_key:
   try:
    _restore_session()
   except Exception:
    pass
  if not self.aes_key:
   self.handshake()
  inner_headers=headers or{"X-App-Package":APP_PACKAGE,"X-App-Signature":APP_SIGNATURE,"X-App-Version-Code":APP_VERSION_CODE,"X-App-Version-Name":APP_VERSION,}
  payload={"method":method.upper(),"path":path,"query":query or "","headers":inner_headers,"body":body or ""}
  code,resp=self._send(payload,path)
  _retry_t0=time.time()
  for _wait in(1.0,2.0):
   if code==200:
    break
   if not(code==429 or b"4003" in resp or b"4002" in resp):
    break
   if time.time()-_retry_t0>8:
    break
   time.sleep(_wait)
   code,resp=self._send(payload,path)
  j=None
  try:
   j=json.loads(resp.decode("utf-8"))
  except Exception:
   pass
  raw=None
  if isinstance(j,dict):
   if isinstance(j.get("bundle"),str):
    raw=b64d(j["bundle"])
   elif isinstance(j.get("data"),str)and j.get("encrypted"):
    raw=b64d(j["data"])
   elif isinstance(j.get("data"),str)and j["data"].startswith("enc:"):
    raw=b64d(j["data"][4:])
  plain=None
  if raw is not None:
   try:
    plain=aes_gcm_decrypt(b64d(self.aes_key),raw).decode("utf-8")
   except Exception:
    plain=None
  if code!=200:
   raise RuntimeError("business call %s http %s: %s"%(path,code,(plain or resp[:160])))
  if plain is not None:
   try:
    return json.loads(plain)
   except Exception:
    return{"raw":plain}
  if j is not None:
   return j
  return{"raw":resp}
CLIENT=NoXClient()
try:
 from base.spider import Spider as _BaseSpider
except Exception:
 try:
  sys.path.append("..")
  from base.spider import Spider as _BaseSpider
 except Exception:
  class _BaseSpider(object):
   def log(self,msg):
    try:
     print("[NOX]",msg)
    except Exception:
     pass
def _log(msg):
 try:
  print("[NOX]",msg)
 except Exception:
  pass
 try:
  _diag(msg)
 except Exception:
  pass
_DIAG=[]
_DIAG_MAX=80
_DIAG_FILE=""
_DIAG_FILE_READY=False
_DIAG_KEYS=("诊断","诊断信息","自检","debug","diag","日志","状态")
def _diag_candidates():
 paths=[]
 try:
  from java import jclass
  context=jclass("com.chaquo.python.Python").getPlatform().getApplication()
  try:
   value=context.getExternalFilesDir(None)
   if value:
    paths.append(str(value))
  except Exception:
   pass
  try:
   value=context.getFilesDir()
   if value:
    paths.append(str(value))
  except Exception:
   pass
 except Exception:
  pass
 for path in("/storage/emulated/0/Download","/sdcard/Download"):
  try:
   if os.path.isdir(path):
    paths.append(path)
  except Exception:
   pass
 try:
  import tempfile
  paths.append(tempfile.gettempdir())
 except Exception:
  pass
 try:
  paths.append(os.path.join(os.path.expanduser("~"),".zhuoyi"))
 except Exception:
  pass
 return paths
def _diag_file():
 global _DIAG_FILE,_DIAG_FILE_READY
 if _DIAG_FILE_READY:
  return _DIAG_FILE
 _DIAG_FILE_READY=True
 for root in _diag_candidates():
  try:
   if not root or not os.path.isdir(root):
    continue
   path=os.path.join(root,"zhuoyi-diag.log")
   with open(path,"a",encoding="utf-8")as fh:
    fh.write("")
   _DIAG_FILE=path
   break
  except Exception:
   continue
 return _DIAG_FILE
def _diag(msg):
 try:
  line="%s %s"%(time.strftime("%m-%d %H:%M:%S"),msg)
  _DIAG.append(line)
  if len(_DIAG)>_DIAG_MAX:
   _DIAG.pop(0)
 except Exception:
  pass
 try:
  path=_diag_file()
  if path:
   with open(path,"a",encoding="utf-8")as fh:
    fh.write(line+"\n")
 except Exception:
  pass
def _diag_text():
 rows=["【追忆影视 诊断】","","requests=%s  python=%s"%(globals().get("requests")is not None,sys.version.split()[0]),"base=%s"%(globals().get("RELAY_BASE")or "(未发现)"),"登录=%s  账号=%s"%("已登录" if globals().get("ACCESS_TOKEN")else "未登录",globals().get("_CUR_ACCOUNT")or "游客"),"诊断日志=%s"%(_diag_file()or "不可写"),""]
 rows.extend(_DIAG[-40:]or["(暂无记录)"])
 return "\n".join(rows)
_SRC_BY_FLAG={}
ACCESS_TOKEN=""
REFRESH_TOKEN=""
_STATE={}
_STATE_PATH=""
_ACCT_LAST_LOGIN=0.0
_ACCT_LOGIN_COOLDOWN=5.0
_ROTATE_LAST=0.0
_ROTATE_COOLDOWN=30.0
_AUTO_REGISTER=True
_AUTO_DONE=False
_AUTO_ERR=""
_PARSE_CACHE={}
_PARSE_CACHE_TTL=90
_HOME_DEADLINE=25
_PROBE_TIMEOUT=8
_BUILTIN_ACCOUNTS=[("noxupja2jdf7","Nxo8sRaBoNaK1O"),("noxujzuus5fq","Nx2zMEUgiogQJL"),]
_ACCT_IDX=-1
_CUR_ACCOUNT=""
_INVITE_CODE=""
def _login(name,password,remember=False):
 global REFRESH_TOKEN
 body=json.dumps({"name":name,"password":password},separators=(",",":"))
 r=CLIENT.call("POST","/api/auth/login",body=body)
 d=_unwrap(r)
 if not isinstance(d,dict):
  raise RuntimeError("登录响应异常: %r"%(d,))
 tok=""
 for k in("access_token","jwt_access_token","token"):
  if d.get(k):
   tok=str(d[k])
   break
 if not tok:
  raise RuntimeError("登录响应里没有 token: %s"%json.dumps(d,ensure_ascii=False)[:160])
 try:
  REFRESH_TOKEN=str(d.get("refresh_token")or "")
 except Exception:
  REFRESH_TOKEN=""
 if remember:
  _remember_account(name,password,tok,REFRESH_TOKEN)
 return tok
def _jwt_exp(tok):
 try:
  p=str(tok).split(".")[1]
  p+="="*((4-len(p)%4)%4)
  d=json.loads(base64.urlsafe_b64decode(p.encode("ascii")).decode("utf-8","replace"))
  return int(d.get("exp")or 0)
 except Exception:
  return 0
def _state_paths():
 paths=[]
 if _STATE_PATH:
  paths.append(_STATE_PATH)
 try:
  from java import jclass
  context=jclass("com.chaquo.python.Python").getPlatform().getApplication()
  for getter in("getExternalFilesDir","getFilesDir"):
   try:
    if getter=="getExternalFilesDir":
     folder=context.getExternalFilesDir(None)
    else:
     folder=context.getFilesDir()
    if folder:
     paths.append(os.path.join(str(folder),"zhuoyi","account.json"))
   except Exception:
    pass
 except Exception:
  pass
 try:
  paths.append(os.path.join(os.path.expanduser("~"),".zhuoyi","account.json"))
 except Exception:
  pass
 try:
  paths.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),"zhuoyi-account.json"))
 except Exception:
  pass
 try:
  import tempfile
  paths.append(os.path.join(tempfile.gettempdir(),"zhuoyi-account.json"))
 except Exception:
  pass
 out=[]
 for p in paths:
  if p and p not in out:
   out.append(p)
 return out
def _load_account_state():
 global _STATE
 for p in _state_paths():
  try:
   if os.path.exists(p):
    with open(p,"r",encoding="utf-8")as fh:
     v=json.load(fh)
    if isinstance(v,dict)and(v.get("account")or v.get("access_token")or v.get("refresh_token")):
     _STATE=v
     _log("已载入本机账号: %s"%(v.get("account")or "(仅token)"))
     return v
  except Exception:
   continue
 return None
def _save_account_state():
 if not isinstance(_STATE,dict):
  return False
 _STATE["updated_at"]=int(time.time())
 for p in _state_paths():
  try:
   folder=os.path.dirname(p)
   if folder:
    os.makedirs(folder,exist_ok=True)
   tmp=p+".tmp"
   with open(tmp,"w",encoding="utf-8")as fh:
    json.dump(_STATE,fh,ensure_ascii=False)
   os.replace(tmp,p)
   return True
  except Exception:
   continue
 _log("账号档案保存失败(所有路径都不可写), 每次启动都会重新注册; " "请在 ext 里指定 state_path 到可写目录")
 return False
def _ensure_device_id():
 global _STATE
 if not isinstance(_STATE,dict):
  _STATE={}
 did=str(_STATE.get("device_id")or "")
 if did:
  return did
 did=uuid.uuid4().hex[:16]
 _STATE["device_id"]=did
 _save_account_state()
 _log("已生成本机设备号: %s"%did)
 return did
def _remember_account(name,password,token,refresh=""):
 global _STATE
 if not isinstance(_STATE,dict):
  _STATE={}
 _STATE["account"]=str(name or "")
 _STATE["password"]=str(password or "")
 _STATE["access_token"]=str(token or "")
 _STATE["refresh_token"]=str(refresh or "")
 _STATE["exp"]=_jwt_exp(token)
 _save_account_state()
def _token_alive(tok,margin=120):
 if not tok:
  return False
 exp=_jwt_exp(tok)
 if not exp:
  return True
 return exp>int(time.time())+margin
def _refresh_session():
 global ACCESS_TOKEN,REFRESH_TOKEN
 rt=REFRESH_TOKEN or str(_STATE.get("refresh_token")or "")
 if not rt:
  return False
 try:
  r=CLIENT.call("POST","/api/auth/refresh",body=json.dumps({"refresh_token":rt},separators=(",",":")))
  d=_unwrap(r)
  if isinstance(d,dict):
   tok=d.get("access_token")or d.get("token")
   if tok:
    ACCESS_TOKEN=str(tok)
    new_rt=str(d.get("refresh_token")or rt)
    REFRESH_TOKEN=new_rt
    if isinstance(_STATE,dict):
     _STATE["access_token"]=ACCESS_TOKEN
     _STATE["refresh_token"]=new_rt
     _STATE["exp"]=_jwt_exp(ACCESS_TOKEN)
     _save_account_state()
    _log("会话已刷新")
    return True
 except Exception as e:
  _log("刷新会话失败: %s"%str(e)[:100])
 return False
def _relogin_own(force=False):
 global ACCESS_TOKEN,_ACCT_LAST_LOGIN
 name=str(_STATE.get("account")or "")
 pwd=str(_STATE.get("password")or "")
 if not name or not pwd:
  return False
 now=time.time()
 if not force and now-_ACCT_LAST_LOGIN<_ACCT_LOGIN_COOLDOWN:
  return False
 _ACCT_LAST_LOGIN=now
 try:
  ACCESS_TOKEN=_login(name,pwd,remember=True)
  _log("专属账号重新登录成功: %s"%name)
  try:
   _ensure_vip()
  except Exception:
   pass
  return True
 except Exception as e:
  _log("专属账号登录失败: %s"%str(e)[:90])
  return False
_ALLOW_VIP=os.environ.get("NOX_ALLOW_VIP","")not in("","0","false","False")
_SHOW_ALL=True
def _unwrap(resp):
 if resp is None:
  return{}
 if isinstance(resp,dict):
  for k in("data","result","payload"):
   if k in resp and isinstance(resp[k],(dict,list)):
    return resp[k]
  if "list" in resp and isinstance(resp["list"],list):
   return{"list":resp["list"]}
  return resp
 return resp
def _as_list(obj):
 if isinstance(obj,list):
  return obj
 if isinstance(obj,dict):
  for k in("list","items","rows","records","videos","data","categories","types","classes"):
   if isinstance(obj.get(k),list):
    return obj[k]
 return[]
def _pic(v):
 if isinstance(v,dict):
  return v.get("url")or v.get("cover")or v.get("image")or v.get("pic")or ""
 return v or ""
def _vod(vid,name,pic="",note=""):
 return{"vod_id":str(vid),"vod_name":str(name or ""),"vod_pic":_pic(pic),"vod_content":note}
try:
 import zlib as _zlib
except Exception:
 _zlib=None
def _cap_png_rgba(data):
 if data[:8]!=b'\x89PNG\r\n\x1a\n':
  raise ValueError('not png')
 pos=8
 idat=[]
 plte=None
 trns=None
 w=h=bd=ct=inter=0
 n=len(data)
 while pos+8<=n:
  ln=int.from_bytes(data[pos:pos+4],'big')
  typ=data[pos+4:pos+8]
  body=data[pos+8:pos+8+ln]
  pos+=12+ln
  if typ==b'IHDR':
   w=int.from_bytes(body[0:4],'big')
   h=int.from_bytes(body[4:8],'big')
   bd=body[8]
   ct=body[9]
   inter=body[12]
  elif typ==b'PLTE':
   plte=body
  elif typ==b'tRNS':
   trns=body
  elif typ==b'IDAT':
   idat.append(body)
  elif typ==b'IEND':
   break
 if inter:
  raise ValueError('interlaced png not supported')
 raw=_zlib.decompress(b''.join(idat))if _zlib else b''
 ch={0:1,2:3,3:1,4:2,6:4}.get(ct)
 if not ch:
  raise ValueError('bad color type')
 if bd not in(8,16)and ct!=3:
  raise ValueError('bad bit depth')
 stride=(w*ch*bd+7)//8
 fbpp=max(1,ch*bd//8)
 prev=bytearray(stride)
 rows=[]
 p=0
 for y in range(h):
  ft=raw[p]
  p+=1
  line=bytearray(raw[p:p+stride])
  p+=stride
  if ft==1:
   for i in range(fbpp,stride):
    line[i]=(line[i]+line[i-fbpp])&255
  elif ft==2:
   for i in range(stride):
    line[i]=(line[i]+prev[i])&255
  elif ft==3:
   for i in range(stride):
    a=line[i-fbpp]if i>=fbpp else 0
    line[i]=(line[i]+((a+prev[i])>>1))&255
  elif ft==4:
   for i in range(stride):
    a=line[i-fbpp]if i>=fbpp else 0
    b=prev[i]
    c=prev[i-fbpp]if i>=fbpp else 0
    pp=a+b-c
    pa=abs(pp-a)
    pb=abs(pp-b)
    pc=abs(pp-c)
    pr=a if(pa<=pb and pa<=pc)else(b if pb<=pc else c)
    line[i]=(line[i]+pr)&255
  elif ft!=0:
   raise ValueError('bad filter')
  rows.append(line)
  prev=line
 out=bytearray(w*h*4)
 if ct==6 and bd==8:
  for y in range(h):
   out[y*w*4:(y+1)*w*4]=rows[y]
 elif ct==2 and bd==8:
  for y in range(h):
   s=rows[y]
   o=y*w*4
   for i in range(w):
    out[o+i*4]=s[i*3]
    out[o+i*4+1]=s[i*3+1]
    out[o+i*4+2]=s[i*3+2]
    out[o+i*4+3]=255
 elif ct==0 and bd==8:
  for y in range(h):
   s=rows[y]
   o=y*w*4
   for i in range(w):
    g=s[i]
    out[o+i*4]=g
    out[o+i*4+1]=g
    out[o+i*4+2]=g
    out[o+i*4+3]=255
 elif ct==3:
  per=8//bd
  mask=(1<<bd)-1
  for y in range(h):
   s=rows[y]
   o=y*w*4
   for i in range(w):
    byte=s[i//per]
    shift=8-bd*(i%per)-bd
    idx=(byte>>shift)&mask
    out[o+i*4]=plte[idx*3]
    out[o+i*4+1]=plte[idx*3+1]
    out[o+i*4+2]=plte[idx*3+2]
    out[o+i*4+3]=trns[idx]if(trns and idx<len(trns))else 255
 else:
  raise ValueError('unsupported png variant')
 return w,h,out
def _cap_rot_size(n,deg):
 s=math.sin(math.pi*deg/180.0)
 c=math.cos(math.pi*deg/180.0)
 def rp(x,y):
  return x*c-y*s,x*s+y*c
 pts=[rp(n-1,0),rp(n-1,n-1),rp(0,n-1)]
 xs=[q[0]for q in pts]+[0.0]
 ys=[q[1]for q in pts]+[0.0]
 W=max(xs)-min(xs)+1
 H=max(ys)-min(ys)+1
 if W-math.floor(W)>0.1:
  W+=1
 if H-math.floor(H)>0.1:
  H+=1
 return int(W),int(H)
def _cap_samples(size,step):
 pts=[]
 for j in range(0,size,step):
  for i in range(0,size,step):
   pts.append((i,j,j*size+i))
 return pts
def _cap_resid(theta,size,base,thumb,pts,near=False):
 w,h=_cap_rot_size(size,theta)
 cX=w/2.0
 cY=h/2.0
 fx=(w-size)/2.0
 fy=(h-size)/2.0
 ang=math.radians(theta)
 c=math.cos(ang)
 s=math.sin(ang)
 dxo=max(0,min(((w-size)//2)+1,w-size))
 dyo=max(0,min(((h-size)//2)+1,h-size))
 tot=0.0
 cnt=0
 for(i,j,idx)in pts:
  if thumb[idx*4+3]<=128:
   continue
  dxf=dxo+i+0.5
  dyf=dyo+j+0.5
  ux=c*(dxf-cX)-s*(dyf-cY)+cX-fx-0.5
  uy=s*(dxf-cX)+c*(dyf-cY)+cY-fy-0.5
  x0=int(math.floor(ux))
  y0=int(math.floor(uy))
  if x0<0 or y0<0 or x0+1>=size or y0+1>=size:
   continue
  if near:
   dx=ux-(size/2.0-0.5)
   dy=uy-(size/2.0-0.5)
   if dx*dx+dy*dy>72.0*72.0:
    continue
  fxw=ux-x0
  fyw=uy-y0
  o=(y0*size+x0)*3
  o2=o+size*3
  w00=(1-fxw)*(1-fyw)
  w01=fxw*(1-fyw)
  w10=(1-fxw)*fyw
  w11=fxw*fyw
  k=idx*4
  for ch in range(3):
   v=base[o+ch]*w00+base[o+3+ch]*w01+base[o2+ch]*w10+base[o2+3+ch]*w11
   tot+=abs(v-thumb[k+ch])
   cnt+=1
 return(tot/cnt)if cnt else 1e9
def _cap_solve_angle(master_b64,thumb_b64,verbose=False):
 def dec(b):
  if isinstance(b,(bytes,bytearray)):
   return _cap_png_rgba(b)
  s=b.split(',',1)[-1]if ',' in b else b
  return _cap_png_rgba(base64.b64decode(s+'='*((4-len(s)%4)%4)))
 mw,mh,mp=dec(master_b64)
 tw,th,tp=dec(thumb_b64)
 size=tw
 off=(mw-size)//2
 base=[0.0]*(size*size*3)
 for j in range(size):
  srow=(off+j)*mw*4
  drow=j*size*3
  for i in range(size):
   k=srow+(off+i)*4
   o=drow+i*3
   base[o]=mp[k]
   base[o+1]=mp[k+1]
   base[o+2]=mp[k+2]
 coarse=_cap_samples(size,max(1,size//14))
 fine=_cap_samples(size,max(1,size//50))
 res=[]
 for th in range(0,360):
  r=_cap_resid(th,size,base,tp,coarse)
  res.append((r,th))
 res.sort()
 if verbose:
  for r,th in res[:5]:
   print('   coarse theta=%3d res=%.3f'%(th,r))
 cands=sorted(set([th for _,th in res[:8]]+[max(0,th-1)for _,th in res[:4]]+[min(359,th+1)for _,th in res[:4]]))
 res2=[]
 for th in cands:
  r=_cap_resid(th,size,base,tp,fine)
  res2.append((r,th))
 res2.sort()
 if verbose:
  for r,th in res2[:5]:
   print('   fine   theta=%3d res=%.3f'%(th,r))
 best=res2[0]
 if len(res2)>1 and res2[1][0]<=best[0]*1.15:
  full=_cap_samples(size,1)
  res3=sorted((_cap_resid(th,size,base,tp,full,near=True),th)for th in[best[1],res2[1][1]])
  best=res3[0]
  if verbose:
   print('   full   theta=%3d res=%.3f'%(best[1],best[0]))
 return int(best[1]),float(best[0])
def _cap_human_track(dx,n=30,y=40.0,seed=1,x0=0.0,t0=1700000000000,jit=1.5,span=700):
 rng=random.Random(seed)
 pts=[]
 for i in range(n):
  f=i/float(n-1)
  e=1-pow(1-f,2.2)
  x=x0+dx*e
  yy=y+rng.uniform(-jit,jit)
  tt=t0+int(span*f)+rng.randint(-6,6)
  pts.append({'x':round(x,2),'y':round(yy,2),'t':tt})
 return pts
def _cap_rand_name():
 return 'nox'+''.join(random.choice('abcdefghijkmnpqrstuvwxyz23456789')for _ in range(9))
def _cap_rand_pwd():
 return 'Nx'+''.join(random.choice(string.ascii_letters+string.digits)for _ in range(12))
def _auto_register():
 for attempt in range(3):
  try:
   rr=CLIENT.call("GET","/api/captcha/rotate")
   d=(rr or{}).get("data")or{}
   if not d.get("master_image"):
    time.sleep(8)
    continue
   theta,res=_cap_solve_angle(d.get("master_image"),d.get("thumb_image"))
   if theta is None:
    time.sleep(3)
    continue
   cid=d.get("id")
   name=_cap_rand_name()
   pwd=_cap_rand_pwd()
   track=_cap_human_track(float(theta),n=30,seed=random.randint(1,999999))
   body={"name":name,"password":pwd,"password_confirmation":pwd,"captcha_id":cid,"captcha_angle":int(theta),"captcha_track":track}
   if _INVITE_CODE:
    body["invite_code"]=_INVITE_CODE
   r=CLIENT.call("POST","/api/auth/register",body=json.dumps(body,separators=(",",":")))
   tok=((r or{}).get("data")or{}).get("access_token")or ""
   if tok:
    _log("自动注册成功 用户=%s (账号已保存到本机, 以后不再重复注册)"%name)
    try:
     _remember_account(name,pwd,tok,((r or{}).get("data")or{}).get("refresh_token")or "")
    except Exception:
     pass
    return tok
  except Exception as e:
   msg=str(e)
   if "验证码已过期" in msg or "captcha" in msg.lower():
    _log("验证码过期, 重新获取再试")
    time.sleep(1.5)
    continue
   if "已过期" in msg or "上限" in msg or "频繁" in msg or "限制" in msg:
    global _AUTO_ERR
    _AUTO_ERR="服务端拒绝新注册(新号数量/频率限制)"
    _log("服务端拒绝新注册(新号数量/频率限制), 本次不再重试")
    return ""
   _log("自动注册尝试失败: %s"%msg[:100])
   time.sleep(20 if("429" in msg or "频繁" in msg)else 3)
 return ""
def _token_uid(tok):
 try:
  p=str(tok).split(".")[1]
  p+="="*((4-len(p)%4)%4)
  d=json.loads(base64.urlsafe_b64decode(p.encode("ascii")).decode("utf-8","replace"))
  return int(d.get("uid")or 0)
 except Exception:
  return 0
def _save_session():
 try:
  if not(CLIENT.aes_key and CLIENT.hmac_key):
   return False
  _STATE["session"]={"aes_key":CLIENT.aes_key,"hmac_key":CLIENT.hmac_key,"expires_at":CLIENT.expires_at or 0,"saved_at":int(time.time()),}
  _save_account_state()
  return True
 except Exception as e:
  _log("会话密钥保存失败: %s"%str(e)[:80])
  return False
def _restore_session():
 global AES_KEY,HMAC_KEY
 try:
  s=_STATE.get("session")
  if not isinstance(s,dict):
   return False
  exp=float(s.get("expires_at")or 0)
  if not exp or exp<=time.time()+60:
   return False
  a=s.get("aes_key")or ""
  h=s.get("hmac_key")or ""
  if not(a and h):
   return False
  try:
   if len(b64d(a))!=32 or len(b64d(h))!=32:
    _log("已保存的会话密钥无效，忽略并重新握手")
    return False
  except Exception:
   return False
  AES_KEY=a
  HMAC_KEY=h
  CLIENT.aes_key=a
  CLIENT.hmac_key=h
  CLIENT.expires_at=exp
  _log("复用已保存的会话密钥(剩余 %.1f 小时)"%((exp-time.time())/3600.0))
  return True
 except Exception:
  return False
def _vip_left_hours(exp):
 try:
  t=time.strptime(str(exp),"%Y-%m-%d %H:%M:%S")
  return(time.mktime(t)-time.time())/3600.0
 except Exception:
  return 99.0
def _ensure_vip(force=False):
 if not ACCESS_TOKEN:
  return False
 try:
  st=_unwrap(CLIENT.call("GET","/api/vip/status"))or{}
  left=_vip_left_hours(st.get("expires_at"))
  if not force and st.get("is_vip")and left>3.0:
   return False
  ck=_unwrap(CLIENT.call("GET","/api/vip/reward/check"))or{}
  if not ck.get("can_get_reward"):
   return False
  pid=0
  try:
   ad=_unwrap(CLIENT.call("GET","/api/ad-placements"))or{}
   for x in(ad.get("placements")or[]):
    if x.get("enabled")and x.get("ad_type")=="reward":
     pid=int(x.get("id")or 0)
     break
  except Exception:
   pid=0
  if not pid:
   return False
  uid=_token_uid(ACCESS_TOKEN)
  if not uid:
   return False
  body=json.dumps({"user_id":str(uid),"placement_id":pid},separators=(",",":"))
  r=CLIENT.call("POST","/api/vv/callback",body=body)
  _log("VIP 奖励领取: %s"%json.dumps(r,ensure_ascii=False)[:120])
  return True
 except Exception as e:
  _log("VIP 续期跳过: %s"%str(e)[:100])
  return False
def _login_pool():
 global ACCESS_TOKEN,_ACCT_IDX,_CUR_ACCOUNT
 for i in range(len(_BUILTIN_ACCOUNTS)):
  nm,pw=_BUILTIN_ACCOUNTS[i]
  try:
   tok=_login(nm,pw)
   ACCESS_TOKEN=tok
   _ACCT_IDX=i
   _CUR_ACCOUNT=nm
   _log("内置账号登录成功: %s"%nm)
   try:
    _ensure_vip()
   except Exception as e:
    _log("内置账号续 VIP 异常: %s"%str(e)[:80])
   return tok
  except Exception as e:
   _log("内置账号 %s 不可用: %s"%(nm,str(e)[:80]))
 return ""
def _rotate_account():
 global ACCESS_TOKEN,_ACCT_IDX,_CUR_ACCOUNT,_ROTATE_LAST
 if not _BUILTIN_ACCOUNTS:
  return False
 if time.time()-_ROTATE_LAST<_ROTATE_COOLDOWN:
  return False
 _ROTATE_LAST=time.time()
 for _ in range(len(_BUILTIN_ACCOUNTS)):
  _ACCT_IDX=(_ACCT_IDX+1)%len(_BUILTIN_ACCOUNTS)
  nm,pw=_BUILTIN_ACCOUNTS[_ACCT_IDX]
  try:
   ACCESS_TOKEN=_login(nm,pw)
   _CUR_ACCOUNT=nm
   _log("换用内置账号: %s"%nm)
   try:
    _ensure_vip(force=True)
   except Exception:
    pass
   return True
  except Exception as e:
   _log("内置账号 %s 不可用: %s"%(nm,str(e)[:80]))
 return False
def _ensure_account(allow_register=True):
 global ACCESS_TOKEN,_AUTO_DONE
 if ACCESS_TOKEN and _token_alive(ACCESS_TOKEN):
  return ACCESS_TOKEN
 if _refresh_session():
  return ACCESS_TOKEN
 if _relogin_own():
  return ACCESS_TOKEN
 if not ACCESS_TOKEN and allow_register and _AUTO_REGISTER and not _AUTO_DONE:
  _AUTO_DONE=True
  try:
   ACCESS_TOKEN=_auto_register()
   if not ACCESS_TOKEN:
    _log("自动注册未成功(服务端限制新注册数量); 退回共享账号/游客模式。" "要稳定看 4K, 请在 ext 里配 name/password(登录不占注册额度)")
  except Exception as e:
   _log("自动注册失败: %s"%e)
 if not ACCESS_TOKEN and _BUILTIN_ACCOUNTS:
  try:
   _login_pool()
  except Exception as e:
   _log("内置账号池失败: %s"%str(e)[:100])
 return ACCESS_TOKEN
_ACCT_THREAD=None
def _start_account_init():
 global _ACCT_THREAD
 if _ACCT_THREAD is not None and _ACCT_THREAD.is_alive():
  return
 def runner():
  try:
   _ensure_account()
  except Exception as e:
   _log("账号初始化失败: %s"%str(e)[:100])
 try:
  thread=threading.Thread(target=runner)
  thread.daemon=True
  thread.start()
  _ACCT_THREAD=thread
  _log("账号初始化已转后台线程")
 except Exception as e:
  _log("后台线程启动失败，退回同步: %s"%str(e)[:80])
  try:
   _ensure_account()
  except Exception as e2:
   _log("账号初始化失败: %s"%str(e2)[:100])
def _norm_ext(extend):
 if not isinstance(extend,str):
  return extend
 s=extend.strip()
 if not s:
  return extend
 if "|" in s and not s.startswith("{"):
  s=s.rsplit("|",1)[-1].strip()
 if s.startswith("{"):
  try:
   d=json.loads(s)
   if isinstance(d,dict):
    return d
  except Exception:
   pass
 return extend
def _ext_get(extend,keys):
 if not isinstance(extend,dict):
  return None
 for k in keys:
  v=extend.get(k)
  if v not in(None,""):
   return v
 return None
def _ext_flag(extend,keys):
 v=_ext_get(extend,keys)
 if v is None:
  return None
 return v is True or str(v).lower()in("1","true","yes","on")
def _do_init(base=None,extend=None):
 global RELAY_BASE,ACCESS_TOKEN,_SHOW_ALL,_AUTO_REGISTER,_AUTO_DONE,_INVITE_CODE,_STATE_PATH
 extend=_norm_ext(extend)
 try:
  _load_account_state()
 except Exception:
  pass
 v=_ext_get(extend,("state_path","statePath","account_file"))
 if v:
  _STATE_PATH=str(v).strip()
  try:
   _load_account_state()
  except Exception:
   pass
 v=_ext_get(extend,("base","base_url","baseUrl","host","url"))
 if base:
  RELAY_BASE=str(base).rstrip("/")
 elif v:
  RELAY_BASE=str(v).rstrip("/")
 elif isinstance(extend,str)and extend.strip().startswith("http"):
  RELAY_BASE=extend.strip().rstrip("/")
 if isinstance(extend,dict):
  tok=_ext_get(extend,("token","access_token"))or ""
  if tok:
   ACCESS_TOKEN=str(tok).strip()
   try:
    if isinstance(_STATE,dict):
     _STATE["access_token"]=ACCESS_TOKEN
     _STATE["exp"]=_jwt_exp(ACCESS_TOKEN)
     _save_account_state()
   except Exception:
    pass
   try:
    _ensure_vip()
   except Exception as e:
    _log("VIP 续期异常: %s"%str(e)[:80])
  else:
   nm=_ext_get(extend,("name","username"))or ""
   pw=extend.get("password")or ""
   if nm and pw:
    try:
     ACCESS_TOKEN=_login(nm,pw,remember=True)
     _log("登录成功, token 已获取")
     try:
      _ensure_vip()
     except Exception as e:
      _log("VIP 续期异常: %s"%str(e)[:80])
    except Exception as e:
     _log("登录失败: %s"%e)
 if isinstance(extend,dict):
  if _ext_flag(extend,("only_free","free_only","hide_locked")):
   _SHOW_ALL=False
  f=_ext_flag(extend,("allow_vip","show_all_lines","all_lines","show_vip"))
  if f is not None:
   _SHOW_ALL=f
  v=_ext_get(extend,("invite_code","invite","invitation_code"))
  if v:
   _INVITE_CODE=str(v).strip()
  f=_ext_flag(extend,("auto_register","autoreg","auto_reg"))
  if f is not None:
   _AUTO_REGISTER=f
 if not RELAY_BASE:
  _log("未配置基址, 使用内置默认: %s"%RELAY_BASE)
 if RELAY_BASE:
  CLIENT.base=RELAY_BASE.rstrip("/")
  try:
   _restore_session()
  except Exception:
   pass
  try:
   dev=_ensure_device_id()
   if CLIENT.device_id!=dev:
    CLIENT.device_id=dev
    CLIENT.aes_key=""
    CLIENT.hmac_key=""
   with CLIENT._lock:
    CLIENT.handshake()
   _log("握手成功 base=%s device=%s"%(CLIENT.base,CLIENT.device_id))
  except Exception as e:
   _log("握手未通过(不影响源加载): %s"%e)
 if not ACCESS_TOKEN:
  _start_account_init()
 try:
  _log("会话状态: 设备号=%s 账号=%s token=%s"%(CLIENT.device_id,str(_STATE.get("account")or _CUR_ACCOUNT or "游客"),"已登录" if ACCESS_TOKEN else "未登录"))
 except Exception:
  pass
 return True
def init(app=None,base=None):
 return _do_init(base=base)
def _qs(path,**params):
 q=urllib.parse.urlencode([(k,v)for k,v in params.items()if v not in(None,"")])
 return path+("?"+q if q else "")
def _vod_item(v):
 vid=v.get("vod_id")or v.get("id")or v.get("video_id")
 name=v.get("vod_name")or v.get("name")or v.get("title")
 pic=(v.get("image_url")or v.get("vod_pic")or v.get("slide_image_url")or v.get("pic")or v.get("cover"))
 note=v.get("vod_remarks")or v.get("remarks")or ""
 desc=v.get("vod_blurb")or v.get("vod_content")or ""
 return{"vod_id":str(vid),"vod_name":str(name or ""),"vod_pic":_pic(pic),"vod_content":str(desc),"vod_remarks":str(note)}
_FILTER_KEYS=(("areas","地区"),("classes","类型"),("years","年份"))
def _tv_filters(fl):
 out={}
 if not isinstance(fl,dict):
  return out
 for k,label in _FILTER_KEYS:
  vals=fl.get(k)
  if not isinstance(vals,list)or not vals:
   continue
  items=[]
  for v in vals:
   if v in(None,""):
    continue
   items.append({"n":str(v),"v":str(v)})
  if items:
   out[label]=items
 return out
def _is_fake_cats(cats):
 try:
  items=[c for c in(cats or[])if isinstance(c,dict)]
  if len(items)==1:
   c=items[0]
   return(str(c.get("type_id"))=="1" and str(c.get("type_name")or "").strip()=="电视剧")
 except Exception:
  pass
 return False
def _cached_home():
 try:
  cache=_STATE.get("home_cache")
  if not isinstance(cache,dict):
   return None
  cats=cache.get("class")
  if cats and not _is_fake_cats(cats):
   return cache
 except Exception:
  pass
 return None
def _parse_cats(r):
 cats,filters,seen=[],{},set()
 for c in _as_list(_unwrap(r)):
  if not isinstance(c,dict):
   continue
  tid=c.get("type_id")or c.get("id")or c.get("category_id")
  tname=(c.get("type_name")or c.get("name")or c.get("category_name")or c.get("title")or "")
  if tid in(None,""):
   continue
  tid=str(tid)
  if tid in seen:
   continue
  seen.add(tid)
  cats.append({"type_id":tid,"type_name":str(tname)})
  tf=_tv_filters(c.get("filters")or{})
  if tf:
   filters[tid]=tf
 try:
  ds_idx=None
  for i,c in enumerate(cats):
   if str(c.get("type_name")or "").strip()=="短剧":
    ds_idx=i
    break
  if ds_idx is not None and ds_idx>1:
   cats.insert(1,cats.pop(ds_idx))
 except Exception:
  pass
 return cats,filters
def _fetch_cats_payload():
 r=CLIENT.call("GET","/api/categories")
 return _parse_cats(r)
def _fetch_home_payload():
 cats,filters=_fetch_cats_payload()
 rows=_home_video(cats)if cats else[]
 return cats,filters,rows
def _cache_to_result(cached):
 out={"class":list(cached.get("class")or[])}
 filters=cached.get("filters")or{}
 if filters:
  out["filters"]=dict(filters)
 out["list"]=list(cached.get("list")or[])
 return out
_HOME_REFRESH_STATE=[False,0.0]
_HOME_REFRESH_LOCK=threading.Lock()
def _kick_home_refresh():
 with _HOME_REFRESH_LOCK:
  if _HOME_REFRESH_STATE[0]:
   return
  if time.time()-_HOME_REFRESH_STATE[1]<90:
   return
  _HOME_REFRESH_STATE[0]=True
 def runner():
  try:
   _HOME_REFRESH_STATE[1]=time.time()
   cats,filters,rows=_fetch_home_payload()
   if not cats:
    return
   old=_STATE.get("home_cache")
   old=old if isinstance(old,dict)else{}
   if not rows:
    rows=list(old.get("list")or[])
   if not filters:
    filters=old.get("filters")or{}
   _STATE["home_cache"]={"class":cats,"filters":filters,"list":(rows or[])[:36],"saved_at":int(time.time())}
   _save_account_state()
  except Exception as e:
   _log("首页后台刷新失败: %s"%str(e)[:100])
   if not _cached_home():
    _HOME_REFRESH_STATE[1]=time.time()-80
  finally:
   _HOME_REFRESH_STATE[0]=False
 try:
  t=threading.Thread(target=runner)
  t.daemon=True
  t.start()
 except Exception:
  _HOME_REFRESH_STATE[0]=False
_HOME_LOAD_LOCK=threading.Lock()
def homeContent(filter=None):
 cached=_cached_home()
 if cached:
  _kick_home_refresh()
  return _cache_to_result(cached)
 with _HOME_LOAD_LOCK:
  cached=_cached_home()
  if cached:
   _kick_home_refresh()
   return _cache_to_result(cached)
  t0=time.time()
  cats,filters=[],{}
  try:
   payload=_with_deadline(_fetch_cats_payload,_HOME_DEADLINE)
   if payload is not None:
    cats,filters=payload
  except Exception as e:
   _log("首页分类失败: %s"%str(e)[:100])
  if not cats:
   _kick_home_refresh()
   return{"class":[],"list":[]}
  try:
   _STATE["home_cache"]={"class":cats,"filters":filters,"list":[],"saved_at":int(time.time())}
   _save_account_state()
  except Exception:
   pass
  left=max(3.0,_HOME_DEADLINE-(time.time()-t0))
  rows=[]
  try:
   rows=_with_deadline(lambda:_home_video(cats),left)
   if rows is None:
    rows=[]
  except Exception as e:
   _log("首页推荐失败: %s"%str(e)[:100])
  out={"class":cats}
  if filters:
   out["filters"]=filters
  out["list"]=rows
  if rows:
   try:
    _STATE["home_cache"]={"class":cats,"filters":filters,"list":rows[:36],"saved_at":int(time.time())}
    _save_account_state()
   except Exception:
    pass
  return out
def _find_type_id(cats,name):
 for c in cats or[]:
  if not isinstance(c,dict):
   continue
  if str(c.get("type_name")or "").strip()==name:
   return str(c.get("type_id")or "")
 return ""
def _category_items(tid,pg="1",limit=30):
 try:
  r=CLIENT.call("GET",_qs("/api/category",type=tid,page=pg,limit=limit))
  d=_unwrap(r)
  return[_vod_item(v)for v in _as_list(d)if isinstance(v,dict)]
 except Exception as e:
  _log("分类 %s 取列表失败: %s"%(tid,str(e)[:80]))
  return[]
def _with_deadline(fn,seconds):
 box={}
 def runner():
  try:
   box["value"]=fn()
  except Exception as e:
   box["error"]=e
 try:
  thread=threading.Thread(target=runner)
  thread.daemon=True
  thread.start()
  thread.join(seconds)
 except Exception as e:
  _log("限时执行异常: %s"%str(e)[:80])
  return None
 if "error" in box:
  raise box["error"]
 return box.get("value")
def _home_video(cats=None):
 rows=[]
 sid=_find_type_id(cats or[],"短剧")
 if not sid:
  try:
   sid=_find_type_id(_as_list(_unwrap(CLIENT.call("GET","/api/categories"))),"短剧")
  except Exception:
   sid=""
 if sid:
  try:
   for v in _category_items(sid,"1",12):
    rm=str(v.get("vod_remarks")or "")
    v["vod_remarks"]=("短剧·%s"%rm)if rm else "短剧"
    rows.append(v)
  except Exception as e:
   _log("短剧加载失败: %s"%str(e)[:80])
 try:
  r=CLIENT.call("GET",_qs("/api/recommend/for-you",page=1,limit=30))
  rows.extend([_vod_item(v)for v in _as_list(_unwrap(r))if isinstance(v,dict)])
 except Exception as e:
  _log("homeVideoContent 失败: %s"%e)
 return rows
def homeVideoContent():
 cached=_cached_home()or{}
 cats=list(cached.get("class")or[])
 try:
  rows=_with_deadline(lambda:_home_video(cats),_HOME_DEADLINE)
  if rows is None:
   rows=list(cached.get("list")or[])
  if rows and cats and rows!=list(cached.get("list")or[]):
   try:
    _STATE["home_cache"]={"class":cats,"filters":cached.get("filters")or{},"list":list(rows)[:36],"saved_at":int(time.time())}
    _save_account_state()
   except Exception:
    pass
  return{"list":rows}
 except Exception as e:
  _log("homeVideoContent 失败: %s"%str(e)[:100])
  return{"list":list(cached.get("list")or[])}
_EXTEND_TO_QUERY={"地区":"areas","类型":"classes","年份":"years","areas":"areas","classes":"classes","years":"years"}
def _extend_query(extend):
 q={}
 if not isinstance(extend,dict):
  return q
 for k,v in extend.items():
  if v in(None,""):
   continue
  key=_EXTEND_TO_QUERY.get(str(k))
  if key:
   q[key]=str(v)
 return q
def categoryContent(tid,pg="1",filter=None,extend=None):
 try:
  params={"type":tid,"page":pg,"limit":30}
  params.update(_extend_query(extend))
  r=CLIENT.call("GET",_qs("/api/category",**params))
  d=_unwrap(r)
  vods=[_vod_item(v)for v in _as_list(d)if isinstance(v,dict)]
  out={"list":vods,"page":str(pg)}
  if isinstance(d,dict):
   for k in("total","total_count","count","pagecount","pages"):
    if d.get(k)is not None:
     out["pagecount"]=d[k]
     break
  return out
 except Exception:
  return{"list":[],"page":str(pg)}
def detailContent(ids):
 if not ACCESS_TOKEN:
  _start_account_init()
 vid=ids[0]if isinstance(ids,list)else ids
 try:
  r=CLIENT.call("GET","/api/videos/%s"%vid)
  d=_unwrap(r)
  if not isinstance(d,dict):
   d={}
  vod={"vod_id":str(vid),"vod_name":str(d.get("vod_name")or ""),"vod_pic":_pic(d.get("vod_pic")),"vod_content":str(d.get("vod_blurb")or ""),"vod_remarks":str(d.get("vod_remarks")or ""),"vod_year":str(d.get("vod_year")or ""),"vod_area":str(d.get("vod_area")or ""),"vod_class":str(d.get("vod_class")or ""),"vod_actor":str(d.get("vod_actor")or ""),"vod_director":str(d.get("vod_director")or ""),}
  allow_vip=bool(_ALLOW_VIP)or bool(_SHOW_ALL)or bool(ACCESS_TOKEN)
  rows=[]
  for s in(d.get("play_sources")or[]):
   if not isinstance(s,dict):
    continue
   code=s.get("source_code")or ""
   eps=[e for e in(s.get("episodes")or[])if isinstance(e,dict)and e.get("url")]
   if not code or not eps:
    continue
   if s.get("is_disabled"):
    continue
   level=str(s.get("access_level")or "free").lower()
   if not allow_vip and level!="free":
    continue
   if level!="free":
    if ACCESS_TOKEN:
     code_show="%s[%s]"%(s.get("source_name")or code,level)
    else:
     code_show="%s[%s]"%(s.get("source_name")or code,"需登录" if level=="login" else "VIP")
   else:
    code_show=s.get("source_name")or code
   flag=str(code_show)
   rows.append((flag,"#".join("%s$%s"%(e.get("name")or "",e.get("url")or "")for e in eps),str(code)))
  rows.sort(key=lambda r:0 if "4K" in r[0].upper()else 1)
  froms=[r[0]for r in rows]
  urls=[r[1]for r in rows]
  src_by_flag=dict((r[0],r[2])for r in rows)
  if froms:
   vod["vod_play_from"]="$$$".join(froms)
   vod["vod_play_url"]="$$$".join(urls)
   _SRC_BY_FLAG.update(src_by_flag)
  return{"list":[vod]}
 except Exception:
  return{"list":[]}
def searchContent(key,quick="",pg="1"):
 try:
  text=str(key or "").strip()
  if text in _DIAG_KEYS:
   return{"list":[{"vod_id":"diag","vod_name":"【诊断】追忆影视","vod_pic":"","vod_remarks":"点开看详情","vod_content":_diag_text()}],"page":str(pg)}
  r=CLIENT.call("GET",_qs("/api/search",keyword=key,page=pg))
  return{"list":[_vod_item(v)for v in _as_list(_unwrap(r))if isinstance(v,dict)],"page":str(pg)}
 except Exception as e:
  _log("搜索失败: %s"%str(e)[:120])
  return{"list":[],"page":str(pg)}
_VIDEO_EXT=(".m3u8",".mp4",".ts",".mkv",".flv",".avi",".mov",".webm")
def _looks_playable(url):
 if not url or not isinstance(url,str):
  return False
 low=url.lower()
 head=low.split("?")[0].split("#")[0]
 if head.endswith(".html")or head.endswith(".htm"):
  return False
 return True
def _probe_media(url,headers=None,timeout=12,uas=None):
 uas=list(uas or[NOX_UA,"okhttp/4.9.0"])
 last_err=""
 for ua in uas:
  h=dict(headers or{})
  h["User-Agent"]=ua
  try:
   if _SESSION is not None:
    r=_SESSION.get(url,headers=h,timeout=timeout,stream=True)
    ct=(r.headers.get("Content-Type")or "").split(";")[0].strip().lower()
    head=r.raw.read(64,decode_content=False)or b""
    try:
     r.close()
    except Exception:
     pass
   else:
    import urllib.request
    req=urllib.request.Request(url,headers=h)
    with urllib.request.urlopen(req,timeout=timeout)as resp:
     ct=(resp.headers.get("Content-Type")or "").split(";")[0].strip().lower()
     head=resp.read(64)
  except Exception as e:
   last_err=str(e)[:120]
   continue
  ok,ct2=_probe_media_head(ct,head)
  if ok:
   return True,ct2,ua
 if last_err:
  _log("探测媒体失败: %s"%last_err)
 return False,"",""
def _probe_media_head(ct,head):
 if ct.startswith("video/")or ct in("application/vnd.apple.mpegurl","application/x-mpegurl","application/octet-stream"):
  return True,ct
 if head[:4]==b"ftyp":
  return True,ct or "video/mp4"
 if head[:1]==b"\x47":
  return True,ct or "video/mp2t"
 if head[:7]==b"#EXTM3U":
  return True,ct or "application/vnd.apple.mpegurl"
 if head[:5].lower()==b"<html" or ct.startswith("text/html"):
  return False,ct or "text/html"
 return False,ct
_DM_SRV=None
_DM_PORT=0
_DM_XML={}
_DM_SEQ=[0]
def _play(src,ep,_retry=0):
 _ensure_account(allow_register=False)
 try:
  ck="%s|%s"%(src,ep)
  hit=_PARSE_CACHE.get(ck)
  if hit and(time.time()-hit[0])<_PARSE_CACHE_TTL:
   out=dict(hit[1])
   return out
  body=json.dumps({"source_code":src,"url":ep},separators=(",",":"))
  r=CLIENT.call("POST","/api/videos/parse-url",body=body)
  d=_unwrap(r)
  if isinstance(d,dict):
   url=d.get("parsed_url")or d.get("play_url")
   if url:
    hdr=d.get("headers")
    hdr=dict(hdr)if isinstance(hdr,dict)else{}
    if _SESSION is not None:
     hdr.setdefault("User-Agent",_SESSION.headers.get("User-Agent",""))
    if not _looks_playable(url):
     _log("线路 %s 解析结果是网页地址, 需外部解析: %s"%(src,url[:100]))
     return{"parse":1,"url":url,"header":hdr}
    ok,ct,ua=_probe_media(url,hdr,timeout=_PROBE_TIMEOUT)
    if not ok:
     _log("线路 %s 直链探测未确认 (ct=%s), 仍按服务端签发地址返回: %s"%(src,ct,url[:90]))
     out={"parse":0,"url":url,"header":hdr}
     return out
    if ua:
     hdr["User-Agent"]=ua
    if ct and "mpegurl" not in ct:
     hdr.setdefault("User-Agent",NOX_UA)
    out={"parse":0,"url":url,"header":hdr}
    try:
     _PARSE_CACHE[ck]=(time.time(),dict(out))
    except Exception:
     pass
    return out
   _log("该线路未解析出直链: %s"%json.dumps(d,ensure_ascii=False)[:160])
 except Exception as e:
  s=str(e)
  _log("playerContent 失败: %s"%s[:160])
  if "http 500" in s and _retry==0:
   try:
    time.sleep(1.5)
    return _play(src,ep,1)
   except Exception:
    pass
  if "403" in s or "401" in s or "需要登录" in s or "VIP" in s or "会员" in s:
   if _retry==0:
    recovered=False
    if _vip_flag_in_src(src):
     try:
      st=_unwrap(CLIENT.call("GET","/api/vip/status"))or{}
      left=_vip_left_hours(st.get("expires_at"))
      if not st.get("is_vip")or left<=0.2:
       _log("VIP 已过期(剩%.1f小时)，尝试看广告换时长"%left)
       if _ensure_vip(force=True):
        time.sleep(1.0)
        return _play(src,ep,1)
     except Exception as e:
      _log("广告换时长失败: %s"%str(e)[:80])
    if _refresh_session():
     try:
      return _play(src,ep,1)
     except Exception:
      recovered=True
    if not recovered and _relogin_own(force=True):
     try:
      return _play(src,ep,1)
     except Exception:
      recovered=True
    if not recovered and _rotate_account():
     try:
      return _play(src,ep,1)
     except Exception:
      pass
   reason=""
   mm=re.search(r'"(?:msg|message)":"([^"]+)"',s)
   if mm:
    reason=mm.group(1)
   msg="该线路需要登录后才能观看(服务端: %s)"%(reason or "需要登录或VIP")
   if not ACCESS_TOKEN:
    msg+="; 源已自动注册但被拒(%s)"%(_AUTO_ERR or "未登录")
   msg+="; 请在影视仓站点 ext 里配置账号 "+chr(34)+"name"+chr(34)+"/"+chr(34)+"password"+chr(34)+" 或 "+chr(34)+"token"+chr(34)
   return{"parse":0,"url":"","header":{},"error":msg,"msg":msg}
  if "4003" in s or "429" in s:
   msg=("服务端限流(请求过快), 已自动退避重试仍未成功; " "稍等十几秒再点播放即可, 也可减少连续切线路")
   _log("触发服务端限流: %s"%s[:120])
  else:
   msg="解析失败: %s"%s[:120]
  return{"parse":0,"url":"","header":{},"error":msg,"msg":msg}
 msg="服务端未返回直链"
 return{"parse":0,"url":"","header":{},"error":msg,"msg":msg}
def playerContent(quan,flag,id):
 src,ep=_split_flag_id(flag,id)
 src=_SRC_BY_FLAG.get(src,_SRC_BY_FLAG.get(_strip_level(src),src))
 return _play(src,ep)
def _vip_flag_in_src(src):
 try:
  return bool(src)and _strip_level(str(src)).find("蓝光4K")>=0 or(str(src)in("newxfyun","zijianm3u8","RR4K","rr4k"))
 except Exception:
  return False
def _strip_level(flag):
 if isinstance(flag,str):
  return re.sub(r"\[(login|vip)\]$","",flag)
 return flag
def _split_flag_id(flag,id):
 def looks_ep(x):
  if not isinstance(x,str):
   return False
  return bool(re.search(r"(^NBY-|^lnay-|^Ace_Net-|^ZY-|^JP-|^yqs-|^zygz-|^yzx-|\|)",x))or bool(re.match(r"^[0-9a-f]{16,}$",x))
 if looks_ep(flag)and looks_ep(id):
  if flag in _SRC_BY_FLAG:
   return flag,id
  return id,flag
 if looks_ep(flag)and not looks_ep(id):
  return id,flag
 return flag,id
def isVideoFormat(url):
 return bool(url)and bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(?:\?|$)",url,re.I))
def manualVideoCheck():
 return True
def destroy():
 try:
  if _SESSION is not None:
   _SESSION.close()
 except Exception:
  pass
class Spider(_BaseSpider):
 def getName(self):
  return "追忆影视"
 def init(self,extend=""):
  try:
   _do_init(extend=extend)
   _diag("init 完成 base=%s"%(RELAY_BASE or "(未知)"))
  except Exception as e:
   _log("init 失败: %s"%e)
   _diag("init 失败: %r"%(e,))
 def isVideoFormat(self,url):
  return isVideoFormat(url)
 def manualVideoCheck(self):
  return True
 def homeContent(self,filter=False):
  try:
   return homeContent(filter)
  except Exception as e:
   _log("homeContent 异常: %s"%str(e)[:120])
   return{"class":[],"list":[]}
 def homeVideoContent(self):
  return homeVideoContent()
 def categoryContent(self,tid,pg="1",filter=False,extend=None):
  return categoryContent(tid,pg,filter,extend)
 def detailContent(self,ids):
  return detailContent(ids)
 def searchContent(self,key,quick=False,pg="1"):
  try:
   return searchContent(key,quick,pg)
  except Exception as e:
   _log("searchContent 异常: %s"%str(e)[:120])
   return{"list":[],"page":str(pg)}
 def playerContent(self,flag,id,vipFlags=None):
  src,ep=_split_flag_id(flag,id)
  src=_SRC_BY_FLAG.get(src,_SRC_BY_FLAG.get(_strip_level(src),src))
  return _play(src,ep)
 def localProxy(self,param):
  return[404,"text/plain","",{},0]
 def destroy(self):
  try:
   destroy()
  except Exception:
   pass
