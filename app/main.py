
"""IDEIA TECNOLOGIA Central de Ofertas etapa1. Integrações só credenciais oficiais, sem simular vendas/comissões."""
import base64,hashlib,hmac,json,math,os,re,secrets,time,unicodedata
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse,RedirectResponse
from pydantic import BaseModel,Field
from sqlalchemy import Column,DateTime,Float,Integer,String,Text,create_engine,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent; VERSAO="1.1.0"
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
 __tablename__="users";id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");slug=Column(String(100),unique=True);password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);plan=Column(String(30),default="gratuito");theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);created_at=Column(DateTime(timezone=True),default=now)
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

# ---------- Entrar com digital / rosto (WebAuthn, padrão DJ/linha PRO) ----------
# A biometria fica só no celular/computador. O servidor guarda apenas a
# chave pública, manda um desafio de uso único e confere a assinatura.
# Cadastro só depois de entrar com a senha (Configurações); depois, na
# tela de login, entra sem senha confirmando no aparelho. A senha continua
# valendo sempre. Trocar a senha invalida a biometria antiga (impressão
# do hash da senha) e cada aparelho pode ser revogado. Sem foto/digital
# guardada e sem padrão de outro dispositivo (só autenticador embutido).
class WebAuthnCredential(Base):
 __tablename__="webauthn_credentials";id=Column(Integer,primary_key=True);username=Column(String(160),index=True,nullable=False);credential_id=Column(String(700),unique=True,index=True,nullable=False);public_key=Column(Text,nullable=False);algorithm=Column(Integer,nullable=False);sign_count=Column(Integer,default=0);transports=Column(String(200),default="");device_name=Column(String(120),default="Este aparelho");rp_id=Column(String(255),index=True,default="");pw_fingerprint=Column(String(64),default="");created_at=Column(DateTime(timezone=True),default=now);last_used_at=Column(DateTime(timezone=True),nullable=True);revoked_at=Column(DateTime(timezone=True),nullable=True)
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
for _ddl in ("ALTER TABLE users ADD COLUMN name VARCHAR(160) DEFAULT ''",):
 try:
  with engine.begin() as _c:_c.execute(text(_ddl))
 except Exception:pass
with Session() as s:
 if not s.query(User).filter_by(username="admin").first():s.add(User(username="admin",company="IDEIA TECNOLOGIA",slug="ideia",password_hash=hp(os.environ.get("ADMIN_PASSWORD","admin123")),role="Administrador",tenant_id=0))
 for k,v in [("planos",json.dumps({"gratuito":0,"pro":49.9,"premium":99.9}))]:
  if not s.query(Setting).filter_by(key=k).first():s.add(Setting(key=k,value=v))
 s.commit()
app=FastAPI(title="Central de Ofertas")
attempts=defaultdict(list)
def _aware(dt):return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
def token(u):
 p={"sub":u.username,"role":u.role,"tenant_id":u.tenant_id,"exp":int(time.time())+30*86400};b=base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()
def auth(h):
 if not h or not h.startswith("Bearer "):raise HTTPException(401,"Entre para continuar")
 b,sig=h[7:].split(".",1)
 if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()):raise HTTPException(401,"Sessão inválida")
 p=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
 if p["exp"]<time.time():raise HTTPException(401,"Sessão expirada. Entre de novo.")
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first()
  if not u or not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  p.update({"uid":u.id,"role":u.role,"tenant_id":u.tenant_id})
 return p
def tenant(p):return 0 if p["role"]=="Administrador" else p["tenant_id"]
def payload(u):
 exp=_aware(u.trial_expires_at) if u.trial_expires_at else None
 demo=bool(exp and exp>now() and u.role!="Administrador")
 return {"token":token(u),"usuario":u.username,"nome":u.name or "","empresa":u.company,"slug":u.slug,"role":u.role,"papel":u.role,"is_admin":u.role=="Administrador","is_cliente":u.role=="Cliente" and bool(u.tenant_id),"email":u.email or "","whatsapp":u.whatsapp or "","tenant_id":u.tenant_id,"theme":u.theme or "","tema":(u.theme or "") if u.role!="Administrador" else "","demo":demo,"teste":demo,"dias_restantes":max(math.ceil((exp-now()).total_seconds()/86400),0) if demo else None,"teste_ate":exp.isoformat() if exp else None,"trial_expires_at":exp.isoformat() if exp else None,"versao":VERSAO}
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
def login(b:Login,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time()
 attempts[ip]=[t for t in attempts[ip] if agora-t<900]
 if len(attempts[ip])>=10:raise HTTPException(429,"Muitas tentativas. Aguarde 15 minutos.")
 with Session() as s:
  ident=b.username.strip().lower()
  u=s.query(User).filter((User.username==ident)|((User.email==ident)&(User.email!=""))).first() if ident else None
  senha_ok=bool(u) and (cp(b.password,u.password_hash) or cp(b.password.strip(),u.password_hash))
  if not u or not senha_ok:
   attempts[ip].append(agora);raise HTTPException(401,"Usuário ou senha incorretos.")
  if not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  return payload(u)
@app.get("/api/me")
def me(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first()
  d=payload(u);d.pop("token",None);return d
@app.post("/api/cadastro",status_code=201)
def cadastro(b:Cadastro,request:Request):
 """NÃO SOU CLIENTE: conta DEMO 14 dias, painel isolado, sem valores
 dos planos durante o teste e sem nenhum acesso de administrador."""
 ip=request.client.host if request.client else "?";agora=time.time();chave="cadastro:"+ip
 attempts[chave]=[t for t in attempts[chave] if agora-t<3600]
 if len(attempts[chave])>=5:raise HTTPException(429,"Muitos cadastros deste aparelho. Aguarde 1 hora.")
 email=b.email.strip().lower()
 if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):raise HTTPException(400,"Digite um e-mail válido.")
 whats=re.sub(r"\D","",b.whatsapp)
 if whats.startswith("55") and len(whats) in (12,13):whats=whats[2:]
 if len(whats) not in (10,11):raise HTTPException(400,"Digite o WhatsApp com DDD, ex.: (99) 99999-9999.")
 if not b.nome.strip() or not b.empresa.strip() or not b.desejo.strip():raise HTTPException(400,"Preencha nome, empresa e o que você deseja no sistema.")
 if b.senha!=b.repita_senha:raise HTTPException(400,"As senhas não conferem. Digite a mesma senha nos dois campos.")
 if len(b.senha)<8 or not any(c.isalpha() for c in b.senha) or not any(c.isdigit() for c in b.senha):raise HTTPException(400,"A senha precisa ter pelo menos 8 caracteres, com letras e números.")
 with Session() as s:
  if s.query(User).filter((User.username==email)|(User.email==email)).first():raise HTTPException(409,"Este e-mail já tem cadastro. Toque em Entrar.")
  if s.query(User).filter_by(whatsapp=whats).first():raise HTTPException(409,"Este WhatsApp já tem cadastro. Toque em Entrar.")
  slug=slugify(b.empresa);base=slug;i=2
  while s.query(User).filter_by(slug=slug).first():slug=f"{base}-{i}";i+=1
  u=User(username=email,name=b.nome.strip(),email=email,whatsapp=whats,company=b.empresa.strip(),slug=slug,password_hash=hp(b.senha),role="Cliente",trial_expires_at=now()+timedelta(days=14))
  s.add(u);s.flush();u.tenant_id=u.id
  s.add(Idea(user_id=u.id,tenant_id=u.id,texto=b.desejo.strip()))
  s.commit();attempts[chave].append(agora);return payload(u)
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

# ---------- Digital / rosto (WebAuthn clonado do DJ, adaptado) ----------
def _b64e(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


_WEBAUTHN_CHALLENGES = {}
_WEBAUTHN_TTL = 5 * 60


class PasskeyLoginIn(BaseModel):
    username: str = Field(max_length=80)


class PasskeyVerifyIn(BaseModel):
    challenge_id: str = Field(max_length=120)
    credential: dict
    device_name: str = Field(default="", max_length=120)


def _webauthn_origin_rp(request):
    host = (request.headers.get("host") or "").strip().lower()
    if not host or "/" in host or " " in host:
        raise HTTPException(400, "Endereço do sistema inválido para a biometria.")
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").split(",")[0].strip().lower()
    rp_id = host.split(":")[0].strip("[]")
    if proto != "https" and rp_id not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(400, "A digital/rosto só funciona no endereço seguro (https) "
                                 "do sistema ou neste computador. Entre com a senha por aqui.")
    return f"{proto}://{host}", rp_id


def _pw_fingerprint(u):
    return hashlib.sha256((u.password_hash or "").encode()).hexdigest()[:32]


def _usuario_ativo(s, username):
    ident=(username or "").strip().lower()
    u=s.query(User).filter((User.username==ident)|((User.email==ident)&(User.email!=""))).first() if ident else None
    if not u or not u.active:
        return None
    return u


def _webauthn_rows(s, u):
    return s.query(WebAuthnCredential).filter_by(
        username=u.username, pw_fingerprint=_pw_fingerprint(u),
        revoked_at=None).order_by(WebAuthnCredential.created_at.desc()).all()


def _webauthn_new_challenge(purpose, username, origin, rp_id):
    now = time.time()
    for k in [k for k, v in _WEBAUTHN_CHALLENGES.items() if v["expires_at"] < now]:
        _WEBAUTHN_CHALLENGES.pop(k, None)
    cid = secrets.token_urlsafe(24)
    challenge = secrets.token_bytes(32)
    _WEBAUTHN_CHALLENGES[cid] = {"challenge": challenge, "purpose": purpose,
        "username": username, "origin": origin, "rp_id": rp_id,
        "expires_at": now + _WEBAUTHN_TTL}
    return cid, challenge


def _webauthn_take_challenge(cid, purpose):
    entry = _WEBAUTHN_CHALLENGES.pop(cid or "", None)
    if entry is None or entry["purpose"] != purpose or entry["expires_at"] < time.time():
        raise HTTPException(400, "O pedido de digital/rosto venceu. Toque de novo para "
                                 "tentar outra vez; a senha continua valendo.")
    return entry


def _cbor_decode(data, offset=0, depth=0):
    """CBOR mínimo (mapas/listas/texto/bytes/números) do WebAuthn."""
    if depth > 12 or offset >= len(data):
        raise ValueError("cbor")
    first = data[offset]; offset += 1
    major, info = first >> 5, first & 31
    if info < 24:
        value = info
    elif info == 24:
        if offset >= len(data): raise ValueError("cbor")
        value = data[offset]; offset += 1
    elif info == 25:
        value = int.from_bytes(data[offset:offset + 2], "big"); offset += 2
    elif info == 26:
        value = int.from_bytes(data[offset:offset + 4], "big"); offset += 4
    elif info == 27:
        value = int.from_bytes(data[offset:offset + 8], "big"); offset += 8
    else:
        raise ValueError("cbor")
    if offset > len(data):
        raise ValueError("cbor")
    if major == 0:
        return value, offset
    if major == 1:
        return -1 - value, offset
    if major in (2, 3):
        end = offset + value
        if end > len(data): raise ValueError("cbor")
        raw = data[offset:end]
        return (raw if major == 2 else raw.decode("utf-8")), end
    if major == 4:
        items = []
        for _ in range(value):
            item, offset = _cbor_decode(data, offset, depth + 1)
            items.append(item)
        return items, offset
    if major == 5:
        items = {}
        for _ in range(value):
            key, offset = _cbor_decode(data, offset, depth + 1)
            item, offset = _cbor_decode(data, offset, depth + 1)
            items[key] = item
        return items, offset
    if major == 7:
        if info == 20: return False, offset
        if info == 21: return True, offset
        if info == 22: return None, offset
    raise ValueError("cbor")


def _webauthn_b64(value):
    if not isinstance(value, str) or len(value) > 200_000:
        raise ValueError("base64")
    return _b64d(value)


def _webauthn_client_data(raw, expected_type, challenge, origin):
    data = json.loads(raw.decode("utf-8"))
    if data.get("type") != expected_type:
        raise ValueError("type")
    if _webauthn_b64(data.get("challenge") or "") != challenge:
        raise ValueError("challenge")
    if data.get("origin") != origin or data.get("crossOrigin") is True:
        raise ValueError("origin")


def _webauthn_parse_auth_data(auth_data, rp_id, require_attested):
    if len(auth_data) < 37:
        raise ValueError("authData")
    if not hmac.compare_digest(auth_data[:32], hashlib.sha256(rp_id.encode()).digest()):
        raise ValueError("rp")
    flags = auth_data[32]
    if not flags & 0x01 or not flags & 0x04:  # presença + verificação da pessoa
        raise ValueError("flags")
    result = {"flags": flags, "sign_count": int.from_bytes(auth_data[33:37], "big")}
    offset = 37
    if flags & 0x40:  # dados da credencial nova
        if len(auth_data) < offset + 18:
            raise ValueError("attested")
        offset += 16
        cred_len = int.from_bytes(auth_data[offset:offset + 2], "big"); offset += 2
        credential_id = auth_data[offset:offset + cred_len]; offset += cred_len
        if len(credential_id) != cred_len or not credential_id:
            raise ValueError("credential")
        cose_key, offset = _cbor_decode(auth_data, offset)
        result["credential_id"] = credential_id
        result["cose_key"] = cose_key
    elif require_attested:
        raise ValueError("attested")
    return result


_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_P256_A = _P256_P - 3
_P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def _p256_add(p1, p2):
    if p1 is None: return p2
    if p2 is None: return p1
    x1, y1 = p1; x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _P256_P == 0:
        return None
    if p1 == p2:
        slope = (3 * x1 * x1 + _P256_A) * pow(2 * y1, -1, _P256_P) % _P256_P
    else:
        slope = (y2 - y1) * pow((x2 - x1) % _P256_P, -1, _P256_P) % _P256_P
    x3 = (slope * slope - x1 - x2) % _P256_P
    return x3, (slope * (x1 - x3) - y1) % _P256_P


def _p256_mul(scalar, point):
    result = None
    addend = point
    while scalar:
        if scalar & 1:
            result = _p256_add(result, addend)
        addend = _p256_add(addend, addend)
        scalar >>= 1
    return result


def _ecdsa_p256_verify(public, message, signature):
    try:
        x = int.from_bytes(_webauthn_b64(public["x"]), "big")
        y = int.from_bytes(_webauthn_b64(public["y"]), "big")
        if not (0 < x < _P256_P and 0 < y < _P256_P):
            return False
        if (y * y - (x * x * x + _P256_A * x + _P256_B)) % _P256_P:
            return False
        if len(signature) < 8 or signature[0] != 0x30:
            return False
        pos = 2
        if signature[1] & 0x80:
            pos += signature[1] & 0x7F
        values = []
        for _ in range(2):
            if signature[pos] != 0x02:
                return False
            size = signature[pos + 1]
            values.append(int.from_bytes(signature[pos + 2:pos + 2 + size], "big"))
            pos += 2 + size
        r, s = values
        if not (1 <= r < _P256_N and 1 <= s < _P256_N):
            return False
        digest = int.from_bytes(hashlib.sha256(message).digest(), "big")
        w = pow(s, -1, _P256_N)
        point = _p256_add(_p256_mul(digest * w % _P256_N, _P256_G),
                          _p256_mul(r * w % _P256_N, (x, y)))
        return point is not None and point[0] % _P256_N == r
    except Exception:
        return False


def _rsa_verify(public, message, signature):
    try:
        modulus = int.from_bytes(_webauthn_b64(public["n"]), "big")
        exponent = int.from_bytes(_webauthn_b64(public["e"]), "big")
        size = (modulus.bit_length() + 7) // 8
        if size < 256 or exponent < 3 or len(signature) != size:
            return False
        encoded = pow(int.from_bytes(signature, "big"), exponent, modulus).to_bytes(size, "big")
        digest_info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(message).digest()
        expected = b"\x00\x01" + b"\xff" * (size - len(digest_info) - 3) + b"\x00" + digest_info
        return hmac.compare_digest(encoded, expected)
    except Exception:
        return False


def _webauthn_public_key(cose_key):
    if not isinstance(cose_key, dict):
        raise ValueError("key")
    algorithm = cose_key.get(3)
    if algorithm == -7:  # ES256, curva P-256
        if cose_key.get(1) != 2 or cose_key.get(-1) != 1:
            raise ValueError("key")
        x, y = cose_key.get(-2), cose_key.get(-3)
        if not isinstance(x, bytes) or not isinstance(y, bytes) or len(x) != 32 or len(y) != 32:
            raise ValueError("key")
        public = {"x": _b64e(x), "y": _b64e(y)}
        xi, yi = int.from_bytes(x, "big"), int.from_bytes(y, "big")
        if (yi * yi - (xi * xi * xi + _P256_A * xi + _P256_B)) % _P256_P:
            raise ValueError("key")
        return algorithm, public
    if algorithm == -257:  # RS256
        n, e = cose_key.get(-1), cose_key.get(-2)
        if cose_key.get(1) != 3 or not isinstance(n, bytes) or not isinstance(e, bytes):
            raise ValueError("key")
        if len(n) < 256 or len(n) > 1024 or not (1 < len(e) <= 8):
            raise ValueError("key")
        return algorithm, {"n": _b64e(n), "e": _b64e(e)}
    raise ValueError("algorithm")


def _webauthn_out(row, rp_id):
    return {"id": row.id, "device_name": row.device_name or "Este aparelho",
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
            "this_address": row.rp_id == rp_id}


@app.get("/api/auth/passkeys")
def list_passkeys(request: Request, authorization: str | None = Header(None)):
    p = auth(authorization)
    _, rp_id = _webauthn_origin_rp(request)
    with Session() as s:
        u = _usuario_ativo(s, p["sub"])
        if not u:
            raise HTTPException(403, "Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
        return {"credentials": [_webauthn_out(r, rp_id) for r in _webauthn_rows(s, u)],
                "message": "A digital e o rosto ficam só no aparelho. Aqui fica só a "
                           "chave pública; a senha continua valendo."}


@app.post("/api/auth/passkeys/register/options")
def passkey_register_options(request: Request, authorization: str | None = Header(None)):
    p = auth(authorization)
    origin, rp_id = _webauthn_origin_rp(request)
    with Session() as s:
        u = _usuario_ativo(s, p["sub"])
        if not u:
            raise HTTPException(403, "Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
        cid, challenge = _webauthn_new_challenge("register", u.username, origin, rp_id)
        user_handle = hashlib.sha256(f"central-ofertas|{u.username}".encode()).digest()
        return {"challenge_id": cid, "publicKey": {
            "challenge": _b64e(challenge),
            "rp": {"id": rp_id, "name": "CENTRAL DE OFERTAS"},
            "user": {"id": _b64e(user_handle), "name": u.username,
                     "displayName": u.company or u.username},
            "pubKeyCredParams": [{"type": "public-key", "alg": -7},
                                 {"type": "public-key", "alg": -257}],
            "timeout": 120000, "attestation": "none",
            # Só o autenticador embutido NESTE aparelho; credencial não
            # descobrível evita passkey sincronizada de outro dispositivo.
            "hints": ["client-device"],
            "authenticatorSelection": {
                "authenticatorAttachment": "platform",
                "residentKey": "discouraged", "requireResidentKey": False,
                "userVerification": "required"},
            "excludeCredentials": [
                {"type": "public-key", "id": r.credential_id,
                 "transports": ["internal"]}
                for r in _webauthn_rows(s, u) if r.rp_id == rp_id],
        }}


@app.post("/api/auth/passkeys/register/verify", status_code=201)
def passkey_register_verify(body: PasskeyVerifyIn, request: Request,
                            authorization: str | None = Header(None)):
    p = auth(authorization)
    origin, rp_id = _webauthn_origin_rp(request)
    entry = _webauthn_take_challenge(body.challenge_id, "register")
    if (entry["username"], entry["origin"], entry["rp_id"]) != (p["sub"], origin, rp_id):
        raise HTTPException(400, "Este pedido de cadastro não confere. Toque em cadastrar de novo.")
    try:
        credential = body.credential or {}
        response = credential.get("response") or {}
        client_data = _webauthn_b64(response.get("clientDataJSON") or "")
        _webauthn_client_data(client_data, "webauthn.create", entry["challenge"], origin)
        attestation, _end = _cbor_decode(_webauthn_b64(response.get("attestationObject") or ""))
        if not isinstance(attestation, dict) or attestation.get("fmt") != "none":
            raise ValueError("attestation")
        parsed = _webauthn_parse_auth_data(attestation.get("authData") or b"", rp_id, True)
        raw_id = _webauthn_b64(credential.get("rawId") or credential.get("id") or "")
        if raw_id != parsed["credential_id"]:
            raise ValueError("credential")
        algorithm, public = _webauthn_public_key(parsed["cose_key"])
    except Exception:
        raise HTTPException(422, "Não consegui cadastrar a digital/rosto deste aparelho. "
                                 "Confira se ele tem digital ou rosto cadastrado e tente "
                                 "de novo; a senha continua valendo.")
    with Session() as s:
        u = _usuario_ativo(s, p["sub"])
        if not u:
            raise HTTPException(403, "Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
        credential_id = _b64e(raw_id)
        row = s.query(WebAuthnCredential).filter_by(credential_id=credential_id).first()
        if row is not None and row.username != u.username:
            raise HTTPException(409, "Este aparelho já está cadastrado para outro login. "
                                     "Entre com a senha ou revogue o cadastro antigo.")
        transports = response.get("transports") or credential.get("transports") or []
        if not isinstance(transports, list):
            transports = []
        if row is None:
            row = WebAuthnCredential(credential_id=credential_id)
            s.add(row)
        row.username = u.username
        row.public_key = json.dumps(public)
        row.algorithm = algorithm
        row.sign_count = parsed["sign_count"]
        row.transports = ",".join(str(t)[:30] for t in transports[:8])
        row.device_name = (body.device_name or "Este aparelho").strip()[:120] or "Este aparelho"
        row.rp_id = rp_id
        row.pw_fingerprint = _pw_fingerprint(u)
        row.revoked_at = None
        s.commit(); s.refresh(row)
        return {"ok": True, "credential": _webauthn_out(row, rp_id),
                "message": "Aparelho cadastrado! Da próxima vez, na tela de login, toque "
                           "em Entrar com digital / rosto, sem senha. A senha continua valendo."}


@app.delete("/api/auth/passkeys/{credential_db_id}")
def revoke_passkey(credential_db_id: int, authorization: str | None = Header(None)):
    p = auth(authorization)
    with Session() as s:
        row = s.get(WebAuthnCredential, credential_db_id)
        if row is None or row.revoked_at is not None or row.username != p["sub"]:
            raise HTTPException(404, "Aparelho não encontrado nesta conta.")
        row.revoked_at = datetime.now(timezone.utc)
        s.commit()
        return {"ok": True, "message": "Aparelho revogado. Ele não entra mais com "
                                       "digital/rosto; a senha continua valendo."}


def _passkey_rate_limit(request):
    ip = request.client.host if request.client else "?"
    now = time.time()
    attempts[ip] = [t for t in attempts[ip] if now - t < 900]
    if len(attempts[ip]) >= 10:
        raise HTTPException(429, "Muitas tentativas. Aguarde 15 minutos ou entre com a senha.")
    return ip


@app.post("/api/auth/passkeys/login/options")
def passkey_login_options(body: PasskeyLoginIn, request: Request):
    _passkey_rate_limit(request)
    origin, rp_id = _webauthn_origin_rp(request)
    with Session() as s:
        u = _usuario_ativo(s, body.username)
        rows = [r for r in _webauthn_rows(s, u) if r.rp_id == rp_id] if u else []
        if not rows:
            raise HTTPException(404, "Nenhum aparelho com digital/rosto cadastrado para este "
                                     "usuário neste endereço. Entre com a senha uma vez e "
                                     "cadastre em Configurações → Digital / rosto neste aparelho.")
        cid, challenge = _webauthn_new_challenge("login", u.username, origin, rp_id)
        return {"challenge_id": cid, "publicKey": {
            "challenge": _b64e(challenge), "rpId": rp_id,
            "timeout": 120000, "userVerification": "required",
            "hints": ["client-device"],
            "allowCredentials": [
                {"type": "public-key", "id": r.credential_id,
                 "transports": ["internal"]} for r in rows],
        }}


@app.post("/api/auth/passkeys/login/verify")
def passkey_login_verify(body: PasskeyVerifyIn, request: Request):
    ip = _passkey_rate_limit(request)
    entry = _webauthn_take_challenge(body.challenge_id, "login")
    origin, rp_id = _webauthn_origin_rp(request)
    if (entry["origin"], entry["rp_id"]) != (origin, rp_id):
        raise HTTPException(400, "Este pedido de entrada não confere. Toque em Entrar com digital / rosto de novo.")
    with Session() as s:
        u = _usuario_ativo(s, entry["username"])
        if not u:
            attempts[ip].append(time.time())
            raise HTTPException(401, "Não consegui confirmar a digital/rosto. Entre com a senha.")
        try:
            credential = body.credential or {}
            response = credential.get("response") or {}
            raw_id = _webauthn_b64(credential.get("rawId") or credential.get("id") or "")
            row = s.query(WebAuthnCredential).filter_by(
                credential_id=_b64e(raw_id), username=u.username,
                pw_fingerprint=_pw_fingerprint(u), rp_id=rp_id,
                revoked_at=None).first()
            if row is None:
                raise ValueError("credential")
            client_data = _webauthn_b64(response.get("clientDataJSON") or "")
            _webauthn_client_data(client_data, "webauthn.get", entry["challenge"], origin)
            auth_data = _webauthn_b64(response.get("authenticatorData") or "")
            parsed = _webauthn_parse_auth_data(auth_data, rp_id, False)
            signature = _webauthn_b64(response.get("signature") or "")
            public = json.loads(row.public_key)
            signed = auth_data + hashlib.sha256(client_data).digest()
            verified = (_ecdsa_p256_verify(public, signed, signature)
                        if row.algorithm == -7 else
                        _rsa_verify(public, signed, signature)
                        if row.algorithm == -257 else False)
            if not verified:
                raise ValueError("signature")
            if parsed["sign_count"] and row.sign_count and parsed["sign_count"] <= row.sign_count:
                raise ValueError("sign_count")
        except HTTPException:
            raise
        except Exception:
            attempts[ip].append(time.time())
            raise HTTPException(401, "Não consegui confirmar a digital/rosto. Tente de novo ou entre com a senha.")
        row.sign_count = max(int(row.sign_count or 0), parsed["sign_count"])
        row.last_used_at = datetime.now(timezone.utc)
        s.commit()
        return payload(u)
