
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import struct
import sys
import tempfile
import threading
import time
import uuid
from urllib.parse import quote,urljoin,urlsplit
_SITE_NAME='幕启星河'
APP_KEY='zy-7e948cb6179c'
APP_SIGNATURE=('0DAB8857DF8DE55097B3DA1677F2F3A89B7571DD34D21B7F0AB' '811B01CF8FA5C')
APP_VERSION='0.1.0'
APP_BUILD=1
APP_RUNTIME_PROOF=('23d54acaa986d920daf6d0a20e20a0ccaea27ddd07cc424c6f' '191d17941259f942f2813af5b379b11ebcc99b68ac23dcd6b57f' '4e5ce3984aab05ad46b9d6800b')
_DEVICE_MODEL='Xiaomi 24122RKC7C'
_DEVICE_ENV='n'
TUNNEL_PREFIX='/api/v1'
BOOTSTRAP_URLS=['http://43.248.116.12:1257/mq.txt','http://110.42.67.130:7410/mq.txt',]
DEFAULT_BASE='http://43.226.59.92:1999'
_PLATFORM='android'
_UA='Dart/3.13 (dart:io)'
_TIMEOUT=(10,25)
_TIMEOUT_FAST=(4,8)
_TYPES_TTL=21600
_HOME_TTL=60
_DETAIL_TTL=30
_HOME_DEADLINE=25
_REFRESH_BACKOFF=600
try:
 from base.spider import Spider as _BaseSpider
except Exception:
 class _BaseSpider(object):
  pass
try:
 import requests
except Exception:
 requests=None
try:
 from Crypto.Cipher import AES as _AES
 from Crypto.Hash import SHA256 as _SHA256
 from Crypto.PublicKey import ECC as _ECC
 from Crypto.Signature import DSS as _DSS
except Exception:
 _AES=_SHA256=_ECC=_DSS=None
def _log(msg):
 try:
  print('[muqixinghe] %s'%(msg,),file=sys.stderr)
 except Exception:
  pass
class _ProtoError(Exception):
 def __init__(self,message,code=0):
  Exception.__init__(self,str(message))
  self.code=code if type(code)is int else 0
def _json_bytes(value):
 return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def _nonce_hex():
 return secrets.token_hex(8)
def _text(value):
 return '' if value is None else str(value)
def _number(value,default=0):
 try:
  return int(value)
 except(ValueError,TypeError,OverflowError):
  return default
def _b64_std_decode(value):
 return base64.b64decode(value,validate=True)
def _pkcs7_pad(data):
 count=16-len(data)%16
 return data+bytes([count])*count
def _pkcs7_unpad(data):
 if not data or len(data)%16:
  raise ValueError('bad padded length')
 count=data[-1]
 if not 1<=count<=16 or data[-count:]!=bytes([count])*count:
  raise ValueError('bad pkcs7 padding')
 return data[:-count]
_ZY_SEED=(1779022910,3144152284,1013885227,2773462883,1359874086,2600809173,528712690,1541445440)
_MASK32=4294967295
def _rol32(value,count):
 return((value<<count)|(value>>(32-count)))&_MASK32
def _zy_digest(data):
 state=list(_ZY_SEED)
 padded=data+b'\x80'
 padded+=b'\x00'*((24-len(padded))%32)
 padded+=struct.pack('<Q',len(data)*8)
 for offset in range(0,len(padded),32):
  words=struct.unpack('<8I',padded[offset:offset+32])
  for _ in range(10):
   for i in range(8):
    mixed=(state[i]+state[(i+1)&7])&_MASK32
    mixed=_rol32(mixed,5)^words[i]
    mixed=(mixed*2246822507)&_MASK32
    state[i]=mixed^_rol32(state[(i+3)&7],13)
 return struct.pack('<8I',*state)
def _zy_digest_hex(data):
 return _zy_digest(data).hex()
_STD64=('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz' '0123456789+/')
_ZY64=('ZYXWVUTSRQPONMLKJIHGFEDCBAzyxwvutsrqponmlkjihgfedcba' '9876543210-_')
_TO_ZY=str.maketrans(_STD64,_ZY64)
_TO_STD=str.maketrans(_ZY64,_STD64)
def _zy64_encode(raw):
 return base64.b64encode(raw).decode('ascii').rstrip('=').translate(_TO_ZY)
def _zy64_decode(text):
 if any(c not in _ZY64 for c in text)or len(text)%4==1:
  raise ValueError('invalid zy64')
 plain=text.translate(_TO_STD)
 return _b64_std_decode(plain+'='*(-len(plain)%4))
def _layer_key(key,label):
 return hmac.digest(key,('zy-mx1|'+label).encode('utf-8'),'sha256')
def _hmac_stream(key,seed,size):
 out=b''
 counter=0
 while len(out)<size:
  out+=hmac.digest(key,seed+struct.pack('<Q',counter),'sha256')
  counter+=1
 return out[:size]
def _block_permutation(key):
 stream=_hmac_stream(key,b'pm',64)
 perm=list(range(16))
 cursor=0
 for i in range(15,0,-1):
  j=(stream[cursor]|(stream[cursor+1]<<8))%(i+1)
  perm[i],perm[j]=perm[j],perm[i]
  cursor+=2
 return perm
def _permute_blocks(data,permutation):
 out=bytearray(data)
 for offset in range(0,len(data)-15,16):
  out[offset:offset+16]=bytes(data[offset+p]for p in permutation)
 return bytes(out)
def _aes_cbc_encrypt(key,iv,data):
 return _AES.new(key,_AES.MODE_CBC,iv).encrypt(data)
def _aes_cbc_decrypt(key,iv,data):
 return _AES.new(key,_AES.MODE_CBC,iv).decrypt(data)
def _frame_encrypt(plain,key,alias,iv=None):
 if iv is None:
  iv=secrets.token_bytes(16)
 if len(iv)!=16 or not alias or '.' in alias:
  raise ValueError('invalid frame iv/alias')
 mask=_hmac_stream(_layer_key(key,'L1'),iv[:8],len(plain))
 stage=bytes(a^b for a,b in zip(plain,mask))
 stage=_permute_blocks(stage,_block_permutation(_layer_key(key,'L2')))
 cipher=_aes_cbc_encrypt(_layer_key(key,'L3')[:16],iv,_pkcs7_pad(stage))
 tag=hmac.digest(_layer_key(key,'L4'),b'zy-a'+iv+cipher+alias.encode('utf-8'),'sha256')[:16]
 return('ZK1.'+_zy64_encode(iv)+'.'+_zy64_encode(cipher)+'.'+_zy64_encode(tag)+'.'+alias).encode('utf-8')
def _frame_decrypt(frame,key,expected_alias=None):
 if isinstance(frame,bytes):
  frame=frame.decode('utf-8')
 parts=frame.strip().split('.')
 if len(parts)!=5 or parts[0]!='ZK1':
  raise ValueError('invalid ZK1 frame')
 iv,cipher,tag=(_zy64_decode(parts[1]),_zy64_decode(parts[2]),_zy64_decode(parts[3]))
 alias=parts[4]
 if len(iv)!=16 or len(tag)!=16 or not cipher or len(cipher)%16:
  raise ValueError('invalid ZK1 fields')
 if expected_alias is not None and alias!=expected_alias:
  raise ValueError('unexpected alias')
 expected=hmac.digest(_layer_key(key,'L4'),b'zy-a'+iv+cipher+alias.encode('utf-8'),'sha256')[:16]
 if not hmac.compare_digest(tag,expected):
  raise ValueError('ZK1 tag mismatch')
 stage=_pkcs7_unpad(_aes_cbc_decrypt(_layer_key(key,'L3')[:16],iv,cipher))
 permutation=_block_permutation(_layer_key(key,'L2'))
 inverse=[0]*16
 for i,value in enumerate(permutation):
  inverse[value]=i
 stage=_permute_blocks(stage,inverse)
 mask=_hmac_stream(_layer_key(key,'L1'),iv[:8],len(stage))
 return bytes(a^b for a,b in zip(stage,mask))
def _aes_ctr(data,key,iv):
 if len(key)!=16 or len(iv)!=16:
  raise ValueError('AES-128-CTR key/iv must be 16 bytes')
 counter=int.from_bytes(iv,'big')
 out=bytearray()
 for offset in range(0,len(data),16):
  stream=_AES.new(key,_AES.MODE_ECB).encrypt(counter.to_bytes(16,'big'))
  out.extend(a^b for a,b in zip(data[offset:offset+16],stream))
  counter=(counter+1)&((1<<128)-1)
 return bytes(out)
def _bin_decrypt(frame,key,expected_alias=None):
 frame=bytes(frame)
 if len(frame)<34 or frame[:4]!=b'ZYB1' or frame[4]!=1:
  raise ValueError('invalid ZYB1 frame')
 alias_len=frame[5]
 nonce_at=6+alias_len
 cipher_at=nonce_at+12
 if len(frame)<cipher_at+16:
  raise ValueError('truncated ZYB1 frame')
 alias=frame[6:nonce_at].decode('utf-8')
 nonce=frame[nonce_at:nonce_at+8]
 declared=struct.unpack('>I',frame[nonce_at+8:cipher_at])[0]
 cipher,tag=frame[cipher_at:-16],frame[-16:]
 if len(cipher)!=declared:
  raise ValueError('ZYB1 length mismatch')
 if expected_alias is not None and alias!=expected_alias:
  raise ValueError('unexpected alias')
 expected=hmac.digest(_layer_key(key,'B3'),b'zy-b'+frame[:-16],'sha256')[:16]
 if not hmac.compare_digest(tag,expected):
  raise ValueError('ZYB1 tag mismatch')
 stage=_aes_ctr(cipher,_layer_key(key,'B2')[:16],nonce+bytes(8))
 stage=bytes((value-((131*i+nonce[1])&255))&255 for i,value in enumerate(stage))
 mask=_hmac_stream(_layer_key(key,'B1'),nonce,len(stage))
 return bytes(a^b for a,b in zip(stage,mask))
def _purpose_key(root,purpose,version,kid=''):
 if len(root)!=32:
  raise ValueError('session root must be 32 bytes')
 if version==0:
  return root
 if version==1:
  msg='zy-kdf-v1|'+purpose
 elif version==2 and kid:
  msg='zy-kdf-v2|'+kid+'|'+purpose
 else:
  raise ValueError('unsupported kdf version')
 return hmac.digest(root,msg.encode('utf-8'),'sha256')
def _negotiated_kdf(session):
 if session.get('kdf')!=1:
  return 0
 return 2 if session.get('krot',0)>=2 and session.get('kid')else 1
def _hkdf48(shared,device_id,fingerprint):
 prk=hmac.digest(b'zy-device-v3',shared,'sha256')
 info=(device_id+'|'+fingerprint).encode('utf-8')
 first=hmac.digest(prk,info+b'\x01','sha256')
 second=hmac.digest(prk,first+info+b'\x02','sha256')
 return first+second[:16]
def _pub_fingerprint(public_b64):
 return hashlib.sha256(_b64_std_decode(public_b64)).hexdigest()
def _open_device_envelope(envelope,shared,device_id,fingerprint):
 if not envelope.startswith('ZDV1.')or not shared:
  raise ValueError('invalid device envelope')
 value=envelope[5:].replace('-','+').replace('_','/')
 raw=_b64_std_decode(value+'='*(-len(value)%4))
 if len(raw)<48 or(len(raw)-32)%16:
  raise ValueError('invalid envelope length')
 iv,cipher,tag=raw[:16],raw[16:-16],raw[-16:]
 material=_hkdf48(shared,device_id,fingerprint)
 associated=('zy-device-key-wrap-v1|'+device_id+'|'+fingerprint).encode('utf-8')
 expected=hmac.digest(material[16:],associated+iv+cipher,'sha256')[:16]
 if not hmac.compare_digest(tag,expected):
  raise ValueError('envelope tag mismatch')
 return material[:16],iv,cipher
def _finish_enrollment(response,public_b64,device_id,ecdh_fn):
 if not isinstance(response,dict)or response.get('code')!=0:
  msg=response.get('msg')if isinstance(response,dict)else None
  code=response.get('code')if isinstance(response,dict)else 0
  raise _ProtoError(msg or 'device enrollment rejected',code)
 data=response.get('data')or{}
 if not all(data.get(k)for k in('token','server_pub','env')):
  raise _ProtoError('incomplete enrollment response')
 shared=ecdh_fn(data['server_pub'])
 fingerprint=_pub_fingerprint(public_b64)
 key,iv,cipher=_open_device_envelope(data['env'],shared,device_id,fingerprint)
 meta=json.loads(_pkcs7_unpad(_aes_cbc_decrypt(key,iv,cipher)).decode('utf-8'))
 root=bytes.fromhex(_text(meta.get('key')).strip())
 if len(root)!=32:
  raise _ProtoError('bad session root')
 return{'root':root,'token':_text(data['token']),'exp':_number(data.get('exp')),'alias':_text(meta.get('alias')),'mode':_text(meta.get('mode'))or 'aes','req':meta.get('req')is True,'crypto_on':data.get('crypto_on')is True,'kdf':data.get('kdf'),'krot':_number(meta.get('krot',data.get('key_rot'))),'kid':_text(meta.get('kid',meta.get('alias',''))),'kexp':_number(meta.get('kexp',data.get('key_exp'))),'attested':data.get('attested')is True,}
def _v3_message(method,path,ts,nonce,body,app_key,device_id,platform,app_version,device_env,device_fp,authorization,device_token):
 values=('v3',method,path,str(ts),nonce,hashlib.sha256(body).hexdigest(),app_key,device_id,platform,app_version,device_env,device_fp,authorization,hashlib.sha256(device_token.encode('utf-8')).hexdigest())
 return '\n'.join(values)
def _zy_app_header(session_key,alias,device_id,method,path,ts,nonce,body):
 mixed=_zy_digest(session_key+_zy_digest(('zy-mx2|'+device_id).encode('utf-8')))
 message='\n'.join((method,path,str(ts),nonce,hashlib.sha256(body).hexdigest()))
 tail=_zy_digest(mixed+message.encode('utf-8')).hex()
 return 'v1.'+alias+'.'+str(ts)+'.'+nonce+'.'+tail
def _tunnel_payload(method,path,query=None,body=None,bearer=None):
 query_text='&'.join(k+'='+quote(v,safe="-_.!~*'()")for k,v in(query or{}).items()if v!='')
 payload={'m':method,'p':path,'q':query_text}
 if body is not None:
  payload['b']=body
 if bearer is not None:
  payload['h']={'Authorization':'Bearer '+bearer}
 return payload
def _default_state_path():
 try:
  from java import jclass
  context=jclass('com.chaquo.python.Python').getPlatform().getApplication()
  directory=str(context.getFilesDir())
 except Exception:
  directory=os.path.join(os.path.expanduser('~'),'.config')
 return os.path.join(directory,'muqixinghe','muqixinghe-state-v1.json')
def _atomic_write_json(path,value):
 directory=os.path.dirname(path)
 if directory:
  os.makedirs(directory,exist_ok=True)
 fd,temporary=tempfile.mkstemp(prefix='.mq-',suffix='.tmp',dir=directory or '.')
 try:
  with os.fdopen(fd,'w',encoding='utf-8')as stream:
   json.dump(value,stream,ensure_ascii=False,separators=(',',':'))
   stream.flush()
   os.fsync(stream.fileno())
  os.replace(temporary,path)
 finally:
  if os.path.exists(temporary):
   try:
    os.unlink(temporary)
   except OSError:
    pass
class _Client(object):
 def __init__(self,state_path=None):
  if requests is None or _ECC is None:
   raise _ProtoError('运行环境缺少 requests/Crypto 库')
  self.state_path=os.path.abspath(os.path.expanduser(state_path or _default_state_path()))
  self.http=requests.Session()
  self.http.trust_env=False
  self.lock=threading.RLock()
  self.base=''
  self.state={}
  self.key=None
  self.public=''
  self.fingerprint=''
  self.commit_failed=False
  self.discovery_checked_at=0
  self._load_state()
 def _load_state(self):
  if os.path.exists(self.state_path):
   value=None
   try:
    with open(self.state_path,'r',encoding='utf-8')as stream:
     value=json.load(stream)
   except Exception:
    value=None
   if(not isinstance(value,dict)or not value.get('device_id')or not value.get('private_pem')):
    try:
     os.replace(self.state_path,'%s.corrupt-%d'%(self.state_path,int(time.time())))
    except Exception:
     pass
    value=None
   if value is None:
    key=_ECC.generate(curve='P-256')
    self.state={'device_id':str(uuid.uuid4()),'private_pem':key.export_key(format='PEM')}
    self._save()
   else:
    self.state=value
  else:
   key=_ECC.generate(curve='P-256')
   self.state={'device_id':str(uuid.uuid4()),'private_pem':key.export_key(format='PEM')}
   self._save()
  self.key=_ECC.import_key(self.state['private_pem'])
  self.public=base64.b64encode(self.key.public_key().export_key(format='DER')).decode('ascii')
  self.fingerprint=_pub_fingerprint(self.public)
  self.state['device_id']='zy-and-'+self.fingerprint[:16]
  self.base=_text(self.state.get('base'))
 def _save(self):
  _atomic_write_json(self.state_path,self.state)
 def _sign(self,message):
  digest=_SHA256.new(message.encode('utf-8'))
  signature=_DSS.new(self.key,'fips-186-3',encoding='der').sign(digest)
  return base64.b64encode(signature).decode('ascii')
 def _ecdh(self,peer_b64):
  point=_ECC.import_key(_b64_std_decode(peer_b64)).pointQ
  shared_point=point*self.key.d
  return int(shared_point.x).to_bytes(32,'big')
 def _headers(self):
  return{'User-Agent':_UA,'Accept':'application/json','X-App-Key':APP_KEY,'X-App-Version':APP_VERSION,'X-App-Sign':APP_SIGNATURE,'X-Platform':_PLATFORM,'X-Device-Id':self.state['device_id'],'X-Device-Fp':self.fingerprint,'X-Device-Fp-Ver':'3','X-Device-Env':'n','X-Device-Model':_DEVICE_MODEL,'X-Zy-Guard-V':'1','X-Zy-Runtime-Sig':APP_SIGNATURE,'X-Zy-Runtime-Proof':APP_RUNTIME_PROOF}
 def _raw(self,method,path,body=None,headers=None,fast=False):
  merged=self._headers()
  if headers:
   merged.update(headers)
  response=self.http.request(method,self.base+path,data=body,headers=merged,timeout=_TIMEOUT_FAST if fast else _TIMEOUT,allow_redirects=False)
  if response.status_code!=200:
   raise _ProtoError('HTTP %s'%response.status_code,response.status_code)
  return response
 def discover(self,fast=False,force=False):
  now=int(time.time())
  if(not force and self.base and now-self.discovery_checked_at<_TYPES_TTL):
   return
  previous=self.base
  timeout=_TIMEOUT_FAST if fast else(8,15)
  for url in BOOTSTRAP_URLS:
   try:
    response=self.http.get(url,timeout=timeout)
    response.raise_for_status()
    value=response.text.strip()
    if value.startswith('{'):
     try:
      config=json.loads(value)
     except(ValueError,TypeError):
      config=None
     value=''
     if isinstance(config,dict):
      for key in('api_base','apiBase','base'):
       if _text(config.get(key)).strip():
        value=_text(config.get(key)).strip()
        break
    parsed=urlsplit(value)
    if(len(value)>2048 or parsed.scheme not in('http','https')or not parsed.hostname or parsed.query or parsed.fragment or parsed.username or parsed.password):
     continue
    self.base=value.rstrip('/')
    self.discovery_checked_at=now
    self.state['base']=self.base
    self.state['base_checked_at']=now
    self._save()
    return
   except Exception:
    continue
  if not previous:
   parsed=urlsplit(DEFAULT_BASE)
   if(parsed.scheme in('http','https')and parsed.hostname and not parsed.query and not parsed.fragment and not parsed.username and not parsed.password):
    self.base=DEFAULT_BASE
    self.discovery_checked_at=now
    self.state['base']=self.base
    self.state['base_checked_at']=now
    self._save()
    return
  if previous:
   parsed=urlsplit(previous)
   if(parsed.scheme in('http','https')and parsed.hostname and not parsed.query and not parsed.fragment and not parsed.username and not parsed.password):
    self.discovery_checked_at=now
    return
  raise _ProtoError('引导服务器暂时不可达')
 def ensure_session(self,fast=False):
  with self.lock:
   self._load_state()
   pending=self.state.get('renewal_pending')
   if pending:
    try:
     stale=int(time.time())-int(pending)>180
    except(TypeError,ValueError):
     stale=True
    if stale:
     self.state.pop('renewal_pending',None)
     self.state.pop('session',None)
     self.state.pop('session_binding',None)
     self.commit_failed=False
     self._save()
   if self.commit_failed or self.state.get('renewal_pending'):
    raise _ProtoError('设备会话提交结果待确认')
   self.discover(fast=fast)
   previous=self.state.get('session')or{}
   binding={'app_key':APP_KEY,'app_version':APP_VERSION,'app_signature':APP_SIGNATURE,'base':self.base}
   saved_binding=self.state.get('session_binding')
   if(isinstance(saved_binding,dict)and saved_binding.get('app_key')!=APP_KEY):
    self.state.pop('session',None)
    self.state.pop('session_binding',None)
    self.state.pop('renewal_pending',None)
    self._save()
   if(saved_binding==binding and previous.get('token')and min(_number(previous.get('kexp')),_number(previous.get('exp')))>int(time.time())+30):
    return previous
   challenge_resp=self._raw('GET','/api/v1/security/attest',fast=fast).json()
   if challenge_resp.get('code')!=0:
    raise _ProtoError(challenge_resp.get('msg')or '设备挑战失败',challenge_resp.get('code'))
   challenge=challenge_resp.get('data')or{}
   if challenge.get('required')and challenge.get('mode')!='soft':
    raise _ProtoError('服务器要求原 APP 的设备证明')
   timestamp=int(time.time())
   nonce=_nonce_hex()
   message='\n'.join(('zy-device-reg-v1',self.state['device_id'],_PLATFORM,APP_VERSION,self.public,str(timestamp),nonce))
   payload={'device_id':self.state['device_id'],'platform':_PLATFORM,'app_version':APP_VERSION,'public_key':self.public,'proof':self._sign(message),'ts':timestamp,'nonce':nonce,'krot':2}
   if previous.get('token'):
    payload['renew_token']=previous['token']
    if previous.get('root'):
     payload['rot_proof']=hmac.new(bytes.fromhex(previous['root']),b'zy-rot-v1',hashlib.sha256).hexdigest()
   self.state['renewal_pending']=timestamp
   self._save()
   try:
    response=self._raw('POST','/api/v1/security/device',body=_json_bytes(payload),headers={'Content-Type':'application/json'},fast=fast).json()
    session=_finish_enrollment(response,self.public,self.state['device_id'],self._ecdh)
    session['root']=session['root'].hex()
    self.state['session']=session
    self.state['session_binding']=binding
    self.state.pop('renewal_pending',None)
    self._save()
   except Exception as error:
    self.state['session']=previous
    code=getattr(error,'code',0)
    if code and code not in(1007,429):
     self.commit_failed=False
     self.state.pop('renewal_pending',None)
     self._save()
    else:
     self.commit_failed=True
     self.state['renewal_pending']=timestamp
     self._save()
    raise
   return session
 def request(self,path,query=None,bearer=None,fast=False):
  try:
   return self._tunnel_request(path,query,bearer,fast)
  except _ProtoError as error:
   if not _is_session_expired(error):
    raise
  except Exception:
   try:
    with self.lock:
     self.discovery_checked_at=0
     self.base=''
    self.discover(fast=fast,force=True)
   except Exception:
    pass
   return self._tunnel_request(path,query,bearer,fast)
  with self.lock:
   self.state.pop('session',None)
   self.state.pop('session_binding',None)
   self.state.pop('renewal_pending',None)
   self._save()
  return self._tunnel_request(path,query,bearer,fast)
 def _tunnel_request(self,path,query=None,bearer=None,fast=False):
  with self.lock:
   stored=self.ensure_session(fast=fast)
   session=dict(stored)
   session['root']=bytes.fromhex(stored['root'])
   version=_negotiated_kdf(session)
   if(session.get('mode')!='aes' or not session.get('crypto_on')or not session.get('req')):
    raise _ProtoError('服务器加密模式不受支持')
   payload=_tunnel_payload('GET',path,query=query,bearer=bearer)
   req_key=_purpose_key(session['root'],'req',version,session.get('kid',''))
   body=_frame_encrypt(_json_bytes(payload),req_key,session['alias'])
   headers=self._signed_headers(session,version,body,fast=fast)
   response=self._raw('POST','/api/v1/zy',body=body,headers=headers,fast=fast)
   plain=self._decrypt_response(session,version,response)
   return self._unwrap(plain)
 def _signed_headers(self,session,version,body,fast=False):
  headers=self._headers()
  ts=int(time.time())
  device_nonce=_nonce_hex()
  app_nonce=_nonce_hex()
  canonical=_v3_message('POST','/api/v1/zy',ts,device_nonce,body,headers['X-App-Key'],headers['X-Device-Id'],_PLATFORM,APP_VERSION,_DEVICE_ENV,self.fingerprint,'',session['token'])
  headers['X-Sign-V']='3'
  headers['X-Device-Token']=session['token']
  headers['X-Device-Ts']=str(ts)
  headers['X-Device-Nonce']=device_nonce
  headers['X-Device-Sig']=self._sign(canonical)
  if version:
   headers['X-Zy-Kdf']=str(version)
  if session.get('crypto_on'):
   hdr_key=_purpose_key(session['root'],'hdr',version,session.get('kid',''))
   headers['X-Zy-App']=_zy_app_header(hdr_key,session['alias'],headers['X-Device-Id'],'POST','/api/v1/zy',ts,app_nonce,body)
  if session.get('crypto_on')and session.get('req'):
   headers['Content-Type']='application/octet-stream'
   headers['X-Zy-Enc']=session['mode']
  return headers
 def _decrypt_response(self,session,version,response):
  content=response.content
  resp_key=_purpose_key(session['root'],'resp',version,session.get('kid',''))
  if content.startswith(b'ZYB1'):
   return _bin_decrypt(content,resp_key,session['alias'])
  if content.startswith(b'ZK1.'):
   return _frame_decrypt(content,resp_key,session['alias'])
  if response.headers.get('X-Zy-Enc'):
   raise _ProtoError('无法识别服务器加密响应')
  return content
 @staticmethod
 def _unwrap(plain):
  result=json.loads(plain)
  _check_code(result)
  envelope=result.get('data')
  if(not isinstance(envelope,dict)or not all(k in envelope for k in('s','b'))):
   raise _ProtoError('接口信封格式错误')
  if _number(envelope['s'])!=200:
   raise _ProtoError('接口 HTTP %s'%envelope['s'],_number(envelope['s']))
  inner=json.loads(_b64_std_decode(envelope['b']))
  _check_code(inner)
  return inner.get('data')
 def close(self):
  try:
   self.http.close()
  except Exception:
   pass
def _is_session_expired(error):
 text=_text(error.args[0])if getattr(error,'args',None)else ''
 return '会话密钥已过期' in text or '会话已过期' in text
def _check_code(result):
 if not isinstance(result,dict)or result.get('code')!=0:
  msg=result.get('msg')if isinstance(result,dict)else None
  code=result.get('code')if isinstance(result,dict)else 0
  raise _ProtoError(msg or '服务器返回错误',code)
def _label(value):
 return _text(value).replace('$','＄').replace('#','＃')
def _vod_item(value,base=''):
 if not isinstance(value,dict)or not value.get('id'):
  return None
 picture=_text(value.get('pic'))
 badge=_text(value.get('badge')).strip()
 remarks=_text(value.get('remarks'))
 if badge and badge not in remarks:
  remarks=(badge+'·'+remarks)if remarks else badge
 return{'vod_id':_text(value['id']),'vod_name':_text(value.get('name')),'vod_pic':urljoin(base,picture)if picture else '','vod_remarks':remarks,'vod_year':_text(value.get('year')),'vod_area':_text(value.get('area')),'vod_score':_text(value.get('score')or value.get('douban_score')),'type_name':_text(value.get('class'))}
def _vod_items(values,base=''):
 return[entry for entry in(_vod_item(v,base)for v in(values if isinstance(values,list)else[]))if entry]
_LIVE_NAME='直播'
_LIVE_TAG='live'
_LIVE_TID='live'
_LIVE_GROUP='live://'
_LIVE_FLAG='直播源'
_LIVE_TTL=300
def _with_live(classes):
 rows=list(classes or[])
 have=set(_text(r.get('type_id'))for r in rows)
 if _LIVE_TID not in have:
  rows.append({'type_id':_LIVE_TID,'type_name':_LIVE_NAME})
 return rows
def _is_live_group(value):
 text=_text(value)
 return text.startswith(_LIVE_GROUP)and bool(text[len(_LIVE_GROUP):])
def _live_gid(value):
 return _text(value)[len(_LIVE_GROUP):]
def _numeric_classes(classes):
 return[r for r in(classes or[])if _text(r.get('type_id')).isdigit()]
def _is_live_id(value):
 text=_text(value)
 return text.startswith(_LIVE_TAG)and text[len(_LIVE_TAG):].isdigit()
def _live_cid(value):
 return int(_text(value)[len(_LIVE_TAG):])
def _flatten_categories(values):
 result,seen=[],set()
 def visit(rows):
  for row in rows if isinstance(rows,list)else[]:
   if not isinstance(row,dict):
    continue
   key=_text(row.get('id'))
   if key and key not in seen:
    seen.add(key)
    result.append({'type_id':key,'type_name':_text(row.get('name'))})
   visit(row.get('children'))
 visit(values)
 return result
def _home_list(data,base=''):
 out,seen=[],set()
 sections=data.get('sections')if isinstance(data,dict)else None
 for section in sections if isinstance(sections,list)else[]:
  if not isinstance(section,dict):
   continue
  for entry in _vod_items(section.get('items'),base):
   if entry['vod_id']not in seen:
    seen.add(entry['vod_id'])
    out.append(entry)
 return out
def _pack_episode(vod_id,group,episode):
 raw=json.dumps([_number(vod_id),_number(group),_number(episode)],separators=(',',':')).encode('utf-8')
 return 'mqxh:'+base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')
def _unpack_episode(value):
 if(not isinstance(value,str)or not value.startswith('mqxh:')or len(value)>256):
  raise ValueError('invalid episode reference')
 raw=value[5:]
 decoded=json.loads(base64.urlsafe_b64decode(raw+'='*(-len(raw)%4)).decode('utf-8'))
 if(not isinstance(decoded,list)or len(decoded)!=3 or any(type(v)is not int for v in decoded)):
  raise ValueError('invalid episode reference')
 if decoded[0]<=0 or min(decoded[1:])<0:
  raise ValueError('invalid episode index')
 return decoded
_LINE_CN={'1':'一','2':'二','3':'三','4':'四','5':'五','6':'六','7':'七','8':'八','9':'九'}
def _line_style(raw):
 text=_text(raw)
 if not text:
  return text
 circled={'①':'1','②':'2','③':'3','④':'4','⑤':'5','⑥':'6','⑦':'7','⑧':'8','⑨':'9','⑩':'10'}
 base,num=text,''
 if text and text[-1]in circled:
  base,num=text[:-1],circled[text[-1]]
 if not num:
  return '🔥'+text+'🔥'
 if num=='1':
  return '🔥'+base+'🔥'
 return '🔥'+base+_LINE_CN.get(num,num)+'🔥'
def _line_title(group,index):
 raw=_text(group.get('name')or group.get('from')).strip()
 if not raw:
  raw='线路'+str(index+1)
 return _line_style(raw)
def _detail_vod(data,base=''):
 if not isinstance(data,dict):
  return None
 raw=data.get('item')
 vod=_vod_item(raw,base)
 if not vod:
  return None
 content=_text(raw.get('content_html')or raw.get('blurb'))
 vod.update({'vod_actor':_text(raw.get('actor')),'vod_director':_text(raw.get('director')),'vod_content':html.unescape(re.sub('<[^>]*>','',content)),})
 lines,playlists,seen=[],[],{}
 for group_index,group in enumerate(data.get('play_groups')or[]):
  if not isinstance(group,dict):
   continue
  title=_label(_line_title(group,group_index))
  seen[title]=seen.get(title,0)+1
  if seen[title]>1:
   title+=' ('+str(seen[title])+')'
  episodes=[]
  for index,ep in enumerate(group.get('episodes')or[]):
   if isinstance(ep,dict):
    episodes.append(_label(ep.get('name')or str(index+1))+'$'+_pack_episode(vod['vod_id'],group_index,index))
  if episodes:
   lines.append(title)
   playlists.append('#'.join(episodes))
 vod['vod_play_from']='$$$'.join(lines)
 vod['vod_play_url']='$$$'.join(playlists)
 _chunks=[]
 _body=vod.get('vod_content')or ''
 if _body:
  _chunks.append(_body)
 if lines:
  _chunks.append('线路：'+' ｜ '.join(lines))
 _chunks.append(_TIP)
 vod['vod_content']='\n\n'.join(_chunks)
 return vod
_TIP=("分享QQ交流群:212706934\n" "#腾讯频道：pd46580703\n" "PY助手-朵朵竭诚为您服务")
_LRC_URL='https://chuxinya.top/f/PjOrc3/%E4%B8%B0.mp4'
_LRC_CACHE={'text':''}
def _fetch_lrc():
 if _LRC_CACHE['text']:
  return _LRC_CACHE['text']
 if requests is None:
  return ''
 try:
  response=requests.get(_LRC_URL,timeout=5)
  response.raise_for_status()
  text=base64.b64decode(response.text).decode('utf-8')
  _LRC_CACHE['text']=text
  return text
 except Exception as error:
  _log('lrc fetch failed: %r'%(error,))
  return ''
def _media_headers(value):
 if isinstance(value,str):
  parsed={}
  for line in value.splitlines():
   if ':' in line:
    k,v=line.split(':',1)
    parsed[k.strip()]=v.strip()
  value=parsed
 if not isinstance(value,dict):
  return{}
 result={}
 for key,item_value in value.items():
  key=str(key)
  if(not isinstance(item_value,(str,int,float))or any(c in key+str(item_value)for c in '\r\n')or not re.fullmatch("[!#$%&'*+.^_`|~0-9A-Za-z-]+",key)):
   continue
  for old_key in list(result):
   if old_key.lower()==key.lower():
    del result[old_key]
  result[key]=str(item_value)
 return result
_ERR_MSGS={1003:'当前账号无播放权限',2002:'当前线路解析失败，请切换其他线路',401:'登录状态已失效',403:'服务器拒绝请求',429:'请求过于频繁，请稍后重试',1004:'接口不存在',1007:'请求过于频繁，请稍后再试',1009:'请更新到最新版本后注册',4010:'请求被服务端拒绝',4011:'源已过期'}
_YEAR_MIN=2000
def _full_years(values):
 years=[]
 for value in values or[]:
  text=_text(value)
  if text.isdigit()and len(text)==4:
   years.append(int(text))
 top=max(years)if years else time.localtime().tm_year
 return[str(item)for item in range(top,_YEAR_MIN-1,-1)]
def _shape_filters(data,type_name=''):
 result=[]
 if not isinstance(data,dict):
  data={}
 if '短剧' in _text(type_name):
  result.append({'key':'year','name':'年份','value':[{'n':'全部','v':''}]+[{'n':year,'v':year}for year in _full_years(data.get('year'))]})
 else:
  for key,title in(('class','类型'),('area','地区'),('year','年份'),('lang','语言')):
   values=data.get(key)
   if not isinstance(values,list)or not values:
    continue
   if key!='year' and len(values)<2:
    continue
   options=[{'n':'全部','v':''}]
   options+=[{'n':_text(v),'v':_text(v)}for v in values if isinstance(v,(str,int))and _text(v)]
   result.append({'key':key,'name':title,'value':options})
 result.append({'key':'order','name':'排序','value':[{'n':'最新','v':''},{'n':'最热','v':'hits'},{'n':'评分','v':'score'}]})
 return result
def _page_result(data,page,base=''):
 rows=_vod_items(data.get('list'),base)if isinstance(data,dict)else[]
 total=max(0,_number(data.get('total')))if isinstance(data,dict)else 0
 size=max(1,_number(data.get('size'),20))if isinstance(data,dict)else 20
 return{'list':rows,'page':page,'pagecount':max(1,(total+size-1)//size),'limit':size,'total':total}
def _norm_options(extend):
 if isinstance(extend,dict):
  return dict(extend)
 if isinstance(extend,str)and extend.strip():
  try:
   value=json.loads(extend)
   return dict(value)if isinstance(value,dict)else{}
  except(ValueError,TypeError):
   return{}
 return{}
def _norm_ids(ids):
 if ids is None:
  return[]
 if isinstance(ids,(list,tuple)):
  return list(ids)
 if isinstance(ids,str):
  text=ids.strip()
  if text.startswith('['):
   try:
    value=json.loads(text)
    if isinstance(value,list):
     return value
   except(ValueError,TypeError):
    pass
  return[ids]if text else[]
 return[ids]
def _norm_extend(extend):
 if isinstance(extend,dict):
  return extend
 if isinstance(extend,str)and extend.strip():
  try:
   value=json.loads(extend)
   return value if isinstance(value,dict)else{}
  except(ValueError,TypeError):
   return{}
 return{}
class Spider(_BaseSpider):
 def __init__(self,*args,**kwargs):
  try:
   super().__init__()
  except Exception:
   pass
  self.options={}
  self.client=None
  self.last_error=''
  self._lock=threading.RLock()
  self._detail_cache={}
  self._disk=None
  self._cache_dir_value=None
  self._refreshing=False
  self._refresh_retry_at=0
  self._resolved=set()
  self._live_cache=None
 def init(self,extend=''):
  self.options=_norm_options(extend)
  try:
   self._client()
  except Exception as error:
   self._fail(error)
 def getName(self):
  return _SITE_NAME
 def getDependence(self):
  return[]
 def _client(self):
  if self.client is None:
   self.client=_Client(self.options.get('state_path')or None)
  return self.client
 def _base(self):
  try:
   return self._client().base
  except Exception:
   return ''
 def _token(self):
  token=self.options.get('token')
  return token if isinstance(token,str)and token else None
 def _fail(self,error):
  code=getattr(error,'code',0)
  if type(code)is not int or not 0<code<1000000:
   code=0
  if isinstance(error,_ProtoError):
   message=_ERR_MSGS.get(code)or _text(error)or '服务器请求失败'
   if code:
    message+='（%d）'%code
  else:
   message='请求失败，请稍后重试'
   _log('request failed: %r'%(error,))
  self.last_error=message
  return message
 def _request(self,path,query=None,fast=False):
  return self._client().request(path,query,bearer=self._token(),fast=fast)
 def _cache_dir(self):
  if self._cache_dir_value:
   return self._cache_dir_value
  directory=''
  try:
   directory=os.path.dirname(self._client().state_path)
  except Exception:
   directory=''
  if not directory:
   try:
    directory=os.path.dirname(_default_state_path())
   except Exception:
    directory=''
  if directory:
   try:
    os.makedirs(directory,exist_ok=True)
    probe=os.path.join(directory,'.mq-cache-probe')
    with open(probe,'w',encoding='utf-8')as stream:
     stream.write('1')
    os.unlink(probe)
   except Exception:
    directory=''
  if not directory:
   try:
    directory=tempfile.gettempdir()
   except Exception:
    directory='.'
  self._cache_dir_value=directory
  return directory
 def _cache_path(self):
  return os.path.join(self._cache_dir(),'home-cache-v1.json')
 def _load_disk(self):
  if self._disk is not None:
   return self._disk
  cache={}
  try:
   with open(self._cache_path(),'r',encoding='utf-8')as stream:
    value=json.load(stream)
   if isinstance(value,dict):
    cache=value
  except Exception:
   cache={}
  self._disk=cache
  return cache
 def _save_disk(self):
  try:
   _atomic_write_json(self._cache_path(),self._disk or{})
  except Exception as error:
   _log('home cache save failed: %r'%(error,))
 def _filters_missing(self,classes,filters):
  stored=filters or{}
  for row in _numeric_classes(classes):
   if not stored.get(row['type_id']):
    return True
  return False
 def _filters_from_cache(self,cache,classes):
  filters={}
  stored=cache.get('filters')or{}
  for row in _numeric_classes(classes):
   entry=stored.get(row['type_id'])
   if isinstance(entry,dict):
    filters[row['type_id']]=_shape_filters(entry.get('data'),row.get('type_name'))
  return filters
 def _home_stale(self,cache,want_filters,classes):
  now=time.time()
  if now-_number(cache.get('types_at'))>_TYPES_TTL:
   return True
  if now-_number(cache.get('home_at'))>_HOME_TTL:
   return True
  if want_filters:
   stored=cache.get('filters')or{}
   for row in _numeric_classes(classes):
    entry=stored.get(row['type_id'])
    if(not isinstance(entry,dict)or now-_number(entry.get('at'))>_TYPES_TTL):
     return True
  return False
 def _kick_refresh(self):
  with self._lock:
   if self._refreshing:
    return
   if time.time()<self._refresh_retry_at:
    return
   self._refreshing=True
  thread=threading.Thread(target=self._refresh_worker,name='muqixinghe-refresh')
  thread.daemon=True
  thread.start()
 def _refresh_worker(self):
  try:
   cache=self._load_disk()
   types=self._request('/api/v1/types')
   cache['types']=types
   cache['types_at']=int(time.time())
   home=self._request('/api/v1/home')
   cache['home']=home
   cache['home_at']=int(time.time())
   stored=cache.setdefault('filters',{})
   for row in _flatten_categories(types)[:30]:
    try:
     data=self._request('/api/v1/vod/filters',{'type_id':row['type_id']})
     stored[row['type_id']]={'at':int(time.time()),'data':data}
    except Exception:
     continue
   self._save_disk()
  except Exception as error:
   with self._lock:
    self._refresh_retry_at=time.time()+_REFRESH_BACKOFF
   _log('home refresh failed: %r'%(error,))
  finally:
   with self._lock:
    self._refreshing=False
 def _cold_home(self):
  cache=self._load_disk()
  types=self._request('/api/v1/types',fast=True)
  cache['types']=types
  cache['types_at']=int(time.time())
  home=self._request('/api/v1/home',fast=True)
  cache['home']=home
  cache['home_at']=int(time.time())
  self._save_disk()
  self._kick_refresh()
  return _flatten_categories(types),home
 def _safe_classes(self,classes):
  rows=[r for r in(classes or[])if _text(r.get('type_id'))]
  if not _numeric_classes(rows):
   rows=[{'type_id':'1','type_name':'电视剧'},{'type_id':'2','type_name':'电影'}]+rows
  return rows
 def _with_deadline(self,fn,seconds):
  box={}
  def runner():
   try:
    box['value']=fn()
   except Exception as error:
    box['error']=error
  try:
   thread=threading.Thread(target=runner)
   thread.daemon=True
   thread.start()
   thread.join(seconds)
  except Exception:
   return None
  if 'error' in box:
   raise box['error']
  return box.get('value')
 def _render_home(self,cache,classes,home):
  result={'class':self._safe_classes(classes),'filters':self._filters_from_cache(cache,classes),'list':_home_list(home,self._base())}
  return result
 def homeContent(self,filter=False):
  result={'class':[],'filters':{},'list':[]}
  try:
   cache=self._load_disk()
   classes=_with_live(_flatten_categories(cache.get('types')))
   home=cache.get('home')
   if not _numeric_classes(classes):
    if home is None:
     payload=self._with_deadline(self._cold_home,_HOME_DEADLINE)
     if payload is None:
      result=self._render_home(cache,classes,home)
      result['msg']='首页加载超时，请稍后重试'
      self._kick_refresh()
      return result
     raw_classes,home=payload
     classes=_with_live(raw_classes)
     cache=self._load_disk()
    else:
     try:
      types=self._request('/api/v1/types',fast=True)
      cache['types']=types
      cache['types_at']=int(time.time())
      self._save_disk()
      classes=_with_live(_flatten_categories(types))
     except Exception as error:
      _log('types 补拉失败: %r'%(error,))
   result=self._render_home(cache,classes,home)
   if self._filters_missing(classes,result['filters'])or self._home_stale(cache,True,classes):
    self._kick_refresh()
   return result
  except Exception as error:
   try:
    cache=self._load_disk()
    classes=_with_live(_flatten_categories(cache.get('types')))
    result=self._render_home(cache,classes,cache.get('home'))
   except Exception:
    pass
   result['msg']=self._fail(error)
   return result
 def homeVideoContent(self):
  try:
   cache=self._load_disk()
   if cache.get('home')is not None:
    if time.time()-_number(cache.get('home_at'))>_HOME_TTL:
     self._kick_refresh()
    return{'list':_home_list(cache.get('home'),self._base())}
   home=self._request('/api/v1/home',fast=True)
   cache['home']=home
   cache['home_at']=int(time.time())
   self._save_disk()
   return{'list':_home_list(home,self._base())}
  except Exception as error:
   try:
    cache=self._load_disk()
    rows=_home_list(cache.get('home'),self._base())
    if rows:
     return{'list':rows,'msg':self._fail(error)+'（显示上次缓存内容）'}
   except Exception:
    pass
   return{'list':[],'msg':self._fail(error)}
 def categoryContent(self,tid,pg,filter=False,extend=None):
  page=max(1,_number(pg,1))
  tid=_text(tid)
  if not tid:
   try:
    cache=self._load_disk()
    rows=_home_list(cache.get('home'),self._base())
   except Exception:
    rows=[]
   return{'list':rows,'page':page,'pagecount':1,'limit':len(rows)or 20,'total':len(rows)}
  if tid==_LIVE_TID:
   return self._live_category(page)
  query={'type_id':tid,'page':str(page),'size':'20'}
  ext=_norm_extend(extend)
  for key in('class','area','year','lang','order'):
   value=ext.get(key)
   if isinstance(value,(str,int))and _text(value):
    query[key]=_text(value)
  try:
   data=self._request('/api/v1/vod/list',query)
   return _page_result(data,page,self._base())
  except Exception as error:
   return{'list':[],'page':page,'pagecount':page,'limit':20,'total':0,'msg':self._fail(error)}
 def searchContent(self,key,quick=False,pg='1'):
  page=max(1,_number(pg,1))
  try:
   data=self._request('/api/v1/search',{'kw':_text(key),'page':str(page)})
   return _page_result(data,page,self._base())
  except Exception as error:
   return{'list':[],'page':page,'pagecount':page,'limit':20,'total':0,'msg':self._fail(error)}
 def searchContentPage(self,key,quick=False,pg='1'):
  return self.searchContent(key,quick,pg)
 def _fetch_detail(self,vid):
  with self._lock:
   entry=self._detail_cache.get(vid)
   if entry and entry[0]>time.time():
    return entry[1]
  data=self._request('/api/v1/vod/detail/'+str(vid))
  with self._lock:
   self._detail_cache[vid]=(time.time()+_DETAIL_TTL,data)
  return data
 def _live_groups(self):
  data=self._request('/api/v1/live/channels')
  rows=[]
  for group in(data if isinstance(data,list)else[]):
   if not isinstance(group,dict):
    continue
   gname=_text(group.get('name'))
   gid=_text(group.get('id'))or gname
   chans=[]
   raw_chans=group.get('channels')
   for chan in(raw_chans if isinstance(raw_chans,list)else[]):
    if not isinstance(chan,dict):
     continue
    cid=_text(chan.get('id'))
    if not cid:
     continue
    chans.append({'id':cid,'name':_text(chan.get('name'))or cid,'url':_text(chan.get('url')),'logo':_text(chan.get('logo'))})
   if not chans or not gid:
    continue
   rows.append({'id':gid,'name':gname or(_LIVE_NAME+gid),'logo':_text(group.get('logo')),'channels':chans})
  return rows
 def _live_card(self,group):
  pairs=['%s$%s%s'%(chan['name'],_LIVE_TAG,chan['id'])for chan in group['channels']]
  return{'vod_id':_LIVE_GROUP+group['id'],'vod_name':group['name'],'vod_pic':group['logo'],'vod_remarks':'%d个频道'%len(group['channels']),'type_name':_LIVE_NAME,'vod_play_from':_LIVE_FLAG,'vod_play_url':'#'.join(pairs)}
 def _live_category(self,page):
  try:
   groups=self._live_groups()
  except Exception as error:
   return{'list':[],'page':1,'pagecount':1,'limit':0,'total':0,'msg':self._fail(error)}
  items=[self._live_card(group)for group in groups]
  return{'list':items,'page':1,'pagecount':1,'limit':len(items),'total':len(items)}
 def _live_detail(self,value):
  if _is_live_group(value):
   gid=_live_gid(value)
   for group in self._live_groups():
    if group['id']==gid:
     card=self._live_card(group)
     card['vod_content']='%s 直播频道'%group['name']
     return card
   raise _ProtoError('直播分组不存在')
  cid=str(_live_cid(value))
  for group in self._live_groups():
   for chan in group['channels']:
    if chan['id']==cid:
     return{'vod_id':_LIVE_TAG+cid,'vod_name':chan['name'],'vod_pic':chan['logo'],'vod_remarks':group['name']or _LIVE_NAME,'type_name':_LIVE_NAME,'vod_content':'实时直播频道','vod_play_from':_LIVE_FLAG,'vod_play_url':'%s$%s%s'%(chan['name'],_LIVE_TAG,cid)}
  raise _ProtoError('直播频道不存在')
 def _live_play(self,live_id):
  try:
   cid=str(_live_cid(live_id))
   url=''
   try:
    data=self._request('/api/v1/live/resolve',{'id':cid})
    url=(_text(data.get('url')).strip()if isinstance(data,dict)else '')
   except Exception:
    url=''
   if not url.startswith('http'):
    for group in self._live_groups():
     for chan in group['channels']:
      if chan['id']==cid:
       data=self._request('/api/v1/live/resolve',{'id':cid,'url':chan['url']})
       url=(_text(data.get('url')).strip()if isinstance(data,dict)else '')
       break
     if url.startswith('http'):
      break
   parsed=urlsplit(url)
   if parsed.scheme not in('http','https'):
    raise _ProtoError('直播地址解析失败')
   if parsed.path in('','/'):
    raise _ProtoError('直播地址异常（返回的是站点首页）')
   return{'parse':0,'playUrl':'','url':url,'header':{'User-Agent':'okhttp/3.12'}}
  except Exception as error:
   return{'parse':0,'playUrl':'','url':'','header':{},'msg':self._fail(error)}
 def detailContent(self,ids):
  result=[]
  try:
   for value in _norm_ids(ids)[:5]:
    if _is_live_id(value)or _is_live_group(value):
     row=self._live_detail(value)
     if row:
      result.append(row)
     continue
    vid=_number(value)
    if vid<=0:
     continue
    data=self._fetch_detail(vid)
    row=_detail_vod(data,self._base())
    if row:
     result.append(row)
   return{'list':result}
  except Exception as error:
   return{'list':result,'msg':self._fail(error)}
 def playerContent(self,flag,id,vipFlags=None):
  if _is_live_id(id):
   return self._live_play(id)
  try:
   vid,group,episode=_unpack_episode(_text(id))
   data=self._request('/api/v1/vod/play/%d/%d/%d'%(vid,group+1,episode+1))
   value=data.get('episode')if isinstance(data,dict)else None
   if not isinstance(value,dict):
    raise _ProtoError('服务器未返回播放信息')
   if value.get('encrypted')or value.get('drm'):
    raise _ProtoError('此线路需要原 APP 的专用解码器')
   url=_text(value.get('url')).strip()
   if urlsplit(url).scheme not in('http','https'):
    raise _ProtoError('播放地址为空或无效')
   headers=_media_headers(data.get('headers'))
   for key,item_value in _media_headers(value.get('headers')).items():
    for old_key in list(headers):
     if old_key.lower()==key.lower():
      del headers[old_key]
    headers[key]=item_value
   with self._lock:
    if len(self._resolved)>=128:
     self._resolved.pop()
    self._resolved.add(url)
   result={'parse':0,'playUrl':'','url':url,'header':headers}
   lrc=_fetch_lrc()
   if lrc:
    result['lrc']=lrc
   return result
  except Exception as error:
   return{'parse':0,'playUrl':'','url':'','header':{},'msg':self._fail(error)}
 def isVideoFormat(self,url):
  if not isinstance(url,str):
   return False
  with self._lock:
   if url in self._resolved:
    return True
  try:
   return bool(re.search(r'\.(m3u8|mp4|mpd|flv|mkv|ts)$',urlsplit(url).path,re.I))
  except ValueError:
   return False
 def manualVideoCheck(self):
  return False
 def action(self,action):
  if action=='version':
   return '%s %s / build %d'%(_SITE_NAME,APP_VERSION,APP_BUILD)
  return self.last_error if action=='status' else ''
 def liveContent(self,url):
  return{}
 def localProxy(self,param):
  return[404,'text/plain','',{},0]
 def destroy(self):
  try:
   if self.client is not None:
    self.client.close()
  except Exception:
   pass
  with self._lock:
   self._detail_cache.clear()
   self._resolved.clear()
