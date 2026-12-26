import base64,hashlib,json,os,sys
os.environ['DATABASE_URL']='sqlite:////tmp/central-test.db'
try:os.remove('/tmp/central-test.db')
except:pass
sys.path.insert(0,os.path.expanduser('~/workspace/central-ofertas'))
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
def b64e(raw):return base64.urlsafe_b64encode(raw).decode().rstrip('=')
def b64d(v):return base64.urlsafe_b64decode(v+'='*(-len(v)%4))
def cbor(v):
 if isinstance(v,int):
  if v>=0:return bytes([v]) if v<24 else b'\x18'+bytes([v])
  n=-1-v;return bytes([0x20+n]) if n<24 else b'\x38'+bytes([n])
 if isinstance(v,bytes):
  n=len(v);return (bytes([0x40+n]) if n<24 else b'\x58'+bytes([n]))+v
 if isinstance(v,str):
  r=v.encode();n=len(r);return (bytes([0x60+n]) if n<24 else b'\x78'+bytes([n]))+r
 if isinstance(v,dict):
  n=len(v);return (bytes([0xa0+n]) if n<24 else b'\xb8'+bytes([n]))+b''.join(cbor(k)+cbor(x) for k,x in v.items())
 raise TypeError(v)
def test_fluxo():
 assert c.get('/health').json()['versao']=='1.1.0'
 html=c.get('/').text
 for m in ['NÃO SOU CLIENTE','Entrar com digital / rosto','sessionStorage','mascaraTel',
           'falarParaCampo','MINHA IDEIA','toggleEyeId','14 dias','Digital / rosto neste aparelho']:
  assert m in html,m
 assert 'localStorage.token' not in html
 # login admin + /api/me (senha de teste local, nao repetir no relatorio)
 r=c.post('/api/login',json={'username':'admin','password':'admin123'});assert r.status_code==200
 ha={'Authorization':'Bearer '+r.json()['token']}
 me=c.get('/api/me',headers=ha).json();assert me['is_admin'] and me['versao']=='1.1.0'
 assert c.post('/api/login',json={'username':'admin','password':'errada1'}).status_code==401
 # cadastro padrao DJ: validacoes
 base={'nome':'A','empresa':'Loja A','email':'a@a.com','whatsapp':'(99) 99999-9999',
       'senha':'senha123','repita_senha':'senha123','desejo':'quero controlar ofertas'}
 assert c.post('/api/cadastro',json={**base,'whatsapp':'123'}).status_code==400
 assert c.post('/api/cadastro',json={**base,'senha':'soletraa','repita_senha':'soletraa'}).status_code==400
 assert c.post('/api/cadastro',json={**base,'repita_senha':'senha124'}).status_code==400
 assert c.post('/api/cadastro',json={**base,'desejo':''}).status_code==400
 r=c.post('/api/cadastro',json=base);assert r.status_code==201,r.text
 assert r.json()['demo'] and r.json()['dias_restantes'] in (13,14)
 h={'Authorization':'Bearer '+r.json()['token']};slug=r.json()['slug']
 assert c.get('/api/planos',headers=h).json()['planos']['pro'] is None  # DEMO sem valores
 for m,p in [('Shopee',90),('Amazon',100)]:
  assert c.post('/api/ofertas',headers=h,json={'title':'Fone X','price':p,'old_price':150,'coupon':'IDEIA10','marketplace':m,'affiliate_url':'https://example.com/x','group_key':'fone-x'}).status_code==201
 v=c.get('/api/vitrine/'+slug).json();assert len(v['ofertas'])==2 and v['ofertas'][0]['discount']>0
 comp=c.get(f'/api/comparador/{slug}/fone-x').json();assert comp['menor_preco']==90
 oid=v['ofertas'][0]['id'];assert c.get('/ir/'+str(oid),follow_redirects=False).status_code in (307,302)
 assert c.post('/api/alerta/'+str(oid),json={'contact':'a@a.com','target_price':80}).status_code==201
 assert c.put('/api/integracoes',headers=h,json={'marketplace':'Shopee','affiliate_id':'abc','credentials':'segredo'}).status_code==200
 ints=c.get('/api/integracoes',headers=h).json()['items'];assert 'segredo' not in str(ints)
 c.post('/api/financeiro',headers=h,json={'kind':'comissao','description':'manual','amount':10,'status':'pendente'})
 assert c.get('/api/financeiro',headers=h).json()['comissoes_pendentes']==10
 assert c.post('/api/minha-ideia',headers=h,json={'texto':'quero mudar cor do sistema'}).json()['tipo']=='ideia'
 # tema individual preservado
 assert c.put('/api/tema',headers=h,json={'theme':'verde'}).json()['theme']=='verde'
 assert c.get('/api/me',headers=h).json()['tema']=='verde'
 # isolamento
 r2=c.post('/api/cadastro',json={'nome':'B','empresa':'Loja B','email':'b@b.com','whatsapp':'(98) 88888-8888','senha':'senha123','repita_senha':'senha123','desejo':'testar'})
 h2={'Authorization':'Bearer '+r2.json()['token']};assert c.get('/api/ofertas',headers=h2).json()['items']==[]
 assert c.get('/api/me',headers=h2).json()['tema']==''
def test_biometria_webauthn():
 # fluxo completo no servidor: cadastrar aparelho apos login senha + entrar com digital
 from cryptography.hazmat.primitives.asymmetric import ec
 from cryptography.hazmat.primitives import hashes
 from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature,encode_dss_signature
 hdr={'host':'localhost','x-forwarded-proto':'https'}
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});assert r.status_code==200
 h={'Authorization':'Bearer '+r.json()['token'],**hdr}
 assert c.get('/api/auth/passkeys',headers=h).json()['credentials']==[]
 # login digital sem aparelho cadastrado: orienta, nao finge
 assert c.post('/api/auth/passkeys/login/options',headers=hdr,json={'username':'b@b.com'}).status_code==404
 opts=c.post('/api/auth/passkeys/register/options',headers=h,json={}).json()
 pk=opts['publicKey']
 assert pk['rp']['name']=='CENTRAL DE OFERTAS'
 assert pk['authenticatorSelection']['authenticatorAttachment']=='platform'
 assert pk['authenticatorSelection']['userVerification']=='required'
 key=ec.generate_private_key(ec.SECP256R1());nums=key.public_key().public_numbers()
 cred_id=b'\x01'*16
 cose=cbor({1:2,3:-7,-1:1,-2:nums.x.to_bytes(32,'big'),-3:nums.y.to_bytes(32,'big')})
 auth_data=hashlib.sha256(b'localhost').digest()+bytes([0x45])+(1).to_bytes(4,'big')+b'\x00'*16+len(cred_id).to_bytes(2,'big')+cred_id+cose
 client=json.dumps({'type':'webauthn.create','challenge':pk['challenge'],'origin':'https://localhost','crossOrigin':False}).encode()
 att=cbor({'fmt':'none','attStmt':{},'authData':auth_data})
 cred={'id':b64e(cred_id),'rawId':b64e(cred_id),'type':'public-key',
       'response':{'clientDataJSON':b64e(client),'attestationObject':b64e(att),'transports':['internal']}}
 rv=c.post('/api/auth/passkeys/register/verify',headers=h,
           json={'challenge_id':opts['challenge_id'],'device_name':'Celular teste','credential':cred})
 assert rv.status_code==201,rv.text
 assert len(c.get('/api/auth/passkeys',headers=h).json()['credentials'])==1
 # entrar com digital (sem senha)
 lo=c.post('/api/auth/passkeys/login/options',headers=hdr,json={'username':'a@a.com'})
 assert lo.status_code==200,lo.text
 lo=lo.json()
 auth2=hashlib.sha256(b'localhost').digest()+bytes([0x05])+(2).to_bytes(4,'big')
 client2=json.dumps({'type':'webauthn.get','challenge':lo['publicKey']['challenge'],'origin':'https://localhost','crossOrigin':False}).encode()
 sig=key.sign(auth2+hashlib.sha256(client2).digest(),ec.ECDSA(hashes.SHA256()))
 cred2={'id':b64e(cred_id),'rawId':b64e(cred_id),'type':'public-key',
        'response':{'clientDataJSON':b64e(client2),'authenticatorData':b64e(auth2),'signature':b64e(sig)}}
 lv=c.post('/api/auth/passkeys/login/verify',headers=hdr,
           json={'challenge_id':lo['challenge_id'],'credential':cred2})
 assert lv.status_code==200,lv.text
 assert lv.json()['usuario']=='a@a.com' and lv.json()['token']
 # assinatura errada nao entra
 lo2=c.post('/api/auth/passkeys/login/options',headers=hdr,json={'username':'a@a.com'}).json()
 client3=json.dumps({'type':'webauthn.get','challenge':lo2['publicKey']['challenge'],'origin':'https://localhost','crossOrigin':False}).encode()
 outra=ec.generate_private_key(ec.SECP256R1())
 sig3=outra.sign(auth2+hashlib.sha256(client3).digest(),ec.ECDSA(hashes.SHA256()))
 cred3={'id':b64e(cred_id),'rawId':b64e(cred_id),'type':'public-key',
        'response':{'clientDataJSON':b64e(client3),'authenticatorData':b64e(auth2),'signature':b64e(sig3)}}
 assert c.post('/api/auth/passkeys/login/verify',headers=hdr,
               json={'challenge_id':lo2['challenge_id'],'credential':cred3}).status_code==401
