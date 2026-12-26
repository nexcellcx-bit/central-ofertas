import os,sys
os.environ['DATABASE_URL']='sqlite:////tmp/central-test.db'
try:os.remove('/tmp/central-test.db')
except:pass
sys.path.insert(0,os.path.expanduser('~/workspace/central-ofertas'))
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
def test_fluxo():
 assert c.get('/health').json()['ok']
 r=c.post('/api/cadastro',json={'nome':'A','empresa':'Loja A','email':'a@a.com','whatsapp':'99999999999','senha':'senha123','repita_senha':'senha123'});assert r.status_code==201
 h={'Authorization':'Bearer '+r.json()['token']};slug=r.json()['slug']
 assert c.get('/api/planos',headers=h).json()['planos']['pro'] is None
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
 # isolamento
 r2=c.post('/api/cadastro',json={'nome':'B','empresa':'Loja B','email':'b@b.com','whatsapp':'98888888888','senha':'senha123','repita_senha':'senha123'})
 h2={'Authorization':'Bearer '+r2.json()['token']};assert c.get('/api/ofertas',headers=h2).json()['items']==[]
