import base64,hashlib,json,os,sys
os.environ['DATABASE_URL']='sqlite:////tmp/central-test.db'
os.environ['DISABLE_SCHEDULER']='1'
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
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['NÃO SOU CLIENTE','Entrar com digital / rosto','sessionStorage','mascaraTel',
           'falarParaCampo','CHAT COM RAFAEL','toggleEyeId','14 dias','Digital / rosto neste aparelho',
           'button type="button" class="kpi"','Ver todos os anúncios','Ver catálogo','Ver comissões','Ver publicações']:
  assert m in html,m
 assert 'localStorage.token' not in html
 # login admin + /api/me (senha de teste local, nao repetir no relatorio)
 r=c.post('/api/login',json={'username':'admin','password':'admin123'});assert r.status_code==200
 ha={'Authorization':'Bearer '+r.json()['token']}
 me=c.get('/api/me',headers=ha).json();assert me['is_admin'] and me['versao']=='2.9.0'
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
 assert c.get('/api/planos',headers=h).json()['planos']['profissional'] is None  # DEMO sem valores
 for m,p in [('Shopee',90),('Amazon',100)]:
  assert c.post('/api/ofertas',headers=h,json={'title':'Fone X','price':p,'old_price':150,'coupon':'IDEIA10','marketplace':m,'affiliate_url':'https://example.com/x-'+m.lower(),'group_key':'fone-x'}).status_code==201
 v=c.get('/api/vitrine/'+slug).json();assert len(v['ofertas'])==2 and v['ofertas'][0]['discount']>0
 comp=c.get(f'/api/comparador/{slug}/fone-x').json();assert comp['menor_preco']==90
 oid=v['ofertas'][0]['id'];assert c.get('/ir/'+str(oid),follow_redirects=False).status_code in (307,302)
 assert c.post('/api/alerta/'+str(oid),json={'contact':'a@a.com','target_price':80}).status_code==201
 assert c.put('/api/integracoes',headers=h,json={'marketplace':'Shopee','affiliate_id':'abc','credentials':'segredo'}).status_code==200
 ints=c.get('/api/integracoes',headers=h).json()['items'];assert 'segredo' not in str(ints)
 c.post('/api/financeiro',headers=h,json={'kind':'comissao','description':'manual','amount':10,'status':'pendente'})
 assert c.get('/api/financeiro',headers=h).json()['comissoes_pendentes']==10
 assert c.post('/api/minha-ideia',headers=h,json={'texto':'quero mudar cor do sistema'}).json()['tipo']=='ideia'
 # chat do vendedor: Rafael responde divulgacao/importacao/comissao na hora
 for q in ['Como divulgar meu produto?','Como importar produto pelo link?','Como sei minha comissão?']:
  r=c.post('/api/minha-ideia',headers=h,json={'texto':q});assert r.json()['tipo']=='duvida' and len(r.json()['resposta'])>40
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
def _png_teste(w=2,h=3):
 import struct,zlib
 def chunk(tipo,dados):
  c=struct.pack('>I',len(dados))+tipo+dados
  return c+struct.pack('>I',zlib.crc32(tipo+dados)&0xffffffff)
 ihdr=struct.pack('>IIBBBBB',w,h,8,2,0,0,0)
 raw=b''.join(b'\x00'+b'\x10\x20\x30'*w for _ in range(h))
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',ihdr)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
def test_minha_ideia_anexo_e_reparo():
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});assert r.status_code==200
 h={'Authorization':'Bearer '+r.json()['token']}
 r2=c.post('/api/login',json={'username':'b@b.com','password':'senha123'})
 h2={'Authorization':'Bearer '+r2.json()['token']}
 ra=c.post('/api/login',json={'username':'admin','password':'admin123'})
 ha={'Authorization':'Bearer '+ra.json()['token']}
 png=_png_teste();b64=base64.b64encode(png).decode()
 # erro/bug com print: reparo automatico sem autorizacao, anexo no banco
 r=c.post('/api/minha-ideia',headers=h,json={'texto':'Deu erro e travou na tela de ofertas','anexo_nome':'print erro.png','anexo_base64':'data:image/png;base64,'+b64})
 assert r.status_code==201,r.text
 d=r.json();assert d['tipo']=='reparo' and d['ideia']['status']=='reparo'
 assert 'não consegui ler texto' in d['resposta'] and '2×3' in d['resposta']
 anexo=d['anexo'];assert anexo['tipo']=='image/png' and anexo['largura']==2 and anexo['altura']==3
 url='/api/minha-ideia/anexos/'+str(anexo['id'])
 assert c.get(url,headers=h).content==png
 assert c.get(url,headers=ha).status_code==200
 assert c.get(url,headers=h2).status_code==403
 assert c.get(url).status_code==401
 caixa=c.get('/api-admin/ideias',headers=ha).json()
 assert caixa['reparos']>=1
 assert [i for i in caixa['items'] if i['id']==d['ideia']['id']][0]['anexo']['id']==anexo['id']
 assert c.patch('/api-admin/ideias/'+str(d['ideia']['id']),headers=ha,json={'status':'feita'}).json()['ideia']['status']=='feita'
 msgs=c.get('/api/minha-ideia',headers=h).json()['mensagens']
 assert any('Reparo/pedido feito' in m['texto'] for m in msgs)
 # so foto sem texto -> pendente; tema claro com print -> feito so na conta
 r=c.post('/api/minha-ideia',headers=h,json={'texto':'','anexo_nome':'foto.jpg','anexo_base64':'/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/xAAUAQEAAAAAAAAAAAAAAAAAAAAA/8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAwDAQACEQMRAD8AvwH/2Q=='})
 assert r.json()['ideia']['status']=='pendente' and r.json()['anexo']['tipo']=='image/jpeg'
 r=c.post('/api/minha-ideia',headers=h,json={'texto':'Quero o tema roxo na interface','anexo_nome':'print.webp','anexo_base64':'UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA'})
 assert r.json()['tipo']=='feito' and r.json()['tema']=='roxo' and r.json()['anexo']['tipo']=='image/webp'
 assert c.get('/api/me',headers=h).json()['tema']=='roxo'
 assert c.get('/api/me',headers=h2).json()['tema']==''
 # formulario/programacao -> pendente de autorizacao
 r=c.post('/api/minha-ideia',headers=h,json={'texto':'Quero mudar o formulário de ofertas com campo novo'})
 assert r.json()['ideia']['status']=='pendente'
 # admin tambem conversa na janela da bolinha; invalidos
 assert c.post('/api/minha-ideia',headers=ha,json={'texto':'teste admin'}).status_code==201
 falso=base64.b64encode(b'GIF89a'+b'\x00'*50).decode()
 assert c.post('/api/minha-ideia',headers=h,json={'texto':'segue print','anexo_nome':'x.png','anexo_base64':falso}).status_code==400
 grande=base64.b64encode(png+b'\x00'*(3*1024*1024)).decode()
 assert c.post('/api/minha-ideia',headers=h,json={'texto':'segue print','anexo_nome':'x.png','anexo_base64':grande}).status_code==413
 html=c.get('/').text
 for trecho in ['📎 Anexar foto/print','ideia_anexo','anexoPreview','escolherAnexoIdeia','reparo automático']:
  assert trecho in html,trecho


def test_profissional_21_money_dedupe_painel():
 from app.main import _money
 assert _money('19.90')==19.90 and _money('19,90')==19.90
 assert _money('1.234,56','brasileiro')==1234.56
 assert _money('1,234.56','internacional')==1234.56
 assert _money('1.234,56')==1234.56 and _money('1,234.56')==1234.56
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 html=c.get('/').text
 for trecho in ['Conectar plataformas','Encontrar produtos','Divulgar ofertas','Acompanhar ganhos','SHEIN','imp_formato','fin_formato']:
  assert trecho in html,trecho
 csvp='title,marketplace,price,old_price,freight,commission_rate,affiliate_url,external_id\nProduto 19,SHEIN,19.90,29,90,5.00,10,https://example.com/p19,p19'
 # price internacional e old brasileiro nao misturam: usa automatico com aspas CSV
 csvp='title,marketplace,price,old_price,freight,commission_rate,affiliate_url,external_id\n"Produto 19",SHEIN,19.90,"29,90","5,00",10,https://example.com/p19,p19'
 d=c.post('/api/produtos/importar',headers=h,json={'csv':csvp,'formato':'automatico'}).json();assert d['criados']==1,d
 prod=[x for x in c.get('/api/produtos',headers=h).json()['items'] if x['external_id']=='p19'][0]
 assert prod['price']==19.90 and prod['old_price']==29.90 and prod['total_com_frete']==24.90
 csvf='description,marketplace,amount,status,external_id\nComissao 19,SHEIN,19.90,pendente,pedido-19\nComissao BR,SHEIN,"19,90",aprovada,pedido-br'
 d1=c.post('/api/financeiro/importar',headers=h,json={'csv':csvf,'formato':'automatico'}).json();assert d1['criados']==2,d1
 d2=c.post('/api/financeiro/importar',headers=h,json={'csv':csvf,'formato':'automatico'}).json()
 assert d2['criados']==0 and d2['duplicados']==2,d2
 dash=c.get('/api/dashboard',headers=h).json();assert dash['comissoes_estimadas_catalogo']>=1.99
 ints=c.get('/api/integracoes-v2',headers=h).json()['items']
 shein=[x for x in ints if x['marketplace']=='SHEIN'][0];assert shein['semaforo'] in ('vermelho','amarelo') and 'senha pessoal' in shein['solucao']
 redes=c.get('/api/redes-sociais',headers=h).json()['items'];assert len(redes)==8 and all(x['solucao'] for x in redes)


def test_importar_link_mercado_livre_automatico(monkeypatch):
 import app.main as main
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 assert c.post('/api/ofertas/importar-link',json={'url':'https://meli.la/25zwXtC'}).status_code==401
 assert c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://example.com/produto'}).status_code==400
 monkeypatch.setattr(main,'_resolver_link_ml',lambda url:('https://produto.mercadolivre.com.br/MLB-123456789-panelas-_JM',''))
 def fake_json(caminho):
  if caminho=='/items/MLB123456789':
   return {'id':'MLB123456789','title':'Brinox - Jogo De Panelas Antiaderente Ceramic Life 6 Peças Easy - Carbono Cinza-escuro','price':289.99,'original_price':899.99,'category_id':'MLB1234','pictures':[{'secure_url':'https://http2.mlstatic.com/panelas.jpg'}],'available_quantity':10,'sold_quantity':1000,'attributes':[{'name':'Marca','value_name':'Brinox'}]}
  if caminho=='/categories/MLB1234':
   return {'name':'Panelas','path_from_root':[{'name':'Casa, Móveis e Decoração'},{'name':'Cozinha'},{'name':'Panelas'}]}
  return None
 monkeypatch.setattr(main,'_json_ml',fake_json)
 d=c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://meli.la/25zwXtC'})
 assert d.status_code==200,d.text
 x=d.json();assert x['title'].startswith('Brinox') and x['price']==289.99 and x['old_price']==899.99
 assert x['image_url'].endswith('panelas.jpg') and x['category']=='Cozinha / Panelas'
 assert x['affiliate_url']=='https://meli.la/25zwXtC' and x['commission_rate'] is None and 'comissão não vem' in x['aviso']
 # salvar com a comissão conferida no app (12% da tela do Renilson) e ver na vitrine
 oferta={k:x[k] for k in ('title','description','category','marketplace','price','old_price','freight','coupon','image_url','affiliate_url','rating','sales_count','stock_status','external_id','source')}
 oferta['commission_rate']=12
 assert c.post('/api/ofertas',headers=h,json=oferta).status_code==201
 vitrine=c.get('/api/vitrine/loja-a').json()['ofertas']
 salva=[o for o in vitrine if o['external_id']=='MLB123456789'][0]
 assert salva['commission_rate']==12 and salva['estimated_commission']==34.8 and salva['image_url'].endswith('panelas.jpg')
 html=c.get('/').text
 for trecho in ['Cole aqui o link do Mercado Livre','Preencher automaticamente','importarLinkOferta','Salvar na vitrine','o_preview']:
  assert trecho in html,trecho


def test_importar_link_html_sem_id_na_url(monkeypatch):
 # Regressão da tela do Renilson: foto preenchia, mas Salvar bloqueava
 # porque título/preço não vinham quando a URL final não tinha MLB.
 import app.main as main
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 html='''<html><head><meta property="og:image" content="https://http2.mlstatic.com/D_NQ_NP_960612-MLB112233445566_1.jpg"></head>
 <body><script>window.__PRELOADED_STATE__={"item_id":"MLB112233445566","title":"Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Peças Easy","category_id":"MLB1234","price":{"value":289.99},"original_price":{"value":899.99},"rating_average":4.8};</script></body></html>'''
 monkeypatch.setattr(main,'_resolver_link_ml',lambda url:('https://www.mercadolivre.com.br/social/afiliado?matt_word=oferta',html))
 monkeypatch.setattr(main,'_json_ml',lambda caminho:({'name':'Panelas','path_from_root':[{'name':'Casa'},{'name':'Cozinha'},{'name':'Panelas'}]} if caminho=='/categories/MLB1234' else None))
 d=c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://meli.la/25zwXtC'})
 assert d.status_code==200,d.text
 x=d.json()
 assert x['title'].startswith('Brinox') and x['price']==289.99 and x['old_price']==899.99
 assert x['category']=='Cozinha / Panelas' and x['external_id']=='MLB112233445566'
 assert x['image_url'].endswith('_1.jpg') and x['affiliate_url']=='https://meli.la/25zwXtC'
 oferta={k:x[k] for k in ('title','description','category','marketplace','price','old_price','freight','coupon','image_url','affiliate_url','rating','sales_count','stock_status','external_id','source')}
 oferta['commission_rate']=12
 assert c.post('/api/ofertas',headers=h,json=oferta).status_code==201
 html_app=c.get('/').text
 assert 'Faltou o preço do produto' in html_app and 'await importarLinkOferta()' in html_app
 assert 'Cole o link e confira produto e preço antes de salvar' not in html_app


def test_importar_link_preco_formatos_pagina_social(monkeypatch):
 # Regressão 27/12 15:08: título/descrição/categoria preenchiam, mas o
 # preço ficava vazio (placeholder 79,90) na página social do link curto.
 import app.main as main
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 for trecho_preco in (
  '"price":{"amount":289.99,"currency_id":"BRL"},"original_price":{"amount":899.99}',
  '"price":{"fraction":289,"cents":99},"original_price":{"fraction":899,"cents":99}',
  '"current_price":{"amount":"289.99"},"original_price":{"amount":"899.99"}',
 ):
  html='<html><head><meta property="og:title" content="Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Peças Easy">'
  html+='<meta property="og:description" content="Olha o que eu encontrei! Brinox - Jogo de Panelas">'
  html+='<meta property="og:image" content="https://http2.mlstatic.com/D_NQ_NP_960612-MLB3904474987_1.jpg"></head>'
  html+='<body><script>window.__PRELOADED_STATE__={"item_id":"MLB3904474987","category_id":"MLB1234",'+trecho_preco+'};</script></body></html>'
  monkeypatch.setattr(main,'_resolver_link_ml',lambda url,html=html:('https://www.mercadolivre.com.br/social/afiliado',html))
  monkeypatch.setattr(main,'_json_ml',lambda caminho:({'name':'Panelas','path_from_root':[{'name':'Casa'},{'name':'Panelas e Frigideiras'},{'name':'Jogo de Panelas'}]} if caminho=='/categories/MLB1234' else None))
  d=c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://meli.la/25zwXtC'})
  assert d.status_code==200,d.text
  x=d.json()
  assert x['price']==289.99 and x['old_price']==899.99,x
  assert x['category']=='Panelas e Frigideiras / Jogo de Panelas'
 # Spans andes-money-amount e texto R$ também preenchem sozinhos.
 html='''<html><head><meta property="og:title" content="Brinox - Jogo de Panelas"></head><body>
 <span class="andes-money-amount andes-money-amount--previous"><span class="andes-money-amount__fraction">899</span><span class="andes-money-amount__cents">99</span></span>
 <span class="andes-money-amount"><span class="andes-money-amount__fraction">289</span><span class="andes-money-amount__cents">99</span></span>
 </body></html>'''
 monkeypatch.setattr(main,'_resolver_link_ml',lambda url:('https://www.mercadolivre.com.br/social/afiliado',html))
 monkeypatch.setattr(main,'_json_ml',lambda caminho:None)
 x=c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://meli.la/25zwXtC'}).json()
 assert x['price']==289.99 and x['old_price']==899.99,x
 oferta={k:x[k] for k in ('title','description','category','marketplace','price','old_price','freight','coupon','image_url','affiliate_url','rating','sales_count','stock_status','external_id','source')}
 oferta['commission_rate']=12
 assert c.post('/api/ofertas',headers=h,json=oferta).status_code==201


def test_preco_invertido_titulo_sem_preco(monkeypatch):
 # Regressão 27/12 15:13: salvou título "... - R$ 289,99" e verde R$ 899,00.
 import app.main as main
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 html='''<html><head><meta property="og:title" content="Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Peças Easy - Carbono - R$ 289,99">
 <meta property="og:image" content="https://http2.mlstatic.com/D_NQ_NP_960612-MLB3904474987_1.jpg"></head>
 <body><script>window.__PRELOADED_STATE__={"item_id":"MLB3904474987","price":{"amount":899},"original_price":{"amount":899.99}};</script></body></html>'''
 monkeypatch.setattr(main,'_resolver_link_ml',lambda url:('https://www.mercadolivre.com.br/social/afiliado',html))
 monkeypatch.setattr(main,'_json_ml',lambda caminho:None)
 x=c.post('/api/ofertas/importar-link',headers=h,json={'url':'https://meli.la/25zwXtC'}).json()
 assert x['title']=='Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Peças Easy - Carbono',x
 assert x['price']==289.99 and x['old_price']==899.99,x
 oferta={k:x[k] for k in ('title','description','category','marketplace','price','old_price','freight','coupon','image_url','affiliate_url','rating','sales_count','stock_status','external_id','source')}
 oferta['commission_rate']=12
 salva=c.post('/api/ofertas',headers=h,json=oferta).json()
 assert salva['price']==289.99 and salva['old_price']==899.99 and 'R$' not in salva['title']
 assert 'carbono' in salva['group_key'] and '289' not in salva['group_key']
 # Mesmo se o formulário mandar invertido, o servidor corrige ao salvar.
 invertida=dict(oferta,title=oferta['title']+' - R$ 289,99',price=899,old_price=899.99,external_id='MLB3904474987-invertida')
 corrigida=c.post('/api/ofertas',headers=h,json=invertida).json()
 assert corrigida['price']==289.99 and corrigida['old_price']==899.99 and 'R$' not in corrigida['title']


def test_oferta_duplicada_mesmo_link_nao_duplica_e_preserva_cliques():
 # Regressão 27/12 15:20: Brinox salva duas vezes com o mesmo link.
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 oferta={'title':'Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Peças Easy - Carbono',
 'description':'Panelas','category':'Panelas e Frigideiras / Jogo de Panelas','marketplace':'Mercado Livre',
 'price':289.99,'old_price':899.99,'image_url':'https://http2.mlstatic.com/panelas.jpg',
 'affiliate_url':'https://meli.la/25zwXtC','commission_rate':12,'external_id':'MLB3904474987','source':'mercado-livre-link'}
 primeira=c.post('/api/ofertas',headers=h,json=oferta).json()
 assert c.get('/ir/'+str(primeira['id']),follow_redirects=False).status_code in (307,302)
 # Salvar de novo (até com barra final) atualiza a mesma, sem duplicar.
 segunda=c.post('/api/ofertas',headers=h,json={**oferta,'affiliate_url':'https://meli.la/25zwXtC/'}).json()
 assert segunda['id']==primeira['id'] and segunda['duplicada'] is True
 assert 'sem duplicar' in segunda['mensagem']
 itens=[o for o in c.get('/api/ofertas',headers=h).json()['items'] if o['title'].startswith('Brinox')]
 assert len(itens)==1 and itens[0]['clicks']==1 and itens[0]['price']==289.99
 vitrine=[o for o in c.get('/api/vitrine/loja-a').json()['ofertas'] if o['title'].startswith('Brinox')]
 assert len(vitrine)==1
 # Limpeza de duplicadas antigas já no banco: mescla e transfere cliques.
 import app.main as main
 with main.Session() as s:
  tid=s.query(main.Offer).filter_by(id=primeira['id']).first().tenant_id
  dup=main.Offer(tenant_id=tid,title=oferta['title'],category=oferta['category'],marketplace='Mercado Livre',
   price=289.99,old_price=899.99,affiliate_url='https://meli.la/25zwXtC',commission_rate=12,active=1)
  s.add(dup);s.flush();dup_id=dup.id
  s.add(main.Click(offer_id=dup_id,tenant_id=tid));s.commit()
  assert main._limpar_ofertas_duplicadas(s)==1;s.commit()
 itens=[o for o in c.get('/api/ofertas',headers=h).json()['items'] if o['title'].startswith('Brinox')]
 assert len(itens)==1 and itens[0]['id']==primeira['id'] and itens[0]['clicks']==2
 assert 'sem duplicar' in c.get('/').text

def test_marketplaces_automaticos_oficiais(monkeypatch):
 import app.main as main
 # assinatura Shopee conhecida: SHA256(app_id+timestamp+payload+secret)
 assert main._shopee_assinatura('123','seg','{"query":"x"}',1700000000)== \
  hashlib.sha256(b'1231700000000{"query":"x"}seg').hexdigest()
 assert main._comissao_pct('0.12')==12 and main._comissao_pct('5.0%')==5
 r=c.post('/api/cadastro',json={'nome':'S','empresa':'Loja S','email':'s@s.com',
  'whatsapp':'(99) 97777-7777','senha':'senha123','repita_senha':'senha123','desejo':'shopee automatico'})
 assert r.status_code==201,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 itens=c.get('/api/marketplaces-auto',headers=h).json()['items']
 por={x['marketplace']:x for x in itens}
 assert por['Shopee']['semaforo']=='vermelho' and por['Mercado Livre']['manual']
 assert 'sem API pública' in por['Magazine Luiza']['status']
 # credencial cifrada e nunca devolvida
 assert c.put('/api/marketplaces-auto/Shopee/credenciais',headers=h,
  json={'campos':{'app_id':'app123','secret':'segredo-shopee'}}).status_code==200
 itens=c.get('/api/marketplaces-auto',headers=h).json()
 assert 'segredo-shopee' not in str(itens) and 'app123' not in str(itens)
 # GraphQL controlado (sem rede): produto + conversão + link
 chamadas=[]
 def fake_graphql(cred,query):
  chamadas.append(query)
  assert cred['app_id']=='app123'
  if 'generateShortLink' in query:
   return {'generateShortLink':{'shortLink':'https://s.shopee.com.br/abc'}}
  if 'conversionReport' in query:
   return {'conversionReport':{'nodes':[{'conversionId':'chk1','totalCommission':'7.50'}],
    'pageInfo':{'scrollId':'','hasNextPage':False}}}
  return {'productOfferV2':{'nodes':[
   {'itemId':11,'shopId':22,'productName':'Fone Shopee','imageUrl':'https://img/x.jpg',
    'priceMin':'50.00','priceDiscountRate':'0.5','commissionRate':'0.12','sales':900,
    'ratingStar':'4.8','shopName':'Loja','offerLink':'https://s.shopee.com.br/fone',
    'productCatIds':[100]}],
   'pageInfo':{'page':1,'limit':50,'hasNextPage':False}}}
 monkeypatch.setattr(main,'_shopee_graphql',fake_graphql)
 assert c.post('/api/marketplaces-auto/Shopee/testar',headers=h,json={}).json()['semaforo']=='verde'
 c.put('/api/marketplaces-auto/Shopee/config',headers=h,json={'auto_sync':1,'keyword':'','limit':50})
 d=c.post('/api/marketplaces-auto/Shopee/sincronizar',headers=h,json={}).json()
 assert d['criados']==1 and d['conversoes']['criados']==1,d
 ofertas=c.get('/api/ofertas',headers=h).json()['items']
 fone=[o for o in ofertas if o['marketplace']=='Shopee'][0]
 assert fone['price']==50 and fone['old_price']==100 and fone['commission_rate']==12
 resumo=c.get('/api/marketplaces-auto/Shopee/resumo',headers=h).json()
 assert resumo['comissoes_pendentes']==7.5 and resumo['ofertas_ativas']==1
 # re-sincronizar não duplica oferta nem comissão
 d2=c.post('/api/marketplaces-auto/Shopee/sincronizar',headers=h,json={}).json()
 assert d2['criados']==0 and d2['atualizados']==1 and d2['conversoes']['atualizados']==1
 assert len([o for o in c.get('/api/ofertas',headers=h).json()['items']
  if o['marketplace']=='Shopee'])==1
 link=c.post('/api/marketplaces-auto/Shopee/link',headers=h,
  json={'url':'https://shopee.com.br/produto','sub_ids':['insta gram']}).json()
 assert link['link']=='https://s.shopee.com.br/abc'
 assert 'instagram' in chamadas[-1]
 # divulgar melhores cria publicação com identificação de afiliado, sem duplicar
 pub=c.post('/api/marketplaces-auto/Shopee/divulgar-melhores',headers=h,
  json={'channel':'Instagram','quantity':3}).json()
 assert pub['criadas']==1
 pubs=c.get('/api/publicacoes',headers=h).json()['items']
 assert any('Link de afiliado' in x['content'] for x in pubs)
 assert c.post('/api/marketplaces-auto/Shopee/divulgar-melhores',headers=h,
  json={'channel':'Instagram','quantity':3}).json()['criadas']==0
 # ML/Magalu manual honesto no teste genérico
 ml=c.post('/api/integracoes/Mercado%20Livre/testar',headers=h,json={}).json()
 assert ml['status']=='manual honesto' and 'não tem API pública' in ml['mensagem']
 # AliExpress/Awin/Hotmart: assinatura e financeiro sem duplicar (controlado)
 assert main._ali_assinatura('sec',{'b':'2','a':'1'})== \
  hashlib.md5(b'seca1b2sec').hexdigest().upper()
 monkeypatch.setattr(main,'_awin_chamada',lambda cred,caminho:
  [{'id':1}] if 'programmes' in caminho else
  [{'id':'tx1','commissionAmount':{'amount':'12.30','currency':'BRL'},'commissionStatus':'approved','advertiserId':9}])
 c.put('/api/marketplaces-auto/Awin/credenciais',headers=h,
  json={'campos':{'publisher_id':'123','api_token':'tok-awin'}})
 d=c.post('/api/marketplaces-auto/Awin/sincronizar',headers=h,json={}).json()
 assert d['criados']==1 and d['programas_aprovados']==1
 assert c.post('/api/marketplaces-auto/Awin/sincronizar',headers=h,json={}).json()['atualizados']==1
 assert c.get('/api/marketplaces-auto/Awin/resumo',headers=h).json()['comissoes_aprovadas']==12.3
 # isolamento: outro cliente não vê credencial nem oferta Shopee
 r2=c.post('/api/cadastro',json={'nome':'T','empresa':'Loja T','email':'t@t.com',
  'whatsapp':'(99) 96666-6666','senha':'senha123','repita_senha':'senha123','desejo':'isolar'})
 h2={'Authorization':'Bearer '+r2.json()['token']}
 assert c.get('/api/ofertas',headers=h2).json()['items']==[]
 assert 'segredo-shopee' not in str(c.get('/api/marketplaces-auto',headers=h2).json())

def test_painel_logos_plataformas_clicaveis():
 from pathlib import Path
 from app import main
 html=(Path(__file__).resolve().parent.parent/'static'/'index.html').read_text()
 assert 'Plataformas integradas' in html and 'faixaPlataformas()' in html
 for nome in ('Mercado Livre','Shopee','Amazon','Magazine Luiza','Americanas','SHEIN','AliExpress'):
  assert nome in html
 assert "abrirPlataforma('${p.nome}','${p.destino}')" in html
 assert 'data-market=' in html
 assert main.MARKET_INFO['Americanas']['cadastro'].endswith('/especial/afiliados')
 assert 'affiliate/recruit' in main.MARKET_INFO['SHEIN']['cadastro']
 assert 'EM CONSTRUÇÃO' not in html  # tarja retirada só da Central (2.3.1)

def test_logomarca_ideia_shop():
 r=c.get('/logo-ideia-shop.jpg')
 assert r.status_code==200 and r.headers['content-type'].startswith('image/jpeg')
 assert r.content[:2]==b'\xff\xd8' and len(r.content)>20000
 html=c.get('/').text
 assert html.count('/logo-ideia-shop.jpg')>=4 and 'Ideia Shop' in html

def test_divulgar_todos_uma_vez():
 # cenario da captura: varios produtos ML, um toque gera todos em fila
 r=c.post('/api/cadastro',json={'nome':'M','empresa':'Loja M','email':'m@m.com',
  'whatsapp':'(99) 95555-5555','senha':'senha123','repita_senha':'senha123','desejo':'divulgar todos'})
 h={'Authorization':'Bearer '+r.json()['token']}
 for i,(nome,preco) in enumerate([('Sanduicheira',58.19),('Kit Caipirinha',71.01),
  ('Perfume',94.99),('Brinox Panelas',289.99)]):
  assert c.post('/api/ofertas',headers=h,json={'title':nome,'price':preco,
   'marketplace':'Mercado Livre','commission_rate':12-i,
   'affiliate_url':f'https://meli.la/produto{i}'}).status_code==201
 d=c.post('/api/publicacoes/divulgar-todos',headers=h,
  json={'channel':'Instagram','interval_minutes':60,
        'scheduled_at':'2026-12-28T12:00:00+00:00'})
 assert d.status_code==201,d.text
 j=d.json();assert j['criadas']==4 and j['total_produtos']==4 and j['ja_na_fila']==0
 assert j['status']=='aguardando aprovação' and j['rede_conectada'] is False
 horarios=[x['scheduled_at'] for x in j['items']]
 assert horarios==sorted(horarios) and len(set(horarios))==4
 assert all('Link de afiliado' in x['content'] and '#ofertas' in x['content'] for x in j['items'])
 # tocar de novo nao duplica a fila
 j2=c.post('/api/publicacoes/divulgar-todos',headers=h,
  json={'channel':'Instagram','interval_minutes':60}).json()
 assert j2['criadas']==0 and j2['ja_na_fila']==4
 assert len(c.get('/api/publicacoes',headers=h).json()['items'])==4
 # outro canal gera fila propria; canal invalido recusado
 assert c.post('/api/publicacoes/divulgar-todos',headers=h,
  json={'channel':'Facebook','interval_minutes':30}).json()['criadas']==4
 assert c.post('/api/publicacoes/divulgar-todos',headers=h,
  json={'channel':'RedeX'}).status_code==400
 html=c.get('/').text
 assert 'ENVIO EM MASSA — Divulgar TODOS de uma vez' in html and 'GERAR ANÚNCIOS DE TODOS E AGENDAR' in html

def test_botao_ia_descricao_divulgacao():
 # captura: campo de texto vazio; botao IA colado na descricao preenche automatico
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 o=c.post('/api/ofertas',headers=h,json={'title':'Kit Caipirinha 7 Pecas','price':71.01,
  'marketplace':'Mercado Livre','commission_rate':10,
  'affiliate_url':'https://meli.la/kitcaipirinha'}).json()
 d=c.post('/api/ia/anuncio',headers=h,json={'offer_id':o['id'],'channel':'Instagram'})
 assert d.status_code==200 and 'Kit Caipirinha' in d.json()['legenda']
 assert '71' in d.json()['legenda'] and '#ofertas' in d.json()['legenda']
 html=c.get('/').text
 assert 'IA — PREENCHER DESCRIÇÃO AUTOMATICAMENTE' in html
 assert 'preencherDescricaoIA()' in html and "$('pub_text').value=d.legenda" in html
 assert html.index('pub_ia_btn')<html.index('id="pub_text"')

def test_bolinha_chat_rafael_e_plataformas():
 html=c.get('/').text
 assert 'bolinha-icone' in html and 'bolinha-online' in html and '>Rafael</span>' in html
 assert 'abrirChatBolinha()' in html and 'chatJanela' in html and 'Janela de conversa com o Rafael' in html
 assert "$('btnMinhaIdeia').style.display='flex'" in html  # visivel p/ vendedor e admin
 assert '📎 Anexar foto/print' in html and 'Plataformas automáticas' in html
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 d=c.post('/api/minha-ideia',headers=h,
  json={'texto':'Como funcionam as plataformas automáticas Shopee AliExpress Amazon?'}).json()
 assert d['tipo']=='duvida' and '30 minutos' in d['resposta'] and 'clipe' in d['resposta']
 assert 'Mercado Livre e Magalu' in d['resposta']

def test_selecionar_varias_plataformas_divulgar():
 # captura: lista de canais; marcar varias com caixinhas e mandar p/ todas
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 d=c.post('/api/publicacoes/divulgar-todos',headers=h,json={
  'channels':['WhatsApp Business','TikTok','Telegram'],'interval_minutes':60,
  'scheduled_at':'2026-12-29T12:00:00+00:00'})
 assert d.status_code==201,d.text
 j=d.json();assert j['canais']==['WhatsApp Business','TikTok','Telegram']
 assert j['criadas']>=12 and set(j['resumo'])==set(j['canais'])
 assert {x['channel'] for x in j['items']}==set(j['canais'])
 # repetir as mesmas plataformas nao duplica
 j2=c.post('/api/publicacoes/divulgar-todos',headers=h,json={
  'channels':['WhatsApp Business','TikTok']}).json()
 assert j2['criadas']==0
 # nenhuma plataforma marcada e recusado
 assert c.post('/api/publicacoes/divulgar-todos',headers=h,json={
  'channels':['RedeX']}).status_code==400
 # um produto tambem vai para varias plataformas marcadas
 oid=c.get('/api/produtos',headers=h).json()['items'][0]['id']
 p=c.post('/api/publicacoes',headers=h,json={'offer_id':oid,
  'channels':['YouTube','Pinterest'],'content':'Oferta teste','status':'aguardando aprovação'})
 assert p.status_code==201 and p.json()['criadas']==2
 assert p.json()['canais']==['YouTube','Pinterest']
 html=c.get('/').text
 assert 'Para quais plataformas mandar?' in html and 'canaisCheck' in html
 assert 'Marcar todas' in html and "canaisMarcados('todos')" in html
 assert "canaisMarcados('pub')" in html and 'todos_channel' not in html

def test_status_envio_log_e_sem_repetir():
 # captura: 'Como saber se o anuncio foi? Tem coisa repetida' + bolinha/log
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 d=c.get('/api/publicacoes',headers=h).json()
 assert d['resumo']['total']>=4 and 'log' in d
 assert d['resumo']['enviados']==0  # fila nao e enviado
 item=[x for x in d['items'] if x['status']=='aguardando aprovação'][0]
 assert item['foi'] is False and 'ainda não foi' in item['rotulo']
 assert item['resultado'].startswith('Ainda não foi')
 # marcar compartilhado vira enviado e gera log
 a=c.post(f"/api/publicacoes/{item['id']}/acao",headers=h,
  json={'acao':'publicada-manualmente'}).json()
 assert a['foi'] is True and 'Enviado' in a['rotulo'] and a['published_at']
 assert any(x['action']=='publicada-manualmente' for x in a['log'])
 d2=c.get('/api/publicacoes',headers=h).json()
 assert d2['resumo']['enviados']>=1
 assert any(x['action']=='entrou na fila' for x in d2['log'])
 # repetir divulgar nao duplica e resultado diz isso
 j=c.post('/api/publicacoes/divulgar-todos',headers=h,
  json={'channel':'Instagram','interval_minutes':60}).json()
 assert 'resumo_fila' in j and 'log' in j and j['resultado_envio']
 html=c.get('/').text
 assert 'bolinha-gerando' in html and 'Gerando envio em massa para' in html
 assert 'Como saber se foi?' in html and 'Falta compartilhar' in html
 assert 'Log de envio' in html and 'Já compartilhei' in html
 assert 'Só um produto (opcional)' in html


def test_bolinha_janela_conversa_admin_e_vendedor():
 html=c.get('/').text
 for m in ['chatWin_texto','chatWin_anexo','Foto/arquivo',"falarParaCampo('chatWin_texto',this)",
           'enviarChatWin()','Rafael está respondendo','fecharChatJanela()']:
  assert m in html,m
 # administrador tambem conversa e Rafael responde (sem ideia p/ ele aprovar)
 r=c.post('/api/login',json={'username':'admin','password':'admin123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 d=c.post('/api/minha-ideia',headers=h,
  json={'texto':'Como divulgar todos os produtos de uma vez?'})
 assert d.status_code==201,d.text
 assert d.json()['resposta'] and d.json()['ideia'] is None
 msgs=c.get('/api/minha-ideia',headers=h).json()['items']
 assert msgs[-1]['sender']=='rafael'


def test_chat_responde_envio_mercado_livre():
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 for q in ['Como fico sabendo se o envio do mercado livre foi enviado?',
           'Como sei se ja foi enviado?', 'Onde vejo o log de envio?',
           'O anuncio esta na fila?']:
  d=c.post('/api/minha-ideia',headers=h,json={'texto':q}).json()
  assert d['tipo']=='duvida' and 'Enviados' in d['resposta']
  assert 'Encaminhei' not in d['resposta']
 # so estrutura vai ao administrador; resto responde
 d=c.post('/api/minha-ideia',headers=h,json={'texto':'Quero mudar o formulario com campo novo'}).json()
 assert d['tipo']=='ideia' and 'administrador' in d['resposta']
 d=c.post('/api/minha-ideia',headers=h,json={'texto':'Preciso de ajuda com isso aqui'}).json()
 assert d['tipo']=='duvida' and 'Encaminhei' not in d['resposta']


def test_campo_link_ml_topo_minhas_ofertas():
 html=c.get('/').text
 # campo visivel no topo de Minhas ofertas, divulgacao como antes
 assert '➕ Adicionar produto do Mercado Livre' in html
 assert '⚡ Cole aqui o link do Mercado Livre' in html
 assert 'topo de Minhas ofertas' in html
 assert html.index('Adicionar produto do Mercado Livre') < html.index('id="o_title"')
 assert '📣 ENVIO EM MASSA — Divulgar TODOS de uma vez' in html
 assert 'ml_link_painel' not in html and 'ml_link_divulgar' not in html


def test_rafael_le_print_ocr_e_responde_pela_tela():
 r=c.post('/api/login',json={'username':'a@a.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 png=_png_teste(108,240);b64='data:image/png;base64,'+base64.b64encode(png).decode()
 # cenario da captura do Renilson: print da tela Criar divulgacao, sem texto
 ocr=("Criar divulgação\nDivulgar TODOS de uma vez\nEnviados 0\nNa fila 0\n"
      "Falta compartilhar 0\nInstagram\nFacebook\nGERAR ANÚNCIOS DE TODOS E AGENDAR\nLog de envio")
 d=c.post('/api/minha-ideia',headers=h,json={'texto':'','anexo_nome':'print.png','anexo_base64':b64,'anexo_ocr':ocr}).json()
 assert d['tipo']=='duvida',d
 assert 'Li seu print' in d['resposta'] and 'Criar divulgação' in d['resposta']
 assert 'visão externa' not in d['resposta'] and 'não vou fingir que vi' not in d['resposta']
 assert d['anexo']['ocr_texto']==ocr
 # print com erro legivel -> reparo automatico
 d=c.post('/api/minha-ideia',headers=h,json={'texto':'','anexo_nome':'erro.png','anexo_base64':b64,
  'anexo_ocr':'Erro ao salvar\nAlgo deu errado\nTentar novamente'}).json()
 assert d['tipo']=='reparo' and 'Li seu print' in d['resposta']
 # print sem texto legivel -> honesto, nao finge
 d=c.post('/api/minha-ideia',headers=h,json={'texto':'','anexo_nome':'foto.png','anexo_base64':b64,'anexo_ocr':''}).json()
 assert 'não consegui ler texto' in d['resposta']
 html=c.get('/').text
 for m in ['lerPrintOCR','Rafael está lendo seu print','tesseract.js@5','anexo_ocr',"createWorker('por')"]:
  assert m in html,m


def test_manutencao_250_rotas_500_diagnostico_onboarding():
 r=c.post('/api/login',json={'username':'admin','password':'admin123'});assert r.status_code==200
 ha={'Authorization':'Bearer '+r.json()['token']}
 for rota in ['/api/dashboard','/api/marketplaces-auto','/api/integracoes-v2','/api/redes-sociais','/api/onboarding']:
  assert c.get(rota).status_code==401,rota
  assert c.get(rota,headers={'Authorization':'Bearer lixo-sem-ponto'}).status_code==401,rota
  assert c.get(rota,headers={'Authorization':'Bearer a.b'}).status_code==401,rota
  resp=c.get(rota,headers=ha);assert resp.status_code==200,(rota,resp.text)
 on=c.get('/api/onboarding',headers=ha).json()
 assert on['etapas'][0]=='Configurar perfil' and on['etapas'][2].startswith('Cadastrar-se')
 assert on['etapas'][8].startswith('Acompanhar') and len(on['instrucoes'])==9
 assert set(on['detectado'])=={'perfil','categorias','afiliados','marketplaces','produtos','redes','anuncios','automacao','resultados'}
 diag=c.get('/api/diagnostico',headers=ha);assert diag.status_code==200,diag.text
 diag=diag.json();assert diag['versao']=='2.9.0'
 nomes={x['nome']:x for x in diag['detalhes']}
 assert nomes['Banco de dados']['semaforo']=='verde'
 assert nomes['Estrutura do banco (migrações)']['semaforo']=='verde'
 assert nomes['Dashboard']['semaforo']=='verde'
 # sem credencial aprovada nenhum marketplace pode estar verde (nada ficticio)
 assert all(x['semaforo']!='verde' for x in diag['detalhes'] if x['nome'].startswith('Marketplace '))
 assert c.get('/api/status-v2',headers=ha).json()['detalhes']==diag['detalhes']
 html=c.get('/').text
 for m in ['erroCard','Promise.allSettled','Diagnóstico real','keys=[\'perfil\',\'categorias\'']:
  assert m in html,m

def test_meta_facebook_instagram_automatico_260(monkeypatch):
 import app.main as main
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Pecas Easy - Carbono','price':289.99,'old_price':899.99,'image_url':'','stock_status':'disponível','external_id':'MLB1'})
 from fastapi import HTTPException
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['Facebook + Instagram automático (Meta oficial)','Testar conexão real',
           'Publicar automático agora','salvarMeta','testarMeta']:
  assert m in html,m
 r=c.post('/api/login',json={'username':'admin','password':'admin123'})
 assert r.status_code in (200,201),r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 redes=c.get('/api/redes-sociais',headers=h).json()
 assert redes['meta']['conectado'] is False and len(redes['meta']['guia'])>=6
 assert 'pages_manage_posts' in redes['meta']['permissoes'] and 'instagram_content_publish' in redes['meta']['permissoes']
 assert 'whatsapp' in ' '.join(redes['meta']['guia']).lower()
 # salvar credencial NAO conecta sozinho e token nunca volta
 d=c.put('/api/redes-sociais/meta',headers=h,json={'page_id':'123456','page_name':'Loja Meta',
  'handle':'@lojameta','page_access_token':'TOKEN-TESTE-NAO-REAL'})
 assert d.status_code==200,d.text
 assert d.json()['meta']['credenciais_salvas'] is True
 assert d.json()['meta']['conectado'] is False
 assert 'TOKEN-TESTE-NAO-REAL' not in c.get('/api/redes-sociais',headers=h).text
 # generico nao sobrescreve Meta
 assert c.put('/api/redes-sociais',headers=h,json={'platform':'Facebook','credentials':'x'}).status_code==400
 original=main._meta_graph;original_foto=main._arte_baixar_foto
 from PIL import Image as _Img260
 main._arte_baixar_foto=lambda url:_Img260.new('RGB',(800,800),(240,240,240))
 try:
  def graph_erro(method,path,token,params=None):
   raise HTTPException(502,'A Meta recusou: token inválido (código 190).')
  main._meta_graph=graph_erro
  assert c.post('/api/redes-sociais/meta/testar',headers=h,json={}).status_code==502
  assert c.get('/api/redes-sociais',headers=h).json()['meta']['facebook']['status']=='erro na conexão Meta'
  chamadas=[]
  def graph_ok(method,path,token,params=None):
   chamadas.append((method,path,params or {}))
   assert token=='TOKEN-TESTE-NAO-REAL'
   if method=='GET' and path=='123456':
    return {'id':'123456','name':'Loja Meta','instagram_business_account':{'id':'7890','username':'lojameta','name':'Loja Meta'}}
   if path=='123456/photos':return {'id':'foto1','post_id':'123456_999'}
   if path=='7890/media':return {'id':'container1'}
   if method=='GET' and path=='container1':return {'status_code':'FINISHED'}
   if path=='7890/media_publish':return {'id':'igpost1'}
   if method=='GET' and path=='igpost1':return {'permalink':'https://www.instagram.com/p/teste/'}
   raise AssertionError((method,path))
  main._meta_graph=graph_ok
  t=c.post('/api/redes-sociais/meta/testar',headers=h,json={})
  assert t.status_code==200,t.text
  assert t.json()['meta']['conectado'] is True and t.json()['meta']['instagram_conectado'] is True
  assert t.json()['meta']['ig_user_id']=='7890'
  o=c.post('/api/ofertas',headers=h,json={'title':'Panela Meta','marketplace':'Mercado Livre','price':100,
   'old_price':200,'image_url':'https://example.com/panela.jpg','affiliate_url':'https://meli.la/teste','commission_rate':10})
  assert o.status_code in (200,201),o.text;oid=o.json()['id']
  p=c.post('/api/publicacoes',headers=h,json={'offer_id':oid,'channels':['Facebook','Instagram'],'content':'Oferta teste'})
  assert p.status_code==201,p.text
  for item in p.json()['items']:
   a=c.post(f"/api/publicacoes/{item['id']}/acao",headers=h,json={'acao':'publicar-agora'})
   assert a.status_code==200,a.text
   assert a.json()['status']=='publicada' and a.json()['foi'] is True and a.json()['external_id']
   assert any('publicado automático Meta' in x['action'] for x in a.json()['log'])
  paths=[x[1] for x in chamadas]
  assert '123456/photos' in paths and '7890/media' in paths and '7890/media_publish' in paths
  # chat ensina conexao e limite do status
  chat=c.post('/api/minha-ideia',headers=h,json={'texto':'Como conectar Facebook e Instagram para postar automático?'})
  assert 'Redes sociais' in chat.json()['resposta'] and 'WhatsApp' in chat.json()['resposta']
 finally:
  main._meta_graph=original;main._arte_baixar_foto=original_foto

def test_27_clique_origem_financeiro_periodos_arte_e_senha():
 r=c.post('/api/login',json={'username':'admin','password':'admin123'});h={'Authorization':'Bearer '+r.json()['token']}
 # oferta + clique com origem/campanha
 r=c.post('/api/ofertas',headers=h,json={'title':'Produto Arte','marketplace':'Mercado Livre','price':100,'old_price':200,'affiliate_url':'https://meli.la/arte27','commission_rate':10})
 assert r.status_code==201,r.text; oid=r.json()['id']
 red=c.get(f'/ir/{oid}?origem=Instagram&campanha=teste27',follow_redirects=False)
 assert red.status_code in (302,307)
 fin=c.get('/api/financeiro-v2',headers=h).json()
 assert fin['periodos']['diario']['cliques']>=1 and fin['cliques_por_origem'].get('Instagram',0)>=1
 assert 'estimadas_pendentes' in fin['periodos']['mensal']
 arte=c.get(f'/api/ia/arte/{oid}.svg',headers=h)
 assert arte.status_code==200 and 'IDEIA SHOP' in arte.text and '50% OFF' in arte.text
 assert c.get(f'/api/ia/arte/{oid}.svg').status_code==401
 # recuperação: resposta genérica, sem vazar existência; token inválido recusado
 d=c.post('/api/senha/esqueci',json={'email':'nao-existe@example.com'}).json()
 assert d['ok'] and 'enviado' in d
 assert c.post('/api/senha/redefinir',json={'token':'invalido','new':'NovaSenha1','repeat':'NovaSenha1'}).status_code==400
 # vitrine ordenada/compartilhável
 v=c.get('/api/vitrine/ideia').json(); assert v['ofertas'] and v['ofertas'][0]['buy_label']=='Comprar agora'
 html=c.get('/').text; assert 'Compartilhar oferta' in html and 'Esqueci minha senha' in html and 'Arte IA' in html

def test_272_envio_massa_horario_automatico_paginas_log():
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 for i in range(3):
  assert c.post('/api/ofertas',headers=h,json={'title':f'Produto Massa {i}','price':50+i,
   'marketplace':'Mercado Livre','commission_rate':10,
   'affiliate_url':f'https://meli.la/massa{i}'}).status_code==201
 d=c.post('/api/publicacoes/divulgar-todos',headers=h,json={
  'channels':['Threads','Pinterest'],'horario_automatico':1,
  'campaign':'Campanha teste massa','scheduled_at':'2026-12-28T13:00:00+00:00'})
 assert d.status_code==201,d.text;j=d.json()
 assert j['horario_automatico'] is True and j['horarios_automaticos']==['09:00','12:00','19:00']
 assert [p['canal'] for p in j['paginas']]==['Threads','Pinterest']
 assert all(p['criadas']>=3 and len(p['horarios'])==p['criadas'] for p in j['paginas'])
 from datetime import datetime
 horas={datetime.fromisoformat(x['scheduled_at'].replace('Z','+00:00')).hour for x in j['items']}
 assert horas<={12,15,22},horas  # 09/12/19 Fortaleza em UTC
 assert all(x['campaign']=='Campanha teste massa' for x in j['items'])
 assert any('Horário automático' in (x['detail'] or '') for x in j['log'])
 html=c.get('/').text
 for m in ('ENVIO EM MASSA','Campo do envio em massa','Horário automático — 09:00, 12:00 e 19:00',
           'Páginas onde foi anunciado','verDivulgacoes','Gerando envio em massa'):
  assert m in html,m

def test_273_painel_eletronicos_promocoes_compre_seguro():
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 assert c.post('/api/ofertas',headers=h,json={'title':'Smartphone Galaxy Teste 256GB','category':'Eletrônicos',
  'price':1499.90,'old_price':2199.90,'marketplace':'Mercado Livre','commission_rate':8,
  'affiliate_url':'https://meli.la/eletronico-teste'}).status_code==201
 assert c.post('/api/ofertas',headers=h,json={'title':'Jogo de Panelas Teste','category':'Casa',
  'price':289.99,'old_price':899.99,'marketplace':'Mercado Livre','commission_rate':12,
  'affiliate_url':'https://meli.la/panela-teste-273'}).status_code==201
 slug=c.get('/api/me',headers=h).json()['slug']
 v=c.get(f'/api/vitrine/{slug}?secao=eletronicos').json()
 titulos=[o['title'] for o in v['ofertas']]
 assert 'Smartphone Galaxy Teste 256GB' in titulos and 'Jogo de Panelas Teste' not in titulos
 elet=[o for o in v['ofertas'] if o['title'].startswith('Smartphone')][0]
 assert elet['eletronico'] is True and elet['promocao'] is True and elet['discount']>0
 assert 'Compre seguro' in elet['compra_segura'] and 'Mercado Livre' in elet['compra_segura']
 assert v['total_eletronicos']>=1 and v['total_promocoes']>=2
 vp=c.get(f'/api/vitrine/{slug}?secao=promocoes').json()
 assert {'Smartphone Galaxy Teste 256GB','Jogo de Panelas Teste'} <= {o['title'] for o in vp['ofertas']}
 html=c.get('/').text
 for m in ('📱 Eletrônicos','Eletrônicos em promoção','Compre seguro','Comprar seguro no','abaEletronicos','secao=eletronicos','logoMarket'):
  assert m in html,m

def test_274_janela_eletronico_varias_fotos():
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 fotos=['https://exemplo.com/foto1.jpg','https://exemplo.com/foto2.jpg','javascript:alert(1)']
 d=c.post('/api/ofertas',headers=h,json={'title':'Fone Bluetooth Teste Janela','category':'Eletrônicos','price':199.90,
  'old_price':349.90,'marketplace':'Mercado Livre','affiliate_url':'https://meli.la/fone-janela','images':fotos})
 assert d.status_code==201,d.text;j=d.json()
 assert j['images']==fotos[:2] and j['image_url']==fotos[0] and j['eletronico'] is True
 html=c.get('/').text
 for m in ('fab-mais','abrirJanelaEletronico','Sincronizar preço e foto pelo link','Adicionar fotos do aparelho','Salvar no painel de eletrônicos','galeria'):
  assert m in html,m


def test_275_painel_afiliados_comissoes_pagamento():
 assert c.get('/api/painel-afiliados').status_code==401
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'});h={'Authorization':'Bearer '+r.json()['token']}
 d=c.get('/api/painel-afiliados',headers=h);assert d.status_code==200,d.text;j=d.json()
 nomes=[i['marketplace'] for i in j['items']]
 for m in ('Mercado Livre','Shopee','Amazon','AliExpress','Magazine Luiza','Americanas','SHEIN','Awin','Hotmart'):
  assert m in nomes,m
 ml=[i for i in j['items'] if i['marketplace']=='Mercado Livre'][0]
 assert ml['portal']=='https://www.mercadolivre.com.br/afiliados'
 assert 'Mercado Pago' in ml['como_paga'] and ml['ofertas_ativas']>=1
 assert ml['semaforo']=='amarelo'  # link em uso, atribuição ainda não validada
 assert 'Não precisa cadastrar API do Mercado Pago' in j['aviso']
 assert c.put('/api/painel-afiliados/Shopee',headers=h,
  json={'status_cadastro':'aguardando','affiliate_id':''}).status_code==200
 j2=c.get('/api/painel-afiliados',headers=h).json()
 sh=[i for i in j2['items'] if i['marketplace']=='Shopee'][0]
 assert 'aguardando aprovação' in sh['status_cadastro'] and sh['semaforo']=='amarelo'
 antes=j2['resumo']['recebidas']
 p=c.post('/api/painel-afiliados/pagamento',headers=h,
  json={'marketplace':'Mercado Livre','amount':34.80,'description':'Comissão teste painel'})
 assert p.status_code==201,p.text
 j3=c.get('/api/painel-afiliados',headers=h).json()
 assert j3['resumo']['recebidas']==antes
 assert round(j3['resumo']['repasses_nao_conciliados']-j2['resumo']['repasses_nao_conciliados'],2)==34.80
 assert c.post('/api/painel-afiliados/pagamento',headers=h,
  json={'marketplace':'Mercado Livre','amount':0}).status_code==400
 html=c.get('/').text
 for m in ('Painel de Afiliados','vAfiliados','Abrir painel oficial de afiliados',
           'Registrar pagamento recebido','Como eles se comunicam'):
  assert m in html,m
def test_275_percentual_e_links_afiliados():
 import app.main as main
 assert main._comissao_pct("0,5%")==0.5
 assert main._comissao_pct("0.005")==0.5
 assert main._comissao_pct("0.5","percentual")==0.5
 assert main._comissao_pct("0.5%","percentual")==0.5
 assert main._comissao_pct("NaN")==0
 assert not main._url_parceiro("https://shopee.com.br/produto","Shopee",True)
 assert not main._url_parceiro("https://s.shopee.com.br.evil.example/x","Shopee",True)
 assert not main._url_parceiro("https://s.shopee.com.br@evil.example/x","Shopee",True)
 assert main._url_parceiro("https://s.shopee.com.br/x","Shopee",True)
 assert not main._url_parceiro("https://www.aliexpress.com/item/1.html","AliExpress",True)
 assert main._url_parceiro("https://s.click.aliexpress.com/e/teste","AliExpress",True)
 assert not main._url_parceiro("https://www.amazon.com.br/dp/X?tag=outro","Amazon",True,tag="meu")


def test_275_importacoes_sem_atribuicao_nao_entram_e_nao_apagam(monkeypatch):
 import app.main as main
 tid=999001
 with main.Session() as s:
  main._upsert_oferta_auto(s,tid,"Shopee",{"title":"Oferta anterior","price":20,"affiliate_url":"https://s.shopee.com.br/antiga","external_id":"1:1","source":"Shopee API oficial"})
  s.commit()
  monkeypatch.setattr(main,"_shopee_produtos",lambda *args:([
   {"itemId":2,"shopId":2,"productName":"Sem link","priceMin":"10","productLink":"https://shopee.com.br/produto","commissionRate":"0.005"},
   {"itemId":3,"shopId":3,"productName":"Com link","priceMin":"10","offerLink":"https://s.shopee.com.br/valido","commissionRate":"0,5%"}
  ],True))
  result=main._shopee_importar(s,tid,{},{"keyword":""})
  assert result["criados"]==1 and result["ignorados"]==1 and result["expiradas"]==0
  old=s.query(main.Offer).filter_by(tenant_id=tid,external_id="1:1").one()
  assert old.active==1
  assert s.query(main.Offer).filter_by(tenant_id=tid,external_id="3:3").one().commission_rate==0.5
  monkeypatch.setattr(main,"_ali_produtos",lambda *args:[
   {"product_id":1,"product_title":"Link comum","target_sale_price":20,"product_detail_url":"https://www.aliexpress.com/item/1.html","commission_rate":"0.5"},
   {"product_id":2,"product_title":"Afiliado","target_sale_price":20,"promotion_link":"https://s.click.aliexpress.com/e/x","commission_rate":"0.5"}
  ])
  result=main._ali_importar(s,tid,{},{});assert result["criados"]==1 and result["ignorados"]==1
  assert s.query(main.Offer).filter_by(tenant_id=tid,marketplace="AliExpress").one().commission_rate==0.5
  legacy=main.Offer(tenant_id=tid,title="Legado",price=10,marketplace="Shopee",active=1,affiliate_url="https://shopee.com.br/p",source="Shopee API oficial")
  s.add(legacy);s.commit();oid=legacy.id
 assert c.get("/ir/"+str(oid),follow_redirects=False).status_code==404
 with main.Session() as s:assert s.query(main.Click).filter_by(offer_id=oid).count()==0


def test_275_amazon_creators_oauth_preco_e_tag(monkeypatch):
 import app.main as main
 chamadas=[]
 def http(url,method="GET",body=None,headers=None,**kwargs):
  chamadas.append((url,method,body,headers))
  if "auth/o2/token" in url:return 200,{"access_token":"token-teste"}
  assert url=="https://creatorsapi.amazon/catalog/v1/searchItems"
  assert headers["Authorization"]=="Bearer token-teste" and headers["x-marketplace"]=="www.amazon.com.br"
  assert body["partnerTag"]=="lojabrasil-20"
  def item(asin,tag):
   return {"asin":asin,"itemInfo":{"title":{"displayValue":"Produto Amazon"}},"detailPageURL":"https://www.amazon.com.br/dp/"+asin+"?tag="+tag,"images":{"primary":{"large":{"url":"https://images.example/x"}}},"offersV2":{"listings":[{"isBuyBoxWinner":True,"price":{"money":{"amount":90,"currency":"BRL"},"savingBasis":{"money":{"amount":100,"currency":"BRL"}}}}]}}
  return 200,{"searchResult":{"items":[item("A1","lojabrasil-20"),item("A2","outra-tag")]}}
 monkeypatch.setattr(main,"_http_json",http)
 cred={"credential_id":"id-teste","credential_secret":"secret-teste","credential_version":"3.1","partner_tag":"lojabrasil-20"}
 with main.Session() as s:
  out=main._amazon_importar(s,999002,cred,{},10)
  assert out["criados"]==1 and out["ignorados"]==1
  o=s.query(main.Offer).filter_by(tenant_id=999002).one()
  assert o.price==90 and o.old_price==100 and o.commission_rate==0
  assert o.source=="Amazon Creators API oficial"
 assert chamadas[0][0]=="https://api.amazon.com/auth/o2/token"
 assert chamadas[0][2]["scope"]=="creatorsapi::default"


def test_275_amazon_antigo_e_status_nao_verde():
 import app.main as main
 with main.Session() as s:
  r=main.Integration(tenant_id=999003,marketplace="Amazon",status="conectado",last_test_at=main.now(),
    credentials_enc=main.FERNET.encrypt(json.dumps({"access_key":"legado","secret_key":"legado","partner_tag":"tag"}).encode()).decode())
  s.add(r);s.flush()
  status=main._auto_status(s,999003,"Amazon")
  assert status["semaforo"]!="verde" and "migração Creators API" in status["status"]


def test_275_piloto_recupera_horario_e_sem_repetir():
 import app.main as main
 from datetime import datetime,timezone
 from types import SimpleNamespace
 def d(h,m):return datetime(2026,12,28,h,m,tzinfo=timezone.utc)
 # Fortaleza: 09:00 local = 12:00 UTC. Acordar às 09:40 deve recuperar.
 cfg=SimpleNamespace(times='["09:00","19:00"]',last_run=None)
 assert not main._piloto_horario_pendente(cfg,d(11,59))
 assert main._piloto_horario_pendente(cfg,d(12,40))
 cfg.last_run=d(12,40)
 assert not main._piloto_horario_pendente(cfg,d(13,20))
 assert main._piloto_horario_pendente(cfg,d(22,10))


def test_275_comissao_confirmada_nao_volta_pendente():
 import app.main as main
 with main.Session() as s:
  assert main._upsert_financeiro_auto(s,999004,"Shopee","venda1","Confirmada",12,"aprovada")
  assert not main._upsert_financeiro_auto(s,999004,"Shopee","venda1","Estimativa",8,"pendente")
  row=s.query(main.Finance).filter_by(tenant_id=999004).one()
  assert row.status=="aprovada" and row.amount==12


def test_275_credenciais_botao_sem_atributo_quebrado_e_senha():
 import app.main as main
 html=c.get("/").text
 assert "${esc(JSON.stringify(r.campos.map(c=>c[0])))}" in html
 assert not main._senha_admin_forte("admin123")
 assert main._senha_admin_forte("Teste123456789!")


def test_276_catalogo_shopee_preservado_se_conversoes_falharem(monkeypatch):
 import app.main as main
 from fastapi import HTTPException
 tid=999005
 def produtos(s,tid,cred,cfg,limite):
  main._upsert_oferta_auto(s,tid,"Shopee",{"title":"Oferta","price":59,"affiliate_url":"https://s.shopee.com.br/x","external_id":"3:1","source":"Shopee API oficial"})
  return {"criados":1,"atualizados":0,"ignorados":0,"expiradas":0}
 def conversoes(*args):raise HTTPException(502,"Sem permissão")
 monkeypatch.setattr(main,"_shopee_importar",produtos);monkeypatch.setattr(main,"_shopee_conversoes",conversoes)
 with main.Session() as s:
  s.add(main.Integration(tenant_id=tid,marketplace="Shopee",status="conectado",
    credentials_enc=main.FERNET.encrypt(json.dumps({"app_id":"teste","secret":"teste"}).encode()).decode()))
  s.commit()
  out=main._sincronizar_auto(s,tid,"Shopee")
  assert out["parcial"] and out["criados"]==1
  assert main._auto_status(s,tid,"Shopee")["semaforo"]=="amarelo"
  s.commit()
  assert s.query(main.Offer).filter_by(tenant_id=tid,marketplace="Shopee").count()==1

def test_277_conciliacao_csv_previa_idempotencia_repasses():
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 path='/api/painel-afiliados/conciliar'
 def enviar(linhas,confirmar=False):
  return c.post(path,headers=h,json={'marketplace':'Shopee','csv':'id_transacao;valor;status;moeda\n'+linhas,'confirmar':confirmar})
 def resumo():
  return next(x for x in c.get('/api/painel-afiliados',headers=h).json()['items'] if x['marketplace']=='Shopee')
 antes=resumo()
 assert enviar('tx-conc-277;18,50;pendente;BRL').json()['novos']==1
 assert resumo()['pendentes']==antes['pendentes']
 assert enviar('tx-conc-277;18,50;pendente;BRL',True).status_code==200
 assert enviar('tx-conc-277;18,50;pendente;BRL',True).json()['existentes']==1
 assert resumo()['pendentes']==antes['pendentes']+18.5
 assert enviar('tx-conc-277;20;aprovada;BRL',True).status_code==200
 assert resumo()['pendentes']==antes['pendentes']
 assert resumo()['aprovadas']==antes['aprovadas']+20
 assert enviar('tx-conc-277;18;pendente;BRL',True).status_code==200
 assert resumo()['aprovadas']==antes['aprovadas']+20
 assert enviar('nova;10;pendente;BRL\ninválida;10;aprovada;USD',True).status_code==422
 assert enviar('nova;10;pendente;BRL').json()['novos']==1
 pg='/api/painel-afiliados/pagamento'
 assert c.post(pg,headers=h,json={'marketplace':'Shopee','amount':19,'transaction_id':'tx-conc-277'}).status_code==409
 for _ in range(2):
  assert c.post(pg,headers=h,json={'marketplace':'Shopee','amount':20,'transaction_id':'tx-conc-277'}).json()['conciliado']
 assert resumo()['recebidas']==antes['recebidas']+20
 assert resumo()['aprovadas']==antes['aprovadas']
 assert enviar('tx-conc-277;20;aprovada;BRL',True).status_code==200
 assert resumo()['recebidas']==antes['recebidas']+20
 assert c.post(path,json={'marketplace':'Shopee','csv':'id_transacao;valor;status;moeda\na;2;pendente;BRL'}).status_code==401

def test_277_shopee_validada_mesmo_id(monkeypatch):
 import app.main as main
 def graphql(cred,q):
  if 'validatedReport' in q:
   assert 'validationId:123456' in q
   return {'validatedReport':{'nodes':[{'conversionId':'abc277','netCommission':'9.25'}],'pageInfo':{'hasNextPage':False}}}
  return {'conversionReport':{'nodes':[{'conversionId':'abc277','totalCommission':'11.50'}],'pageInfo':{'hasNextPage':False}}}
 monkeypatch.setattr(main,'_shopee_graphql',graphql)
 with main.Session() as s:
  tid=999277
  assert main._shopee_conversoes(s,tid,{})['criados']==1
  assert main._shopee_validadas(s,tid,{},['123456'])['atualizados']==1
  main._shopee_conversoes(s,tid,{})
  row=s.query(main.Finance).filter_by(tenant_id=tid).one()
  assert row.status=='aprovada' and row.amount==9.25
  assert not s.query(main.Finance).filter_by(tenant_id=tid+1).count()

def test_277_awin_reconsulta_validacoes_e_ajustes(monkeypatch):
 import app.main as main
 chamadas=[]
 def chamada(cred,caminho):
  chamadas.append(caminho)
  if 'programmes' in caminho:return []
  status='declined' if 'dateType=amendment' in caminho else 'approved' if 'dateType=validation' in caminho else 'pending'
  return [{'id':'tx277','commissionAmount':{'amount':'12.30','currency':'BRL'},'commissionStatus':status}]
 monkeypatch.setattr(main,'_awin_chamada',chamada)
 with main.Session() as s:
  assert main._awin_sincronizar(s,999278,{})['criados']==1
  assert s.query(main.Finance).filter_by(tenant_id=999278).one().status=='cancelada'
  assert {x.split('dateType=')[-1] for x in chamadas if 'dateType=' in x}=={'transaction','validation','amendment'}


def test_recuperacao_administrativa_controlada(monkeypatch,tmp_path):
 import app.main as m
 from sqlalchemy import create_engine
 from sqlalchemy.orm import sessionmaker
 engine=create_engine("sqlite:///"+str(tmp_path/"admin-reset.db"))
 m.Base.metadata.create_all(engine)
 isolated=sessionmaker(bind=engine)
 monkeypatch.setattr(m,"Session",isolated)
 monkeypatch.setattr(m,"PRODUCAO",True)
 monkeypatch.setattr(m,"attempts",m.defaultdict(list))
 from fastapi.testclient import TestClient
 client=TestClient(m.app)
 with isolated() as s:
  s.add(m.User(username="admin",role="Administrador",tenant_id=0,slug="ideia",password_hash=m.hp("admin123")))
  s.add(m.Offer(tenant_id=0,title="Oferta preservada"))
  s.commit()
 assert client.post("/api/login",json={"username":"admin","password":"admin123"}).status_code==401
 with isolated() as s:
  m._configurar_admin(s,"fraca","recuperacao01",True);s.commit()
  assert m.cp("admin123",s.query(m.User).first().password_hash)
  m._configurar_admin(s,"NovaSenhaForte2026","recuperacao01",True);s.commit()
  assert s.query(m.Offer).count()==1
  assert s.query(m.User).count()==1
 login=client.post("/api/login",json={"username":"admin","password":"NovaSenhaForte2026"})
 assert login.status_code==200
 headers={"Authorization":"Bearer "+login.json()["token"]}
 assert client.get("/api/me",headers=headers).status_code==200
 with isolated() as s:
  m._configurar_admin(s,"OutraSenhaForte2026","recuperacao01",True);s.commit()
  assert m.cp("NovaSenhaForte2026",s.query(m.User).first().password_hash)
  m._configurar_admin(s,"OutraSenhaForte2026","recuperacao02",True);s.commit()
 assert client.get("/api/me",headers=headers).status_code==401
 assert client.post("/api/login",json={"username":"admin","password":"OutraSenhaForte2026"}).status_code==200
 assert client.post("/api/login",json={"username":"admin","password":"admin123"}).status_code==401
 with isolated() as s:
  assert s.query(m.Offer).count()==1
  assert s.query(m.AuditLog).count()==2
 engine.dispose()

def test_280_meta_oauth_oficial(monkeypatch):
 import app.main as main
 from urllib.parse import urlparse,parse_qs
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['Conectar com Facebook','https://central-ofertas-ideia.onrender.com/api/meta/callback','App Secret','Alternativa manual']:
  assert m in html,m
 main.attempts.clear()
 r=c.post('/api/cadastro',json={'nome':'OAuth','empresa':'Loja OAuth','email':'oauth@example.com','whatsapp':'(99) 98888-7777','senha':'senha123','repita_senha':'senha123','desejo':'conectar meta'})
 assert r.status_code==201,r.text;h={'Authorization':'Bearer '+r.json()['token']}
 # state invalido nao conecta
 bad=c.get('/api/meta/callback?code=x&state=invalido')
 assert bad.status_code==200 and 'inválido' in bad.text
 d=c.put('/api/redes-sociais/meta/app',headers=h,json={'app_id':'2329442354295050','app_secret':'SECRET-TESTE-NAO-REAL'})
 assert d.status_code==200,d.text
 assert d.json()['meta']['app_secret_salvo'] is True and 'SECRET-TESTE-NAO-REAL' not in d.text
 ini=c.post('/api/redes-sociais/meta/oauth/iniciar',headers=h,json={})
 assert ini.status_code==200,ini.text
 q=parse_qs(urlparse(ini.json()['url']).query)
 assert q['redirect_uri']==['https://central-ofertas-ideia.onrender.com/api/meta/callback']
 assert set(q['scope'][0].split(','))=={'pages_manage_posts','pages_read_engagement','pages_show_list','instagram_basic','instagram_content_publish','business_management'}
 state=q['state'][0]
 trocas=[]
 def token_url(params):
  trocas.append(params)
  assert params['client_secret']=='SECRET-TESTE-NAO-REAL'
  return 'USER-LONGO' if params.get('grant_type')=='fb_exchange_token' else 'USER-CURTO'
 monkeypatch.setattr(main,'_meta_token_url',token_url)
 def graph(method,path,token,params=None):
  if path=='me/accounts':
   assert token=='USER-LONGO'
   return {'data':[
    {'id':'111','name':'Outra Página','access_token':'PAGE-TOKEN-OUTRA'},
    {'id':'222','name':'Ideia Shop','access_token':'PAGE-TOKEN-TESTE','instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}]}
  assert path=='222' and token=='PAGE-TOKEN-TESTE'
  return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}
 monkeypatch.setattr(main,'_meta_graph',graph)
 cb=c.get('/api/meta/callback',params={'code':'codigo-teste','state':state})
 assert cb.status_code==200 and 'Escolha a Página' in cb.text
 assert 'PAGE-TOKEN' not in cb.text and 'SECRET-TESTE' not in cb.text
 redes=c.get('/api/redes-sociais',headers=h)
 assert [x['name'] for x in redes.json()['meta']['oauth_paginas']]==['Outra Página','Ideia Shop']
 assert 'PAGE-TOKEN' not in redes.text and 'SECRET-TESTE' not in redes.text
 esc=c.post('/api/redes-sociais/meta/oauth/escolher',headers=h,json={'page_id':'222'})
 assert esc.status_code==200,esc.text
 meta=esc.json()['meta']
 assert meta['conectado'] is True and meta['instagram_conectado'] is True
 assert meta['page_id']=='222' and meta['ig_user_id']=='333' and meta['instagram']['handle']=='@conexcell_cx'
 assert 'PAGE-TOKEN' not in esc.text and 'SECRET-TESTE' not in esc.text
 # state e de uso unico
 replay=c.get('/api/meta/callback',params={'code':'codigo-teste','state':state})
 assert 'já foi usado' in replay.text
 assert len(trocas)==2


def test_cartoes_resumo_envio_clicaveis_filtros():
 # captura 28/12: area verde Enviados/Na fila/Falta compartilhar/Cancelados
 # viram botoes grandes que filtram a lista logo abaixo
 r=c.post('/api/login',json={'username':'m@m.com','password':'senha123'})
 assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 d=c.get('/api/publicacoes',headers=h).json()
 grupos={'enviados','na_fila','falta_compartilhar','cancelados_pausados'}
 assert all(x['grupo'] in grupos|{'outros'} for x in d['items'])
 for g in grupos:
  assert d['resumo'][g]==sum(1 for x in d['items'] if x['grupo']==g),g
 # cancelar uma que falta compartilhar move de grupo e contagem acompanha
 falta=[x for x in d['items'] if x['grupo']=='falta_compartilhar']
 if falta:
  antes=d['resumo']['cancelados_pausados']
  a=c.post(f"/api/publicacoes/{falta[0]['id']}/acao",headers=h,json={'acao':'cancelar'}).json()
  assert a['grupo']=='cancelados_pausados'
  d2=c.get('/api/publicacoes',headers=h).json()
  assert d2['resumo']['cancelados_pausados']==antes+1
  assert d2['resumo']['falta_compartilhar']==d['resumo']['falta_compartilhar']-1
 html=c.get('/').text
 for m in ['envio-status-btn','data-status-envio','aria-pressed','filtrarStatusEnvio',
           'renderListaStatusEnvio','lista-status-envio','Ver todas','toque para ver',
           'selecionado — toque para ver todas','Nenhuma divulgação enviada ainda',
           'publicacaoCardHtml','grupoPublicacao','atualizarContagensEnvio']:
  assert m in html,m
 # os 4 cartoes sao botoes de verdade, nao divs
 for g in ['enviados','na_fila','falta_compartilhar','cancelados_pausados']:
  assert f"btn('{g}')" in html
 assert '<div>✅ Enviados' not in html
 # acoes existentes preservadas no card filtrado
 for m in ['Compartilhar agora','Já compartilhei','Cancelar','Publicar automático agora']:
  assert m in html,m

def test_282_meta_token_usuario_sistema(monkeypatch):
 import app.main as main
 from fastapi import HTTPException
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['Token de usuário do sistema da Meta (cole só aqui dentro)','Conectar com token do sistema','conectarMetaTokenSistema']:
  assert m in html,m
 def novo(email,empresa,tel):
  r=c.post('/api/cadastro',json={'nome':'Sistema','empresa':empresa,'email':email,'whatsapp':tel,'senha':'senha123','repita_senha':'senha123','desejo':'conectar meta'})
  assert r.status_code==201,r.text
  return {'Authorization':'Bearer '+r.json()['token']}
 # token invalido: erro em portugues, nada conectado, token nao vaza
 h=novo('sistema1@example.com','Loja Sistema 1','(99) 97777-6661')
 def graph_invalido(method,path,token,params=None):
  raise HTTPException(502,'A Meta recusou: Invalid OAuth access token (código 190).')
 monkeypatch.setattr(main,'_meta_graph',graph_invalido)
 bad=c.post('/api/redes-sociais/meta/token-sistema',headers=h,json={'token':'TOKEN-SISTEMA-RUIM'})
 assert bad.status_code==502 and 'inválido' in bad.text and 'TOKEN-SISTEMA-RUIM' not in bad.text
 assert c.get('/api/redes-sociais',headers=h).json()['meta']['conectado'] is False
 # sem pagina atribuida
 def graph_sem_pagina(method,path,token,params=None):
  return {'id':'999','name':'Ideia Shop'} if path=='me' else {'data':[]}
 monkeypatch.setattr(main,'_meta_graph',graph_sem_pagina)
 sem=c.post('/api/redes-sociais/meta/token-sistema',headers=h,json={'token':'TOKEN-SISTEMA-SEM-PAGINA'})
 assert sem.status_code==502 and 'Nenhuma Página' in sem.text and 'TOKEN-SISTEMA' not in sem.text
 # uma pagina + instagram: conecta direto
 h2=novo('sistema2@example.com','Loja Sistema 2','(99) 97777-6662')
 def graph_uma(method,path,token,params=None):
  if path=='me':
   assert token=='TOKEN-SISTEMA-BOM';return {'id':'999','name':'Ideia Shop'}
  if path=='me/accounts':
   assert token=='TOKEN-SISTEMA-BOM'
   return {'data':[{'id':'222','name':'Ideia Shop','access_token':'PAGE-TOKEN-SISTEMA','tasks':['CREATE_CONTENT','MANAGE'],'instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}]}
  assert path=='222' and token=='PAGE-TOKEN-SISTEMA'
  return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}
 monkeypatch.setattr(main,'_meta_graph',graph_uma)
 ok=c.post('/api/redes-sociais/meta/token-sistema',headers=h2,json={'token':'TOKEN-SISTEMA-BOM'})
 assert ok.status_code==200,ok.text
 meta=ok.json()['meta']
 assert meta['conectado'] is True and meta['instagram_conectado'] is True
 assert meta['page_id']=='222' and meta['ig_user_id']=='333' and meta['instagram']['handle']=='@conexcell_cx'
 assert meta['token_sistema_salvo'] is True
 assert 'TOKEN-SISTEMA' not in ok.text and 'PAGE-TOKEN' not in ok.text
 redes=c.get('/api/redes-sociais',headers=h2)
 assert 'TOKEN-SISTEMA' not in redes.text and 'PAGE-TOKEN' not in redes.text
 assert any('Usuários do sistema' in x for x in redes.json()['meta']['guia_token_sistema'])
 # varias paginas: escolhe pelo nome, tokens nunca expostos
 h3=novo('sistema3@example.com','Loja Sistema 3','(99) 97777-6663')
 def graph_varias(method,path,token,params=None):
  if path=='me':return {'id':'999','name':'Ideia Shop'}
  if path=='me/accounts':
   return {'data':[
    {'id':'111','name':'Outra Página','access_token':'PAGE-TOKEN-OUTRA-SIS','tasks':['CREATE_CONTENT']},
    {'id':'222','name':'Ideia Shop','access_token':'PAGE-TOKEN-SISTEMA','tasks':['CREATE_CONTENT'],'instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}]}
  assert path=='222' and token=='PAGE-TOKEN-SISTEMA'
  return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}
 monkeypatch.setattr(main,'_meta_graph',graph_varias)
 multi=c.post('/api/redes-sociais/meta/token-sistema',headers=h3,json={'token':'TOKEN-SISTEMA-MULTI'})
 assert multi.status_code==200,multi.text
 assert multi.json()['escolher_pagina'] is True
 assert [x['name'] for x in multi.json()['meta']['oauth_paginas']]==['Outra Página','Ideia Shop']
 assert 'TOKEN-SISTEMA' not in multi.text and 'PAGE-TOKEN' not in multi.text
 esc=c.post('/api/redes-sociais/meta/oauth/escolher',headers=h3,json={'page_id':'222'})
 assert esc.status_code==200,esc.text
 assert esc.json()['meta']['conectado'] is True and esc.json()['meta']['instagram']['handle']=='@conexcell_cx'
 assert 'TOKEN-SISTEMA' not in esc.text and 'PAGE-TOKEN' not in esc.text

def test_283_reclassifica_meta_e_teste_um_produto(monkeypatch):
 import app.main as main
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Pecas Easy - Carbono','price':289.99,'old_price':899.99,'image_url':'','stock_status':'disponível','external_id':'MLB1'})
 from fastapi import HTTPException
 from datetime import datetime,timedelta,timezone
 from zoneinfo import ZoneInfo
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['Publicar 1 produto de teste agora (Facebook + Instagram)','publicarTesteMeta','meta_conectado']:
  assert m in html,m
 def novo(email,empresa,tel):
  for k in list(main.attempts):
   if k.startswith('cadastro:'):main.attempts[k]=[]
  r=c.post('/api/cadastro',json={'nome':'Teste','empresa':empresa,'email':email,'whatsapp':tel,'senha':'senha123','repita_senha':'senha123','desejo':'testar meta'})
  assert r.status_code==201,r.text
  return {'Authorization':'Bearer '+r.json()['token']}
 def preparar(h,sufixo):
  for titulo,preco in [('Outro Produto '+sufixo,50),('Brinox - Jogo de Panelas Antiaderente '+sufixo,289.99)]:
   o=c.post('/api/ofertas',headers=h,json={'title':titulo,'marketplace':'Mercado Livre','price':preco,'old_price':899.99,
    'image_url':'https://example.com/foto.jpg','affiliate_url':'https://meli.la/'+sufixo+str(preco),'commission_rate':12})
   assert o.status_code==201,o.text
  d=c.post('/api/publicacoes/divulgar-todos',headers=h,json={'channels':['Facebook','Instagram','Threads'],
   'horario_automatico':1,'campaign':'Teste 283'})
  assert d.status_code==201,d.text
  assert d.json()['resumo_fila']['falta_compartilhar']>=6 and d.json()['resumo_fila']['na_fila']==0
  # um item FB com horario passado, ainda aguardando (criado antes da conexao)
  with main.Session() as ss:
   r=ss.query(main.Publication).filter(main.Publication.channel=='Facebook',
    main.Publication.title.like('Outro Produto%')).first()
   r.scheduled_at=datetime.now(timezone.utc)-timedelta(days=1);ss.commit();passado_id=r.id
  c.put('/api/redes-sociais/meta',headers=h,json={'page_id':'222','page_name':'Ideia Shop',
   'handle':'@conexcell_cx','page_access_token':'PAGE-TOKEN-283'})
  return passado_id
 def graph_base(method,path,token,params=None):
  assert token=='PAGE-TOKEN-283'
  if method=='GET' and path=='222':
   return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx','name':'Ideia Shop'}}
  if path=='222/photos':return {'id':'foto283','post_id':'222_283'}
  if path=='333/media':return {'id':'container283'}
  if method=='GET' and path=='container283':return {'status_code':'FINISHED'}
  if path=='333/media_publish':return {'id':'ig283'}
  if method=='GET' and path=='ig283':return {'permalink':'https://www.instagram.com/p/teste283/'}
  raise AssertionError((method,path))
 # sucesso: conectar reclassifica FB/IG, Threads continua falta; teste prefere Brinox
 h=novo('teste283@example.com','Loja Teste 283','(99) 97777-6283')
 passado_id=preparar(h,'a283')
 monkeypatch.setattr(main,'_meta_graph',graph_base)
 from PIL import Image as _Img
 monkeypatch.setattr(main,'_arte_baixar_foto',lambda url:_Img.new('RGB',(800,800),(240,240,240)))
 t=c.post('/api/redes-sociais/meta/testar',headers=h,json={});assert t.status_code==200,t.text
 d=c.get('/api/publicacoes',headers=h).json()
 fb_ig=[x for x in d['items'] if x['channel'] in ('Facebook','Instagram')]
 threads=[x for x in d['items'] if x['channel']=='Threads']
 assert fb_ig and all(x['grupo']=='na_fila' and x['status']=='agendada' and x['meta_conectado'] for x in fb_ig)
 assert threads and all(x['grupo']=='falta_compartilhar' and not x['meta_conectado'] for x in threads)
 assert d['resumo']['na_fila']>=4 and d['resumo']['falta_compartilhar']>=2 and d['resumo']['enviados']==0
 passado=[x for x in d['items'] if x['id']==passado_id][0]
 quando=datetime.fromisoformat(passado['scheduled_at']).astimezone(ZoneInfo('America/Fortaleza'))
 assert quando>datetime.now(ZoneInfo('America/Fortaleza')) and quando.hour in (9,12,19) and quando.minute==0
 teste=c.post('/api/publicacoes/teste-meta',headers=h,json={})
 assert teste.status_code==200,teste.text
 j=teste.json();assert j['ok'] is True and 'Brinox' in j['produto']
 assert {x['canal']:x['external_id'] for x in j['resultados']}=={'Facebook':'222_283','Instagram':'ig283'}
 assert all(x['ok'] and x['external_url'] for x in j['resultados'])
 assert j['resumo']['enviados']==2
 d2=c.get('/api/publicacoes',headers=h).json()
 assert d2['resumo']['enviados']==2
 assert all(x['grupo']=='enviados' for x in d2['items'] if 'Brinox' in x['title'] and x['channel'] in ('Facebook','Instagram'))
 # erro parcial: Facebook vai, Instagram nao; nao marca IG enviado
 h2=novo('teste283b@example.com','Loja Teste 283B','(99) 97777-6284')
 preparar(h2,'b283')
 def graph_parcial(method,path,token,params=None):
  if path=='333/media':raise HTTPException(502,'A Meta recusou: foto recusada (código 9004).')
  return graph_base(method,path,token,params)
 monkeypatch.setattr(main,'_meta_graph',graph_parcial)
 assert c.post('/api/redes-sociais/meta/testar',headers=h2,json={}).status_code==200
 teste2=c.post('/api/publicacoes/teste-meta',headers=h2,json={})
 assert teste2.status_code==200,teste2.text
 j2=teste2.json();assert j2['ok'] is False and 'Brinox' in j2['produto']
 por_canal={x['canal']:x for x in j2['resultados']}
 assert por_canal['Facebook']['ok'] is True and por_canal['Facebook']['external_id']=='222_283'
 assert por_canal['Instagram']['ok'] is False and por_canal['Instagram']['status']=='erro'
 assert 'NÃO foi' in por_canal['Instagram']['mensagem']
 assert j2['resumo']['enviados']==1

def test_284_arte_publicacao_preco_carrossel(monkeypatch):
 import app.main as main, io
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Pecas Easy - Carbono','price':289.99,'old_price':899.99,'image_url':'','stock_status':'disponível','external_id':'MLB1'})
 from PIL import Image
 from fastapi import HTTPException
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 assert 'arte padrão da plataforma' in html and 'imagem do feed não é clicável' in html and 'CLIQUE NO LINK ABAIXO' in html
 for k in list(main.attempts):
  if k.startswith('cadastro:'):main.attempts[k]=[]
 r=c.post('/api/cadastro',json={'nome':'Teste','empresa':'Loja Arte 284','email':'arte284@example.com',
  'whatsapp':'(99) 97777-6285','senha':'senha123','repita_senha':'senha123','desejo':'arte'})
 assert r.status_code==201,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 fotos=['https://example.com/panela1.jpg','https://example.com/panela2.jpg','https://example.com/panela3.jpg']
 o=c.post('/api/ofertas',headers=h,json={'title':'Brinox - Jogo de Panelas Antiaderente Ceramic Life 6 Pecas Easy - Carbono',
  'marketplace':'Mercado Livre','price':289.99,'old_price':899.99,'image_url':fotos[0],'images':fotos,
  'affiliate_url':'https://meli.la/arte284','commission_rate':12})
 assert o.status_code==201,o.text;oid=o.json()['id']
 monkeypatch.setattr(main,'_arte_baixar_foto',lambda url:Image.new('RGB',(900,700),(235,235,235)))
 arte=c.get(f'/api/arte-publicacao/{oid}.jpg',params={'canal':'Instagram'})
 assert arte.status_code==200 and arte.headers['content-type'].startswith('image/jpeg')
 img=Image.open(io.BytesIO(arte.content));assert img.size==(1080,1080)
 # sem preco/sem foto: aviso honesto, nada inventado
 with main.Session() as ss:
  oferta=ss.query(main.Offer).get(oid)
  oferta.price=0;ss.commit()
  try:
   main._gerar_arte_publicacao(oferta,'Instagram',foto=Image.new('RGB',(100,100)))
   raise AssertionError('deveria recusar sem preco')
  except HTTPException as e:assert 'sem preço' in e.detail
  oferta.price=289.99;oferta.image_url='';ss.commit()
  try:
   main._gerar_arte_publicacao(oferta,'Instagram')
   raise AssertionError('deveria recusar sem foto')
  except HTTPException as e:assert 'sem foto' in e.detail
  oferta.image_url=fotos[0];ss.commit()
 # publicacao com mocks: FB arte+link clicavel, IG carrossel arte+fotos
 d=c.post('/api/publicacoes/divulgar-todos',headers=h,json={'channels':['Facebook','Instagram'],
  'horario_automatico':1,'campaign':'Arte 284'})
 assert d.status_code==201,d.text
 c.put('/api/redes-sociais/meta',headers=h,json={'page_id':'222','page_name':'Ideia Shop',
  'handle':'@conexcell_cx','page_access_token':'PAGE-TOKEN-284'})
 chamadas=[]
 def graph(method,path,token,params=None):
  chamadas.append((method,path,dict(params or {})))
  if method=='GET' and path=='222':
   return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx'}}
  if path=='222/photos':return {'id':'foto284','post_id':'222_284'}
  if path=='333/media':
   if params.get('is_carousel_item'):return {'id':'filho'+str(len(chamadas))}
   return {'id':'container284'}
  if method=='GET':return {'status_code':'FINISHED','permalink':'https://www.instagram.com/p/arte284/'}
  if path=='333/media_publish':return {'id':'ig284'}
  raise AssertionError((method,path))
 monkeypatch.setattr(main,'_meta_graph',graph)
 assert c.post('/api/redes-sociais/meta/testar',headers=h,json={}).status_code==200
 teste=c.post('/api/publicacoes/teste-meta',headers=h,json={})
 assert teste.status_code==200 and teste.json()['ok'] is True,teste.text
 fb=[x for x in chamadas if x[1]=='222/photos'][0][2]
 assert '/api/arte-publicacao/' in fb['url'] and 'canal=Facebook' in fb['url']
 assert fb['caption'].startswith('🛒 CLIQUE AQUI E COMPRE NO MERCADO LIVRE: ') and '?origem=Facebook' in fb['caption'].splitlines()[0]
 assert 'R$ 289,99' in fb['caption'] and '/ir/' in fb['caption'] and 'Link de afiliado' in fb['caption']
 filhos=[x[2]['image_url'] for x in chamadas if x[1]=='333/media' and x[2].get('is_carousel_item')]
 assert len(filhos)==4 and '/api/arte-publicacao/' in filhos[0] and filhos[1:]==fotos
 carrossel=[x[2] for x in chamadas if x[1]=='333/media' and x[2].get('media_type')=='CAROUSEL'][0]
 assert carrossel['children'].count(',')==3
 assert 'R$ 289,99' in carrossel['caption'] and 'CLIQUE NO LINK DA BIO' in carrossel['caption']
 assert 'Link de afiliado' in carrossel['caption']
 # republicar com arte nova: cria publicacoes novas, nao reaproveita as enviadas
 antes=len(chamadas)
 rep=c.post('/api/publicacoes/teste-meta',headers=h,json={'republicar':1})
 assert rep.status_code==200 and rep.json()['ok'] is True,rep.text
 assert all(not x['ja_enviado'] for x in rep.json()['resultados'])
 assert len([x for x in chamadas[antes:] if x[1] in ('222/photos','333/media_publish')])==2


def test_285_arte_padrao_plataforma_alta_resolucao(monkeypatch):
 import app.main as main, io
 from PIL import Image
 assert c.get('/health').json()['versao']=='2.9.0'
 # candidatas em maior resolucao da mesma foto, por plataforma
 ml=main._arte_candidatas_alta_resolucao('https://http2.mlstatic.com/D_NQ_NP_960612-MLB1_102026-P.webp')
 assert ml[0].endswith('-F.webp') and ml[-1].endswith('-P.webp')
 assert main._arte_candidatas_alta_resolucao('https://cf.shopee.com.br/file/abc_tn')[0].endswith('/abc')
 assert '_AC_SL1500_' in main._arte_candidatas_alta_resolucao('https://m.media-amazon.com/images/I/abc._AC_SL500_.jpg')[0]
 assert '/1200x900/' in main._arte_candidatas_alta_resolucao('https://a-static.mlcdn.com.br/800x560/x.jpg')[0]
 # baixa a maior variante disponivel
 tamanhos={'-F.webp':(1152,820),'-O.webp':(500,356),'-P.webp':(250,178)}
 class Resp:
  def __init__(self,dados):self.dados=dados
  def __enter__(self):return self
  def __exit__(self,*a):return False
  def read(self,n=-1):return self.dados
 def fake_open(req,timeout=0):
  url=req.full_url
  for suf,tam in tamanhos.items():
   if url.endswith(suf):
    buf=io.BytesIO();Image.new('RGB',tam,(200,200,200)).save(buf,'WEBP');return Resp(buf.getvalue())
  raise OSError('404')
 monkeypatch.setattr(main,'urlopen',fake_open)
 foto=main._arte_baixar_foto('https://http2.mlstatic.com/D_NQ_NP_960612-MLB1_102026-P.webp')
 assert foto.size==(1152,820)
 # cabecalho amarelo Mercado Livre / laranja Shopee, fundo branco
 class O:pass
 for mercado,cor in [('Mercado Livre',(255,230,0)),('Shopee',(238,77,45)),('Magazine Luiza',(0,134,255))]:
  o=O();o.title='Produto Teste Padrao';o.price=100.0;o.old_price=200.0
  o.affiliate_url='https://meli.la/x';o.marketplace=mercado;o.image_url='https://example.com/f.jpg'
  o.rating=0;o.sales_count=0;o.freight=0;o.coupon=''
  img=Image.open(io.BytesIO(main._gerar_arte_publicacao(o,'Instagram',foto=Image.new('RGB',(1152,820),(240,240,240)))))
  assert img.size==(1080,1080)
  px=img.getpixel((1070,10));assert all(abs(px[i]-cor[i])<12 for i in range(3)),(mercado,px)
  assert img.getpixel((10,400))==(255,255,255)


def test_287_sincronizacao_precos_ml(monkeypatch):
 import app.main as main
 assert c.get('/health').json()['versao']=='2.9.0'
 assert 'Sincronizar preços agora' in c.get('/').text
 r=c.post('/api/login',json={'username':'admin','password':'admin123'})
 h={'Authorization':'Bearer '+r.json()['token']}
 o=c.post('/api/ofertas',headers=h,json={'title':'Panelas Sync','price':289.99,'old_price':899.99,
  'marketplace':'Mercado Livre','affiliate_url':'https://meli.la/sync287',
  'image_url':'https://http2.mlstatic.com/velha-P.webp','external_id':'MLB287'}).json()
 oid=o['id']
 # promocao acabou: preco subiu e antigo some
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Panelas Sync','price':349.90,
  'old_price':0,'image_url':'https://http2.mlstatic.com/nova-F.webp',
  'stock_status':'disponível','external_id':'MLB287','sales_count':10})
 d=c.post('/api/ofertas/sincronizar-precos',headers=h,json={})
 assert d.status_code==200,d.text
 res=[x for x in d.json()['resultados'] if x['id']==oid][0]
 assert res['status']=='atualizado' and res['preco_antes']==289.99 and res['preco_depois']==349.90
 assert 'R$ 289,99' in res['detalhe'] and 'R$ 349,90' in res['detalhe']
 item=[x for x in c.get('/api/ofertas',headers=h).json()['items'] if x['id']==oid][0]
 assert item['price']==349.90 and item['old_price']==0 and item['ultima_sincronizacao']
 assert 'nova-F' in item['image_url']
 # sem mudanca
 d=c.post('/api/ofertas/sincronizar-precos',headers=h,json={}).json()
 assert [x for x in d['resultados'] if x['id']==oid][0]['status']=='sem mudança'
 # fonte fora: mantem ultimo preco, marca desatualizado, nao inventa
 def fora(url):raise main.HTTPException(502,'Mercado Livre não respondeu')
 monkeypatch.setattr(main,'_ler_produto_ml',fora)
 d=c.post('/api/ofertas/sincronizar-precos',headers=h,json={}).json()
 res=[x for x in d['resultados'] if x['id']==oid][0]
 assert res['status']=='erro' and res['preco_depois']==349.90
 item=[x for x in c.get('/api/ofertas',headers=h).json()['items'] if x['id']==oid][0]
 assert item['price']==349.90 and 'desatualizado' in item['sincronizacao_status']
 # conferencia antes de publicar com fonte fora: adia, nao publica preco velho
 with main.Session() as s:
  pub=main.Publication(tenant_id=0,offer_id=oid,channel='Facebook',title='Panelas Sync',
   status='agendada',dedupe_key='sync287-fb');s.add(pub);s.commit()
  assert main._tentar_publicar_meta(s,pub) is False
  assert pub.status=='erro' and 'preço velho' in pub.error
  s.commit()
 # indisponivel: marca oferta e pausa publicacao, sem apagar
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Panelas Sync','price':0,
  'old_price':0,'image_url':'','stock_status':'indisponível','external_id':'MLB287'})
 d=c.post('/api/ofertas/sincronizar-precos',headers=h,json={}).json()
 res=[x for x in d['resultados'] if x['id']==oid][0]
 assert res['status']=='indisponível' and res['publicacoes_pausadas']>=1
 item=[x for x in c.get('/api/ofertas',headers=h).json()['items'] if x['id']==oid][0]
 assert item['stock_status']=='indisponível' and item['divulgavel'] is False
 with main.Session() as s:
  pub=s.query(main.Publication).filter_by(dedupe_key='sync287-fb').first()
  assert pub.status=='pausada'


def test_288_remover_e_republicar(monkeypatch):
 import app.main as main
 from PIL import Image
 from fastapi import HTTPException
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['Remover e republicar','removerRepublicar','API oficial não apaga publicação do feed',
           'Já arquivei/apaguei','Republicar já e arquivar a antiga depois']:
  assert m in html,m
 for k in list(main.attempts):
  if k.startswith('cadastro:'):main.attempts[k]=[]
 r=c.post('/api/cadastro',json={'nome':'Teste','empresa':'Loja Remover 288','email':'remover288@example.com',
  'whatsapp':'(99) 97777-6288','senha':'senha123','repita_senha':'senha123','desejo':'remover'})
 assert r.status_code==201,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 o=c.post('/api/ofertas',headers=h,json={'title':'Brinox Panelas Remover 288','marketplace':'Mercado Livre',
  'price':289.99,'old_price':899.99,'image_url':'https://example.com/panela.jpg',
  'affiliate_url':'https://meli.la/remover288','commission_rate':12})
 assert o.status_code==201,o.text;oid=o.json()['id']
 # preço sincronizado antes de republicar: promoção mudou para 279,99
 monkeypatch.setattr(main,'_ler_produto_ml',lambda url:{'title':'Brinox Panelas Remover 288','price':279.99,
  'old_price':899.99,'image_url':'https://example.com/panela.jpg','stock_status':'disponível','external_id':'MLB288'})
 monkeypatch.setattr(main,'_arte_baixar_foto',lambda url:Image.new('RGB',(900,700),(235,235,235)))
 c.put('/api/redes-sociais/meta',headers=h,json={'page_id':'222','page_name':'Ideia Shop',
  'handle':'@conexcell_cx','page_access_token':'PAGE-TOKEN-288'})
 chamadas=[]
 def graph(method,path,token,params=None):
  chamadas.append((method,path,dict(params or {})))
  if method=='GET' and path=='222':
   return {'id':'222','name':'Ideia Shop','instagram_business_account':{'id':'333','username':'conexcell_cx'}}
  if method=='DELETE' and path=='222_antigo':return {'success':True}
  if method=='DELETE':raise HTTPException(502,'A Meta recusou: sem permissão para apagar (código 200).')
  if path=='222/photos':return {'id':'foto288','post_id':'222_novo288'}
  if path=='333/media':return {'id':'container288'}
  if method=='GET' and path=='container288':return {'status_code':'FINISHED'}
  if path=='333/media_publish':return {'id':'ig_novo288'}
  if method=='GET' and path=='ig_novo288':return {'permalink':'https://www.instagram.com/p/novo288/'}
  raise AssertionError((method,path))
 monkeypatch.setattr(main,'_meta_graph',graph)
 assert c.post('/api/redes-sociais/meta/testar',headers=h,json={}).status_code==200
 with main.Session() as s:
  tid=s.query(main.Offer).get(oid).tenant_id
  fb=main.Publication(tenant_id=tid,offer_id=oid,channel='Facebook',title='Brinox Panelas Remover 288',
   content='antigo',status='publicada',external_id='222_antigo',
   external_url='https://www.facebook.com/222_antigo',dedupe_key='rem288-fb')
  fb_erro=main.Publication(tenant_id=tid,offer_id=oid,channel='Facebook',title='Brinox Panelas Remover 288',
   content='antigo',status='publicada',external_id='222_sem_permissao',dedupe_key='rem288-fb-erro')
  ig=main.Publication(tenant_id=tid,offer_id=oid,channel='Instagram',title='Brinox Panelas Remover 288',
   content='antigo',status='publicada',external_id='ig_antigo',
   external_url='https://www.instagram.com/p/antigo288/',dedupe_key='rem288-ig')
  s.add_all([fb,fb_erro,ig]);s.commit();fb_id,fb_erro_id,ig_id=fb.id,fb_erro.id,ig.id
 # Facebook sucesso: apaga antigo, republica preço sincronizado, histórico guardado
 d=c.post(f'/api/publicacoes/{fb_id}/remover-republicar',headers=h,json={})
 assert d.status_code==200,d.text;j=d.json()
 assert j['ok'] is True and j['removida'] is True and j['external_id']=='222_novo288'
 assert ('DELETE','222_antigo',{}) in chamadas
 fb_caption=[x[2]['caption'] for x in chamadas if x[1]=='222/photos'][-1]
 assert 'R$ 279,99' in fb_caption
 assert j['item_antigo']['status']=='removida e republicada' and j['item_antigo']['grupo']=='cancelados_pausados'
 assert j['item_novo']['grupo']=='enviados'
 # Facebook erro ao apagar: NÃO republica, antiga continua enviada
 antes=len([x for x in chamadas if x[1]=='222/photos'])
 d=c.post(f'/api/publicacoes/{fb_erro_id}/remover-republicar',headers=h,json={})
 assert d.status_code==502 and 'NÃO republicei' in d.json()['detail']
 assert len([x for x in chamadas if x[1]=='222/photos'])==antes
 itens={x['id']:x for x in c.get('/api/publicacoes',headers=h).json()['items']}
 assert itens[fb_erro_id]['grupo']=='enviados'
 assert any('erro ao remover Facebook' in (x['action']) for x in itens[fb_erro_id]['log'])
 # Instagram sem modo: não finge apagar, pede um dos dois caminhos
 d=c.post(f'/api/publicacoes/{ig_id}/remover-republicar',headers=h,json={})
 assert d.status_code==400 and 'não apaga' in d.json()['detail']
 assert not any(x[0]=='DELETE' and x[1]=='ig_antigo' for x in chamadas)
 # Instagram republicar já: nova enviada, antiga continua (arquivar depois no app)
 d=c.post(f'/api/publicacoes/{ig_id}/remover-republicar',headers=h,json={'modo':'republicar-agora'})
 assert d.status_code==200,d.text;j=d.json()
 assert j['ok'] is True and j['removida'] is False and j['external_id']=='ig_novo288'
 assert 'arquive/apague no app' in j['mensagem']
 assert j['item_antigo']['grupo']=='enviados' and j['item_novo']['grupo']=='enviados'
 # Instagram confirmou arquivou: antiga sai de Enviados, histórico/log guardados
 d=c.post(f'/api/publicacoes/{ig_id}/remover-republicar',headers=h,json={'modo':'confirmou-arquivou'})
 assert d.status_code==200,d.text;j=d.json()
 assert j['ok'] is True and j['item_antigo']['status']=='removida e republicada'
 itens={x['id']:x for x in c.get('/api/publicacoes',headers=h).json()['items']}
 assert any('arquivada pelo vendedor' in x['action'] for x in itens[ig_id]['log'])

def test_289_whatsapp_desligado_killswitch(monkeypatch):
 # Seguranca 28/12: WhatsApp automatico DESLIGADO (kill-switch fixo).
 # Fila WhatsApp pausada/manual sem apagar; FB/IG oficiais intactos.
 import app.main as main
 from datetime import datetime,timedelta,timezone
 assert main.WHATSAPP_AUTOMATICO is False
 saude=c.get('/health').json()
 assert saude['versao']=='2.9.0' and saude['whatsapp_automatico'] is False
 assert 'desconectado por segurança' in saude['whatsapp_status']
 html=c.get('/').text
 for m in ['WhatsApp desconectado por segurança','(manual)','compartilhe manualmente']:
  assert m in html,m
 for k in list(main.attempts):
  if k.startswith('cadastro:'):main.attempts[k]=[]
 r=c.post('/api/cadastro',json={'nome':'Teste','empresa':'Loja Whats 289','email':'whats289@example.com',
  'whatsapp':'(99) 97777-6289','senha':'senha123','repita_senha':'senha123','desejo':'whats'})
 assert r.status_code==201,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 o=c.post('/api/ofertas',headers=h,json={'title':'Produto Whats 289','marketplace':'Mercado Livre',
  'price':99.9,'old_price':199.9,'image_url':'https://example.com/p289.jpg',
  'affiliate_url':'https://meli.la/whats289','commission_rate':10})
 assert o.status_code==201,o.text;oid=o.json()['id']
 # conectar WhatsApp (token/QR/bot) recusado, nada salvo como conectado
 r=c.put('/api/redes-sociais',headers=h,json={'platform':'WhatsApp Business','handle':'x','credentials':'token-qualquer','consent':1})
 assert r.status_code==400 and 'desconectado por segurança' in r.json()['detail']
 redes=c.get('/api/redes-sociais',headers=h).json()
 wa=[x for x in redes['items'] if x['platform']=='WhatsApp Business'][0]
 assert wa['semaforo']=='vermelho' and wa['whatsapp_automatico'] is False
 assert 'desconectado por segurança' in wa['status'] and wa['credenciais_salvas'] is False
 assert redes['whatsapp']['automatico'] is False
 # divulgar TODOS com WhatsApp: entra manual assistida/falta compartilhar, share wa.me mantido
 d=c.post('/api/publicacoes/divulgar-todos',headers=h,json={'channels':['WhatsApp Business'],'channel':'WhatsApp Business','horario_automatico':1})
 assert d.status_code==201,d.text;j=d.json()
 assert j['criadas']==1 and j['whatsapp']['automatico'] is False
 item=j['items'][0]
 assert item['status']=='manual assistida' and item['grupo']=='falta_compartilhar' and item['foi'] is False
 assert item['share_url'].startswith('https://wa.me/?text=')
 assert 'desconectado por segurança' in item['resultado']
 assert j['paginas'][0]['rede_conectada'] is False
 assert 'desconectado por segurança' in j['paginas'][0]['whatsapp_status']
 pid=item['id']
 # publicar-agora WhatsApp recusado; aprovar mantem manual (nunca agenda/envia)
 r=c.post(f'/api/publicacoes/{pid}/acao',headers=h,json={'acao':'publicar-agora'})
 assert r.status_code==400 and 'desconectado por segurança' in r.json()['detail']
 r=c.post(f'/api/publicacoes/{pid}/acao',headers=h,json={'acao':'aprovar'})
 assert r.status_code==200 and r.json()['status']=='manual assistida' and r.json()['grupo']=='falta_compartilhar'
 # item WhatsApp antigo agendado/vencido (fila existente): nao apaga, vira falta compartilhar
 with main.Session() as s:
  tid=s.query(main.Offer).get(oid).tenant_id
  antigo=main.Publication(tenant_id=tid,offer_id=oid,channel='WhatsApp Business',title='Produto Whats 289',
   content='antigo',status='agendada',scheduled_at=datetime.now(timezone.utc)-timedelta(hours=2),
   dedupe_key='whats289-antigo')
  # mesmo com SocialAccount WhatsApp 'conectado' legado, nao vira automatico
  s.add(main.SocialAccount(tenant_id=tid,platform='WhatsApp Business',status='conectado',credentials_enc='x'))
  s.add(antigo);s.commit();antigo_id=antigo.id
 pubs=c.get('/api/publicacoes',headers=h).json()
 assert pubs['whatsapp']['automatico'] is False
 velho=[x for x in pubs['items'] if x['id']==antigo_id][0]
 assert velho['grupo']=='falta_compartilhar' and velho['foi'] is False and velho['meta_conectado'] is False
 assert pubs['resumo']['na_fila']==0 and pubs['resumo']['falta_compartilhar']>=2
 # piloto: WhatsApp removido dos canais e nao gera fila WhatsApp
 c.put('/api/piloto-automatico',headers=h,json={'enabled':1,'paused':0,'marketplaces':[],'categories':[],
  'channels':['WhatsApp Business'],'min_commission':0,'per_day':3,'times':['09:00'],
  'interval_minutes':180,'budget_limit':0,'approval':'automatica'})
 piloto=c.get('/api/piloto-automatico',headers=h).json()
 assert piloto['channels']==[] and piloto['whatsapp']['automatico'] is False
 antes=len(c.get('/api/publicacoes',headers=h).json()['items'])
 d=c.post('/api/piloto-automatico/executar',headers=h,json={}).json()
 assert d['criadas']==0 and 'desconectado por segurança' in d['motivo']
 assert len(c.get('/api/publicacoes',headers=h).json()['items'])==antes
 # Facebook/Instagram oficiais NAO mexidos: conectar/testar continua igual
 from fastapi import HTTPException as _HE
 c.put('/api/redes-sociais/meta',headers=h,json={'page_id':'289','page_name':'Ideia Shop',
  'handle':'@conexcell_cx','page_access_token':'PAGE-TOKEN-289'})
 def graph(method,path,token,params=None):
  if method=='GET' and path=='289':
   return {'id':'289','name':'Ideia Shop','instagram_business_account':{'id':'389','username':'conexcell_cx'}}
  raise AssertionError((method,path))
 monkeypatch.setattr(main,'_meta_graph',graph)
 r=c.post('/api/redes-sociais/meta/testar',headers=h,json={})
 assert r.status_code==200,r.text
 redes=c.get('/api/redes-sociais',headers=h).json()
 fb=[x for x in redes['items'] if x['platform']=='Facebook'][0]
 assert fb['status']=='conectado' and fb['semaforo']=='verde'


def test_290_padrao_oficial_somente_mercado_livre(monkeypatch):
 # 2.9.0: padrao da referencia SOMENTE Mercado Livre; Facebook com
 # botao azul + link na legenda; feed IG com faixa amarela; Story/
 # vitrine/cartao com botao azul; demais
 # marketplaces com a arte anterior.
 import app.main as main, io
 from PIL import Image
 from urllib.parse import quote
 assert c.get('/health').json()['versao']=='2.9.0'
 html=c.get('/').text
 for m in ['CLIQUE AQUI','E COMPRE NO MERCADO LIVRE','Baixar Story 9:16','Copiar link da figurinha','CLIQUE NO LINK ABAIXO']:
  assert m in html,m
 for k in list(main.attempts):
  if k.startswith('cadastro:'):main.attempts[k]=[]
 r=c.post('/api/cadastro',json={'nome':'Teste','empresa':'Loja Padrao ML 290','email':'padrao290@example.com',
  'whatsapp':'(99) 97777-6290','senha':'senha123','repita_senha':'senha123','desejo':'padrao ml'})
 assert r.status_code==201,r.text
 h={'Authorization':'Bearer '+r.json()['token']}
 ml=c.post('/api/ofertas',headers=h,json={'title':'Kit Caipirinha Profissional 7 Pecas Inox Coqueteleira 750 Ml',
  'marketplace':'Mercado Livre','price':71.01,'old_price':78.0,'image_url':'https://example.com/kit.jpg',
  'affiliate_url':'https://meli.la/padrao290','commission_rate':22})
 assert ml.status_code==201,ml.text;oid=ml.json()['id']
 sh=c.post('/api/ofertas',headers=h,json={'title':'Produto Shopee Padrao','marketplace':'Shopee',
  'price':50,'old_price':100,'image_url':'https://example.com/shopee.jpg',
  'affiliate_url':'https://shopee.com.br/produto290','commission_rate':5})
 assert sh.status_code==201,sh.text;sid=sh.json()['id']
 monkeypatch.setattr(main,'_arte_baixar_foto',lambda url:Image.new('RGB',(900,700),(240,240,240)))
 def arte(oferta_id,canal,formato='feed'):
  resp=c.get(f'/api/arte-publicacao/{oferta_id}.jpg',params={'canal':canal,'formato':formato})
  assert resp.status_code==200,resp.text
  return Image.open(io.BytesIO(resp.content))
 def azul(px):return px[2]>170 and px[0]<80 and px[1]<140
 vitrine=arte(oid,'Vitrine');assert vitrine.size==(1080,1080)
 px=vitrine.getpixel((1070,10));assert px[0]>245 and px[1]>220 and px[2]<25  # topo amarelo ML
 assert azul(vitrine.getpixel((120,930)))  # tarja CLIQUE AQUI clicavel
 face=arte(oid,'Facebook');assert face.size==(1080,1080)
 px=face.getpixel((1070,10));assert px[0]>245 and px[1]>220 and px[2]<25
 assert azul(face.getpixel((120,930)))  # Facebook com botao azul da 1a referencia
 insta=arte(oid,'Instagram');assert not azul(insta.getpixel((120,930)))  # feed IG com faixa amarela, sem botao azul
 px=insta.getpixel((120,930));assert px[0]>245 and px[1]>220 and px[2]<25  # faixa amarela CLIQUE NO LINK ABAIXO
 story=arte(oid,'Story','story');assert story.size==(1080,1920)
 assert azul(story.getpixel((120,1600)))  # tarja para a figurinha
 shopee=arte(sid,'Instagram')
 px=shopee.getpixel((1070,10));assert all(abs(px[i]-(238,77,45)[i])<12 for i in range(3))  # Shopee inalterada
 # pagina publica da oferta: OG com arte nova, imagem e botao -> /ir
 pagina=c.get(f'/oferta/{oid}')
 assert pagina.status_code==200 and 'og:image' in pagina.text and 'arte-publicacao' in pagina.text
 assert f'href="/ir/{oid}?origem=oferta-publica"' in pagina.text
 assert 'CLIQUE AQUI' in pagina.text and 'Publicidade de afiliado' in pagina.text
 assert 'meli.la/padrao290' not in pagina.text  # afiliado so via /ir
 red=c.get(f'/ir/{oid}?origem=Facebook',follow_redirects=False)
 assert red.status_code in (302,307) and red.headers['location']=='https://meli.la/padrao290'
 # legenda Facebook ML: link clicavel no inicio; Instagram: link na bio
 with main.Session() as ss:
  oferta=ss.query(main.Offer).get(oid)
  pub_fb=main.Publication(tenant_id=oferta.tenant_id,offer_id=oid,channel='Facebook',title=oferta.title,content='',status='agendada',dedupe_key='padrao290-fb')
  pub_ig=main.Publication(tenant_id=oferta.tenant_id,offer_id=oid,channel='Instagram',title=oferta.title,content='',status='agendada',dedupe_key='padrao290-ig')
  pub_wa=main.Publication(tenant_id=oferta.tenant_id,offer_id=oid,channel='WhatsApp Business',title=oferta.title,content='oferta',status='manual assistida',dedupe_key='padrao290-wa')
  pub_tg=main.Publication(tenant_id=oferta.tenant_id,offer_id=oid,channel='Telegram',title=oferta.title,content='oferta',status='manual assistida',dedupe_key='padrao290-tg')
  ss.add_all([pub_fb,pub_ig,pub_wa,pub_tg]);ss.commit()
  legenda_fb=main._meta_caption(pub_fb,oferta)
  assert legenda_fb.startswith('🛒 CLIQUE AQUI E COMPRE NO MERCADO LIVRE: ')
  assert f'/ir/{oid}?origem=Facebook' in legenda_fb.splitlines()[0]
  assert 'CLIQUE NO LINK DA BIO' in main._meta_caption(pub_ig,oferta)
  d_wa=main._pub_dict(pub_wa);d_tg=main._pub_dict(pub_tg)
  assert quote(f'/oferta/{oid}',safe='') in d_wa['share_url'] or f'/oferta/{oid}' in d_wa['share_url']
  assert f'/oferta/{oid}' in d_tg['share_url']
  assert d_wa['story_url'].endswith('formato=story&v=2.9.0')
  assert d_wa['story_link'].endswith(f'/ir/{oid}?origem=instagram-story')
 # vitrine: ML com pagina/arte/story; Shopee sem mudar o destino
 slug=r.json()['slug']
 ofertas={o['id']:o for o in c.get(f'/api/vitrine/{slug}').json()['ofertas']}
 assert ofertas[oid]['offer_path']==f'/oferta/{oid}' and 'formato=story' in ofertas[oid]['story_url']
 assert ofertas[sid]['marketplace']=='Shopee'
