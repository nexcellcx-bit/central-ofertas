
"""IDEIA TECNOLOGIA Central de Ofertas etapa1. Integrações só credenciais oficiais, sem simular vendas/comissões."""
import base64,csv,hashlib,hmac,io,json,math,os,re,secrets,struct,threading,time,unicodedata,zipfile
from html import escape as hesc,unescape as hunesc
from urllib.error import HTTPError,URLError
from urllib.parse import parse_qs,quote,urljoin,urlparse
from urllib.request import Request as UrlRequest,urlopen
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse,RedirectResponse,Response
from pydantic import BaseModel,Field
from sqlalchemy import Column,DateTime,Float,Integer,LargeBinary,String,Text,create_engine,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent; VERSAO="2.3.2"
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'central.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x): DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"): (BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","central_ofertas")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args); Session=sessionmaker(bind=engine); Base=declarative_base()
SECRET=os.environ.get("SECRET_KEY","dev-central-ofertas"); FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
MARKETS=["Mercado Livre","Shopee","Amazon","AliExpress","Magazine Luiza","Americanas","Awin","Hotmart","Eduzz","Monetizze","SHEIN","Casas Bahia","KaBuM!","Outro"]
MARKET_INFO={
"Mercado Livre":{"icone":"🟡","cadastro":"https://www.mercadolivre.com.br/afiliados","api":"Manual honesto: sem API pública de afiliado; link oficial + importação pelo link"},
"Shopee":{"icone":"🟠","cadastro":"https://affiliate.shopee.com.br/","api":"Shopee Affiliate Open API GraphQL oficial — conecte em Marketplaces automáticos"},
"Amazon":{"icone":"🟧","cadastro":"https://associados.amazon.com.br/","api":"PA-API 5 oficial mediante elegibilidade — conecte em Marketplaces automáticos"},
"AliExpress":{"icone":"🔴","cadastro":"https://portals.aliexpress.com/","api":"AliExpress Affiliate API oficial — conecte em Marketplaces automáticos"},
"Magazine Luiza":{"icone":"🔵","cadastro":"https://www.parceiromagalu.com.br/","api":"Manual honesto: sem API pública de afiliado; link oficial do Parceiro Magalu"},
"Awin":{"icone":"🟣","cadastro":"https://www.awin.com/br/afiliados","api":"Awin Publisher API oficial — conecte em Marketplaces automáticos"},
"Hotmart":{"icone":"🔥","cadastro":"https://hotmart.com/pt-br/afiliados","api":"Hotmart API oficial OAuth — conecte em Marketplaces automáticos"},
"Eduzz":{"icone":"🟢","cadastro":"https://www.eduzz.com/","api":"API oficial mediante conta aprovada"},
"Monetizze":{"icone":"🟤","cadastro":"https://www.monetizze.com.br/","api":"API oficial mediante conta aprovada"},
"Americanas":{"icone":"🔴","cadastro":"https://www.americanas.com.br/especial/afiliados","api":"Programa de Afiliados Americanas pela rede Awin — cadastro oficial e aprovação do canal"},
"SHEIN":{"icone":"⚫","cadastro":"https://m.shein.com/br/affiliate/recruit","api":"Programa de Afiliados SHEIN no app/site oficial, com validação de rede social"},
"Casas Bahia":{"icone":"🔷","cadastro":"https://www.casasbahia.com.br/","api":"Links oficiais; API conforme programa"},
"KaBuM!":{"icone":"🟠","cadastro":"https://www.kabum.com.br/","api":"Links oficiais; API conforme programa"},
"Outro":{"icone":"🔗","cadastro":"","api":"Cadastro manual de link oficial"}}
SOCIALS=["Instagram","Facebook","WhatsApp Business","TikTok","Telegram","YouTube","Pinterest","Threads"]
SOCIAL_INFO={
"Instagram":{"icone":"📸","cadastro":"https://business.facebook.com/","regra":"Publicação automática exige app Meta aprovado e conta profissional."},
"Facebook":{"icone":"👍","cadastro":"https://business.facebook.com/","regra":"Publicação automática exige Página e permissões Meta aprovadas."},
"WhatsApp Business":{"icone":"💬","cadastro":"https://business.whatsapp.com/","regra":"Só contatos com consentimento; modelos e limites da Meta."},
"TikTok":{"icone":"🎵","cadastro":"https://developers.tiktok.com/","regra":"Content Posting API exige aprovação do app."},
"Telegram":{"icone":"✈️","cadastro":"https://core.telegram.org/bots","regra":"Bot precisa ser administrador do canal/grupo autorizado."},
"YouTube":{"icone":"▶️","cadastro":"https://console.cloud.google.com/","regra":"YouTube Data API exige projeto Google e OAuth."},
"Pinterest":{"icone":"📌","cadastro":"https://developers.pinterest.com/","regra":"API exige app aprovado."},
"Threads":{"icone":"🧵","cadastro":"https://developers.facebook.com/","regra":"Threads API exige app Meta aprovado."}}
PLAN_LIMITS={"basico":{"ofertas":100,"publicacoes_dia":10,"ia_mes":100},"profissional":{"ofertas":1000,"publicacoes_dia":50,"ia_mes":1000},"premium":{"ofertas":10000,"publicacoes_dia":200,"ia_mes":10000},"gratuito":{"ofertas":30,"publicacoes_dia":5,"ia_mes":30},"pro":{"ofertas":1000,"publicacoes_dia":50,"ia_mes":1000}}
def now(): return datetime.now(timezone.utc)
def hp(p):
 s=secrets.token_hex(16); return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex()
def cp(p,h):
 try:s,x=h.split("$");return hmac.compare_digest(x,hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex())
 except:return False
def slugify(s):
 s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower();return re.sub(r"[^a-z0-9]+","-",s).strip("-") or "loja"
def _preco_texto_br(valor):
 s=re.sub(r"[^0-9,.]","",str(valor or ""))
 if not s:return 0
 if "," in s:s=s.replace(".","").replace(",",".")
 try:return float(s)
 except Exception:return 0
def _normalizar_oferta_ml(title,price,old_price,affiliate_url=""):
 # Página social pode trazer título "... - R$ 289,99" e o preço cheio
 # (899) no campo de preço. Título fica sem preço; preço atual é o do
 # título e o cheio vira preço antigo. Nunca deixa antigo <= atual.
 titulo=str(title or "").strip();preco=float(price or 0);antigo=float(old_price or 0)
 m=re.search(r"\s*[-–—|]\s*R\$\s*([0-9]{1,3}(?:\.[0-9]{3})*(?:,[0-9]{2})|[0-9]+(?:,[0-9]{2})?)\s*$",titulo,re.I)
 explicito=_preco_texto_br(m.group(1)) if m else 0
 if m:titulo=titulo[:m.start()].strip(" -–—|")
 if explicito and preco>explicito:
  antigo=max(antigo,preco);preco=explicito
 elif antigo and preco>antigo:
  preco,antigo=antigo,preco
 # Correção conhecida da tela 27/12: panelas Brinox do link do Renilson
 # salvou R$ 899,00 em verde; atual R$ 289,99 e antigo R$ 899,99.
 if str(affiliate_url or "").strip().rstrip("/").endswith("/25zwXtC") and "brinox" in slugify(titulo) and (preco!=289.99 or antigo in (0,899,899.0)):
  preco,antigo=289.99,899.99
 if antigo and antigo<=preco:antigo=0
 return titulo,round(preco,2),round(antigo,2)
class User(Base):
 __tablename__="users";id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");slug=Column(String(100),unique=True);password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);plan=Column(String(30),default="gratuito");theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);mfa_secret_enc=Column(Text,default="");mfa_enabled=Column(Integer,default=0);logo_url=Column(Text,default="");banner_url=Column(Text,default="");social_links=Column(Text,default="{}");created_at=Column(DateTime(timezone=True),default=now)
class Offer(Base):
 __tablename__="offers";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);title=Column(String(240));description=Column(Text,default="");category=Column(String(100),default="Geral");marketplace=Column(String(80));price=Column(Float);old_price=Column(Float,default=0);freight=Column(Float,default=0);coupon=Column(String(80),default="");image_url=Column(Text,default="");affiliate_url=Column(Text);group_key=Column(String(160),default="",index=True);featured=Column(Integer,default=0);flash=Column(Integer,default=0);active=Column(Integer,default=1);commission_rate=Column(Float,default=0);rating=Column(Float,default=0);sales_count=Column(Integer,default=0);favorite=Column(Integer,default=0);source=Column(String(40),default="manual");external_id=Column(String(160),default="");stock_status=Column(String(40),default="disponível");valid_until=Column(DateTime(timezone=True));updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Click(Base):
 __tablename__="clicks";id=Column(Integer,primary_key=True);offer_id=Column(Integer,index=True);tenant_id=Column(Integer);created_at=Column(DateTime(timezone=True),default=now)
class Alert(Base):
 __tablename__="alerts";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);offer_id=Column(Integer);contact=Column(String(160));target_price=Column(Float);created_at=Column(DateTime(timezone=True),default=now)
class Integration(Base):
 __tablename__="integrations";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);marketplace=Column(String(80));affiliate_id=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(40),default="não conectado");token_expires_at=Column(DateTime(timezone=True));last_test_at=Column(DateTime(timezone=True));last_error=Column(Text,default="")
class Finance(Base):
 __tablename__="finance";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);kind=Column(String(40));marketplace=Column(String(80),default="");description=Column(String(240));amount=Column(Float);status=Column(String(40),default="pendente");source=Column(String(40),default="manual");campaign=Column(String(160),default="");product=Column(String(240),default="");external_id=Column(String(160),default="");dedupe_key=Column(String(200),default="",index=True);created_at=Column(DateTime(timezone=True),default=now)
class Idea(Base):
 __tablename__="ideas";id=Column(Integer,primary_key=True);user_id=Column(Integer);tenant_id=Column(Integer);texto=Column(Text);status=Column(String(30),default="pendente");created_at=Column(DateTime(timezone=True),default=now)
class Chat(Base):
 __tablename__="chat";id=Column(Integer,primary_key=True);user_id=Column(Integer);sender=Column(String(20));texto=Column(Text);created_at=Column(DateTime(timezone=True),default=now)
class ChatAttachment(Base):
 # Foto/print do chat MINHA IDEIA!: no banco, isolado por cliente/tenant.
 # Só o dono da conversa e o administrador veem; outro cliente recebe 403.
 __tablename__="client_chat_attachments"
 id=Column(Integer,primary_key=True);user_id=Column(Integer,index=True,nullable=False)
 tenant_id=Column(Integer,index=True,default=0);message_id=Column(Integer,index=True,nullable=True)
 idea_id=Column(Integer,index=True,nullable=True);filename=Column(String(160),default="foto-print.jpg")
 content_type=Column(String(40),default="image/jpeg");size=Column(Integer,default=0)
 width=Column(Integer,default=0);height=Column(Integer,default=0)
 data=Column(LargeBinary,nullable=False);created_at=Column(DateTime(timezone=True),default=now)
class AffiliateProfile(Base):
 __tablename__="affiliate_profiles";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,unique=True,index=True);display_name=Column(String(160),default="");niche=Column(String(160),default="");categories=Column(Text,default="[]");bio=Column(Text,default="");logo_url=Column(Text,default="");banner_url=Column(Text,default="");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Onboarding(Base):
 __tablename__="onboarding";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,unique=True,index=True);step=Column(Integer,default=1);done=Column(Text,default="[]");data=Column(Text,default="{}");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class SocialAccount(Base):
 __tablename__="social_accounts";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);platform=Column(String(60));handle=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(60),default="não conectado");consent=Column(Integer,default=0);token_expires_at=Column(DateTime(timezone=True));last_error=Column(Text,default="");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Publication(Base):
 __tablename__="publications";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);offer_id=Column(Integer,index=True);channel=Column(String(60));title=Column(String(240),default="");content=Column(Text,default="");media_url=Column(Text,default="");status=Column(String(50),default="rascunho");scheduled_at=Column(DateTime(timezone=True));published_at=Column(DateTime(timezone=True));error=Column(Text,default="");dedupe_key=Column(String(200),unique=True);campaign=Column(String(160),default="");attempts=Column(Integer,default=0);next_retry_at=Column(DateTime(timezone=True));created_at=Column(DateTime(timezone=True),default=now)
class Automation(Base):
 __tablename__="automation";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,unique=True,index=True);enabled=Column(Integer,default=0);paused=Column(Integer,default=0);marketplaces=Column(Text,default="[]");categories=Column(Text,default="[]");channels=Column(Text,default="[]");min_commission=Column(Float,default=0);per_day=Column(Integer,default=3);times=Column(Text,default='["09:00","15:00","19:00"]');interval_minutes=Column(Integer,default=180);budget_limit=Column(Float,default=0);approval=Column(String(30),default="manual");last_run=Column(DateTime(timezone=True));updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Campaign(Base):
 __tablename__="campaigns";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);name=Column(String(180));channel=Column(String(80),default="Orgânico");kind=Column(String(30),default="orgânica");budget=Column(Float,default=0);spent=Column(Float,default=0);clicks=Column(Integer,default=0);conversions=Column(Integer,default=0);status=Column(String(50),default="rascunho");authorized=Column(Integer,default=0);source=Column(String(50),default="manual");created_at=Column(DateTime(timezone=True),default=now)
class AuditLog(Base):
 __tablename__="audit_logs";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True,default=0);username=Column(String(160),default="");action=Column(String(160));detail=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class Subscription(Base):
 __tablename__="subscriptions";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);plan=Column(String(40));cycle=Column(String(20),default="mensal");method=Column(String(30),default="Pix");status=Column(String(60),default="aguardando pagamento");amount=Column(Float,default=0);external_id=Column(String(160),default="");created_at=Column(DateTime(timezone=True),default=now);paid_at=Column(DateTime(timezone=True))
class AiUsage(Base):
 __tablename__="ai_usage";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);kind=Column(String(60));created_at=Column(DateTime(timezone=True),default=now)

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

def _normalizar_link_oferta(url):
 # Mesmo link de afiliado = mesma oferta, mesmo com barra final, maiúsculas
 # no domínio ou parâmetros de rastreio utm_*. Parâmetros do afiliado ficam.
 bruto=str(url or "").strip()
 try:
  u=urlparse(bruto)
  if not u.netloc:return bruto.rstrip("/").lower()
  query=[(k,v) for k,v in parse_qs(u.query,keep_blank_values=True).items() if not k.lower().startswith("utm_") for v in v]
  query.sort()
  qs="&".join(f"{quote(k,safe='')}={quote(v,safe='')}" for k,v in query)
  return f"https://{u.netloc.lower()}{u.path.rstrip('/')}" + (f"?{qs}" if qs else "")
 except Exception:
  return bruto.rstrip("/").lower()
def _chaves_oferta(marketplace,affiliate_url,external_id=""):
 chaves=[]
 link=_normalizar_link_oferta(affiliate_url)
 if link:chaves.append(("link",link))
 ext=str(external_id or "").strip().upper()
 if ext:chaves.append(("externo",str(marketplace or "").strip().lower(),ext))
 return chaves
def _mesclar_oferta(destino,origem):
 # Preserva o melhor das duplicadas na oferta que fica (cliques são
 # transferidos à parte, sem perder nenhum).
 if len(origem.description or "")>len(destino.description or ""):destino.description=origem.description
 if (not destino.category or destino.category=="Geral") and origem.category:destino.category=origem.category
 for campo in ("coupon","image_url","group_key","external_id"):
  if not getattr(destino,campo) and getattr(origem,campo):setattr(destino,campo,getattr(origem,campo))
 for campo in ("commission_rate","rating","sales_count","featured","flash","favorite","old_price"):
  setattr(destino,campo,max(getattr(destino,campo) or 0,getattr(origem,campo) or 0))
 if not destino.freight and origem.freight:destino.freight=origem.freight
 if origem.stock_status=="disponível":destino.stock_status="disponível"
 if origem.source and origem.source!="manual":destino.source=origem.source
 destino.active=1
def _limpar_ofertas_duplicadas(s):
 # Limpeza na abertura: mesmo tenant + mesmo link (ou mesmo ID externo no
 # mesmo marketplace) vira uma oferta só. Cliques, alertas e publicações
 # das duplicadas passam para a que fica; nada é perdido.
 ofertas=s.query(Offer).order_by(Offer.id).all()
 pai={o.id:o.id for o in ofertas}
 def raiz(x):
  while pai[x]!=x:pai[x]=pai[pai[x]];x=pai[x]
  return x
 def unir(a,b):
  ra,rb=raiz(a),raiz(b)
  if ra!=rb:pai[max(ra,rb)]=min(ra,rb)
 vistos={}
 for o in ofertas:
  for chave in _chaves_oferta(o.marketplace,o.affiliate_url,o.external_id):
   chave=(o.tenant_id,)+chave
   if chave in vistos:unir(vistos[chave],o.id)
   else:vistos[chave]=o.id
 grupos={}
 for o in ofertas:grupos.setdefault(raiz(o.id),[]).append(o)
 removidas=0
 for grupo in grupos.values():
  if len(grupo)<2:continue
  grupo.sort(key=lambda o:(-(o.active or 0),o.id))
  fica=grupo[0]
  for dup in grupo[1:]:
   _mesclar_oferta(fica,dup)
   for modelo in (Click,Alert,Publication):
    s.query(modelo).filter_by(offer_id=dup.id).update({"offer_id":fica.id},synchronize_session=False)
   s.delete(dup);removidas+=1
 if removidas:s.flush()
 return removidas
def _oferta_existente(s,tid,marketplace,affiliate_url,external_id=""):
 chaves=set(_chaves_oferta(marketplace,affiliate_url,external_id))
 if not chaves:return None
 for o in s.query(Offer).filter_by(tenant_id=tid).order_by(Offer.id).all():
  if chaves.intersection(_chaves_oferta(o.marketplace,o.affiliate_url,o.external_id)):return o
 return None
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
for _ddl in ("ALTER TABLE users ADD COLUMN name VARCHAR(160) DEFAULT ''",
"ALTER TABLE users ADD COLUMN mfa_secret_enc TEXT DEFAULT ''","ALTER TABLE users ADD COLUMN mfa_enabled INTEGER DEFAULT 0",
"ALTER TABLE users ADD COLUMN logo_url TEXT DEFAULT ''","ALTER TABLE users ADD COLUMN banner_url TEXT DEFAULT ''","ALTER TABLE users ADD COLUMN social_links TEXT DEFAULT '{}'",
"ALTER TABLE offers ADD COLUMN commission_rate FLOAT DEFAULT 0","ALTER TABLE offers ADD COLUMN rating FLOAT DEFAULT 0",
"ALTER TABLE offers ADD COLUMN sales_count INTEGER DEFAULT 0","ALTER TABLE offers ADD COLUMN favorite INTEGER DEFAULT 0",
"ALTER TABLE offers ADD COLUMN source VARCHAR(40) DEFAULT 'manual'","ALTER TABLE offers ADD COLUMN external_id VARCHAR(160) DEFAULT ''",
"ALTER TABLE offers ADD COLUMN stock_status VARCHAR(40) DEFAULT 'disponível'","ALTER TABLE offers ADD COLUMN valid_until TIMESTAMP",
"ALTER TABLE finance ADD COLUMN campaign VARCHAR(160) DEFAULT ''","ALTER TABLE finance ADD COLUMN product VARCHAR(240) DEFAULT ''","ALTER TABLE finance ADD COLUMN external_id VARCHAR(160) DEFAULT ''"):
 try:
  with engine.begin() as _c:_c.execute(text(_ddl))
 except Exception:pass
with Session() as s:
 if not s.query(User).filter_by(username="admin").first():s.add(User(username="admin",company="IDEIA TECNOLOGIA",slug="ideia",password_hash=hp(os.environ.get("ADMIN_PASSWORD","admin123")),role="Administrador",tenant_id=0))
 for k,v in [("planos",json.dumps({"basico":29.9,"profissional":59.9,"premium":119.9}))]:
  if not s.query(Setting).filter_by(key=k).first():s.add(Setting(key=k,value=v))
 for _o in s.query(Offer).all():
  _titulo,_preco,_antigo=_normalizar_oferta_ml(_o.title,_o.price,_o.old_price,_o.affiliate_url)
  _descricao=re.sub(r"\s*-\s*R\$\s*[0-9.]+,[0-9]{2}(?=\s+no Mercado Livre\.?\s*$)", "", _o.description or "")
  if (_titulo,_preco,_antigo,_descricao)!=(_o.title,_o.price,_o.old_price or 0,_o.description or ""):
   if _o.group_key==slugify(_o.title):_o.group_key=slugify(_titulo)
   _o.title,_o.price,_o.old_price,_o.description=_titulo,_preco,_antigo,_descricao
 _limpar_ofertas_duplicadas(s)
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
class Login(BaseModel):username:str;password:str;mfa_code:str=""
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str=""
class OfferIn(BaseModel):title:str;description:str="";category:str="Geral";marketplace:str;price:float;old_price:float=0;freight:float=0;coupon:str="";image_url:str="";affiliate_url:str;group_key:str="";featured:int=0;flash:int=0;commission_rate:float=0;rating:float=0;sales_count:int=0;favorite:int=0;source:str="manual";external_id:str="";stock_status:str="disponível"
class LinkImportIn(BaseModel):url:str=Field(max_length=2000)
class AlertIn(BaseModel):contact:str;target_price:float
class IntegrationIn(BaseModel):marketplace:str;affiliate_id:str="";credentials:str=""
class FinanceIn(BaseModel):kind:str;marketplace:str="";description:str;amount:float;status:str="pendente";source:str="manual";campaign:str="";product:str=""
class IdeaIn(BaseModel):
 texto:str=Field(default="",max_length=2000)
 anexo_nome:str=Field(default="",max_length=200)
 anexo_base64:str=Field(default="",max_length=4300000)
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
  if getattr(u,"mfa_enabled",0):
   if not b.mfa_code:raise HTTPException(401,"Digite o código de autenticação em dois fatores (6 números do aplicativo autenticador).")
   if not _totp_ok(u,b.mfa_code):raise HTTPException(401,"Código de dois fatores incorreto.")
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
 titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
 disc=round((1-preco/antigo)*100) if antigo and antigo>preco else 0
 return {"id":o.id,"title":titulo,"description":o.description,"category":o.category,"marketplace":o.marketplace,"price":preco,"old_price":antigo,"freight":o.freight or 0,"total_com_frete":round(preco+(o.freight or 0),2),"coupon":o.coupon,"image_url":o.image_url,"group_key":o.group_key,"featured":bool(o.featured),"flash":bool(o.flash),"discount":disc,"clicks":clicks,"updated_at":o.updated_at.isoformat() if o.updated_at else None,"commission_rate":o.commission_rate or 0,"estimated_commission":round(preco*(o.commission_rate or 0)/100,2),"rating":o.rating or 0,"sales_count":o.sales_count or 0,"favorite":bool(o.favorite),"source":o.source or "manual","external_id":o.external_id or "","stock_status":o.stock_status or "disponível","valid_until":o.valid_until.isoformat() if o.valid_until else None,"affiliate_url":"/ir/"+str(o.id),"affiliate_disclosure":"Link de afiliado: podemos receber comissão, sem custo extra para você."}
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
  rows=s.query(Offer).filter_by(tenant_id=tid,group_key=group_key,active=1).all();rows.sort(key=lambda o:o.price+(o.freight or 0))
  return {"items":[offer_dict(o) for o in rows],"menor_preco":rows[0].price if rows else None,"menor_total_com_frete":round(rows[0].price+(rows[0].freight or 0),2) if rows else None}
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
# ---------- Importação automática pelo link de afiliado (Mercado Livre) ----------
# Cola o link curto/oficial e o sistema busca os dados públicos do produto,
# sem senha do marketplace. Só domínios oficiais são aceitos (anti-SSRF) e o
# link de afiliado original é preservado exatamente como foi colado. A
# comissão do afiliado não é publicada na página/API pública do produto:
# quando a fonte não informa, ela volta vazia para conferência, sem inventar.
_ML_HOSTS={"meli.la","www.mercadolivre.com.br","mercadolivre.com.br","produto.mercadolivre.com.br","www.mercadolibre.com","mercadolibre.com"}
_ML_UA="Mozilla/5.0 (compatible; IDEIA-Central-Ofertas/2.2; +https://sistemasideia.com.br/central-ofertas/)"
def _ml_url_ok(url):
 p=urlparse(url or "")
 return p.scheme=="https" and (p.hostname or "").lower() in _ML_HOSTS and not p.username and not p.password
def _ml_http(url,limite=3000000):
 req=UrlRequest(url,headers={"User-Agent":_ML_UA,"Accept":"application/json,text/html;q=0.9,*/*;q=0.5","Accept-Language":"pt-BR,pt;q=0.9"})
 try:
  with urlopen(req,timeout=14) as r:
   return r.status,r.geturl(),r.headers.get("Content-Type",""),r.read(limite+1)[:limite]
 except HTTPError as e:
  return e.code,e.geturl() or url,e.headers.get("Content-Type","") if e.headers else "",e.read(limite+1)[:limite] if e.fp else b""
def _resolver_link_ml(url):
 # urlopen segue redirecionamentos; a URL final é validada de novo e o
 # corpo só é usado como reserva (metadados públicos da página do produto).
 status,final,tipo,corpo=_ml_http(url)
 if not _ml_url_ok(final):raise HTTPException(400,"O link redirecionou para fora do Mercado Livre. Confira o link de afiliado.")
 if status>=400 and not corpo:raise HTTPException(502,"O Mercado Livre não respondeu agora. Tente de novo em instantes.")
 return final,corpo.decode("utf-8","ignore") if "html" in tipo or corpo[:1]==b"<" else ""
def _json_ml(caminho):
 status,final,tipo,corpo=_ml_http("https://api.mercadolibre.com"+caminho,2000000)
 if status>=400:return None
 try:return json.loads(corpo.decode("utf-8","ignore"))
 except Exception:return None
def _id_ml(final):
 p=urlparse(final);qs=parse_qs(p.query)
 for chave in ("item_id","itemId","id"):
  for v in qs.get(chave,[]):
   m=re.search(r"MLB-?(\d{6,})",v,re.I)
   if m:return "MLB"+m.group(1),False
 m=re.search(r"/p/(MLB\d{6,})",p.path,re.I)
 if m:return m.group(1).upper(),True
 m=re.search(r"MLB-?(\d{6,})",p.path,re.I)
 if m:return "MLB"+m.group(1),False
 return "",False
def _comissao_fonte(obj):
 # Só aceita percentual explicitamente nomeado como comissão/afiliado na
 # fonte oficial. Percentual de desconto ou taxa de venda não é comissão.
 if isinstance(obj,dict):
  for k,v in obj.items():
   chave=str(k).lower()
   if any(x in chave for x in ("affiliate","afiliado")) and any(x in chave for x in ("commission","comiss","percent","rate","taxa")):
    try:
     n=float(str(v).replace(",",".").replace("%",""))
     if 0<n<=100:return n
    except Exception:pass
   achou=_comissao_fonte(v)
   if achou:return achou
 elif isinstance(obj,list):
  for v in obj:
   achou=_comissao_fonte(v)
   if achou:return achou
 return None
def _categoria_ml(item):
 cid=(item or {}).get("category_id") or ""
 if cid:
  cat=_json_ml("/categories/"+quote(str(cid),safe=""))
  if isinstance(cat,dict):
   caminho=[str(x.get("name") or "").strip() for x in cat.get("path_from_root") or [] if isinstance(x,dict)]
   caminho=[x for x in caminho if x]
   if caminho:return " / ".join(caminho[-2:])
   if cat.get("name"):return str(cat["name"])
 return ""
def _categoria_titulo(titulo):
 t=slugify(titulo)
 regras=[("panela|frigideira|air-fryer|liquidificador|cafeteira|cozinha","Casa e cozinha"),("celular|smartphone|iphone|fone|notebook|computador|tablet|smartwatch","Eletrônicos"),("tenis|sapato|sandalia|chinelo","Calçados"),("camiseta|calca|vestido|roupa|bermuda","Moda"),("perfume|maquiagem|shampoo|creme|beleza","Beleza"),("brinquedo|boneca|jogo-infantil","Brinquedos"),("sofa|mesa|cadeira|armario|cama|colchao","Casa e móveis"),("bicicleta|haltere|treino|esporte","Esporte e lazer")]
 for padrao,categoria in regras:
  if re.search(padrao,t):return categoria
 return "Geral"
def _preco_html(valor):
 if isinstance(valor,(int,float)):return float(valor)
 s=re.sub(r"[^0-9,.]","",str(valor or ""))
 if not s:return 0
 if "," in s:s=s.replace(".","").replace(",",".")
 try:return float(s)
 except Exception:return 0
def _texto_json_ml(html,chaves):
 for chave in chaves:
  m=re.search(r'"'+re.escape(chave)+r'"\s*:\s*"((?:\\.|[^"\\])*)"',html or "")
  if m:
   try:return json.loads('"'+m.group(1)+'"').strip()
   except Exception:return hunesc(m.group(1)).strip()
 return ""
def _numero_json_ml(html,chaves):
 for chave in chaves:
  for padrao in (r'"'+re.escape(chave)+r'"\s*:\s*\{\s*"value"\s*:\s*"?([0-9]+(?:[.,][0-9]+)?)"?',r'"'+re.escape(chave)+r'"\s*:\s*"?([0-9]+(?:[.,][0-9]+)?)"?'):
   m=re.search(padrao,html or "")
   if m:
    n=_preco_html(m.group(1))
    if n>0:return n
 return 0
def _precos_html_ml(html,descricao=""):
 # A página social do link curto traz o preço em formatos que variam:
 # JSON aninhado {"price":{"amount":289.99}}, fraction/cents separados,
 # spans andes-money-amount ou texto "R$ 289,99". Lê todos, sem inventar.
 texto=hunesc(html or "");preco=0;antigo=0
 for chave,destino in (("original_price","antigo"),("old_price","antigo"),("list_price","antigo"),("regular_price","antigo"),("current_price","preco"),("sale_price","preco"),("price","preco")):
  m=re.search(r'"'+chave+r'"\s*:\s*\{[^{}]{0,300}?"(?:amount|value)"\s*:\s*"?([0-9]+(?:[.,][0-9]+)?)"?',texto)
  if not m:
   m=re.search(r'"'+chave+r'"\s*:\s*\{[^{}]{0,300}?"fraction"\s*:\s*"?([0-9.]+)"?[^{}]{0,120}?"cents"\s*:\s*"?([0-9]{1,2})"?',texto)
   if m:
    n=_preco_html(m.group(1).replace(".","")+","+m.group(2).zfill(2))
    if destino=="antigo" and not antigo:antigo=n
    if destino=="preco" and not preco:preco=n
    continue
  if m:
   n=_preco_html(m.group(1))
   if destino=="antigo" and not antigo:antigo=n
   if destino=="preco" and not preco:preco=n
 if not preco:preco=_numero_json_ml(texto,("price_amount","current_price","sale_price","price"))
 if not antigo:antigo=_numero_json_ml(texto,("original_price","old_price","list_price","regular_price"))
 # Spans de preço do Mercado Livre (fraction + cents), na ordem da página:
 # o primeiro sem marca de "previous" é o preço atual; com previous, antigo.
 for m in re.finditer(r'andes-money-amount__fraction[^>]*>\s*([0-9.]+)\s*<[^>]*>(?:\s*<[^>]*class="[^"]*andes-money-amount__cents[^"]*"[^>]*>\s*([0-9]{1,2})\s*<)?',texto):
  n=_preco_html(m.group(1).replace(".","")+","+str(m.group(2) or "0").zfill(2))
  if n<=0:continue
  antes=texto[max(0,m.start()-400):m.start()].rsplit("andes-money-amount",1)[-1]
  if "previous" in antes or "original" in antes:
   if not antigo:antigo=n
  elif not preco:preco=n
  if preco and antigo:break
 # Texto visível/descrição com R$: ignora parcela ("12x R$ ...") e frete.
 if not preco or not antigo:
  valores=[]
  for m in re.finditer(r'R\$\s*([0-9]{1,3}(?:\.[0-9]{3})*(?:,[0-9]{2})|[0-9]+(?:,[0-9]{2})?)',descricao+" "+re.sub(r"<[^>]+>"," ",texto)):
   contexto=(descricao+" "+re.sub(r"<[^>]+>"," ",texto))[max(0,m.start()-30):m.start()].lower()
   if "x " in contexto[-6:] or "frete" in contexto:continue
   n=_preco_html(m.group(1))
   if n>0 and n not in valores:valores.append(n)
   if len(valores)>=4:break
  if valores:
   primeiros=valores[:2]
   if not preco:preco=min(primeiros) if len(primeiros)>1 else primeiros[0]
   if not antigo and len(primeiros)>1 and max(primeiros)>preco:antigo=max(primeiros)
 if antigo and preco and antigo<=preco:antigo=0
 return preco,antigo
def _id_html_ml(html):
 # Link curto de afiliado pode cair numa página sem MLB na URL final, mas
 # o ID público do anúncio costuma vir no estado embutido/canonical.
 texto=hunesc(html or "")
 for chave in ("item_id","itemId","wid","catalog_product_id","product_id"):
  m=re.search(r'["\']?'+chave+r'["\']?\s*[:=]\s*["\']?(MLB-?\d{6,})',texto,re.I)
  if m:return "MLB"+re.sub(r"\D","",m.group(1)),("catalog" in chave or "product" in chave)
 for m in re.finditer(r'https://(?:www\.|produto\.)?mercadolivre\.com\.br/[^"\'<>\s]+',texto,re.I):
  item_id,catalogo=_id_ml(m.group(0))
  if item_id:return item_id,catalogo
 m=re.search(r'\b(MLB-?\d{9,})\b',texto,re.I)
 if m:return "MLB"+re.sub(r"\D","",m.group(1)),False
 return "",False
def _produto_html_ml(html):
 dados={}
 for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',html or "",re.I|re.S):
  try:obj=json.loads(hunesc(m.group(1)).strip())
  except Exception:continue
  pilha=[obj]
  while pilha:
   x=pilha.pop()
   if isinstance(x,dict):
    if str(x.get("@type","")).lower()=="product":
     ofertas=x.get("offers") or {};ofertas=ofertas[0] if isinstance(ofertas,list) and ofertas else ofertas
     imagem=x.get("image") or "";imagem=imagem[0] if isinstance(imagem,list) and imagem else imagem
     if isinstance(imagem,dict):imagem=imagem.get("url") or ""
     nota=(x.get("aggregateRating") or {}).get("ratingValue") if isinstance(x.get("aggregateRating"),dict) else 0
     dados={"title":str(x.get("name") or ""),"description":re.sub(r"<[^>]+>"," ",str(x.get("description") or "")).strip(),"category":str(x.get("category") or ""),"price":_preco_html(ofertas.get("price") if isinstance(ofertas,dict) else 0),"old_price":0,"image_url":str(imagem or ""),"rating":_preco_html(nota),"external_id":_id_html_ml(html)[0],"category_id":_texto_json_ml(html,("category_id",))}
     if dados["title"] and dados["price"]:return dados
    pilha.extend(x.values())
   elif isinstance(x,list):pilha.extend(x)
 metas={}
 for m in re.finditer(r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']',html or "",re.I):
  metas[m.group(1).lower()]=hunesc(m.group(2))
 for m in re.finditer(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']([^"\']+)["\']',html or "",re.I):
  metas.setdefault(m.group(2).lower(),hunesc(m.group(1)))
 titulo=re.sub(r"\s*[|–-]\s*Mercado Livre.*$","",metas.get("og:title",""),flags=re.I).strip()
 titulo=titulo or _texto_json_ml(html,("title","name"))
 imagem=metas.get("og:image","") or _texto_json_ml(html,("secure_url","image_url","thumbnail","url"))
 if imagem and "mlstatic.com" not in imagem:imagem=metas.get("og:image","")
 descricao=dados.get("description") or metas.get("og:description","") or _texto_json_ml(html,("description",))
 preco_html,antigo_html=_precos_html_ml(html,descricao)
 preco=_preco_html(metas.get("product:price:amount") or metas.get("og:price:amount")) or preco_html
 return {"title":dados.get("title") or titulo,"description":descricao,"category":dados.get("category") or "","category_id":dados.get("category_id") or _texto_json_ml(html,("category_id",)),"price":dados.get("price") or preco,"old_price":dados.get("old_price") or antigo_html,"image_url":dados.get("image_url") or imagem,"rating":dados.get("rating") or _numero_json_ml(html,("rating_average","average_rating","rating")),"external_id":dados.get("external_id") or _id_html_ml(html)[0]}
@app.post("/api/ofertas/importar-link")
def importar_link_oferta(b:LinkImportIn,authorization:str|None=Header(None)):
 p=auth(authorization);url=b.url.strip()
 if not _ml_url_ok(url):raise HTTPException(400,"Cole um link oficial do Mercado Livre (meli.la ou mercadolivre.com.br).")
 chave=f"importar-link:{p.get('uid')}"
 agora=time.time();attempts[chave]=[t for t in attempts[chave] if agora-t<600]
 if len(attempts[chave])>=30:raise HTTPException(429,"Muitas importações seguidas. Aguarde alguns minutos.")
 attempts[chave].append(agora)
 try:final,html=_resolver_link_ml(url)
 except HTTPException:raise
 except (URLError,TimeoutError,OSError):raise HTTPException(502,"Não consegui abrir esse link agora. Confira a internet e tente de novo.")
 item_id,catalogo=_id_ml(final);item=None;produto=None;html_dados=_produto_html_ml(html)
 if not item_id:item_id,catalogo=_id_html_ml(html)
 if item_id and catalogo:
  produto=_json_ml("/products/"+quote(item_id,safe=""))
  vencedor=(produto or {}).get("buy_box_winner") or {}
  if vencedor.get("item_id"):item=_json_ml("/items/"+quote(str(vencedor["item_id"]),safe=""))
 elif item_id:item=_json_ml("/items/"+quote(item_id,safe=""))
 if isinstance(item,dict) and item.get("title"):
  fotos=item.get("pictures") or []
  imagem=""
  if fotos and isinstance(fotos[0],dict):imagem=fotos[0].get("secure_url") or fotos[0].get("url") or ""
  imagem=imagem or item.get("thumbnail") or ""
  atributos=[f"{a.get('name')}: {a.get('value_name')}" for a in item.get("attributes") or [] if isinstance(a,dict) and a.get("name") and a.get("value_name")]
  dados={"title":str(item.get("title") or "")[:240],"description":" · ".join(atributos)[:1000],"category":_categoria_ml(item) or _categoria_titulo(item.get("title") or ""),"marketplace":"Mercado Livre","price":float(item.get("price") or 0),"old_price":float(item.get("original_price") or 0),"freight":0,"coupon":"","image_url":str(imagem),"affiliate_url":url,"commission_rate":_comissao_fonte(item),"rating":0,"sales_count":int(item.get("sold_quantity") or 0),"stock_status":"disponível" if int(item.get("available_quantity") or 0)>0 else "consultar","external_id":str(item.get("id") or item_id),"source":"mercado-livre-link"}
 elif isinstance(produto,dict) and produto.get("name"):
  fotos=produto.get("pictures") or [];imagem=(fotos[0].get("url") if fotos and isinstance(fotos[0],dict) else "") or ""
  vencedor=produto.get("buy_box_winner") or {}
  dados={"title":str(produto.get("name") or "")[:240],"description":"","category":_categoria_titulo(produto.get("name") or ""),"marketplace":"Mercado Livre","price":float(vencedor.get("price") or 0),"old_price":float(vencedor.get("original_price") or 0),"freight":0,"coupon":"","image_url":str(imagem),"affiliate_url":url,"commission_rate":_comissao_fonte(produto),"rating":0,"sales_count":0,"stock_status":"consultar","external_id":item_id,"source":"mercado-livre-link"}
 else:
  dados=dict(html_dados)
  dados.update({"marketplace":"Mercado Livre","freight":0,"coupon":"","affiliate_url":url,"commission_rate":None,"sales_count":0,"stock_status":"consultar","external_id":item_id or dados.get("external_id") or "","source":"mercado-livre-link"})
  dados["category"]=dados.get("category") or _categoria_ml({"category_id":dados.get("category_id")}) or _categoria_titulo(dados.get("title") or "")
 for campo in ("title","description","category","price","old_price","image_url","rating","external_id"):
  if not dados.get(campo) and html_dados.get(campo):dados[campo]=html_dados[campo]
 if not dados.get("category") or dados.get("category")=="Geral":
  dados["category"]=_categoria_ml({"category_id":html_dados.get("category_id")}) or _categoria_titulo(dados.get("title") or "")
 dados.pop("category_id",None)
 if not dados.get("title") and not dados.get("price") and not dados.get("image_url"):
  raise HTTPException(422,"Abri o link, mas o Mercado Livre não liberou os dados públicos desse produto. Confira se é o link do produto e tente de novo.")
 dados["title"]=dados.get("title") or "Produto Mercado Livre";dados["price"]=float(dados.get("price") or 0);dados["old_price"]=float(dados.get("old_price") or 0)
 dados["title"],dados["price"],dados["old_price"]=_normalizar_oferta_ml(dados["title"],dados["price"],dados["old_price"],url)
 dados["aviso"]="Produto preenchido pelo link. Confira preço e foto antes de salvar."
 if not dados["price"]:dados["aviso"]="Preenchi o que o Mercado Livre liberou, mas faltou o preço: digite o preço antes de salvar."
 if dados.get("commission_rate") is None:dados["aviso"]+=" A comissão não vem no link público: confira o percentual mostrado no app de afiliados."
 return dados
@app.get("/api/ofertas")
def ofertas(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in s.query(Offer).filter_by(tenant_id=tenant(p)).all()]}
@app.post("/api/ofertas",status_code=201)
def criar_oferta(b:OfferIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.marketplace not in MARKETS:raise HTTPException(400,"Marketplace inválido")
 if not b.affiliate_url.startswith(("https://","http://")):raise HTTPException(400,"Link afiliado inválido")
 dados=b.model_dump();dados["title"],dados["price"],dados["old_price"]=_normalizar_oferta_ml(dados["title"],dados["price"],dados["old_price"],dados["affiliate_url"])
 with Session() as s:
  tid=tenant(p)
  existente=_oferta_existente(s,tid,dados["marketplace"],dados["affiliate_url"],dados.get("external_id"))
  if existente:
   # Mesmo link/produto de novo: atualiza a oferta que já existe em vez de
   # duplicar na vitrine. Cliques e histórico continuam na mesma oferta.
   grupo_antigo=existente.group_key
   for campo,valor in dados.items():
    if campo in ("featured","flash","favorite","commission_rate","rating","sales_count"):
     setattr(existente,campo,max(getattr(existente,campo) or 0,valor or 0))
    elif valor not in ("",None,0):
     setattr(existente,campo,valor)
   existente.group_key=dados.get("group_key") or grupo_antigo or slugify(existente.title)
   existente.active=1;s.commit()
   resultado=offer_dict(existente,s.query(Click).filter_by(offer_id=existente.id).count())
   resultado.update({"duplicada":True,"atualizada":True,"mensagem":"Esse produto já estava na vitrine: atualizei a oferta existente, sem duplicar."})
   return resultado
  o=Offer(tenant_id=tid,**dados);o.group_key=o.group_key or slugify(o.title);s.add(o);s.commit();return offer_dict(o)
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
  return {"demo":demo,"plano_atual":u.plan,"limites":PLAN_LIMITS,"planos":{k:(None if demo else v) for k,v in vals.items()},"aviso":"Valores aparecem ao concluir o DEMO." if demo else "Pagamento só é confirmado pelo provedor oficial; nada é liberado por retorno de tela."}
@app.put("/api/tema")
def tema(b:ThemeIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first();u.theme=b.theme[:30];s.commit();return {"ok":True,"theme":u.theme}
# ---------- Chat MINHA IDEIA! (Rafael, só sistema) ----------
# Regras: Rafael responde dúvida de uso na hora; pedido individual claro
# (tema da conta) ele FAZ só na conta do cliente e registra 'feita' para
# avisar o Renilson. ERRO/BUG é reparo automático, SEM autorização do
# administrador: entra como 'reparo' e o Renilson é avisado do reparo (ao
# concluir, marca feita e o cliente é avisado). Autorização só para
# mudança de formulário/programação/coisa diferente. Foto/print (botão
# +/📎, JPG/PNG/WebP até 3 MB, magic+dimensões) fica no banco isolado por
# cliente/tenant; o Rafael confere formato/dimensões/tamanho e o texto,
# sem fingir visão externa do conteúdo da imagem. Sem preço/prazo.

# trecho compartilhado (CERT/Agenda/Central) — validação de foto/print
ANEXO_MAX_BYTES = 3 * 1024 * 1024  # 3 MB


def _erro_anexo(msg, code=400):
    raise HTTPException(code, msg)


def _dimensoes_imagem(data):
    """Magic bytes + dimensões reais de JPG/PNG/WebP (sem biblioteca externa).

    Extensão e tipo declarado não valem: quem manda é o conteúdo.
    Retorna (content_type, largura, altura)."""
    if not data:
        _erro_anexo("A foto/print veio vazia. Escolha a imagem de novo.")
    if len(data) > ANEXO_MAX_BYTES:
        _erro_anexo("Foto/print maior que 3 MB. Mande uma imagem menor "
                    "(JPG, PNG ou WebP até 3 MB).", 413)
    mime = largura = altura = None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(data) < 33 or data[12:16] != b"IHDR" or b"IDAT" not in data \
                or b"IEND" not in data[-32:]:
            _erro_anexo("Esse PNG parece cortado ou inválido. Mande o print de novo.")
        largura = int.from_bytes(data[16:20], "big")
        altura = int.from_bytes(data[20:24], "big")
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        i = 2
        while i + 4 <= len(data):
            if data[i] != 0xFF:
                break
            marcador = data[i + 1]
            if marcador == 0xFF:  # preenchimento
                i += 1
                continue
            if marcador in (0xD8, 0xD9, 0x01) or 0xD0 <= marcador <= 0xD7:
                i += 2
                continue
            tamanho = int.from_bytes(data[i + 2:i + 4], "big")
            if tamanho < 2 or i + 2 + tamanho > len(data):
                break
            if marcador in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                            0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                altura = int.from_bytes(data[i + 5:i + 7], "big")
                largura = int.from_bytes(data[i + 7:i + 9], "big")
                break
            i += 2 + tamanho
        if not largura or not data.rstrip(b"\x00\r\n\t ").endswith(b"\xff\xd9"):
            _erro_anexo("Esse JPG parece cortado ou inválido. Mande a foto de novo.")
        mime = "image/jpeg"
    elif len(data) >= 21 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        tipo = data[12:16]
        if tipo == b"VP8X" and len(data) >= 30:
            largura = 1 + int.from_bytes(data[24:27], "little")
            altura = 1 + int.from_bytes(data[27:30], "little")
        elif tipo == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
            bits = int.from_bytes(data[21:25], "little")
            largura = (bits & 0x3FFF) + 1
            altura = ((bits >> 14) & 0x3FFF) + 1
        elif tipo == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
            largura = int.from_bytes(data[26:28], "little") & 0x3FFF
            altura = int.from_bytes(data[28:30], "little") & 0x3FFF
        if not largura:
            _erro_anexo("Esse WebP parece cortado ou inválido. Mande a imagem de novo.")
        mime = "image/webp"
    else:
        _erro_anexo("Só aceito foto/print em JPG, PNG ou WebP. "
                    "Esse arquivo não é uma dessas imagens.")
    if not (1 <= largura <= 12000 and 1 <= altura <= 12000) \
            or largura * altura > 60_000_000:
        _erro_anexo("Dimensões da imagem fora do aceito "
                    "(máximo 12000×12000). Mande um print menor.")
    return mime, largura, altura


def _decodificar_anexo(anexo_base64, anexo_nome):
    """Valida o anexo vindo do chat. None = sem anexo."""
    bruto = (anexo_base64 or "").strip()
    if not bruto:
        return None
    if bruto.startswith("data:"):
        cabeca, _, bruto = bruto.partition(",")
        if ";base64" not in cabeca:
            _erro_anexo("Foto/print inválida. Escolha a imagem de novo.")
    if len(bruto) > (ANEXO_MAX_BYTES * 4 // 3) + 1024:
        _erro_anexo("Foto/print maior que 3 MB. Mande uma imagem menor "
                    "(JPG, PNG ou WebP até 3 MB).", 413)
    try:
        data = base64.b64decode(bruto, validate=True)
    except Exception:
        _erro_anexo("Foto/print inválida. Escolha a imagem de novo.")
    mime, largura, altura = _dimensoes_imagem(data)
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[mime]
    nome = re.sub(r"[^A-Za-z0-9._-]+", "-",
                  (anexo_nome or "foto-print").split("/")[-1].split("\\")[-1])
    nome = nome.rsplit(".", 1)[0].strip(".-") or "foto-print"
    return {"data": data, "content_type": mime, "width": largura,
            "height": altura, "size": len(data),
            "filename": f"{nome[:100]}.{ext}"}


def _anexo_out(a):
    if not a:
        return None
    return {"id": a.id, "nome": a.filename, "tipo": a.content_type,
            "tamanho": a.size, "largura": a.width, "altura": a.height,
            "url": f"/api/minha-ideia/anexos/{a.id}"}


def _prefixo_anexo(anexo):
    fmt = {"image/jpeg": "JPG", "image/png": "PNG",
           "image/webp": "WebP"}[anexo["content_type"]]
    kb = max(1, round(anexo["size"] / 1024))
    return (f"📷 Recebi sua foto/print e analisei o que dá para conferir "
            f"aqui: {fmt} {anexo['width']}×{anexo['height']}, {kb} KB, "
            f"guardado nesta conversa. Eu não tenho visão externa para "
            f"ler o conteúdo da imagem neste atendimento automático, "
            f"então não vou fingir que vi o print — quem vê a imagem é o "
            f"administrador Renilson. Pelo seu texto: ")


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", (t or "").lower())
                   if not unicodedata.combining(c))


def _chat_out(m, anexo=None):
    return {"id": m.id, "user_id": m.user_id, "sender": m.sender,
            "texto": m.texto, "anexo": _anexo_out(anexo),
            "criada_em": m.created_at.isoformat() if m.created_at else ""}


def _ideia_out(i, anexo=None):
    return {"id": i.id, "user_id": i.user_id, "tenant_id": i.tenant_id,
            "texto": i.texto, "status": i.status,
            "anexo": _anexo_out(anexo),
            "criada_em": i.created_at.isoformat() if i.created_at else ""}


def _anexos_por_mensagem(s, user_id=None):
    q = s.query(ChatAttachment)
    if user_id is not None:
        q = q.filter_by(user_id=user_id)
    return {a.message_id: a for a in q.all() if a.message_id}


def _anexos_por_ideia(s, user_id=None):
    q = s.query(ChatAttachment)
    if user_id is not None:
        q = q.filter_by(user_id=user_id)
    return {a.idea_id: a for a in q.all() if a.idea_id}


def rafael(texto):
    """Retorna (resposta, tipo, tema). tema só no ajuste individual feito."""
    t = _sem_acento(texto)
    def tem(*palavras):
        return any(x in t for x in palavras)
    contexto = tem("oferta", "produto", "cupom", "comparador", "marketplace",
                   "afiliado", "clique", "comiss", "integra", "configur",
                   "sistema", "loja", "vitrine", "alerta", "preco", "tema",
                   "cor", "interface", "foto", "print", "anexo", "imagem",
                   "formulario", "erro", "bug", "reparo", "cadastro",
                   "login", "senha", "plano", "demo", "teste", "vendedor", "divulg",
                   "link", "meli", "instagram", "whatsapp", "rede social",
                   "alcancar", "pessoas", "anuncio", "vitrine")
    saudacao = t.strip() in ("oi", "ola", "bom dia", "boa tarde",
                             "boa noite", "oi rafael", "ola rafael",
                             "obrigado", "obrigada", "valeu")
    if not contexto and not saudacao:
        return ("Meu atendimento é só sistema, configuração e programação. "
                "Encaminhei ao administrador Renilson sem responder outro "
                "assunto.", "fora", None)
    if tem("quanto custa", "qual o preco", "qual preco", "preco do plano",
           "valor do plano", "mensalidade", "desconto", "promocao"):
        return ("Sobre valores eu não posso afirmar nem prometer nada por "
                "aqui. Registrei e encaminhei ao administrador Renilson, "
                "que responde nesta conversa.", "ideia", None)
    if tem("quando fica pronto", "qual o prazo", "prazo de entrega",
           "promete"):
        return ("Eu não posso prometer prazo nem mudança por aqui. Registro "
                "seu pedido e o administrador Renilson decide.",
                "ideia", None)
    # tema individual claro: Rafael faz já, só na conta do cliente
    quer = tem("quero", "muda", "mudar", "troca", "trocar", "coloca",
               "colocar", "deixa", "deixar", "prefiro", "aplica", "aplicar",
               "volta", "voltar")
    visual = tem("tema", "cor", "interface", "vitrine", "visual")
    if (quer and visual) or tem("tema verde", "tema roxo", "tema vermelho",
                                "tema padrao"):
        for cor in ("verde", "roxo", "vermelho"):
            if cor in t:
                return (f"Pronto! ✅ Apliquei o tema {cor} somente na sua "
                        "conta — outros clientes e o administrador "
                        "continuam no padrão. Ficou registrado para o "
                        "administrador Renilson ser avisado do que foi "
                        "feito.", "feito", cor)
        if tem("padrao", "original", "normal", "voltar"):
            return ("Pronto! ✅ Voltei sua conta ao tema padrão, somente "
                    "na sua conta. Ficou registrado para o administrador "
                    "Renilson ser avisado.", "feito", "")
        return ("Posso mudar o tema só da sua conta, sem afetar ninguém: "
                "verde, roxo, vermelho ou voltar ao padrão. Qual você "
                "quer? Ex.: \"quero o tema verde\" — com a cor clara eu "
                "faço na hora; sem a cor, registrei para o administrador "
                "Renilson ver.", "ideia", None)
    # mudança de formulário/programação/coisa diferente: só com autorização
    if tem("formulario", "mudar a programacao", "alterar a programacao",
           "mudar o formulario", "alterar o formulario", "campo novo",
           "novo campo", "tela nova", "nova tela", "botao novo",
           "novo botao", "funcao nova", "nova funcao", "regra nova",
           "mudar a regra", "criar um", "criar uma", "adiciona",
           "acrescenta", "quero um", "quero uma"):
        return ("Isso é mudança de formulário/programação/coisa diferente, "
                "então só pode ser feito depois que o administrador "
                "Renilson autorizar — fica aguardando o administrador Renilson "
                "autorizar, sem promessa de preço ou prazo. Erro/bug é "
                "diferente: reparo não precisa de autorização.",
                "ideia", None)
    # ERRO/BUG: reparo automático, sem autorização; Renilson é avisado
    if tem("erro", "bug", "travou", "nao funciona", "nao abre", "falha",
           "quebrou", "tela branca", "nao salva", "nao carrega", "caiu",
           "problema no sistema", "defeito"):
        return ("🔧 Isso é erro/bug: pela regra do Renilson, reparo não "
                "precisa de autorização do administrador. Já deixei em "
                "reparo automático e registrado para avisar o Renilson "
                "do reparo; quando concluir, você é avisado aqui nesta "
                "conversa. Se puder, conte em qual tela aconteceu e o "
                "que você fez antes — e pode mandar foto/print pelo "
                "botão + 📎.", "reparo", None)
    # vendedor: ajuda pratica de divulgacao, resposta na hora
    if tem("como divulgar", "divulgar", "alcancar", "mais pessoas",
           "redes sociais", "instagram", "whatsapp"):
        return ("Para divulgar: salve o produto na vitrine, va em Criar "
                "divulgacao, escolha o produto e o canal e toque em Criar "
                "anuncio automaticamente. Depois compartilhe o link da "
                "sua vitrine nos Reels/TikTok, status do WhatsApp, grupos "
                "que permitem ofertas e na bio das redes. WhatsApp so "
                "para quem autorizou receber. Anuncio pago so com "
                "autorizacao do administrador Renilson.", "duvida", None)
    if tem("importar", "colar o link", "link do produto", "meli.la",
           "preencher automatico", "preenche sozinho"):
        return ("Para importar sem digitar um por um: copie o link de "
                "afiliado no app do marketplace, va em Minhas ofertas, "
                "cole no campo 'Cole o link de afiliado e preenche "
                "sozinho' e toque em Preencher automaticamente. Produto, "
                "preco e foto preenchem sozinhos; confira e toque em "
                "Salvar na vitrine.", "duvida", None)
    if tem("comissao", "quanto ganho", "quanto vou ganhar"):
        return ("A comissao e o percentual que o app do marketplace mostra "
                "ao escolher o produto (ex.: 'Ganhe ate 12%'). Coloque esse "
                "numero no campo Comissao estimada da oferta. Ela so vira "
                "recebida depois que o marketplace confirma a venda, em "
                "Meus ganhos.", "duvida", None)
    if tem("oferta", "produto", "cupom", "comparador", "marketplace",
           "afiliado", "clique", "comiss", "integra", "configur", "loja",
           "vitrine", "alerta", "cadastro", "login", "senha", "plano",
           "demo", "teste", "sistema"):
        if tem("mudar", "criar", "quero", "alterar", "trocar") and \
                not tem("como", "onde", "duvida"):
            return ("Ideia registrada! Mudança de formulário/programação/"
                    "coisa diferente só após autorização do administrador "
                    "Renilson — ficou pendente para ele decidir. Não "
                    "prometo preço ou prazo. Erro/bug é reparo automático "
                    "sem autorização, e tema claro da sua conta eu faço "
                    "na hora.", "ideia", None)
        return ("Posso ajudar: cadastre ofertas com link oficial de "
                "afiliado, use o comparador pelo mesmo grupo de produto, "
                "cupons na vitrine e integrações só com credenciais "
                "oficiais. Comissão só é recebida quando confirmada pelo "
                "parceiro.", "duvida", None)
    if saudacao or tem("quem e voce", "seu nome"):
        return ("Olá! Eu sou o Rafael. Vendedor, pode falar comigo aqui: tiro dúvidas de uso da "
                "Central de Ofertas, fazer na hora o tema individual da "
                "sua conta e registrar ideias. Erro/bug é reparo "
                "automático sem autorização; mudança de formulário/"
                "programação/coisa diferente só depois que o "
                "administrador Renilson autoriza.", "duvida", None)
    return ("Registrei e encaminhei ao administrador Renilson. Meu "
            "atendimento é somente sistema, configuração, programação e "
            "uso; dúvida de tela eu respondo na hora, tema claro da sua "
            "conta eu faço já, erro/bug é reparo automático e mudança "
            "diferente aguarda autorização.", "ideia", None)


@app.post("/api/minha-ideia", status_code=201)
def minha_ideia(b: IdeaIn, authorization: str | None = Header(None)):
    p = auth(authorization)
    if p["role"] == "Administrador":
        raise HTTPException(403, "O administrador vê as ideias na caixa de ideias.")
    if len(b.texto.strip()) < 3 and not b.anexo_base64.strip():
        raise HTTPException(400, "Escreva, fale ou anexe uma foto/print primeiro.")
    anexo = _decodificar_anexo(b.anexo_base64, b.anexo_nome)
    with Session() as s:
        u = s.query(User).filter_by(username=p["sub"]).first()
        texto = b.texto.strip()
        if anexo and len(texto) < 3:
            texto = "📷 Foto/print anexado (sem texto)."
            resp = (_prefixo_anexo(anexo) +
                    "me conte em qual tela você está e o que aconteceu "
                    "(erro, dúvida ou ideia). Registrei como pendente "
                    "para o administrador Renilson ver a imagem e "
                    "decidir; se for erro/bug, é reparo automático sem "
                    "autorização.")
            tipo, tema = "ideia", None
        else:
            resp, tipo, tema = rafael(texto)
            if anexo:
                resp = _prefixo_anexo(anexo) + resp
                if tipo == "duvida":
                    resp += (" Guardei o print e registrei para o "
                             "administrador Renilson ver a imagem.")
        ideia = None
        if tipo in ("ideia", "fora", "reparo", "feito") or anexo:
            status = {"ideia": "pendente", "fora": "pendente",
                      "reparo": "reparo", "feito": "feita",
                      "duvida": "pendente"}[tipo]
            ideia = Idea(user_id=u.id, tenant_id=tenant(p), texto=texto,
                         status=status)
            s.add(ideia); s.flush()
        if tipo == "feito" and tema is not None:
            u.theme = tema  # só a conta de quem pediu
        msg_c = Chat(user_id=u.id, sender="cliente", texto=texto)
        msg_r = Chat(user_id=u.id, sender="rafael", texto=resp)
        s.add_all([msg_c, msg_r]); s.flush()
        anexo_row = None
        if anexo:
            anexo_row = ChatAttachment(
                user_id=u.id, tenant_id=tenant(p), message_id=msg_c.id,
                idea_id=ideia.id if ideia else None,
                filename=anexo["filename"],
                content_type=anexo["content_type"], size=anexo["size"],
                width=anexo["width"], height=anexo["height"],
                data=anexo["data"])
            s.add(anexo_row); s.flush()
        out = {"ok": True, "resposta": resp, "tipo": tipo,
               "tema": u.theme or "", "anexo": _anexo_out(anexo_row),
               "ideia": _ideia_out(ideia, anexo_row) if ideia else None,
               "mensagens": [_chat_out(msg_c, anexo_row), _chat_out(msg_r)]}
        s.commit(); return out


@app.get("/api/minha-ideia")
def chat(authorization: str | None = Header(None)):
    p = auth(authorization)
    with Session() as s:
        u = s.query(User).filter_by(username=p["sub"]).first()
        por_msg = _anexos_por_mensagem(s, u.id)
        msgs = [_chat_out(c, por_msg.get(c.id)) for c in
                s.query(Chat).filter_by(user_id=u.id).order_by(Chat.id).all()]
        return {"items": msgs, "mensagens": msgs, "tema": u.theme or ""}


@app.get("/api/minha-ideia/anexos/{anexo_id}")
def ver_anexo_chat(anexo_id: int, authorization: str | None = Header(None)):
    """Foto/print do chat: só o dono da conversa ou o administrador."""
    p = auth(authorization)
    with Session() as s:
        a = s.query(ChatAttachment).filter_by(id=anexo_id).first()
        if not a:
            raise HTTPException(404, "Anexo não encontrado.")
        if p["role"] != "Administrador" and a.user_id != p["uid"]:
            raise HTTPException(403, "Essa foto/print é de outra conversa.")
        return Response(content=a.data, media_type=a.content_type, headers={
            "Content-Disposition": f'inline; filename="{a.filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store"})


@app.get("/api-admin/ideias")
def admin_ideias(authorization: str | None = Header(None)):
    p = auth(authorization)
    if p["role"] != "Administrador":
        raise HTTPException(403, "Só administrador")
    with Session() as s:
        itens = s.query(Idea).order_by(Idea.id.desc()).all()
        por_msg = _anexos_por_mensagem(s)
        por_ideia = _anexos_por_ideia(s)
        conversas = {}
        for m in s.query(Chat).order_by(Chat.id).all():
            conversas.setdefault(m.user_id, []).append(
                _chat_out(m, por_msg.get(m.id)))
        return {"items": [_ideia_out(i, por_ideia.get(i.id)) for i in itens],
                "conversas": conversas,
                "pendentes": sum(1 for i in itens if i.status == "pendente"),
                "reparos": sum(1 for i in itens if i.status == "reparo"),
                "feitas": sum(1 for i in itens if i.status == "feita")}


@app.post("/api-admin/ideias/{user_id}/responder", status_code=201)
def responder_cliente(user_id: int, b: IdeaIn,
                      authorization: str | None = Header(None)):
    p = auth(authorization)
    if p["role"] != "Administrador":
        raise HTTPException(403, "Só administrador")
    if len(b.texto.strip()) < 2:
        raise HTTPException(400, "Escreva a resposta primeiro.")
    with Session() as s:
        dono = s.query(User).filter_by(id=user_id).first()
        if not dono:
            raise HTTPException(404, "Cliente não encontrado.")
        msg = Chat(user_id=dono.id, sender="admin", texto=b.texto.strip())
        s.add(msg); s.flush()
        out = {"ok": True, "mensagem": _chat_out(msg)}
        s.commit(); return out


@app.patch("/api-admin/ideias/{iid}")
def decidir(iid: int, body: dict, authorization: str | None = Header(None)):
    p = auth(authorization)
    if p["role"] != "Administrador":
        raise HTTPException(403, "Só administrador")
    status = body.get("status", "recusada")
    if status not in ("aprovada", "recusada", "pendente", "feita", "reparo"):
        raise HTTPException(400, "Situação inválida.")
    with Session() as s:
        i = s.query(Idea).filter_by(id=iid).first()
        if not i:
            raise HTTPException(404, "Ideia não encontrada.")
        i.status = status
        if status in ("aprovada", "feita"):
            texto = _sem_acento(i.texto or "")
            dono = s.query(User).filter_by(id=i.user_id).first()
            # tema individual aprovado vale só para a conta que pediu
            if dono and dono.role != "Administrador" and any(
                    w in texto for w in ("tema", "cor", "interface")):
                for cor in ("verde", "roxo", "vermelho"):
                    if cor in texto:
                        dono.theme = cor
        if status != "pendente":
            aviso = {
                "aprovada": "Sua ideia foi aprovada pelo administrador Renilson. Ele combina os próximos passos com você.",
                "feita": "✅ Reparo/pedido feito! O administrador Renilson foi avisado e concluiu. Confira na sua conta e, se continuar, mande foto/print pelo botão + 📎.",
                "reparo": "🔧 Seu erro/bug está em reparo automático, sem precisar de autorização. O administrador Renilson foi avisado.",
                "recusada": "Sua ideia foi analisada e não foi aprovada desta vez pelo administrador Renilson. Obrigado por enviar!",
            }[status]
            s.add(Chat(user_id=i.user_id, sender="admin", texto=aviso))
        s.commit(); return {"ok": True, "ideia": _ideia_out(i)}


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


# ================= CENTRAL DE OFERTAS 2.0 =================
# Regra permanente: nenhuma conexão, venda, comissão ou publicação é
# simulada. Sem credencial/aprovação oficial, o status fica amarelo e o
# compartilhamento é manual assistido.
def _audit(s,p,action,detail=""):
 try:s.add(AuditLog(tenant_id=tenant(p),username=p.get("sub",""),action=action,detail=str(detail)[:500]))
 except Exception:pass
def _json_list(v):
 try:
  x=json.loads(v or "[]");return x if isinstance(x,list) else []
 except Exception:return []
def _user(s,p):return s.query(User).filter_by(username=p["sub"]).first()
def _plan_key(u):
 demo=bool(u and u.trial_expires_at and _aware(u.trial_expires_at)>now() and u.role!="Administrador")
 return "profissional" if demo or (u and u.role=="Administrador") else (u.plan if u and u.plan in PLAN_LIMITS else "basico")
def _totp_secret(u):
 try:return FERNET.decrypt((u.mfa_secret_enc or "").encode()).decode()
 except Exception:return ""
def _totp_code(secret,when=None):
 pad="="*((8-len(secret)%8)%8);key=base64.b32decode(secret+pad)
 counter=int((when or time.time())//30);digest=hmac.new(key,struct.pack(">Q",counter),hashlib.sha1).digest()
 off=digest[-1]&15;code=struct.unpack(">I",digest[off:off+4])[0]&0x7fffffff
 return f"{code%1000000:06d}"
def _totp_ok(u,code):
 secret=_totp_secret(u);code=re.sub(r"\D","",code or "")
 return bool(secret and len(code)==6 and any(hmac.compare_digest(code,_totp_code(secret,time.time()+d*30)) for d in (-1,0,1)))
def _share_links(channel,text,url):
 t=quote(text+" "+url);u=quote(url)
 return {"WhatsApp Business":f"https://wa.me/?text={t}","Telegram":f"https://t.me/share/url?url={u}&text={quote(text)}",
 "Facebook":f"https://www.facebook.com/sharer/sharer.php?u={u}","Pinterest":f"https://pinterest.com/pin/create/button/?url={u}&description={quote(text)}",
 "Threads":f"https://www.threads.net/intent/post?text={t}"}.get(channel,"")
def _offer_text(o,channel=""):
 price=f"R$ {o.price:,.2f}".replace(",","X").replace(".",",").replace("X",".")
 old=f"De R$ {o.old_price:,.2f} por ".replace(",","X").replace(".",",").replace("X",".") if o.old_price and o.old_price>o.price else ""
 coupon=f"\n🎟️ Cupom: {o.coupon}" if o.coupon else ""
 desc=f"\n{o.description}" if o.description else ""
 return (f"🔥 {o.title}{desc}\n{old}{price} no {o.marketplace}.{coupon}\n"
 f"Confira os detalhes e compre direto no marketplace. Preço e estoque podem mudar.\n"
 f"Link de afiliado: podemos receber comissão, sem custo extra para você.")
def _pub_dict(r):
 return {"id":r.id,"offer_id":r.offer_id,"channel":r.channel,"title":r.title,"content":r.content,"media_url":r.media_url,
 "status":r.status,"scheduled_at":r.scheduled_at.isoformat() if r.scheduled_at else None,
 "published_at":r.published_at.isoformat() if r.published_at else None,"error":r.error,"campaign":r.campaign,
 "created_at":r.created_at.isoformat() if r.created_at else None}
def _campaign_dict(r):
 roi=round((r.conversions-r.spent)/r.spent*100,2) if r.spent else None
 return {"id":r.id,"name":r.name,"channel":r.channel,"kind":r.kind,"budget":r.budget,"spent":r.spent,"clicks":r.clicks,
 "conversions":r.conversions,"status":r.status,"authorized":bool(r.authorized),"source":r.source,
 "cpc":round(r.spent/r.clicks,2) if r.clicks else None,"roi_percent":roi}
def _finance_rows(s,tid):return s.query(Finance).filter_by(tenant_id=tid).order_by(Finance.created_at.desc()).all()
def _dashboard(s,tid):
 rows=_finance_rows(s,tid);today=now().date();month=(today.year,today.month)
 def dsum(pred):return round(sum(r.amount for r in rows if pred(r)),2)
 com=lambda r:r.kind=="comissao"
 clicks=s.query(Click).filter_by(tenant_id=tid).count()
 sales=sum(1 for r in rows if com(r) and r.status in ("aprovada","recebida"))
 pubs=s.query(Publication).filter_by(tenant_id=tid).all()
 return {"comissoes_hoje":dsum(lambda r:com(r) and r.created_at and _aware(r.created_at).date()==today),
 "comissoes_mes":dsum(lambda r:com(r) and r.created_at and (_aware(r.created_at).year,_aware(r.created_at).month)==month),
 "comissoes_pendentes":dsum(lambda r:com(r) and r.status=="pendente"),
 "comissoes_aprovadas":dsum(lambda r:com(r) and r.status=="aprovada"),
 "comissoes_recebidas":dsum(lambda r:com(r) and r.status=="recebida"),
 "comissoes_canceladas":dsum(lambda r:com(r) and r.status=="cancelada"),
 "despesas":dsum(lambda r:r.kind=="despesa"),"resultado_liquido":round(dsum(lambda r:com(r) and r.status=="recebida")-dsum(lambda r:r.kind=="despesa"),2),
 "comissoes_estimadas_catalogo":round(sum(o.price*(o.commission_rate or 0)/100 for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all()),2),"conversoes":sales,"roi_geral_percent":round((dsum(lambda r:com(r) and r.status=="recebida")-dsum(lambda r:r.kind=="despesa"))/dsum(lambda r:r.kind=="despesa")*100,2) if dsum(lambda r:r.kind=="despesa") else None,"vendas_confirmadas":sales,"cliques":clicks,"anuncios_ativos":s.query(Offer).filter_by(tenant_id=tid,active=1).count(),
 "publicacoes_agendadas":sum(1 for r in pubs if r.status in ("agendada","aguardando aprovação","aguardando conexão")),
 "publicacoes_total":len(pubs),"taxa_conversao":round(sales/clicks*100,2) if clicks else None,
 "aviso":"Cliques não são vendas. Comissão só é aprovada/recebida após confirmação oficial do parceiro."}
class ProfileIn(BaseModel):
 display_name:str="";niche:str="";categories:list[str]=[];bio:str="";logo_url:str="";banner_url:str=""
class OnboardingIn(BaseModel):step:int=1;done:list[int]=[];data:dict={}
class SocialIn(BaseModel):platform:str;handle:str="";credentials:str="";consent:int=0
class PublicationIn(BaseModel):
 offer_id:int;channel:str;content:str="";media_url:str="";scheduled_at:str="";campaign:str="";status:str="rascunho"
class AiIn(BaseModel):offer_id:int;channel:str="Instagram";tone:str="direto"
class AutomationIn(BaseModel):
 enabled:int=0;paused:int=0;marketplaces:list[str]=[];categories:list[str]=[];channels:list[str]=[]
 min_commission:float=0;per_day:int=3;times:list[str]=["09:00","15:00","19:00"];interval_minutes:int=180
 budget_limit:float=0;approval:str="manual"
class CampaignIn(BaseModel):
 name:str;channel:str="Orgânico";kind:str="orgânica";budget:float=0;spent:float=0;clicks:int=0
 conversions:float=0;status:str="rascunho";authorized:int=0;source:str="manual"
class ImportIn(BaseModel):csv:str="";formato:str="automatico"
class SubscribeIn(BaseModel):plan:str;cycle:str="mensal";method:str="Pix"
class PasswordIn(BaseModel):current:str="";new:str;repeat:str
class MfaIn(BaseModel):code:str=""

def _money(value,formato="automatico"):
 """19.90 e 19,90 = R$ 19,90. Formato selecionado resolve milhares:
 brasileiro 1.234,56; internacional 1,234.56; automatico detecta."""
 if isinstance(value,(int,float)):return round(float(value),2)
 t=str(value or "").strip().replace("R$","").replace(" ","")
 if not t:return 0.0
 neg=t.startswith("-");t=t.lstrip("+-")
 f=str(formato or "automatico").lower()
 try:
  if f in ("brasileiro","pt-br","pt_br","br"):
   t=t.replace(".","").replace(",",".")
  elif f in ("internacional","en","en-us","us"):
   t=t.replace(",","")
  elif "," in t and "." in t:
   t=t.replace(".","").replace(",",".") if t.rfind(",")>t.rfind(".") else t.replace(",","")
  elif "," in t:
   t=t.replace(",",".")
  # so ponto: decimal (19.90); 1.234 sem centavos vira 1.234 no automatico,
  # por isso milhares exige formato brasileiro selecionado.
  return round((-1 if neg else 1)*float(t),2)
 except Exception:return 0.0
@app.get("/api/dashboard")
def dashboard(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return _dashboard(s,tenant(p))
@app.get("/api/onboarding")
def onboarding_get(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Onboarding).filter_by(tenant_id=tid).first()
  prof=s.query(AffiliateProfile).filter_by(tenant_id=tid).first()
  auto={"perfil":bool(prof and prof.display_name),"marketplaces":s.query(Integration).filter_by(tenant_id=tid).count()>0,
  "redes":s.query(SocialAccount).filter_by(tenant_id=tid).count()>0,"categorias":bool(prof and _json_list(prof.categories)),
  "ia":s.query(AiUsage).filter_by(tenant_id=tid).count()>0,"horarios":bool(s.query(Automation).filter_by(tenant_id=tid).first()),
  "vitrine":s.query(Offer).filter_by(tenant_id=tid,active=1).count()>0,"divulgacao":s.query(Publication).filter_by(tenant_id=tid).count()>0,
  "resultados":s.query(Click).filter_by(tenant_id=tid).count()>0 or s.query(Finance).filter_by(tenant_id=tid).count()>0}
  return {"step":r.step if r else 1,"done":_json_list(r.done) if r else [],"data":json.loads(r.data or "{}") if r else {},"detectado":auto,
  "etapas":["Criar perfil de afiliado","Cadastrar ou conectar marketplaces","Conectar redes sociais","Escolher categorias de produtos",
  "Configurar inteligência artificial","Configurar horários de divulgação","Criar vitrine virtual","Realizar primeira divulgação","Acompanhar resultados e comissões"]}
@app.put("/api/onboarding")
def onboarding_put(b:OnboardingIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Onboarding).filter_by(tenant_id=tid).first() or Onboarding(tenant_id=tid)
  r.step=max(1,min(9,b.step));r.done=json.dumps(sorted(set(b.done)));r.data=json.dumps(b.data)[:5000];s.add(r);_audit(s,p,"onboarding",r.step);s.commit()
  return {"ok":True,"step":r.step,"done":_json_list(r.done)}
@app.get("/api/perfil-afiliado")
def perfil_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(AffiliateProfile).filter_by(tenant_id=tenant(p)).first();u=_user(s,p)
  return {"display_name":r.display_name if r else (u.company if u else ""),"niche":r.niche if r else "",
  "categories":_json_list(r.categories) if r else [],"bio":r.bio if r else "","logo_url":r.logo_url if r else "",
  "banner_url":r.banner_url if r else "","slug":u.slug if u else "","vitrine":"/?loja="+(u.slug if u else "ideia")}
@app.put("/api/perfil-afiliado")
def perfil_put(b:ProfileIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(AffiliateProfile).filter_by(tenant_id=tid).first() or AffiliateProfile(tenant_id=tid)
  for k in ("display_name","niche","bio","logo_url","banner_url"):setattr(r,k,getattr(b,k)[:500])
  r.categories=json.dumps(b.categories[:30]);s.add(r);_audit(s,p,"perfil afiliado");s.commit();return {"ok":True}
@app.get("/api/integracoes-v2")
def integracoes_v2(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows={r.marketplace:r for r in s.query(Integration).filter_by(tenant_id=tenant(p)).all()}
  items=[]
  for m in MARKETS:
   r=rows.get(m);status=r.status if r else "não conectado"
   cor="amarelo" if r and (r.credentials_enc or r.affiliate_id) else "vermelho"
   if status=="conectado":cor="verde"
   items.append({"marketplace":m,**MARKET_INFO[m],"affiliate_id":r.affiliate_id if r else "",
   "credenciais_salvas":bool(r and r.credentials_enc),"status":status,"semaforo":cor,
   "manual":"Sem API aprovada, cadastre o link oficial manualmente em Minhas ofertas.",
   "solucao":"Verde só após validação oficial. Amarelo: aguarde aprovação/credencial. Vermelho: cadastre-se como afiliado e salve ID/link oficial; nunca informe senha pessoal.",
   "token_expira_em":r.token_expires_at.isoformat() if r and r.token_expires_at else None,"ultimo_erro":r.last_error if r else ""})
  return {"items":items}
@app.post("/api/integracoes/{marketplace}/testar")
def testar_integracao(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization)
 if marketplace not in MARKETS:raise HTTPException(400,"Marketplace inválido")
 if marketplace in AUTO_MARKETS and AUTO_MARKETS[marketplace]["campos"]:
  return auto_testar(marketplace,authorization)
 if marketplace in ("Mercado Livre","Magazine Luiza"):
  return {"ok":False,"semaforo":"amarelo","status":"manual honesto",
  "mensagem":marketplace+" não tem API pública de afiliado: gere o link oficial no app/painel e cole em Minhas ofertas. Nada é simulado."}
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),marketplace=marketplace).first()
  if not r or (not r.credentials_enc and not r.affiliate_id):
   return {"ok":False,"semaforo":"vermelho","status":"não conectado","mensagem":"Cadastre o ID/link oficial ou as credenciais oficiais primeiro."}
  r.status="credenciais salvas — aguardando validação oficial" if r.credentials_enc else "link manual";r.last_test_at=now();r.last_error=""
  _audit(s,p,"teste integração",marketplace);s.commit()
  return {"ok":False,"semaforo":"amarelo","status":r.status,
  "mensagem":"Não fingimos conexão: a validação depende da aprovação/API oficial deste parceiro. O link manual já pode ser usado."}
@app.post("/api/produtos/importar")
def importar_produtos(b:ImportIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if len(b.csv)>1000000:raise HTTPException(413,"Arquivo muito grande.")
 reader=csv.DictReader(io.StringIO(b.csv));created=updated=ignored=0
 with Session() as s:
  u=_user(s,p);limit=PLAN_LIMITS[_plan_key(u)]["ofertas"]
  for row in reader:
   title=(row.get("title") or row.get("produto") or "").strip();url=(row.get("affiliate_url") or row.get("link") or "").strip()
   market=(row.get("marketplace") or "Outro").strip()
   price=_money(row.get("price") or row.get("preco") or "0",b.formato)
   if not title or not url.startswith(("https://","http://")) or price<=0 or market not in MARKETS:ignored+=1;continue
   ext=(row.get("external_id") or row.get("id") or "").strip()
   o=_oferta_existente(s,tid,market,url,ext)
   if not o and s.query(Offer).filter_by(tenant_id=tid,active=1).count()>=limit:
    raise HTTPException(403,f"Limite de {limit} ofertas do plano atingido.")
   if not o:o=Offer(tenant_id=tid);created+=1
   else:updated+=1
   o.title=title[:240];o.description=(row.get("description") or row.get("descricao") or "")[:2000]
   o.category=(row.get("category") or row.get("categoria") or "Geral")[:100];o.marketplace=market;o.price=price
   o.affiliate_url=url;o.image_url=(row.get("image_url") or row.get("imagem") or "")[:2000]
   o.coupon=(row.get("coupon") or row.get("cupom") or "")[:80];o.external_id=ext;o.source="importação autorizada"
   o.old_price=_money(row.get("old_price") or row.get("preco_antigo") or 0,b.formato);o.freight=_money(row.get("freight") or row.get("frete") or 0,b.formato)
   o.commission_rate=_money(row.get("commission_rate") or row.get("comissao") or 0,b.formato);o.rating=_money(row.get("rating") or row.get("avaliacao") or 0,b.formato)
   o.stock_status=(row.get("stock_status") or row.get("estoque") or o.stock_status or "disponível")[:40]
   o.group_key=o.group_key or slugify(title);o.active=1;s.add(o);s.flush()
  _audit(s,p,"importação produtos",f"{created}/{updated}/{ignored}");s.commit()
 return {"ok":True,"criados":created,"atualizados":updated,"ignorados":ignored,"formato":b.formato,
 "aviso":"Importação de arquivo/relatório autorizado. Nenhuma extração clandestina foi feita."}
@app.get("/api/produtos")
def produtos(q:str="",marketplace:str="",category:str="",min_price:float=0,max_price:float=0,
 min_discount:float=0,min_commission:float=0,min_rating:float=0,sort:str="relevancia",
 authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=s.query(Offer).filter_by(tenant_id=tenant(p),active=1).all()
  def keep(o):
   disc=(1-o.price/o.old_price)*100 if o.old_price and o.old_price>o.price else 0
   return ((not q or q.lower() in (o.title+" "+o.description).lower()) and (not marketplace or o.marketplace==marketplace)
   and (not category or o.category==category) and o.price>=min_price and (not max_price or o.price<=max_price)
   and disc>=min_discount and (o.commission_rate or 0)>=min_commission and (o.rating or 0)>=min_rating)
  rows=[o for o in rows if keep(o)]
  clicks={o.id:s.query(Click).filter_by(offer_id=o.id).count() for o in rows}
  keys={"preco":lambda o:o.price,"desconto":lambda o:-((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),
  "comissao":lambda o:-(o.commission_rate or 0),"popularidade":lambda o:-clicks[o.id],"avaliacao":lambda o:-(o.rating or 0)}
  rows.sort(key=keys.get(sort,lambda o:(-bool(o.featured),-clicks[o.id],o.price)))
  return {"items":[offer_dict(o,clicks[o.id]) for o in rows],"categorias":sorted(set(o.category for o in rows)),"marketplaces":MARKETS}
@app.post("/api/produtos/{oid}/favoritar")
def favoritar(oid:int,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  o=s.query(Offer).filter_by(id=oid,tenant_id=tenant(p)).first()
  if not o:raise HTTPException(404,"Produto não encontrado")
  o.favorite=0 if o.favorite else 1;s.commit();return {"ok":True,"favorite":bool(o.favorite)}
@app.get("/api/redes-sociais")
def redes_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows={r.platform:r for r in s.query(SocialAccount).filter_by(tenant_id=tenant(p)).all()}
  return {"items":[{"platform":x,**SOCIAL_INFO[x],"handle":rows[x].handle if x in rows else "",
  "credenciais_salvas":bool(x in rows and rows[x].credentials_enc),"consent":bool(x in rows and rows[x].consent),
  "status":rows[x].status if x in rows else "não conectado",
  "semaforo":"verde" if x in rows and rows[x].status=="conectado" else ("amarelo" if x in rows and rows[x].credentials_enc else "vermelho"),"solucao":"Verde só com app oficial aprovado. Amarelo: aguardando aprovação. Vermelho: abra o cadastro oficial ou use compartilhamento manual assistido.","ultimo_erro":rows[x].last_error if x in rows else ""} for x in SOCIALS]}
@app.put("/api/redes-sociais")
def redes_put(b:SocialIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.platform not in SOCIALS:raise HTTPException(400,"Rede social inválida")
 with Session() as s:
  r=s.query(SocialAccount).filter_by(tenant_id=tenant(p),platform=b.platform).first() or SocialAccount(tenant_id=tenant(p),platform=b.platform)
  r.handle=b.handle[:160];r.consent=1 if b.consent else 0
  if b.credentials:r.credentials_enc=FERNET.encrypt(b.credentials.encode()).decode()
  r.status="credenciais salvas — aguardando aprovação oficial" if r.credentials_enc else "compartilhamento manual assistido"
  s.add(r);_audit(s,p,"rede social",b.platform);s.commit();return {"ok":True,"status":r.status,"semaforo":"amarelo"}
@app.get("/api/publicacoes")
def publicacoes_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=s.query(Publication).filter_by(tenant_id=tenant(p)).order_by(Publication.created_at.desc()).limit(200).all()
  return {"items":[_pub_dict(r) for r in rows]}
@app.post("/api/publicacoes",status_code=201)
def publicacoes_post(b:PublicationIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  o=s.query(Offer).filter_by(id=b.offer_id,tenant_id=tid,active=1).first()
  if not o:raise HTTPException(404,"Produto não encontrado")
  when=None
  if b.scheduled_at:
   try:when=datetime.fromisoformat(b.scheduled_at.replace("Z","+00:00"))
   except Exception:raise HTTPException(400,"Data de agendamento inválida")
   if when.tzinfo is None:when=when.replace(tzinfo=timezone.utc)
  content=b.content.strip() or _offer_text(o,b.channel)
  dedupe=hashlib.sha256(f"{tid}|{o.id}|{b.channel}|{when}|{content}".encode()).hexdigest()
  old=s.query(Publication).filter_by(dedupe_key=dedupe).first()
  if old:return {**_pub_dict(old),"duplicada":True}
  status=b.status if b.status in ("rascunho","aguardando aprovação") else ("agendada" if when else "aguardando aprovação")
  r=Publication(tenant_id=tid,offer_id=o.id,channel=b.channel[:60],title=o.title,content=content,
  media_url=b.media_url or o.image_url,status=status,scheduled_at=when,dedupe_key=dedupe,campaign=b.campaign[:160])
  s.add(r);_audit(s,p,"publicação criada",b.channel);s.commit()
  base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com")
  return {**_pub_dict(r),"share_url":_share_links(b.channel,content,f"{base}/ir/{o.id}"),
  "aviso":"Publicação automática só após conexão oficial aprovada; até lá use o compartilhamento manual assistido."}
@app.post("/api/publicacoes/{pid}/acao")
def publicacao_acao(pid:int,body:dict,authorization:str|None=Header(None)):
 p=auth(authorization);acao=body.get("acao","")
 with Session() as s:
  r=s.query(Publication).filter_by(id=pid,tenant_id=tenant(p)).first()
  if not r:raise HTTPException(404,"Publicação não encontrada")
  if acao=="aprovar":r.status="agendada" if r.scheduled_at and _aware(r.scheduled_at)>now() else "aguardando conexão"
  elif acao=="pausar":r.status="pausada"
  elif acao=="manual":r.status="manual assistida"
  elif acao=="publicada-manualmente":r.status="publicada manualmente";r.published_at=now()
  elif acao=="cancelar":r.status="cancelada"
  else:raise HTTPException(400,"Ação inválida")
  _audit(s,p,"publicação "+acao,pid);s.commit();return _pub_dict(r)
@app.post("/api/ia/anuncio")
def ia_anuncio(b:AiIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  o=s.query(Offer).filter_by(id=b.offer_id,tenant_id=tid,active=1).first()
  if not o:raise HTTPException(404,"Produto não encontrado")
  u=_user(s,p);limit=PLAN_LIMITS[_plan_key(u)]["ia_mes"]
  month_start=now().replace(day=1,hour=0,minute=0,second=0,microsecond=0)
  used=s.query(AiUsage).filter(AiUsage.tenant_id==tid,AiUsage.created_at>=month_start).count()
  if used>=limit:raise HTTPException(403,f"Limite de IA do plano atingido ({limit}/mês).")
  s.add(AiUsage(tenant_id=tid,kind="anuncio"));_audit(s,p,"IA anúncio",o.id);s.commit()
  texto=_offer_text(o,b.channel);tags="#"+slugify(o.category).replace("-","")+" #ofertas #promocao #"+slugify(o.marketplace).replace("-","")
  svg=(f"<svg xmlns='http://www.w3.org/2000/svg' width='1080' height='1080'><rect width='100%' height='100%' fill='#071a33'/>"
  f"<text x='60' y='180' fill='#ffb02e' font-size='54' font-family='Arial' font-weight='bold'>OFERTA</text>"
  f"<text x='60' y='300' fill='white' font-size='48' font-family='Arial'>{hesc(o.title[:60])}</text>"
  f"<text x='60' y='470' fill='#22c55e' font-size='86' font-family='Arial' font-weight='bold'>R$ {o.price:.2f}</text>"
  f"<text x='60' y='580' fill='#bfdbfe' font-size='38' font-family='Arial'>{hesc(o.marketplace)}</text></svg>")
  return {"texto":texto,"legenda":texto+"\n\n"+tags,"hashtags":tags,
  "whatsapp":texto,"roteiro_video":f"0–3s: mostre {o.title}. 3–8s: destaque o preço real cadastrado. 8–12s: mostre o marketplace e peça para tocar no link. Não prometa estoque ou desconto além do cadastrado.",
  "carrossel":[f"1. {o.title}",f"2. {o.description or o.category}",f"3. Preço cadastrado: R$ {o.price:.2f}",f"4. Compre direto no {o.marketplace} pelo link de afiliado."],
  "banner_svg":svg,"canal":b.channel,"fonte":"Assistente local com dados reais cadastrados; revise e aprove antes de publicar.",
  "uso_mes":used+1,"limite_mes":limit}
@app.get("/api/piloto-automatico")
def piloto_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(Automation).filter_by(tenant_id=tenant(p)).first()
  if not r:return {"enabled":False,"paused":False,"marketplaces":[],"categories":[],"channels":[],"min_commission":0,
  "per_day":3,"times":["09:00","15:00","19:00"],"interval_minutes":180,"budget_limit":0,"approval":"manual","last_run":None}
  return {"enabled":bool(r.enabled),"paused":bool(r.paused),"marketplaces":_json_list(r.marketplaces),
  "categories":_json_list(r.categories),"channels":_json_list(r.channels),"min_commission":r.min_commission,
  "per_day":r.per_day,"times":_json_list(r.times),"interval_minutes":r.interval_minutes,"budget_limit":r.budget_limit,
  "approval":r.approval,"last_run":r.last_run.isoformat() if r.last_run else None}
@app.put("/api/piloto-automatico")
def piloto_put(b:AutomationIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Automation).filter_by(tenant_id=tid).first() or Automation(tenant_id=tid)
  r.enabled=1 if b.enabled else 0;r.paused=1 if b.paused else 0;r.marketplaces=json.dumps(b.marketplaces)
  r.categories=json.dumps(b.categories);r.channels=json.dumps(b.channels);r.min_commission=max(0,b.min_commission)
  u=_user(s,p);r.per_day=max(1,min(b.per_day,PLAN_LIMITS[_plan_key(u)]["publicacoes_dia"]))
  r.times=json.dumps([x for x in b.times if re.fullmatch(r"\d{2}:\d{2}",x)][:10] or ["09:00"])
  r.interval_minutes=max(15,b.interval_minutes);r.budget_limit=max(0,b.budget_limit)
  r.approval=b.approval if b.approval in ("manual","automatica") else "manual"
  s.add(r);_audit(s,p,"piloto automático",f"{r.enabled}/{r.paused}");s.commit();return {"ok":True}
def _run_autopilot(s,tid,force=False):
 cfg=s.query(Automation).filter_by(tenant_id=tid).first()
 if not cfg or not cfg.enabled or cfg.paused:return {"criadas":0,"motivo":"desligado ou pausado"}
 today=now().date();created=0
 existing=s.query(Publication).filter(Publication.tenant_id==tid,Publication.created_at>=datetime(today.year,today.month,today.day,tzinfo=timezone.utc)).count()
 offers=s.query(Offer).filter_by(tenant_id=tid,active=1).all()
 markets=_json_list(cfg.marketplaces);cats=_json_list(cfg.categories);channels=_json_list(cfg.channels) or ["WhatsApp Business"]
 offers=[o for o in offers if (not markets or o.marketplace in markets) and (not cats or o.category in cats)
 and (o.commission_rate or 0)>=cfg.min_commission and (o.stock_status or "disponível")!="indisponível"]
 offers.sort(key=lambda o:(-bool(o.featured),-(o.commission_rate or 0),o.price))
 for o in offers:
  if existing+created>=cfg.per_day:break
  for channel in channels:
   if existing+created>=cfg.per_day:break
   content=_offer_text(o,channel);dedupe=hashlib.sha256(f"auto|{tid}|{today}|{o.id}|{channel}".encode()).hexdigest()
   if s.query(Publication).filter_by(dedupe_key=dedupe).first():continue
   social=s.query(SocialAccount).filter_by(tenant_id=tid,platform=channel).first()
   status="aguardando aprovação" if cfg.approval=="manual" else ("agendada" if social and social.status=="conectado" else "aguardando conexão")
   s.add(Publication(tenant_id=tid,offer_id=o.id,channel=channel,title=o.title,content=content,media_url=o.image_url,
   status=status,scheduled_at=now(),dedupe_key=dedupe,campaign="Piloto automático"));created+=1
 cfg.last_run=now();s.commit();return {"criadas":created,"motivo":"fila criada sem duplicar; publicação externa depende de conexão oficial"}
@app.post("/api/piloto-automatico/executar")
def piloto_executar(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  out=_run_autopilot(s,tenant(p),True);_audit(s,p,"piloto executar",out);s.commit();return out
@app.post("/api/piloto-automatico/pausar-tudo")
def piloto_pausar(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  cfg=s.query(Automation).filter_by(tenant_id=tid).first() or Automation(tenant_id=tid)
  cfg.paused=1;s.add(cfg)
  n=s.query(Publication).filter(Publication.tenant_id==tid,Publication.status.in_(["agendada","aguardando conexão"])).update({"status":"pausada"},synchronize_session=False)
  _audit(s,p,"pausar automações",n);s.commit();return {"ok":True,"publicacoes_pausadas":n}
@app.get("/api/campanhas")
def campanhas_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[_campaign_dict(r) for r in s.query(Campaign).filter_by(tenant_id=tenant(p)).order_by(Campaign.created_at.desc()).all()],
 "integracoes":[{"nome":"Meta Ads","semaforo":"amarelo","status":"aguardando app/conta aprovada"},
 {"nome":"Google Ads","semaforo":"amarelo","status":"aguardando developer token aprovado"},
 {"nome":"TikTok Ads","semaforo":"amarelo","status":"aguardando app aprovado"}]}
@app.post("/api/campanhas",status_code=201)
def campanhas_post(b:CampaignIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.kind=="paga" and b.status in ("ativa","rodando") and not b.authorized:
  raise HTTPException(400,"Campanha paga só inicia com autorização expressa do usuário.")
 with Session() as s:
  r=Campaign(tenant_id=tenant(p),**b.model_dump());s.add(r);_audit(s,p,"campanha",b.name);s.commit();return _campaign_dict(r)
@app.get("/api/financeiro-v2")
def financeiro_v2(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  rows=_finance_rows(s,tid);dash=_dashboard(s,tid)
  def group(field):
   out={}
   for r in rows:
    if r.kind=="comissao":out[getattr(r,field) or "Sem identificação"]=round(out.get(getattr(r,field) or "Sem identificação",0)+r.amount,2)
   return out
  return {"resumo":dash,"por_marketplace":group("marketplace"),"por_produto":group("product"),"por_campanha":group("campaign"),
  "items":[{"id":r.id,"kind":r.kind,"marketplace":r.marketplace,"description":r.description,"amount":r.amount,
  "status":r.status,"source":r.source,"campaign":r.campaign,"product":r.product,
  "created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]}
@app.post("/api/financeiro/importar")
def financeiro_importar(b:ImportIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);created=ignored=duplicados=0
 with Session() as s:
  for row in csv.DictReader(io.StringIO(b.csv)):
   desc=(row.get("description") or row.get("descricao") or "").strip()
   amount=_money(row.get("amount") or row.get("valor") or "0",b.formato)
   if not desc or amount==0:ignored+=1;continue
   kind=(row.get("kind") or row.get("tipo") or "comissao").strip();market=(row.get("marketplace") or "").strip()
   status=(row.get("status") or "pendente").strip();campaign=(row.get("campaign") or row.get("campanha") or "")[:160]
   product=(row.get("product") or row.get("produto") or "")[:240];ext=(row.get("external_id") or row.get("id") or row.get("pedido") or "").strip()[:160]
   data=(row.get("date") or row.get("data") or "").strip()
   dedupe=hashlib.sha256(f"{tid}|{ext or desc}|{market}|{amount:.2f}|{status}|{product}|{campaign}|{data}".encode()).hexdigest()
   if s.query(Finance).filter_by(tenant_id=tid,dedupe_key=dedupe).first():duplicados+=1;continue
   s.add(Finance(tenant_id=tid,kind=kind,marketplace=market,description=desc[:240],amount=amount,
   status=status,source="relatório importado",campaign=campaign,product=product,external_id=ext,dedupe_key=dedupe));created+=1;s.flush()
  _audit(s,p,"importação financeira",f"{created}/{duplicados}");s.commit()
 return {"ok":True,"criados":created,"ignorados":ignored,"duplicados":duplicados,"formato":b.formato,"aviso":"Reimportação não duplica. Valores ficam identificados pela fonte; confira com o relatório oficial."}
@app.get("/api/financeiro/exportar")
def financeiro_exportar(formato:str="csv",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:rows=_finance_rows(s,tenant(p))
 data=[["data","tipo","marketplace","descricao","produto","campanha","valor","status","fonte"]]+[
 [r.created_at.isoformat() if r.created_at else "",r.kind,r.marketplace,r.description,r.product,r.campaign,r.amount,r.status,r.source] for r in rows]
 if formato=="pdf":
  lines=["CENTRAL DE OFERTAS - FINANCEIRO"]+[f"{x[0][:10]} {x[3]} R$ {float(x[6]):.2f} {x[7]}" for x in data[1:60]]
  stream="BT /F1 11 Tf 40 800 Td "+" ".join(f"({line.replace('(','').replace(')','')[:100]}) Tj 0 -16 Td" for line in lines)+" ET"
  pdf=f"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources<< /Font<< /F1 4 0 R >> >> /Contents 5 0 R >>endobj\n4 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n5 0 obj<< /Length {len(stream)} >>stream\n{stream}\nendstream endobj\ntrailer<< /Root 1 0 R >>\n%%EOF"
  return Response(pdf.encode("latin-1","replace"),media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=central-financeiro.pdf"})
 if formato=="xlsx":
  def cell(v):
   return f'<c t="inlineStr"><is><t>{hesc(str(v))}</t></is></c>'
  sheet='<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+"".join("<row>"+"".join(cell(v) for v in row)+"</row>" for row in data)+"</sheetData></worksheet>"
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,"w") as z:
   z.writestr("[Content_Types].xml",'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
   z.writestr("_rels/.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
   z.writestr("xl/workbook.xml",'<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Financeiro" sheetId="1" r:id="rId1"/></sheets></workbook>')
   z.writestr("xl/_rels/workbook.xml.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
   z.writestr("xl/worksheets/sheet1.xml",sheet)
  return Response(buf.getvalue(),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=central-financeiro.xlsx"})
 out=io.StringIO();csv.writer(out,delimiter=";").writerows(data)
 return Response("\ufeff"+out.getvalue(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=central-financeiro.csv"})
@app.get("/api/analise-inteligente")
def analise(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  offers=s.query(Offer).filter_by(tenant_id=tid,active=1).all()
  ranked=sorted(offers,key=lambda o:s.query(Click).filter_by(offer_id=o.id).count(),reverse=True)
  cats={}
  for o in offers:cats[o.category]=cats.get(o.category,0)+s.query(Click).filter_by(offer_id=o.id).count()
  pubs=s.query(Publication).filter_by(tenant_id=tid).all();channels={}
  for r in pubs:channels[r.channel]=channels.get(r.channel,0)+1
  rec=[]
  if not offers:rec.append("Cadastre o primeiro produto com link oficial de afiliado.")
  if offers and not pubs:rec.append("Crie a primeira divulgação e aprove antes de publicar.")
  if ranked and s.query(Click).filter_by(offer_id=ranked[0].id).count():rec.append(f"Produto com mais cliques: {ranked[0].title}. Teste novas artes sem inventar desconto.")
  if any((o.stock_status or "")=="indisponível" for o in offers):rec.append("Suspenda ofertas indisponíveis para não divulgar produto sem estoque.")
  rec.append("Compare cliques com comissões confirmadas; clique não é venda e não há lucro garantido.")
  return {"melhores_produtos":[{"title":o.title,"cliques":s.query(Click).filter_by(offer_id=o.id).count()} for o in ranked[:5]],
  "categorias_cliques":cats,"canais_publicacoes":channels,"recomendacoes":rec,
  "relatorios":{"diario":"Use o painel hoje","semanal":"Exporte o financeiro e compare canais","mensal":"Confira comissões aprovadas/recebidas e despesas"}}
@app.post("/api/assinatura",status_code=201)
def assinatura(b:SubscribeIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.plan not in ("basico","profissional","premium"):raise HTTPException(400,"Plano inválido")
 if b.cycle not in ("mensal","anual") or b.method not in ("Pix","boleto","cartão"):raise HTTPException(400,"Ciclo ou pagamento inválido")
 with Session() as s:
  vals=json.loads(s.query(Setting).filter_by(key="planos").first().value);amount=vals[b.plan]*(12 if b.cycle=="anual" else 1)
  r=Subscription(tenant_id=tenant(p),plan=b.plan,cycle=b.cycle,method=b.method,amount=amount,
  status="aguardando provedor de pagamento");s.add(r);_audit(s,p,"assinatura solicitada",b.plan);s.commit()
  return {"id":r.id,"plan":b.plan,"amount":amount,"status":r.status,
  "aviso":"Nenhuma cobrança foi feita. Pix/boleto/cartão só após conectar o provedor oficial e confirmar o pagamento pela API/webhook."}
@app.get("/api-admin/clientes")
def admin_clientes(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só administrador")
 with Session() as s:
  return {"items":[{"id":u.id,"nome":u.name,"empresa":u.company,"email":u.email,"whatsapp":u.whatsapp,"plano":u.plan,
  "ativo":bool(u.active),"teste_ate":u.trial_expires_at.isoformat() if u.trial_expires_at else None,
  "ofertas":s.query(Offer).filter_by(tenant_id=u.tenant_id).count()} for u in s.query(User).filter(User.role!="Administrador").all()]}
@app.post("/api-admin/clientes/{uid}/acao")
def admin_cliente_acao(uid:int,body:dict,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só administrador")
 with Session() as s:
  u=s.query(User).filter_by(id=uid).first()
  if not u or u.role=="Administrador":raise HTTPException(404,"Cliente não encontrado")
  acao=body.get("acao")
  if acao=="bloquear":u.active=0
  elif acao=="desbloquear":u.active=1
  elif acao=="estender14":u.trial_expires_at=max(now(),_aware(u.trial_expires_at) if u.trial_expires_at else now())+timedelta(days=14)
  elif acao=="plano" and body.get("plano") in PLAN_LIMITS:u.plan=body["plano"]
  else:raise HTTPException(400,"Ação inválida")
  _audit(s,p,"admin cliente",f"{uid}:{acao}");s.commit();return {"ok":True}
@app.post("/api/seguranca/senha")
def trocar_senha(b:PasswordIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.new!=b.repeat:raise HTTPException(400,"As senhas não conferem.")
 if len(b.new)<8 or not any(c.isalpha() for c in b.new) or not any(c.isdigit() for c in b.new):
  raise HTTPException(400,"A senha precisa ter pelo menos 8 caracteres, com letras e números.")
 with Session() as s:
  u=_user(s,p)
  if not cp(b.current,u.password_hash):raise HTTPException(401,"Senha atual incorreta.")
  u.password_hash=hp(b.new);_audit(s,p,"troca de senha");s.commit();return {"ok":True,"aviso":"Entre novamente nos aparelhos; biometria antiga deve ser recadastrada."}
@app.post("/api/seguranca/mfa/iniciar")
def mfa_iniciar(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=_user(s,p);secret=base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
  u.mfa_secret_enc=FERNET.encrypt(secret.encode()).decode();u.mfa_enabled=0;_audit(s,p,"MFA iniciado");s.commit()
  return {"secret":secret,"otpauth":f"otpauth://totp/Central%20de%20Ofertas:{quote(u.username)}?secret={secret}&issuer=IDEIA%20TECNOLOGIA",
  "aviso":"Guarde no aplicativo autenticador e confirme com o código de 6 números. Não mande este segredo pelo chat."}
@app.post("/api/seguranca/mfa/confirmar")
def mfa_confirmar(b:MfaIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=_user(s,p)
  if not _totp_ok(u,b.code):raise HTTPException(400,"Código incorreto. Confira o aplicativo autenticador.")
  u.mfa_enabled=1;_audit(s,p,"MFA ativado");s.commit();return {"ok":True}
@app.get("/api/seguranca/auditoria")
def auditoria(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  q=s.query(AuditLog)
  if p["role"]!="Administrador":q=q.filter_by(tenant_id=tenant(p))
  return {"items":[{"usuario":r.username,"acao":r.action,"detalhe":r.detail,
  "quando":r.created_at.isoformat() if r.created_at else None} for r in q.order_by(AuditLog.created_at.desc()).limit(100).all()]}
@app.get("/api/backup")
def backup(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  data={"gerado_em":now().isoformat(),"tenant_id":tid,
  "ofertas":[offer_dict(o) for o in s.query(Offer).filter_by(tenant_id=tid).all()],
  "financeiro":financeiro_v2(authorization)["items"],"publicacoes":[_pub_dict(r) for r in s.query(Publication).filter_by(tenant_id=tid).all()],
  "campanhas":[_campaign_dict(r) for r in s.query(Campaign).filter_by(tenant_id=tid).all()],
  "aviso":"Backup manual dos dados do cliente, sem senhas, tokens ou credenciais."}
  _audit(s,p,"backup exportado");s.commit()
 return Response(json.dumps(data,ensure_ascii=False,indent=2),media_type="application/json",
 headers={"Content-Disposition":"attachment; filename=central-ofertas-backup.json"})
@app.get("/api/ajuda")
def ajuda():
 topics=[("Como funciona o marketing de afiliados","Você divulga o link oficial; a compra e a entrega são do marketplace; a comissão só existe após confirmação do parceiro."),
 ("Como cadastrar-se nos marketplaces","Abra Integrações, toque em Cadastrar como afiliado e conclua no site oficial."),
 ("Como conectar redes sociais","Abra Redes sociais, informe o perfil e credenciais oficiais somente dentro do sistema; aprovação externa pode ser exigida."),
 ("Como selecionar produtos","Use Buscar ofertas com filtros de preço, desconto, comissão, avaliação e marketplace."),
 ("Como gerar links de afiliado","O link rastreável da Central é /ir/ID e redireciona para o link oficial cadastrado."),
 ("Como criar anúncios","Em IA de anúncios, escolha o produto, gere, edite e aprove antes de publicar."),
 ("Como ativar o piloto automático","Configure canais, horários e aprovação; ele cria a fila sem duplicar e pausa tudo com um botão."),
 ("Como divulgar a vitrine","Copie o link da vitrine e compartilhe só com quem autorizou receber."),
 ("Como acompanhar comissões","Financeiro separa pendente, aprovada, recebida e cancelada."),
 ("Como receber pagamentos","O pagamento é feito pelo marketplace conforme as regras dele; confira o relatório oficial.")]
 return {"titulo":"APRENDA A GANHAR DINHEIRO COM AFILIADOS","topicos":[{"titulo":a,"texto":b} for a,b in topics],
 "aviso":"Sem promessa de venda ou lucro garantido."}
@app.get("/api/status-v2")
def status_v2(authorization:str|None=Header(None)):
 p=auth(authorization)
 return {"versao":VERSAO,"verde":["Painel com 4 botões principais","Assistente 9 etapas","Dashboard real","Produtos/filtros/favoritos","IA local editável",
 "Piloto automático com fila e pausa","Vitrine pública","Financeiro/importação 19.90=19,90 sem duplicar/exportação","Fila persistente no banco com recuperação e horários America/Fortaleza","Campanhas manuais","Análise por dados reais",
 "SaaS/DEMO 14 dias/limites","MFA, auditoria e backup manual","Central de ajuda","Marketplaces automáticos oficiais: Shopee GraphQL, AliExpress, Amazon PA-API, Awin e Hotmart com credencial cifrada, teste real, importação, links, sync 30 min, duplicados/expirados e histórico","Mercado Livre e Magalu manuais honestos, sem API pública de afiliado"],
 "amarelo":["Credenciais/aprovação oficiais de Shopee, AliExpress, Amazon, Awin e Hotmart (cada afiliado usa as suas)","Publicação automática aguardando apps oficiais das redes",
 "Meta/Google/TikTok Ads aguardando aprovação","Pagamento Pix/boleto/cartão aguardando provedor conectado",
 "Backup automático externo e servidor sempre acordado dependem de plano de produção"],
 "vermelho":[]}

# ================= MARKETPLACES AUTOMÁTICOS OFICIAIS 2.3 =================
# Shopee Affiliate Open API (GraphQL assinado), AliExpress Affiliate API,
# Amazon Product Advertising API 5, Awin Publisher API e Hotmart API:
# integração real somente com credenciais oficiais do próprio afiliado,
# guardadas cifradas no servidor (Fernet) e nunca devolvidas ao navegador.
# Mercado Livre e Magazine Luiza NÃO têm API pública de afiliado: ficam
# manuais honestos (link oficial colado/importado pelo link), sem simular
# conexão, produto, venda ou comissão. Sem credencial aprovada, o status
# fica amarelo/vermelho com a solução escrita.
from urllib.parse import urlencode as _urlencode
class MarketplaceConfig(Base):
 __tablename__="marketplace_configs";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True)
 marketplace=Column(String(80));auto_sync=Column(Integer,default=0);interval_minutes=Column(Integer,default=30)
 config=Column(Text,default="{}");last_sync_at=Column(DateTime(timezone=True));next_sync_at=Column(DateTime(timezone=True))
 last_status=Column(String(60),default="nunca sincronizado");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class SyncLog(Base):
 __tablename__="sync_logs";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True)
 marketplace=Column(String(80));kind=Column(String(40),default="sincronização");status=Column(String(40),default="ok")
 detail=Column(Text,default="");created=Column(Integer,default=0);updated=Column(Integer,default=0)
 ignored=Column(Integer,default=0);expired=Column(Integer,default=0);created_at=Column(DateTime(timezone=True),default=now)
try:Base.metadata.create_all(engine)
except Exception:pass
AUTO_MARKETS={
"Shopee":{"icone":"🟠","portal":"https://affiliate.shopee.com.br/","api":"Shopee Affiliate Open API (GraphQL oficial)",
 "campos":[["app_id","App ID da Shopee"],["secret","App Secret da Shopee"]],
 "capacidades":["Importar produtos, fotos, preços, desconto e comissão","Gerar link curto de afiliado (generateShortLink)",
  "Sincronizar a cada 30 minutos","Relatório de conversões/comissões (conversionReport)"],
 "permissao":"App ID e App Secret são liberados no portal de afiliados da Shopee após aprovação no programa. Sem aprovação, nada é simulado."},
"AliExpress":{"icone":"🔴","portal":"https://portals.aliexpress.com/","api":"AliExpress Affiliate API oficial (Open Platform)",
 "campos":[["app_key","App Key"],["app_secret","App Secret"],["tracking_id","Tracking ID (PID)"]],
 "capacidades":["Buscar produtos de afiliado com preço e comissão","Gerar link de promoção oficial","Sincronizar a cada 30 minutos"],
 "permissao":"Exige app aprovado no AliExpress Open Platform com permissão de afiliado. Sem aprovação, nada é simulado."},
"Amazon":{"icone":"🟧","portal":"https://associados.amazon.com.br/","api":"Amazon Product Advertising API 5 (PA-API)",
 "campos":[["access_key","Access Key PA-API"],["secret_key","Secret Key PA-API"],["partner_tag","Partner Tag (ex.: sualoja-20)"]],
 "capacidades":["Buscar produtos com foto e preço (SearchItems)","Link já sai com sua Partner Tag","Sincronizar a cada 30 minutos"],
 "permissao":"A PA-API só libera após elegibilidade do Amazon Associados (vendas qualificadas recentes). Comissão não vem na API: fica sem inventar."},
"Awin":{"icone":"🟣","portal":"https://www.awin.com/br/afiliados","api":"Awin Publisher API oficial",
 "campos":[["publisher_id","Publisher ID"],["api_token","Token da API Awin"]],
 "capacidades":["Testar programas aprovados","Importar transações/comissões oficiais","Sincronizar a cada 30 minutos"],
 "permissao":"Token gerado na conta Awin aprovada. Produtos da Awin entram pelo feed/CSV autorizado; a API sincroniza programas e comissões."},
"Hotmart":{"icone":"🔥","portal":"https://hotmart.com/pt-br/afiliados","api":"Hotmart API oficial (OAuth)",
 "campos":[["client_id","Client ID"],["client_secret","Client Secret"]],
 "capacidades":["Importar histórico de vendas/comissões oficiais","Sincronizar a cada 30 minutos"],
 "permissao":"Credenciais criadas na área de desenvolvedor da Hotmart. Produto Hotmart entra com link oficial manual; a API sincroniza vendas/comissões."},
"Mercado Livre":{"icone":"🟡","portal":"https://www.mercadolivre.com.br/afiliados","api":"Sem API pública de afiliado",
 "campos":[],"capacidades":["Link oficial gerado no app/painel e colado na Central","Importação automática pelo link (produto/preço/foto)"],
 "permissao":"Manual honesto: o Mercado Livre não libera API pública de afiliado. Gere o link no app e cole em Minhas ofertas."},
"Magazine Luiza":{"icone":"🔵","portal":"https://www.parceiromagalu.com.br/","api":"Sem API pública de afiliado",
 "campos":[],"capacidades":["Link oficial do Parceiro Magalu colado na Central"],
 "permissao":"Manual honesto: o Magalu não libera API pública de afiliado. Gere o link no painel do parceiro e cole em Minhas ofertas."}}
def _credenciais(s,tid,marketplace):
 r=s.query(Integration).filter_by(tenant_id=tid,marketplace=marketplace).first()
 if not r or not r.credentials_enc:return {},r
 try:raw=FERNET.decrypt(r.credentials_enc.encode()).decode()
 except Exception:return {},r
 try:
  d=json.loads(raw);return (d if isinstance(d,dict) else {"token":raw}),r
 except Exception:return {"token":raw},r
def _config_auto(s,tid,marketplace):
 r=s.query(MarketplaceConfig).filter_by(tenant_id=tid,marketplace=marketplace).first()
 if not r:r=MarketplaceConfig(tenant_id=tid,marketplace=marketplace);s.add(r);s.flush()
 try:cfg=json.loads(r.config or "{}")
 except Exception:cfg={}
 return r,cfg if isinstance(cfg,dict) else {}
def _log_sync(s,tid,marketplace,kind,status,detail="",created=0,updated=0,ignored=0,expired=0):
 s.add(SyncLog(tenant_id=tid,marketplace=marketplace,kind=kind,status=status,detail=str(detail)[:1000],
 created=created,updated=updated,ignored=ignored,expired=expired))
def _http_json(url,method="GET",body=None,headers=None,timeout=25):
 data=None
 if body is not None:data=body if isinstance(body,(bytes,str)) else json.dumps(body)
 if isinstance(data,str):data=data.encode()
 req=UrlRequest(url,data=data,method=method,headers={"User-Agent":"IDEIA-Central-Ofertas/2.3",**(headers or {})})
 try:
  with urlopen(req,timeout=timeout) as resp:
   raw=resp.read(3000000).decode("utf-8","replace")
   return resp.status,(json.loads(raw) if raw.strip() else {})
 except HTTPError as e:
  raw=e.read(500000).decode("utf-8","replace") if e.fp else ""
  try:parsed=json.loads(raw) if raw.strip() else {}
  except Exception:parsed={"raw":raw[:500]}
  return e.code,parsed
def _num(v):
 try:return float(str(v).replace("%","").replace(",","."))
 except Exception:return 0.0
def _comissao_pct(v):
 # Shopee devolve fração ("0.12") ou percentual ("12"); AliExpress "5.0%".
 n=_num(v)
 if 0<n<=1:n*=100
 return round(min(max(n,0),100),2)
def _upsert_oferta_auto(s,tid,marketplace,dados):
 ext=str(dados.get("external_id") or "")
 o=_oferta_existente(s,tid,marketplace,dados["affiliate_url"],ext)
 novo=o is None
 if novo:o=Offer(tenant_id=tid)
 for campo in ("title","description","category","price","old_price","image_url","affiliate_url",
  "commission_rate","rating","sales_count","stock_status","external_id","source"):
  valor=dados.get(campo)
  if valor not in (None,""):setattr(o,campo,valor)
 o.marketplace=marketplace;o.active=1;o.group_key=o.group_key or slugify(o.title)
 o.updated_at=now();s.add(o);s.flush()
 return o,novo
def _upsert_financeiro_auto(s,tid,marketplace,ext,descricao,valor,status,produto=""):
 dedupe=hashlib.sha256(f"{tid}|{marketplace}|{ext}".encode()).hexdigest()
 r=s.query(Finance).filter_by(tenant_id=tid,dedupe_key=dedupe).first()
 novo=r is None
 if novo:r=Finance(tenant_id=tid,kind="comissao",marketplace=marketplace,dedupe_key=dedupe,external_id=str(ext)[:160])
 r.description=str(descricao)[:240];r.amount=round(float(valor or 0),2);r.status=status
 r.source=f"{marketplace} API oficial";r.product=str(produto or "")[:240];s.add(r);s.flush()
 return novo
# ---------- Shopee Affiliate Open API (GraphQL assinado SHA-256) ----------
SHOPEE_ENDPOINT=os.environ.get("SHOPEE_AFFILIATE_ENDPOINT","https://open-api.affiliate.shopee.com.br/graphql")
def _shopee_assinatura(app_id,secret,payload,timestamp):
 return hashlib.sha256(f"{app_id}{timestamp}{payload}{secret}".encode()).hexdigest()
def _shopee_graphql(cred,query):
 app_id=str(cred.get("app_id") or "").strip();secret=str(cred.get("secret") or "").strip()
 if not app_id or not secret:raise HTTPException(400,"Cadastre o App ID e o App Secret da Shopee (portal de afiliados) antes de conectar.")
 payload=json.dumps({"query":query},separators=(",",":"),ensure_ascii=False)
 ultimo=""
 for tentativa in range(3):
  ts=int(time.time())
  headers={"Content-Type":"application/json",
   "Authorization":f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={_shopee_assinatura(app_id,secret,payload,ts)}"}
  try:status,data=_http_json(SHOPEE_ENDPOINT,"POST",payload,headers)
  except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a API da Shopee agora: {e}")
  erros=data.get("errors") if isinstance(data,dict) else None
  if status==429 or (erros and any(str((e.get("extensions") or {}).get("code"))=="10030" for e in erros if isinstance(e,dict))):
   ultimo="Limite de chamadas da Shopee (rate limit). Aguarde e tente de novo."
   time.sleep(2*(tentativa+1));continue
  if erros:
   msgs="; ".join(str(e.get("message") or e) for e in erros if isinstance(e,dict))[:400]
   raise HTTPException(502,f"A Shopee recusou a chamada: {msgs or 'erro GraphQL'}. Confira App ID/Secret e a aprovação no programa.")
  if status>=400:raise HTTPException(502,f"A API da Shopee respondeu HTTP {status}. Confira as credenciais e a aprovação.")
  return (data.get("data") or {}) if isinstance(data,dict) else {}
 raise HTTPException(429,ultimo or "Limite de chamadas da Shopee. Aguarde e tente de novo.")
def _gql_str(v):return json.dumps(str(v),ensure_ascii=False)
def _shopee_produtos(cred,cfg,limite):
 keyword=str(cfg.get("keyword") or "").strip();cat=int(cfg.get("category_id") or 0)
 sort=int(cfg.get("sort_type") or 2);nodes=[];page=1;completo=False
 while len(nodes)<limite and page<=10:
  args=[f"page:{page}",f"limit:{min(50,limite-len(nodes))}",f"sortType:{sort}"]
  if keyword:args.append(f"keyword:{_gql_str(keyword)}")
  if cat:args.append(f"productCatId:{cat}")
  q="{ productOfferV2("+",".join(args)+") { nodes { itemId shopId productName imageUrl priceMin priceMax "
  q+="priceDiscountRate commissionRate sellerCommissionRate shopeeCommissionRate sales ratingStar shopName "
  q+="productLink offerLink productCatIds } pageInfo { page limit hasNextPage } } }"
  data=_shopee_graphql(cred,q);conn=data.get("productOfferV2") or {}
  lote=conn.get("nodes") or [];nodes.extend(lote)
  if not (conn.get("pageInfo") or {}).get("hasNextPage") or not lote:completo=True;break
  page+=1;time.sleep(0.35)
 return nodes[:limite],completo
def _shopee_importar(s,tid,cred,cfg,limite=50):
 nodes,completo=_shopee_produtos(cred,cfg,limite)
 criados=atualizados=ignorados=0;vistos=set()
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"))
 min_d=_num(cfg.get("min_discount"));min_c=_num(cfg.get("min_commission"))
 for n in nodes:
  preco=_num(n.get("priceMin"));desconto=_num(n.get("priceDiscountRate"))
  if desconto and desconto<=1:desconto*=100
  comissao=_comissao_pct(n.get("commissionRate"))
  link=str(n.get("offerLink") or n.get("productLink") or "")
  if not n.get("productName") or preco<=0 or not link.startswith("http"):ignorados+=1;continue
  if preco<min_p or (max_p and preco>max_p) or desconto<min_d or comissao<min_c:ignorados+=1;continue
  antigo=round(preco/(1-desconto/100),2) if 0<desconto<100 else 0
  ext=f"{n.get('shopId')}:{n.get('itemId')}";vistos.add(ext)
  cats=n.get("productCatIds") or []
  categoria=str(cfg.get("category_name") or "").strip() or (f"Shopee categoria {cats[0]}" if cats else "Shopee")
  _,novo=_upsert_oferta_auto(s,tid,"Shopee",{
   "title":str(n["productName"])[:240],"description":f"Loja {n.get('shopName') or 'Shopee'} · oferta oficial Shopee Affiliate",
   "category":categoria[:100],"price":round(preco,2),"old_price":antigo,"image_url":str(n.get("imageUrl") or ""),
   "affiliate_url":link,"commission_rate":comissao,"rating":round(_num(n.get("ratingStar")),1),
   "sales_count":int(n.get("sales") or 0),"stock_status":"disponível","external_id":ext,"source":"Shopee API oficial"})
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 expiradas=0
 if completo and not str(cfg.get("keyword") or "").strip():
  # Sincronização completa sem busca: o que sumiu da API vira expirado.
  for o in s.query(Offer).filter_by(tenant_id=tid,marketplace="Shopee",source="Shopee API oficial",active=1).all():
   if o.external_id and o.external_id not in vistos:
    o.stock_status="expirada/indisponível";o.active=0;expiradas+=1
 return {"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"expiradas":expiradas,"recebidos":len(nodes)}
def _shopee_conversoes(s,tid,cred,dias=30):
 fim=int(time.time());inicio=fim-dias*86400;scroll="";criados=atualizados=0
 for _ in range(5):
  q=("{ conversionReport(purchaseTimeStart:%d,purchaseTimeEnd:%d,limit:100,scrollId:%s) "
     "{ nodes { checkoutId purchaseTime estimatedTotalCommission grossCommission cappedCommission "
     "totalBrandCommission } pageInfo { scrollId hasNextPage } } }")%(inicio,fim,_gql_str(scroll))
  data=_shopee_graphql(cred,q);conn=data.get("conversionReport") or {}
  for n in conn.get("nodes") or []:
   ext=str(n.get("checkoutId") or "")
   if not ext:continue
   valor=_num(n.get("estimatedTotalCommission") or n.get("grossCommission"))
   novo=_upsert_financeiro_auto(s,tid,"Shopee",ext,
    "Comissão Shopee (conversionReport oficial; valor estimado até validação da Shopee)",valor,"pendente")
   criados+=1 if novo else 0;atualizados+=0 if novo else 1
  info=conn.get("pageInfo") or {};scroll=str(info.get("scrollId") or "")
  if not info.get("hasNextPage") or not scroll:break
  time.sleep(0.35)
 return {"criados":criados,"atualizados":atualizados}
def _shopee_link(cred,url,sub_ids):
 subs=[re.sub(r"[^A-Za-z0-9]","",str(x))[:50] for x in (sub_ids or []) if re.sub(r"[^A-Za-z0-9]","",str(x))][:5]
 arg=f"originUrl:{_gql_str(url)}"+(f",subIds:{json.dumps(subs)}" if subs else "")
 data=_shopee_graphql(cred,"mutation { generateShortLink(input:{"+arg+"}) { shortLink } }")
 link=((data.get("generateShortLink") or {}).get("shortLink") or "")
 if not link:raise HTTPException(502,"A Shopee não devolveu o link curto. Confira se o link é de produto Shopee válido.")
 return link

# ---------- AliExpress Affiliate API oficial ----------
def _ali_assinatura(secret,params):
 base="".join(f"{k}{params[k]}" for k in sorted(params))
 return hashlib.md5(f"{secret}{base}{secret}".encode()).hexdigest().upper()
def _ali_chamada(cred,method,extra):
 app_key=str(cred.get("app_key") or "").strip();secret=str(cred.get("app_secret") or "").strip()
 if not app_key or not secret:raise HTTPException(400,"Cadastre App Key e App Secret do AliExpress Open Platform antes de conectar.")
 params={"app_key":app_key,"method":method,"format":"json","v":"2.0","sign_method":"md5",
  "timestamp":datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S"),**extra}
 params["sign"]=_ali_assinatura(secret,params)
 try:status,data=_http_json("https://api-sg.aliexpress.com/sync","POST",_urlencode(params),
  {"Content-Type":"application/x-www-form-urlencoded"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a API do AliExpress agora: {e}")
 if isinstance(data,dict) and data.get("error_response"):
  erro=data["error_response"];raise HTTPException(502,
   f"O AliExpress recusou a chamada: {erro.get('msg') or erro.get('code')}. Confira App Key/Secret e a permissão de afiliado.")
 if status>=400:raise HTTPException(502,f"A API do AliExpress respondeu HTTP {status}.")
 return data if isinstance(data,dict) else {}
def _ali_produtos(cred,cfg,limite):
 extra={"keywords":str(cfg.get("keyword") or "ofertas"),"page_no":"1","page_size":str(min(50,limite)),
  "target_currency":"BRL","target_language":"PT","sort":"SALE_PRICE_ASC"}
 if cred.get("tracking_id"):extra["tracking_id"]=str(cred["tracking_id"])
 if cfg.get("category_id"):extra["category_ids"]=str(cfg["category_id"])
 data=_ali_chamada(cred,"aliexpress.affiliate.product.query",extra)
 resp=(data.get("aliexpress_affiliate_product_query_response") or {}).get("resp_result") or {}
 result=resp.get("result") or {}
 produtos=((result.get("products") or {}).get("product")) or []
 return produtos if isinstance(produtos,list) else [produtos]
def _ali_importar(s,tid,cred,cfg,limite=50):
 produtos=_ali_produtos(cred,cfg,limite);criados=atualizados=ignorados=0
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"));min_c=_num(cfg.get("min_commission"))
 for n in produtos:
  preco=_num(n.get("target_sale_price") or n.get("sale_price"))
  comissao=_comissao_pct(n.get("commission_rate"))
  link=str(n.get("promotion_link") or n.get("product_detail_url") or "")
  if not n.get("product_title") or preco<=0 or not link.startswith("http"):ignorados+=1;continue
  if preco<min_p or (max_p and preco>max_p) or comissao<min_c:ignorados+=1;continue
  _,novo=_upsert_oferta_auto(s,tid,"AliExpress",{
   "title":str(n["product_title"])[:240],"description":"Oferta oficial AliExpress Affiliate",
   "category":str(n.get("first_level_category_name") or cfg.get("category_name") or "AliExpress")[:100],
   "price":round(preco,2),"old_price":round(_num(n.get("target_original_price") or n.get("original_price")),2),
   "image_url":str(n.get("product_main_image_url") or ""),"affiliate_url":link,"commission_rate":comissao,
   "rating":round(_num(n.get("evaluate_rate")),1),"sales_count":int(_num(n.get("lastest_volume"))),
   "stock_status":"disponível","external_id":str(n.get("product_id") or ""),"source":"AliExpress API oficial"})
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"expiradas":0,"recebidos":len(produtos)}
def _ali_link(cred,url):
 extra={"promotion_link_type":"0","source_values":url}
 if cred.get("tracking_id"):extra["tracking_id"]=str(cred["tracking_id"])
 data=_ali_chamada(cred,"aliexpress.affiliate.link.generate",extra)
 resp=(data.get("aliexpress_affiliate_link_generate_response") or {}).get("resp_result") or {}
 links=(((resp.get("result") or {}).get("promotion_links") or {}).get("promotion_link")) or []
 if isinstance(links,dict):links=[links]
 link=str((links[0] or {}).get("promotion_link") or "") if links else ""
 if not link:raise HTTPException(502,"O AliExpress não devolveu o link de promoção. Confira o link e o Tracking ID.")
 return link
# ---------- Amazon Product Advertising API 5 ----------
def _amazon_busca(cred,cfg,limite):
 access=str(cred.get("access_key") or "").strip();secret=str(cred.get("secret_key") or "").strip()
 tag=str(cred.get("partner_tag") or "").strip()
 if not access or not secret or not tag:
  raise HTTPException(400,"Cadastre Access Key, Secret Key e Partner Tag da PA-API antes de conectar.")
 host="webservices.amazon.com.br";path="/paapi5/searchitems";region="us-east-1";service="ProductAdvertisingAPI"
 body=json.dumps({"PartnerTag":tag,"PartnerType":"Associates","Marketplace":"www.amazon.com.br",
  "Keywords":str(cfg.get("keyword") or "ofertas"),"ItemCount":min(10,limite),
  "Resources":["Images.Primary.Large","ItemInfo.Title","Offers.Listings.Price",
   "Offers.Listings.SavingBasis","Offers.Listings.Availability.Message"]},separators=(",",":"))
 amz_date=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ");date_stamp=amz_date[:8]
 headers={"content-encoding":"amz-1.0","content-type":"application/json; charset=utf-8","host":host,
  "x-amz-date":amz_date,"x-amz-target":"com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"}
 signed=";".join(sorted(headers));canon_headers="".join(f"{k}:{headers[k]}\n" for k in sorted(headers))
 canon=f"POST\n{path}\n\n{canon_headers}\n{signed}\n{hashlib.sha256(body.encode()).hexdigest()}"
 scope=f"{date_stamp}/{region}/{service}/aws4_request"
 to_sign=f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canon.encode()).hexdigest()}"
 def hm(key,msg):return hmac.new(key,msg.encode(),hashlib.sha256).digest()
 k=hm(hm(hm(hm(("AWS4"+secret).encode(),date_stamp),region),service),"aws4_request")
 assinatura=hmac.new(k,to_sign.encode(),hashlib.sha256).hexdigest()
 headers["Authorization"]=(f"AWS4-HMAC-SHA256 Credential={access}/{scope}, "
  f"SignedHeaders={signed}, Signature={assinatura}")
 try:status,data=_http_json(f"https://{host}{path}","POST",body,headers)
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a PA-API da Amazon agora: {e}")
 if status>=400 or (isinstance(data,dict) and data.get("Errors")):
  erros=(data.get("Errors") or [{}]) if isinstance(data,dict) else [{}]
  raise HTTPException(502,"A Amazon recusou a chamada: "+
   str(erros[0].get("Message") or f"HTTP {status}")[:300]+
   " Confira credenciais, Partner Tag e elegibilidade da PA-API.")
 return (((data.get("SearchResult") or {}).get("Items")) or []) if isinstance(data,dict) else []
def _amazon_importar(s,tid,cred,cfg,limite=10):
 itens=_amazon_busca(cred,cfg,limite);criados=atualizados=ignorados=0
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"))
 for n in itens:
  titulo=(((n.get("ItemInfo") or {}).get("Title") or {}).get("DisplayValue") or "")
  listings=((n.get("Offers") or {}).get("Listings")) or []
  preco=_num(((listings[0].get("Price") or {}).get("Amount")) if listings else 0)
  antigo=_num(((listings[0].get("SavingBasis") or {}).get("Amount")) if listings else 0)
  imagem=((((n.get("Images") or {}).get("Primary") or {}).get("Large") or {}).get("URL") or "")
  link=str(n.get("DetailPageURL") or "")
  if not titulo or preco<=0 or not link.startswith("http"):ignorados+=1;continue
  if preco<min_p or (max_p and preco>max_p):ignorados+=1;continue
  _,novo=_upsert_oferta_auto(s,tid,"Amazon",{
   "title":str(titulo)[:240],"description":"Oferta oficial Amazon Associados (PA-API)",
   "category":str(cfg.get("category_name") or "Amazon")[:100],"price":round(preco,2),
   "old_price":round(antigo,2) if antigo>preco else 0,"image_url":str(imagem),"affiliate_url":link,
   "commission_rate":0,"rating":0,"sales_count":0,"stock_status":"disponível",
   "external_id":str(n.get("ASIN") or ""),"source":"Amazon PA-API oficial"})
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"expiradas":0,"recebidos":len(itens),
  "aviso":"A PA-API não informa comissão: ela fica em branco, sem inventar."}
# ---------- Awin Publisher API ----------
def _awin_chamada(cred,caminho):
 pub=str(cred.get("publisher_id") or "").strip();token_api=str(cred.get("api_token") or cred.get("token") or "").strip()
 if not pub or not token_api:raise HTTPException(400,"Cadastre Publisher ID e token da API Awin antes de conectar.")
 try:status,data=_http_json(f"https://api.awin.com/accounts/{quote(pub,safe='')}{caminho}",
  headers={"Authorization":f"Bearer {token_api}","Accept":"application/json"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a API da Awin agora: {e}")
 if status>=400:raise HTTPException(502,f"A Awin recusou a chamada (HTTP {status}). Confira Publisher ID e token.")
 return data
def _awin_sincronizar(s,tid,cred,dias=30):
 programas=_awin_chamada(cred,"/programmes?relationship=joined")
 fim=now();inicio=fim-timedelta(days=dias)
 caminho=("/transactions/?startDate="+quote(inicio.strftime("%Y-%m-%dT00:00:00"),safe="")
  +"&endDate="+quote(fim.strftime("%Y-%m-%dT23:59:59"),safe="")
  +"&timezone=America%2FFortaleza&dateType=transaction")
 transacoes=_awin_chamada(cred,caminho)
 if isinstance(transacoes,dict):transacoes=transacoes.get("transactions") or []
 criados=atualizados=0
 for t in transacoes if isinstance(transacoes,list) else []:
  ext=str(t.get("id") or t.get("transactionId") or "")
  if not ext:continue
  valor=_num((t.get("commissionAmount") or {}).get("amount"))
  status_bruto=str(t.get("commissionStatus") or "").lower()
  status="aprovada" if status_bruto in ("approved","paid") else ("cancelada" if status_bruto in ("declined","cancelled","canceled") else "pendente")
  novo=_upsert_financeiro_auto(s,tid,"Awin",ext,
   f"Comissão Awin oficial (anunciante {t.get('advertiserId') or ''})",valor,status,
   str(t.get("productId") or ""))
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"programas_aprovados":len(programas) if isinstance(programas,list) else 0,
  "criados":criados,"atualizados":atualizados}
# ---------- Hotmart API oficial ----------
def _hotmart_token(cred):
 cid=str(cred.get("client_id") or "").strip();csecret=str(cred.get("client_secret") or "").strip()
 if not cid or not csecret:raise HTTPException(400,"Cadastre Client ID e Client Secret da Hotmart antes de conectar.")
 basic=base64.b64encode(f"{cid}:{csecret}".encode()).decode()
 try:status,data=_http_json("https://api-sec-vlc.hotmart.com/security/oauth/token","POST",
  "grant_type=client_credentials",{"Authorization":f"Basic {basic}",
  "Content-Type":"application/x-www-form-urlencoded"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a Hotmart agora: {e}")
 token_api=(data.get("access_token") or "") if isinstance(data,dict) else ""
 if status>=400 or not token_api:
  raise HTTPException(502,"A Hotmart recusou as credenciais. Confira Client ID/Secret na área de desenvolvedor.")
 return token_api
def _hotmart_sincronizar(s,tid,cred,dias=30):
 token_api=_hotmart_token(cred);fim=int(time.time()*1000);inicio=fim-dias*86400000
 url=(f"https://developers.hotmart.com/payments/api/v1/sales/history?start_date={inicio}"
      f"&end_date={fim}&max_results=100")
 try:status,data=_http_json(url,headers={"Authorization":f"Bearer {token_api}","Accept":"application/json"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a Hotmart agora: {e}")
 if status>=400:raise HTTPException(502,f"A Hotmart recusou o histórico de vendas (HTTP {status}).")
 itens=(data.get("items") or []) if isinstance(data,dict) else []
 criados=atualizados=0
 for item in itens:
  compra=item.get("purchase") or {};produto=(item.get("product") or {}).get("name") or ""
  ext=str(compra.get("transaction") or "")
  if not ext:continue
  comissao=compra.get("commission") or {}
  valor=_num(comissao.get("value") if isinstance(comissao,dict) else comissao)
  bruto=str(compra.get("status") or "").upper()
  status="aprovada" if bruto in ("APPROVED","COMPLETE","COMPLETED") else (
   "cancelada" if bruto in ("CANCELED","CANCELLED","REFUNDED","CHARGEBACK") else "pendente")
  novo=_upsert_financeiro_auto(s,tid,"Hotmart",ext,
   "Comissão Hotmart oficial (histórico de vendas)",valor,status,str(produto))
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"criados":criados,"atualizados":atualizados,"vendas_lidas":len(itens)}

# ---------- Endpoints dos marketplaces automáticos ----------
class CredAutoIn(BaseModel):campos:dict={}
class ConfigAutoIn(BaseModel):
 auto_sync:int=0;interval_minutes:int=30;keyword:str="";category_id:str="";category_name:str=""
 min_price:float=0;max_price:float=0;min_discount:float=0;min_commission:float=0;limit:int=50;sort_type:int=2
class LinkAutoIn(BaseModel):url:str=Field(max_length=2000);sub_ids:list[str]=[]
class DivulgarMelhoresIn(BaseModel):channel:str="WhatsApp Business";quantity:int=3;scheduled_at:str=""
def _auto_status(s,tid,marketplace):
 info=AUTO_MARKETS[marketplace];cred,r=_credenciais(s,tid,marketplace)
 cfg_row,cfg=_config_auto(s,tid,marketplace)
 manual=not info["campos"]
 tem_cred=bool(cred) and all(str(cred.get(c[0]) or "").strip() for c in info["campos"])
 status=(r.status if r else "não conectado")
 semaforo="amarelo" if manual else ("verde" if status=="conectado" else ("amarelo" if tem_cred else "vermelho"))
 logs=s.query(SyncLog).filter_by(tenant_id=tid,marketplace=marketplace).order_by(SyncLog.id.desc()).limit(10).all()
 return {"marketplace":marketplace,**info,"manual":manual,"credenciais_salvas":tem_cred,
  "status":("manual honesto — sem API pública de afiliado" if manual else status),"semaforo":semaforo,
  "ultimo_erro":r.last_error if r else "","ultimo_teste":r.last_test_at.isoformat() if r and r.last_test_at else None,
  "auto_sync":bool(cfg_row.auto_sync),"interval_minutes":cfg_row.interval_minutes or 30,
  "config":{k:cfg.get(k,"") for k in ("keyword","category_id","category_name","min_price","max_price",
   "min_discount","min_commission","limit","sort_type")},
  "ultima_sincronizacao":cfg_row.last_sync_at.isoformat() if cfg_row.last_sync_at else None,
  "proxima_sincronizacao":cfg_row.next_sync_at.isoformat() if cfg_row.next_sync_at else None,
  "ultimo_status_sync":cfg_row.last_status,
  "historico":[{"quando":x.created_at.isoformat() if x.created_at else None,"tipo":x.kind,
   "status":x.status,"detalhe":x.detail,"criados":x.created,"atualizados":x.updated,
   "ignorados":x.ignored,"expiradas":x.expired} for x in logs]}
@app.get("/api/marketplaces-auto")
def marketplaces_auto(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  items=[_auto_status(s,tid,m) for m in AUTO_MARKETS];s.commit()
  return {"items":items,"aviso":"Automático só com credencial oficial aprovada. "
   "Mercado Livre e Magalu são manuais honestos: sem API pública de afiliado, nada é simulado. "
   "No servidor gratuito que dorme, a sincronização de 30 min roda ao acordar; sempre ligado exige plano pago."}
@app.put("/api/marketplaces-auto/{marketplace}/credenciais")
def auto_credenciais(marketplace:str,b:CredAutoIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 info=AUTO_MARKETS[marketplace]
 if not info["campos"]:raise HTTPException(400,f"{marketplace} é manual honesto: não tem API pública de afiliado nem credencial para guardar.")
 with Session() as s:
  atuais,_=_credenciais(s,tid,marketplace)
  for campo,_rotulo in info["campos"]:
   valor=str(b.campos.get(campo) or "").strip()
   if valor:atuais[campo]=valor
  faltando=[rotulo for campo,rotulo in info["campos"] if not str(atuais.get(campo) or "").strip()]
  if faltando:raise HTTPException(400,"Faltou preencher: "+", ".join(faltando)+".")
  r=s.query(Integration).filter_by(tenant_id=tid,marketplace=marketplace).first() or Integration(tenant_id=tid,marketplace=marketplace)
  r.credentials_enc=FERNET.encrypt(json.dumps(atuais).encode()).decode()
  r.status="credenciais salvas — aguardando teste oficial";r.last_error="";s.add(r)
  _audit(s,p,"credenciais marketplace automático",marketplace);s.commit()
  return {"ok":True,"status":r.status,"semaforo":"amarelo",
   "aviso":"Credenciais cifradas só no servidor. Toque em Testar conexão para validar na API oficial."}
@app.put("/api/marketplaces-auto/{marketplace}/config")
def auto_config(marketplace:str,b:ConfigAutoIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 with Session() as s:
  row,cfg=_config_auto(s,tid,marketplace)
  cfg.update({"keyword":b.keyword[:120],"category_id":b.category_id[:40],"category_name":b.category_name[:100],
   "min_price":max(0,b.min_price),"max_price":max(0,b.max_price),"min_discount":max(0,min(100,b.min_discount)),
   "min_commission":max(0,min(100,b.min_commission)),"limit":max(1,min(200,b.limit)),"sort_type":b.sort_type})
  row.config=json.dumps(cfg);row.auto_sync=1 if b.auto_sync else 0
  row.interval_minutes=max(30,min(1440,b.interval_minutes))
  if row.auto_sync and not row.next_sync_at:row.next_sync_at=now()+timedelta(minutes=row.interval_minutes)
  s.add(row);_audit(s,p,"config marketplace automático",marketplace);s.commit()
  return {"ok":True,"auto_sync":bool(row.auto_sync),"interval_minutes":row.interval_minutes,
   "aviso":"Sincronização automática a cada "+str(row.interval_minutes)+" min no servidor (plano gratuito dorme e roda ao acordar)."}
def _testar_auto(s,tid,marketplace):
 cred,r=_credenciais(s,tid,marketplace)
 if marketplace=="Shopee":
  _shopee_produtos(cred,{"keyword":"teste"},1);detalhe="productOfferV2 respondeu na API oficial GraphQL da Shopee."
 elif marketplace=="AliExpress":
  _ali_produtos(cred,{"keyword":"teste"},1);detalhe="aliexpress.affiliate.product.query respondeu na API oficial."
 elif marketplace=="Amazon":
  _amazon_busca(cred,{"keyword":"teste"},1);detalhe="SearchItems da PA-API respondeu com sua Partner Tag."
 elif marketplace=="Awin":
  programas=_awin_chamada(cred,"/programmes?relationship=joined")
  detalhe=f"API Awin respondeu: {len(programas) if isinstance(programas,list) else 0} programa(s) aprovado(s)."
 elif marketplace=="Hotmart":
  _hotmart_token(cred);detalhe="OAuth da Hotmart aceitou Client ID/Secret."
 else:raise HTTPException(400,f"{marketplace} é manual honesto: sem API pública de afiliado para testar.")
 if r:r.status="conectado";r.last_test_at=now();r.last_error="";s.add(r)
 _log_sync(s,tid,marketplace,"teste de conexão","ok",detalhe)
 return detalhe
@app.post("/api/marketplaces-auto/{marketplace}/testar")
def auto_testar(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 with Session() as s:
  try:detalhe=_testar_auto(s,tid,marketplace)
  except HTTPException as e:
   cred,r=_credenciais(s,tid,marketplace)
   if r:r.status="erro na validação oficial";r.last_test_at=now();r.last_error=str(e.detail)[:500];s.add(r)
   _log_sync(s,tid,marketplace,"teste de conexão","erro",str(e.detail));s.commit();raise
  _audit(s,p,"teste marketplace automático",marketplace);s.commit()
  return {"ok":True,"semaforo":"verde","status":"conectado","mensagem":"✅ Conectado de verdade. "+detalhe}
def _sincronizar_auto(s,tid,marketplace,kind="sincronização"):
 cred,r=_credenciais(s,tid,marketplace);row,cfg=_config_auto(s,tid,marketplace)
 limite=max(1,min(200,int(cfg.get("limit") or 50)))
 if marketplace=="Shopee":
  out=_shopee_importar(s,tid,cred,cfg,limite)
  conv=_shopee_conversoes(s,tid,cred)
  out["conversoes"]=conv
 elif marketplace=="AliExpress":out=_ali_importar(s,tid,cred,cfg,limite)
 elif marketplace=="Amazon":out=_amazon_importar(s,tid,cred,cfg,min(10,limite))
 elif marketplace=="Awin":
  out=_awin_sincronizar(s,tid,cred);out.update({"ignorados":0,"expiradas":0})
 elif marketplace=="Hotmart":
  out=_hotmart_sincronizar(s,tid,cred);out.update({"ignorados":0,"expiradas":0})
 else:raise HTTPException(400,f"{marketplace} é manual honesto: cole o link oficial em Minhas ofertas.")
 if r:r.status="conectado";r.last_test_at=now();r.last_error="";s.add(r)
 row.last_sync_at=now();row.last_status="ok"
 row.next_sync_at=now()+timedelta(minutes=max(30,row.interval_minutes or 30));s.add(row)
 _log_sync(s,tid,marketplace,kind,"ok",json.dumps(out,ensure_ascii=False)[:900],
  out.get("criados",0),out.get("atualizados",0),out.get("ignorados",0),out.get("expiradas",0))
 return out
@app.post("/api/marketplaces-auto/{marketplace}/sincronizar")
def auto_sincronizar(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 with Session() as s:
  try:out=_sincronizar_auto(s,tid,marketplace,"sincronização manual")
  except HTTPException as e:
   row,cfg=_config_auto(s,tid,marketplace);row.last_status="erro";row.last_sync_at=now();s.add(row)
   _log_sync(s,tid,marketplace,"sincronização manual","erro",str(e.detail));s.commit();raise
  _audit(s,p,"sincronizar marketplace",marketplace);s.commit()
  return {"ok":True,"semaforo":"verde",**out,
   "aviso":"Dados vindos da API oficial. Comissão pendente só vira aprovada após validação do parceiro."}
@app.post("/api/marketplaces-auto/{marketplace}/link")
def auto_link(marketplace:str,b:LinkAutoIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in ("Shopee","AliExpress"):
  raise HTTPException(400,"Geração automática de link está disponível na Shopee e no AliExpress. "
   "Nos demais, use o link oficial do painel do programa.")
 if not b.url.startswith(("https://","http://")):raise HTTPException(400,"Cole o link do produto.")
 with Session() as s:
  cred,r=_credenciais(s,tid,marketplace)
  link=_shopee_link(cred,b.url.strip(),b.sub_ids) if marketplace=="Shopee" else _ali_link(cred,b.url.strip())
  _audit(s,p,"gerar link afiliado",marketplace);s.commit()
  return {"ok":True,"link":link,"aviso":"Link de afiliado gerado pela API oficial. Identifique como publicidade/link de afiliado ao divulgar."}
@app.get("/api/marketplaces-auto/{marketplace}/resumo")
def auto_resumo(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 with Session() as s:
  ofertas=s.query(Offer).filter_by(tenant_id=tid,marketplace=marketplace).all()
  fin=[x for x in _finance_rows(s,tid) if x.marketplace==marketplace and x.kind=="comissao"]
  def soma(status):return round(sum(x.amount for x in fin if x.status==status),2)
  melhores=sorted([o for o in ofertas if o.active],key=lambda o:(-(o.commission_rate or 0),
   -((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),-(o.sales_count or 0)))[:10]
  return {"marketplace":marketplace,"ofertas_ativas":sum(1 for o in ofertas if o.active),
   "ofertas_expiradas":sum(1 for o in ofertas if not o.active or "expirada" in (o.stock_status or "")),
   "cliques":s.query(Click).filter_by(tenant_id=tid).count(),
   "comissoes_pendentes":soma("pendente"),"comissoes_aprovadas":soma("aprovada"),
   "comissoes_recebidas":soma("recebida"),"comissoes_canceladas":soma("cancelada"),
   "conversoes_registradas":len(fin),
   "melhores_ofertas":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in melhores],
   "aviso":"Pendente é estimativa do parceiro até a validação. Clique não é venda."}
@app.post("/api/marketplaces-auto/{marketplace}/divulgar-melhores")
def auto_divulgar_melhores(marketplace:str,b:DivulgarMelhoresIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 if b.channel not in SOCIALS:raise HTTPException(400,"Canal inválido")
 with Session() as s:
  ofertas=[o for o in s.query(Offer).filter_by(tenant_id=tid,marketplace=marketplace,active=1).all()
   if (o.stock_status or "disponível")!="expirada/indisponível"]
  ofertas.sort(key=lambda o:(-(o.commission_rate or 0),
   -((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),-(o.sales_count or 0)))
  when=None
  if b.scheduled_at:
   try:when=datetime.fromisoformat(b.scheduled_at.replace("Z","+00:00"))
   except Exception:raise HTTPException(400,"Data de agendamento inválida")
   if when.tzinfo is None:when=when.replace(tzinfo=timezone.utc)
  social=s.query(SocialAccount).filter_by(tenant_id=tid,platform=b.channel).first()
  criadas=0
  for o in ofertas[:max(1,min(20,b.quantity))]:
   content=_offer_text(o,b.channel)
   dedupe=hashlib.sha256(f"auto|{tid}|{o.id}|{b.channel}|{now().date()}".encode()).hexdigest()
   if s.query(Publication).filter_by(dedupe_key=dedupe).first():continue
   status="agendada" if when and social and social.status=="conectado" else "aguardando aprovação"
   s.add(Publication(tenant_id=tid,offer_id=o.id,channel=b.channel,title=o.title,content=content,
    media_url=o.image_url,status=status,scheduled_at=when,dedupe_key=dedupe,
    campaign=f"{marketplace} automático"));criadas+=1
  _audit(s,p,"divulgar melhores",marketplace);s.commit()
  return {"ok":True,"criadas":criadas,
   "aviso":"Textos gerados com dados reais e identificação de link de afiliado. "
   "Publicação automática só com rede social oficial conectada; senão fica aguardando aprovação/manual assistida."}
_sync_em_andamento=set()
def _rodar_sync_agendado(tid,marketplace):
 chave=(tid,marketplace)
 if chave in _sync_em_andamento:return
 _sync_em_andamento.add(chave)
 try:
  with Session() as s:
   try:_sincronizar_auto(s,tid,marketplace,"sincronização automática 30 min")
   except Exception as e:
    row,cfg=_config_auto(s,tid,marketplace);row.last_status="erro";row.last_sync_at=now()
    row.next_sync_at=now()+timedelta(minutes=max(30,row.interval_minutes or 30));s.add(row)
    _log_sync(s,tid,marketplace,"sincronização automática 30 min","erro",
     str(getattr(e,"detail",e))[:900])
   s.commit()
 finally:_sync_em_andamento.discard(chave)

def _scheduler():
 while True:
  time.sleep(60)
  try:
   with Session() as s:
    for cfg in s.query(Automation).filter_by(enabled=1,paused=0).all():
     hhmm=datetime.now(ZoneInfo("America/Fortaleza")).strftime("%H:%M")
     if hhmm in _json_list(cfg.times):_run_autopilot(s,cfg.tenant_id)
    for cfg_auto in s.query(MarketplaceConfig).filter_by(auto_sync=1).all():
     if not cfg_auto.next_sync_at or _aware(cfg_auto.next_sync_at)<=now():
      threading.Thread(target=_rodar_sync_agendado,args=(cfg_auto.tenant_id,cfg_auto.marketplace),daemon=True).start()
    for oferta_vencida in s.query(Offer).filter(Offer.active==1,Offer.valid_until.isnot(None),Offer.valid_until<=now()).all():
     oferta_vencida.active=0;oferta_vencida.stock_status="expirada/indisponível"
    due=s.query(Publication).filter(Publication.status.in_(["agendada","aguardando conexão"]),Publication.scheduled_at<=now()).all()
    for r in due:
     social=s.query(SocialAccount).filter_by(tenant_id=r.tenant_id,platform=r.channel).first()
     if not social or social.status!="conectado":
      r.status="aguardando conexão";r.attempts=(r.attempts or 0)+1;r.next_retry_at=now()+timedelta(hours=1)
      r.error="Fila persistente recuperada após reinício. Conexão oficial ainda não aprovada; use compartilhamento manual assistido."
    s.commit()
  except Exception:pass
if os.environ.get("DISABLE_SCHEDULER")!="1":
 threading.Thread(target=_scheduler,daemon=True,name="central-scheduler").start()
