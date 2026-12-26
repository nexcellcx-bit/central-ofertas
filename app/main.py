
"""IDEIA TECNOLOGIA Central de Ofertas etapa1. Integrações só credenciais oficiais, sem simular vendas/comissões."""
import base64,hashlib,hmac,json,os,re,secrets,time,unicodedata
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse,RedirectResponse
from pydantic import BaseModel
from sqlalchemy import Column,DateTime,Float,Integer,String,Text,create_engine,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent; VERSAO="1.0.0"
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'central.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x): DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"): (BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","central_ofertas")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args); Session=sessionmaker(bind=engine); Base=declarative_base()
SECRET=os.environ.get("SECRET_KEY","dev-central-ofertas"); FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
MARKETS=["Mercado Livre","Shopee","Amazon","Magazine Luiza","AliExpress","SHEIN","Casas Bahia","KaBuM!","Outro"]
def now(): return datetime.now(timezone.utc)
def hp(p):
 s=secrets.token_hex(16); return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex()
def cp(p,h):
 try:s,x=h.split("$");return hmac.compare_digest(x,hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex())
 except:return False
def slugify(s):
 s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower();return re.sub(r"[^a-z0-9]+","-",s).strip("-") or "loja"
class User(Base):
 __tablename__="users";id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");slug=Column(String(100),unique=True);password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);plan=Column(String(30),default="gratuito");theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);created_at=Column(DateTime(timezone=True),default=now)
class Offer(Base):
 __tablename__="offers";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);title=Column(String(240));description=Column(Text,default="");category=Column(String(100),default="Geral");marketplace=Column(String(80));price=Column(Float);old_price=Column(Float,default=0);freight=Column(Float,default=0);coupon=Column(String(80),default="");image_url=Column(Text,default="");affiliate_url=Column(Text);group_key=Column(String(160),default="",index=True);featured=Column(Integer,default=0);flash=Column(Integer,default=0);active=Column(Integer,default=1);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Click(Base):
 __tablename__="clicks";id=Column(Integer,primary_key=True);offer_id=Column(Integer,index=True);tenant_id=Column(Integer);created_at=Column(DateTime(timezone=True),default=now)
class Alert(Base):
 __tablename__="alerts";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);offer_id=Column(Integer);contact=Column(String(160));target_price=Column(Float);created_at=Column(DateTime(timezone=True),default=now)
class Integration(Base):
 __tablename__="integrations";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);marketplace=Column(String(80));affiliate_id=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(40),default="não conectado")
class Finance(Base):
 __tablename__="finance";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);kind=Column(String(40));marketplace=Column(String(80),default="");description=Column(String(240));amount=Column(Float);status=Column(String(40),default="pendente");source=Column(String(40),default="manual");created_at=Column(DateTime(timezone=True),default=now)
class Idea(Base):
 __tablename__="ideas";id=Column(Integer,primary_key=True);user_id=Column(Integer);tenant_id=Column(Integer);texto=Column(Text);status=Column(String(30),default="pendente");created_at=Column(DateTime(timezone=True),default=now)
class Chat(Base):
 __tablename__="chat";id=Column(Integer,primary_key=True);user_id=Column(Integer);sender=Column(String(20));texto=Column(Text);created_at=Column(DateTime(timezone=True),default=now)
class Setting(Base):
 __tablename__="settings";id=Column(Integer,primary_key=True);key=Column(String(80),unique=True);value=Column(Text,default="")
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
with Session() as s:
 if not s.query(User).filter_by(username="admin").first():s.add(User(username="admin",company="IDEIA TECNOLOGIA",slug="ideia",password_hash=hp(os.environ.get("ADMIN_PASSWORD","admin123")),role="Administrador",tenant_id=0))
 for k,v in [("planos",json.dumps({"gratuito":0,"pro":49.9,"premium":99.9}))]:
  if not s.query(Setting).filter_by(key=k).first():s.add(Setting(key=k,value=v))
 s.commit()
app=FastAPI(title="Central de Ofertas")
def token(u):
 p={"sub":u.username,"role":u.role,"tenant_id":u.tenant_id,"exp":int(time.time())+30*86400};b=base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()
def auth(h):
 if not h or not h.startswith("Bearer "):raise HTTPException(401,"Entre para continuar")
 b,sig=h[7:].split(".",1)
 if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()):raise HTTPException(401,"Sessão inválida")
 p=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
 if p["exp"]<time.time():raise HTTPException(401,"Sessão expirada")
 return p
def tenant(p):return 0 if p["role"]=="Administrador" else p["tenant_id"]
def payload(u):
 demo=bool(u.trial_expires_at and u.trial_expires_at.replace(tzinfo=timezone.utc)>now())
 return {"token":token(u),"usuario":u.username,"empresa":u.company,"slug":u.slug,"role":u.role,"theme":u.theme,"demo":demo,"trial_expires_at":u.trial_expires_at.isoformat() if u.trial_expires_at else None}
class Login(BaseModel):username:str;password:str
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str=""
class OfferIn(BaseModel):title:str;description:str="";category:str="Geral";marketplace:str;price:float;old_price:float=0;freight:float=0;coupon:str="";image_url:str="";affiliate_url:str;group_key:str="";featured:int=0;flash:int=0
class AlertIn(BaseModel):contact:str;target_price:float
class IntegrationIn(BaseModel):marketplace:str;affiliate_id:str="";credentials:str=""
class FinanceIn(BaseModel):kind:str;marketplace:str="";description:str;amount:float;status:str="pendente";source:str="manual"
class IdeaIn(BaseModel):texto:str
class ThemeIn(BaseModel):theme:str
@app.get("/health")
def health():return {"ok":True,"sistema":"IDEIA TECNOLOGIA Central de Ofertas","versao":VERSAO}
@app.get("/")
def home():return FileResponse(BASE/"static/index.html")
@app.post("/api/login")
def login(b:Login):
 with Session() as s:
  u=s.query(User).filter((User.username==b.username.strip().lower())|(User.email==b.username.strip().lower())).first()
  if not u or not cp(b.password,u.password_hash):raise HTTPException(401,"Usuário ou senha incorretos")
  return payload(u)
@app.post("/api/cadastro",status_code=201)
def cadastro(b:Cadastro):
 if b.senha!=b.repita_senha or len(b.senha)<8:raise HTTPException(400,"Senha precisa ter 8+ caracteres e conferir")
 email=b.email.strip().lower()
 with Session() as s:
  if s.query(User).filter((User.username==email)|(User.email==email)).first():raise HTTPException(409,"E-mail já cadastrado")
  slug=slugify(b.empresa);base=slug;i=2
  while s.query(User).filter_by(slug=slug).first():slug=f"{base}-{i}";i+=1
  u=User(username=email,email=email,whatsapp=re.sub(r"\D","",b.whatsapp),company=b.empresa,slug=slug,password_hash=hp(b.senha),trial_expires_at=now()+timedelta(days=14))
  s.add(u);s.flush();u.tenant_id=u.id
  if b.desejo.strip():s.add(Idea(user_id=u.id,tenant_id=u.id,texto=b.desejo.strip()))
  s.commit();return payload(u)
def offer_dict(o,clicks=0):
 disc=round((1-o.price/o.old_price)*100) if o.old_price and o.old_price>o.price else 0
 return {"id":o.id,"title":o.title,"description":o.description,"category":o.category,"marketplace":o.marketplace,"price":o.price,"old_price":o.old_price,"freight":o.freight,"coupon":o.coupon,"image_url":o.image_url,"group_key":o.group_key,"featured":bool(o.featured),"flash":bool(o.flash),"discount":disc,"clicks":clicks,"updated_at":o.updated_at.isoformat() if o.updated_at else None,"affiliate_disclosure":"Link de afiliado: podemos receber comissão, sem custo extra para você."}
@app.get("/api/vitrine/{slug}")
def vitrine(slug:str,q:str="",category:str="",marketplace:str=""):
 with Session() as s:
  u=s.query(User).filter_by(slug=slug).first()
  if not u:raise HTTPException(404,"Loja não encontrada")
  tid=0 if u.role=="Administrador" else u.id
  rows=s.query(Offer).filter_by(tenant_id=tid,active=1).all()
  if q:rows=[o for o in rows if q.lower() in (o.title+" "+o.description).lower()]
  if category:rows=[o for o in rows if o.category==category]
  if marketplace:rows=[o for o in rows if o.marketplace==marketplace]
  return {"loja":u.company,"slug":slug,"theme":u.theme,"categorias":sorted(set(o.category for o in rows)),"marketplaces":MARKETS,"ofertas":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in rows]}
@app.get("/api/comparador/{slug}/{group_key}")
def comparador(slug:str,group_key:str):
 with Session() as s:
  u=s.query(User).filter_by(slug=slug).first();tid=0 if u and u.role=="Administrador" else (u.id if u else -1)
  rows=s.query(Offer).filter_by(tenant_id=tid,group_key=group_key,active=1).order_by(Offer.price).all()
  return {"items":[offer_dict(o) for o in rows],"menor_preco":rows[0].price if rows else None}
@app.get("/ir/{offer_id}")
def ir(offer_id:int):
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id,active=1).first()
  if not o:raise HTTPException(404,"Oferta indisponível")
  s.add(Click(offer_id=o.id,tenant_id=o.tenant_id));s.commit();return RedirectResponse(o.affiliate_url)
@app.post("/api/alerta/{offer_id}",status_code=201)
def alerta(offer_id:int,b:AlertIn):
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id).first()
  if not o:raise HTTPException(404,"Oferta não encontrada")
  s.add(Alert(tenant_id=o.tenant_id,offer_id=o.id,contact=b.contact,target_price=b.target_price));s.commit();return {"ok":True,"aviso":"Alerta guardado. Envio depende de canal configurado pelo lojista."}
@app.get("/api/ofertas")
def ofertas(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in s.query(Offer).filter_by(tenant_id=tenant(p)).all()]}
@app.post("/api/ofertas",status_code=201)
def criar_oferta(b:OfferIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.marketplace not in MARKETS:raise HTTPException(400,"Marketplace inválido")
 if not b.affiliate_url.startswith(("https://","http://")):raise HTTPException(400,"Link afiliado inválido")
 with Session() as s:
  o=Offer(tenant_id=tenant(p),**b.model_dump());o.group_key=o.group_key or slugify(o.title);s.add(o);s.commit();return offer_dict(o)
@app.delete("/api/ofertas/{oid}")
def excluir(oid:int,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  o=s.query(Offer).filter_by(id=oid,tenant_id=tenant(p)).first()
  if not o:raise HTTPException(404,"Não encontrada")
  o.active=0;s.commit();return {"ok":True}
@app.get("/api/integracoes")
def integracoes(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows={r.marketplace:r for r in s.query(Integration).filter_by(tenant_id=tenant(p)).all()}
  return {"items":[{"marketplace":m,"affiliate_id":rows[m].affiliate_id if m in rows else "","status":rows[m].status if m in rows else "não conectado","credenciais_salvas":bool(rows[m].credentials_enc) if m in rows else False} for m in MARKETS]}
@app.put("/api/integracoes")
def salvar_integracao(b:IntegrationIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),marketplace=b.marketplace).first() or Integration(tenant_id=tenant(p),marketplace=b.marketplace)
  r.affiliate_id=b.affiliate_id
  if b.credentials:r.credentials_enc=FERNET.encrypt(b.credentials.encode()).decode()
  r.status="credenciais salvas — aguardando validação oficial" if r.credentials_enc else "link manual"
  s.add(r);s.commit();return {"ok":True,"status":r.status}
@app.get("/api/financeiro")
def financeiro(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=s.query(Finance).filter_by(tenant_id=tenant(p)).all()
  return {"items":[{"id":r.id,"kind":r.kind,"marketplace":r.marketplace,"description":r.description,"amount":r.amount,"status":r.status,"source":r.source} for r in rows],"comissoes_recebidas":sum(r.amount for r in rows if r.kind=="comissao" and r.status=="recebida"),"comissoes_pendentes":sum(r.amount for r in rows if r.kind=="comissao" and r.status=="pendente"),"cliques":s.query(Click).filter_by(tenant_id=tenant(p)).count()}
@app.post("/api/financeiro",status_code=201)
def criar_financeiro(b:FinanceIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=Finance(tenant_id=tenant(p),**b.model_dump());s.add(r);s.commit();return {"id":r.id}
@app.get("/api/planos")
def planos(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first();demo=bool(u and u.trial_expires_at and u.trial_expires_at.replace(tzinfo=timezone.utc)>now() and u.role!="Administrador")
  vals=json.loads(s.query(Setting).filter_by(key="planos").first().value)
  return {"demo":demo,"planos":{k:(None if demo else v) for k,v in vals.items()},"aviso":"Valores aparecem ao concluir o DEMO." if demo else ""}
@app.put("/api/tema")
def tema(b:ThemeIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first();u.theme=b.theme[:30];s.commit();return {"ok":True,"theme":u.theme}
def rafael(texto):
 t=texto.lower()
 if any(x in t for x in ["oferta","produto","cupom","comparador","marketplace","afiliado","clique","comiss","integra","configur","sistema","loja","alerta","preço","preco"]):
  if any(x in t for x in ["mudar","criar","quero","alterar","trocar"]):return "Ideia registrada! Mudança só na sua conta, após autorização do administrador Renilson. Não prometo preço ou prazo.","ideia"
  return "Posso ajudar: cadastre ofertas com link oficial de afiliado, use o comparador pelo mesmo grupo de produto, cupons na vitrine e integrações só com credenciais oficiais. Comissão só é recebida quando confirmada pelo parceiro.","duvida"
 return "Meu atendimento é só sistema, configuração e programação. Encaminhei ao administrador Renilson sem responder outro assunto.","fora"
@app.post("/api/minha-ideia",status_code=201)
def minha_ideia(b:IdeaIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first();resp,tipo=rafael(b.texto)
  idea=None
  if tipo in ("ideia","fora"):idea=Idea(user_id=u.id,tenant_id=tenant(p),texto=b.texto);s.add(idea)
  s.add(Chat(user_id=u.id,sender="cliente",texto=b.texto));s.add(Chat(user_id=u.id,sender="rafael",texto=resp));s.commit();return {"resposta":resp,"tipo":tipo}
@app.get("/api/minha-ideia")
def chat(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first();return {"items":[{"sender":c.sender,"texto":c.texto} for c in s.query(Chat).filter_by(user_id=u.id).all()]}
@app.get("/api-admin/ideias")
def admin_ideias(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só administrador")
 with Session() as s:return {"items":[{"id":i.id,"user_id":i.user_id,"texto":i.texto,"status":i.status} for i in s.query(Idea).all()],"pendentes":s.query(Idea).filter_by(status="pendente").count()}
@app.patch("/api-admin/ideias/{iid}")
def decidir(iid:int,body:dict,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só administrador")
 with Session() as s:
  i=s.query(Idea).filter_by(id=iid).first();i.status=body.get("status","recusada");s.add(Chat(user_id=i.user_id,sender="admin",texto=f"Sua ideia foi {i.status} pelo administrador Renilson."));s.commit();return {"ok":True}
