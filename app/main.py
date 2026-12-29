
"""IDEIA TECNOLOGIA Central de Ofertas etapa1. Integrações só credenciais oficiais, sem simular vendas/comissões."""
import base64,csv,hashlib,smtplib,hmac,io,json,math,os,re,secrets,struct,threading,time,unicodedata,zipfile,zlib
from html import escape as hesc,unescape as hunesc
from email.message import EmailMessage
from urllib.error import HTTPError,URLError
from urllib.parse import parse_qs,quote,urlencode,urljoin,urlparse
from urllib.request import Request as UrlRequest,urlopen
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP
from zoneinfo import ZoneInfo
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse,JSONResponse,RedirectResponse,Response
from pydantic import BaseModel,Field
from sqlalchemy import Column,DateTime,Float,Integer,LargeBinary,String,Text,create_engine,inspect,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent; VERSAO="2.9.0"
# SEGURANÇA WhatsApp (28/12/2026): kill-switch FIXO no código, padrão
# DESLIGADO e sem variável de ambiente para religar. Nenhum envio
# automático, QR, bot ou conector não-oficial de WhatsApp nesta Central:
# o canal é só compartilhamento manual do usuário (link wa.me). A fila
# WhatsApp existente fica pausada/manual, sem apagar histórico. Facebook/
# Instagram oficiais (Meta) NÃO são afetados. Religar exige conexão
# oficial da Meta aprovada + nova versão do código.
WHATSAPP_AUTOMATICO=False
WHATSAPP_STATUS="WhatsApp desconectado por segurança — somente conexão oficial; compartilhe manualmente"
def _eh_whatsapp(canal):return str(canal or "").strip().lower().startswith("whatsapp")
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'central.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x): DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"): (BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","central_ofertas")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args); Session=sessionmaker(bind=engine); Base=declarative_base()
PRODUCAO=os.environ.get("RENDER","").lower() in ("true","1") or os.environ.get("APP_ENV","").lower()=="production"
SECRET=os.environ.get("SECRET_KEY","").strip()
if PRODUCAO and (len(SECRET)<32 or SECRET=="dev-central-ofertas"):
 raise RuntimeError("Configure SECRET_KEY estável e forte no ambiente de produção antes de iniciar.")
SECRET=SECRET or "dev-central-ofertas"
FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
def _senha_admin_forte(senha):
 return len(senha)>=12 and any(c.isalpha() for c in senha) and any(c.isdigit() for c in senha) and senha.lower()!="admin123"

MARKETS=["Mercado Livre","Shopee","Amazon","AliExpress","Magazine Luiza","Americanas","Awin","Hotmart","Eduzz","Monetizze","SHEIN","Casas Bahia","KaBuM!","Outro"]
MARKET_INFO={
"Mercado Livre":{"icone":"🟡","cadastro":"https://www.mercadolivre.com.br/afiliados","api":"Manual honesto: sem API pública de afiliado; link oficial + importação pelo link"},
"Shopee":{"icone":"🟠","cadastro":"https://affiliate.shopee.com.br/","api":"Shopee Affiliate Open API GraphQL oficial — conecte em Marketplaces automáticos"},
"Amazon":{"icone":"🟧","cadastro":"https://associados.amazon.com.br/","api":"Amazon Creators API oficial — exige novas credenciais e elegibilidade"},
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
"WhatsApp Business":{"icone":"💬","cadastro":"https://business.whatsapp.com/","regra":"WhatsApp desconectado por segurança — somente conexão oficial; compartilhe manualmente (link wa.me, 1 toque seu). Sem QR/bot/conector não-oficial."},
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
 if str(affiliate_url or "").strip().rstrip("/").endswith("/25zwXtC") and "brinox" in slugify(titulo) and preco>=899 and antigo in (0,899,899.0,899.99):
  preco,antigo=289.99,899.99
 if antigo and antigo<=preco:antigo=0
 return titulo,round(preco,2),round(antigo,2)
class User(Base):
 __tablename__="users";id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");slug=Column(String(100),unique=True);password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);plan=Column(String(30),default="gratuito");theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);mfa_secret_enc=Column(Text,default="");mfa_enabled=Column(Integer,default=0);logo_url=Column(Text,default="");banner_url=Column(Text,default="");social_links=Column(Text,default="{}");created_at=Column(DateTime(timezone=True),default=now)
class Offer(Base):
 __tablename__="offers";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);title=Column(String(240));description=Column(Text,default="");category=Column(String(100),default="Geral");marketplace=Column(String(80));price=Column(Float);old_price=Column(Float,default=0);freight=Column(Float,default=0);coupon=Column(String(80),default="");image_url=Column(Text,default="");images=Column(Text,default="[]");affiliate_url=Column(Text);group_key=Column(String(160),default="",index=True);featured=Column(Integer,default=0);flash=Column(Integer,default=0);active=Column(Integer,default=1);commission_rate=Column(Float,default=0);rating=Column(Float,default=0);sales_count=Column(Integer,default=0);favorite=Column(Integer,default=0);source=Column(String(40),default="manual");external_id=Column(String(160),default="");stock_status=Column(String(40),default="disponível");last_sync_at=Column(DateTime(timezone=True));last_sync_status=Column(String(80),default="");last_sync_detail=Column(Text,default="");valid_until=Column(DateTime(timezone=True));updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Click(Base):
 __tablename__="clicks";id=Column(Integer,primary_key=True);offer_id=Column(Integer,index=True);tenant_id=Column(Integer);origin=Column(String(80),default="vitrine");campaign=Column(String(160),default="");created_at=Column(DateTime(timezone=True),default=now)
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
 data=Column(LargeBinary,nullable=False);ocr_text=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class AffiliateProfile(Base):
 __tablename__="affiliate_profiles";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,unique=True,index=True);display_name=Column(String(160),default="");niche=Column(String(160),default="");categories=Column(Text,default="[]");bio=Column(Text,default="");logo_url=Column(Text,default="");banner_url=Column(Text,default="");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Onboarding(Base):
 __tablename__="onboarding";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,unique=True,index=True);step=Column(Integer,default=1);done=Column(Text,default="[]");data=Column(Text,default="{}");updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class SocialAccount(Base):
 __tablename__="social_accounts";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);platform=Column(String(60));handle=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(60),default="não conectado");consent=Column(Integer,default=0);token_expires_at=Column(DateTime(timezone=True));last_error=Column(Text,default="");external_id=Column(String(80),default="");account_name=Column(String(200),default="");last_test_at=Column(DateTime(timezone=True));updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Publication(Base):
 __tablename__="publications";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);offer_id=Column(Integer,index=True);channel=Column(String(60));title=Column(String(240),default="");content=Column(Text,default="");media_url=Column(Text,default="");status=Column(String(50),default="rascunho");scheduled_at=Column(DateTime(timezone=True));published_at=Column(DateTime(timezone=True));error=Column(Text,default="");dedupe_key=Column(String(200),unique=True);campaign=Column(String(160),default="");attempts=Column(Integer,default=0);next_retry_at=Column(DateTime(timezone=True));external_id=Column(String(120),default="");external_url=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class PublicationLog(Base):
 __tablename__="publication_logs";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);publication_id=Column(Integer,index=True);title=Column(String(240),default="");channel=Column(String(60),default="");action=Column(String(80));detail=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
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

class PasswordReset(Base):
 __tablename__="password_resets";id=Column(Integer,primary_key=True);user_id=Column(Integer,index=True);token_hash=Column(String(64),unique=True,index=True);expires_at=Column(DateTime(timezone=True));used_at=Column(DateTime(timezone=True));created_at=Column(DateTime(timezone=True),default=now)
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
def _migrar_colunas():
 # Manutencao 2.5.0: tabelas antigas no Postgres nao ganham colunas novas
 # com create_all. Migracao somente aditiva (ADD COLUMN), sem apagar nem
 # alterar dados: preserva clientes/produtos/configuracoes. Reversivel por
 # redeploy da versao anterior (colunas novas sao ignoradas por ela).
 adicionadas=[]
 insp=inspect(engine)
 for tabela in Base.metadata.sorted_tables:
  try: existentes={c["name"] for c in insp.get_columns(tabela.name,schema=SCHEMA if DB.startswith("postgresql") else None)}
  except Exception: continue
  for coluna in tabela.columns:
   if coluna.name in existentes: continue
   tipo=coluna.type.compile(dialect=engine.dialect)
   padrao=""
   if coluna.default is not None and getattr(coluna.default,"arg",None) is not None and not callable(coluna.default.arg):
    v=coluna.default.arg
    padrao=" DEFAULT "+(str(v) if isinstance(v,(int,float)) else "'"+str(v).replace("'","''")+"'")
   try:
    with engine.begin() as c:
     c.execute(text(f'ALTER TABLE "{tabela.name}" ADD COLUMN "{coluna.name}" {tipo}{padrao}'))
    adicionadas.append(f"{tabela.name}.{coluna.name}")
   except Exception: pass
 return adicionadas
MIGRACAO_250=_migrar_colunas()
def _configurar_admin(s, senha_admin, reset_id="", producao=PRODUCAO):
 # Redefinição exclusivamente pelo ambiente privado do servidor, uma vez por ID.
 # Não redefine a senha a cada deploy e não altera MFA, papel, conta ou produtos.
 admin=s.query(User).filter_by(username="admin").with_for_update().first()
 if admin and (admin.role!="Administrador" or (admin.tenant_id or 0)!=0):
  print("[admin] conta existente incompatível; nenhuma alteração realizada.",flush=True)
  return
 if reset_id and producao:
  if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}",reset_id) or not _senha_admin_forte(senha_admin):
   print("[admin] redefinição não aplicada: confira ADMIN_PASSWORD e ADMIN_PASSWORD_RESET_ID.",flush=True)
   return
  chave="admin_reset_"+hashlib.sha256(reset_id.encode()).hexdigest()
  if s.query(Setting).filter_by(key=chave).first():return
  if not admin or not admin.active:
   print("[admin] redefinição não aplicada: administrador inexistente ou bloqueado.",flush=True)
   return
  admin.password_hash=hp(senha_admin)
  s.query(PasswordReset).filter_by(user_id=admin.id,used_at=None).update({"used_at":now()},synchronize_session=False)
  s.add(Setting(key=chave,value="aplicado"))
  s.add(AuditLog(tenant_id=0,username="admin",action="redefinição administrativa via servidor",detail=""))
  print("[admin] redefinição administrativa aplicada; remova as variáveis temporárias.",flush=True)
  return
 if not admin and (not producao or _senha_admin_forte(senha_admin)):
  s.add(User(username="admin",company="IDEIA TECNOLOGIA",slug="ideia",password_hash=hp(senha_admin or "admin123"),role="Administrador",tenant_id=0))
 elif admin and producao and admin.active and cp("admin123",admin.password_hash) and _senha_admin_forte(senha_admin):
  admin.password_hash=hp(senha_admin)
  print("[admin] senha padrão substituída pela configuração privada.",flush=True)
with Session() as s:
 _configurar_admin(s,os.environ.get("ADMIN_PASSWORD",""),os.environ.get("ADMIN_PASSWORD_RESET_ID",""))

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
@app.exception_handler(Exception)
async def _erro_inesperado(request,exc):
 # Nunca devolve stack/segredo ao navegador; registra rota+tipo no log do
 # servidor para diagnostico e responde em portugues com codigo do incidente.
 incidente=secrets.token_hex(4)
 print(f"[erro500] incidente={incidente} rota={request.method} {request.url.path} tipo={type(exc).__name__}",flush=True)
 return JSONResponse(status_code=500,content={"detail":f"Erro interno do servidor. Tente de novo; se continuar, informe o código {incidente}.","incidente":incidente})
attempts=defaultdict(list)
def _aware(dt):return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
def token(u):
 p={"sub":u.username,"role":u.role,"tenant_id":u.tenant_id,"exp":int(time.time())+30*86400}
 if u.role=="Administrador":p["pwdv"]=hmac.new(SECRET.encode(),(u.password_hash or "").encode(),hashlib.sha256).hexdigest()
 b=base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()
def auth(h):
 if not h or not h.startswith("Bearer "):raise HTTPException(401,"Entre para continuar")
 try:
  b,sig=h[7:].strip().split(".",1)
  if not b or not sig or not hmac.compare_digest(sig,hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()):
   raise HTTPException(401,"Sessão inválida. Entre de novo.")
  p=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
  if not isinstance(p,dict) or not p.get("sub"):raise HTTPException(401,"Sessão inválida. Entre de novo.")
  if float(p.get("exp") or 0)<time.time():raise HTTPException(401,"Sessão expirada. Entre de novo.")
 except HTTPException:raise
 except Exception:raise HTTPException(401,"Sessão inválida. Entre de novo.")
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first()
  if not u or not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  if PRODUCAO and u.role=="Administrador":
   if cp("admin123",u.password_hash):raise HTTPException(403,"Administrador: configure uma senha forte no servidor.")
   if not hmac.compare_digest(str(p.get("pwdv") or ""),hmac.new(SECRET.encode(),(u.password_hash or "").encode(),hashlib.sha256).hexdigest()):raise HTTPException(401,"Sessão expirada. Entre de novo.")
  p.update({"uid":u.id,"role":u.role or "Cliente","tenant_id":u.tenant_id or 0})
 return p
def tenant(p):return 0 if p.get("role")=="Administrador" else int(p.get("tenant_id") or 0)
def payload(u):
 exp=_aware(u.trial_expires_at) if u.trial_expires_at else None
 demo=bool(exp and exp>now() and u.role!="Administrador")
 return {"token":token(u),"usuario":u.username,"nome":u.name or "","empresa":u.company,"slug":u.slug,"role":u.role,"papel":u.role,"is_admin":u.role=="Administrador","is_cliente":u.role=="Cliente" and bool(u.tenant_id),"email":u.email or "","whatsapp":u.whatsapp or "","tenant_id":u.tenant_id,"theme":u.theme or "","tema":(u.theme or "") if u.role!="Administrador" else "","demo":demo,"teste":demo,"dias_restantes":max(math.ceil((exp-now()).total_seconds()/86400),0) if demo else None,"teste_ate":exp.isoformat() if exp else None,"trial_expires_at":exp.isoformat() if exp else None,"versao":VERSAO}
class Login(BaseModel):username:str;password:str;mfa_code:str=""
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str=""
class OfferIn(BaseModel):images:list[str]=[];title:str;description:str="";category:str="Geral";marketplace:str;price:float;old_price:float=0;freight:float=0;coupon:str="";image_url:str="";affiliate_url:str;group_key:str="";featured:int=0;flash:int=0;commission_rate:float=0;rating:float=0;sales_count:int=0;favorite:int=0;source:str="manual";external_id:str="";stock_status:str="disponível"
class LinkImportIn(BaseModel):url:str=Field(max_length=2000)
class AlertIn(BaseModel):contact:str;target_price:float
class IntegrationIn(BaseModel):marketplace:str;affiliate_id:str="";credentials:str=""
class FinanceIn(BaseModel):kind:str;marketplace:str="";description:str;amount:float;status:str="pendente";source:str="manual";campaign:str="";product:str=""
class IdeaIn(BaseModel):
 texto:str=Field(default="",max_length=2000)
 anexo_nome:str=Field(default="",max_length=200)
 anexo_base64:str=Field(default="",max_length=4300000)
 anexo_ocr:str=Field(default="",max_length=12000)
class ThemeIn(BaseModel):theme:str
@app.get("/health")
def health():
 try:
  with Session() as s:s.execute(text("SELECT 1"))
 except Exception:return JSONResponse(status_code=503,content={"ok":False,"versao":VERSAO,"banco":"indisponível"})
 return {"ok":True,"sistema":"IDEIA TECNOLOGIA Central de Ofertas","versao":VERSAO,"banco":"conectado","whatsapp_automatico":WHATSAPP_AUTOMATICO,"whatsapp_status":WHATSAPP_STATUS}
@app.get("/")
def home():return FileResponse(BASE/"static/index.html")
# Logomarca Ideia Shop enviada pelo Renilson (27/12), servida em /logo-ideia-shop.jpg
LOGO_IDEIA_SHOP_B64=(
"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"
"5wLlmQOagd3HBy4wNzKOcc45xziA5/VfdN97wSk1mWEl9pKMgmXISE2s1ITezyCdRzCCdTOkE6nSEaljGE6ggGE3VeoJsYagl9pQ"
"L5HyMmNwyFvE0l9zmeSZoVSyScTvG8ahY7qm8NNO7Jyj2nqxPJC8NJNfJfiO8d5rXrpSGRukszPU83ubDpuUOVYS88pUJo48FP4j"
"1PMJ6b5UTHcWk9/nmDIz0r0cku3kdzY6bLjjEYyMjIYTyPajd5Lbx03H57WU7zyfDUa+NGnE7rV49z/VCTWt5VdGc7uqBS6od7Uj"
"vqkd/Uj1CpHqFSO/qR39QPUakes17CP/ANpEdvSeGMjUrm19PyEN+i1u8bhvBuBpCOKXqJwOTZLwznwUjsqreNw3jeHHu3pvBKdw"
"L4L+UTikhM6UgJuZ6QnUM9ILU8shNtpM4umnZO1xR7Fbw1h4PtGw91q3OKW8f9a7b5aTw043xVTStqnV8jnQhEjdhXuvlEjKUa1d"
"SLIjpKO848l5S5BQ4y1GtXlplHGjxiK7eOYov+lwMDAwIRYl3yTTb+OnEcEAi64EVrlkXb3PZ6X/AOzWX48DAwIvxJvkmm2+x1vt"
"qjAwMDAhNckm2f7ix09F7q1mvdxL6ob5F6ik/wBz410fuptk7yy8eF8viruqU5H5fxcDAwMDaNo2DYNg2jaNox1rHNrrjvKncEOb"
"F6qjdva9Yp4fNW9DjfPC6l8nCRw1s53hrT66eg97ZuucrmqJPGx4VKULsbsuaqrlH2mo5O1PnFR21DtG0bRgbRaK7akGnvx1xJG0"
"bRtBZSeo685bfhBq5dgpyOmvrNg2jaNoinwIUZqPT7nHayGtr+wbRtBJ+dRV5zGPp4XNgiNdxKtFbpW0bBsG0RVdu2Y0kn+oSBtG"
"0bRG/DJvmlNWvjpOL/VUWT2jaNoQ1yL1I7vsuiSz/AShSgmvkrCaWaoJ09OMFpqYYLS0owWlHwWk3R7SUC0iC0ike0Wx7SZBaTYH"
"tRge1GB7SZHtFoe0Ggej0Cw05JhIMMr43YCuSvyMjUzXcVnVJ7VRlb6+Kf8AWfRxvdIqdz6y2FqBzZT9dPR+0qmiJa7WZ30/Abo5"
"zkU+leeydZF/xtQ4lEaQ+cqRQU6dmp0sEvwYbN52yLDm0bRtG0E3uPVDpdyNMyOOe4wbS9g2DaNoiyHIqnq2nnBWlq8wWmK1AZg0"
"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"
"ARpevQEU1U0G0RmRzqHIo+hZH6RIuYMUSNVmJFtLlDeNw3DIyMjP8BJmk/U5g9Rlj1KYPUpg9Rlj1GWPUZY9Rlj1GWO/lA5kgwa1"
"K/1FA3xV2RnoXyNSO/3H8EgRBCRV1qpi3JSGUfRWW64YQbchHQgQIECBAgQIECM+uCGCGCHwPgbwbg5THKoG4sGpXgRZG0w5KjRw"
"9qWE0JGqpLgfnyZA3DcMjIyM/wDxDaO3hdWiyu0e55/8EgkhW1xzFPS0obU9n6o0x6IuJeR5AJBKLBl0IECBAgQIEC8TBgwYPrgx"
"tBm2kPWsFgO6njID2qZSg9bTHwasjIz/APHQWueW8RrVwrHEscagrMdk/k/4BBJCvgHKU9KSlCnAavsYlvxjY1G4kM3MF4NqZdHG"
"CbUCSYIgQIF5ngga0BclhAcuYDYc1NCQHNVh3U0xYct5roW845/8qhakK7uQO8kDunzHcvA33VF/BIhBiHJU7JIkGsbhn7yUaQ3Y"
"y2w3fzkBGqJRBOq3AnVYLVTY90tD3S0PdSQrVRheqXwvU8wwvUE1QXbTFhct9YNWf9zj64tXMmolQpEJfnDgvznYWl4zRIrYLZOV"
"cB0XGnu2R9VVHKVP9IgGdgaDm/wiESMchTjxEncMjIz9WBgY+jIyNw3jeN43CLSzppe05Qn1MuvL+AiksVgywfnVaVjTIHs2vD+i"
"o5psK16sfp6/1Ofb6fro1Z5w45ypT0KBFjLVuV9ujyQux1FGZTTCnrTs5s5cSqhSH1SHvp07F7ao1HJ7m38oMNydIhxGYDFndx68"
"Oaommqu1MTq7HUySH5hiI/JNOnrNQk1suH0ZivyA7CksJi1kuYH6KwjowNKR90mc/wBrDi1kycH9P2LCBgRKqZOHtSdiZVy4H2xm"
"DeNThEnIyM/TgY64GBgYGBgY65GRkZGRkUWnkpRZ3sWsNrV6TctbWBHh5DUSQ+HYzzHQm1qBNrUtdZNaR0ZqZ8hMiFIiGEkajRRW"
"TiXo7sddRUPyplitbUF+HJjpbZW8otOWhpeYcjr6x2TkPYREjK1ZZ7tP3yrUtWx0vVdXAsXznsXUqTJ07YQ2BDoJ09hvT81yXY0s"
"qsQ0yp513S09hrSMblstWyuGriQpE91Oi5Roa0xOclWlQ7Um1pCY6063xO1dA/as2lWurerqiVZqRok9ttp6TVp66RPFxqT/AKQa"
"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"
"D4sJX+R/Dhn/AMD4afq02k6O1GmSpsbtZa2a2BSzk1DUS3hQ34eqYzDFhOrord3AVGZ1FLJi7t0v1HqNvBKusPtOvqaONNbqnJWp"
"a5KLBSFIUiI+4gkKUaYr6xgHFfJvGTcjPMl4NfuXZ5l+EEtukI1k36E0o1aOlyJT1c+/ZnL1OrZfalrpFmqmoEx7KmXOW9HaOx0z"
"SQJECrUyu20uTSqnS3g0f/B+Gmq9ubM1LXsQ3SiPqSuBKackRXoqmq+W+huM86pVfLSmPDkSguO624mtmKccbU0rrSniY9+7005D"
"YnWM6IZTFQpDbTUZ6QcKudkzbqpVWyUwZa20oNZnAlJV27pp7SRyPRn4xpgyVDspPM6y4wvpQ/Ex39zo0sm3L+ujHCsIUWrpHIEt"
"ptDDriILf9eq9ItUWUiHPjtsOvBuK2vSUiJIihmM9JNbam1daT4nSP3+llWRSo49Aw5p+mrYr1Za1rSKh1hxhXZSTbo6b1Z6RFcj"
"uuxX2S07VMT1agrUVs1MV9QcYcZWmJIUtSTSfSKf/DeGlZ7UOeuBdpddWt13UBkmkv8ABaesHUR6a4qPUJ0syXqaC6gtXMsnSXzd"
"Api3u5qZ9l9rF5X2caZRlXTb+8drJlzBanW9pqGRX2bsNtnUsrUD8a7cqI7mpWjtTsqupZj2MNudIJ5PG71R+u0PdJ8EzZKY248J"
"mySjQvVosE5kuTKuYk2LJjWs6I2ifJbkHdWCnY8+TEcO2nqOJOkwVSpsiYvwbV/xPhUQ329OWkN5eme9cr9KzLh9uguXFT9OxlXR"
"PXMmRAvrqxeg1dzMdoYNgff197dya+z1khJTutUeJLv7nTSH/b0quORSWj9y1SKN6kROtGb3U1hK9Rhu3PewozMe203cyrOVVSO0"
"pK+dcWL09t57TdrZv1lVe278KLq3DrHSnVtlL/X10pJTKjwXE2+o6q8kz7iLGTDg6WP/AI3Rx/0dLf4mkP2IEpcHSbEhd1p9UOTE"
"q9UNpcr+tUeJb/7wwK/++0q26hmxlo9O0pZWL1bUXzqpMCEu5VNqnFNXlXbd3dXyrhmLEjPs6V1BHW9STrJ2sopivVajUN3IrJ2r"
"2Eb+kdX/ABfia1mkbzMZMyPcYhRnJ0mxjOV8zJixqHYUPeo0/ajbvXB09OFhcRFO6mlsS7G2uGES5LNLYyYtqm01K/Hp1Wp6lR66"
"9Ao3nqS1iQnpFdSsN+Cf1TVbnvOL/wCmxkcj8ijjv3NdSFLtomnocyO3QxJktdLBmw8eaFf2PVCSUu4vEts1V6h2LMsYy9OS50Z3"
"TiraK3TS5dJImlZ1S7uy9Flmc+svIVjbxVHqGZHm2mpp8efJ6wT2vufr6acmMQLCutYjS9Mz4sAoDNK9Htb2K9Yz51V37kqlK0Yv"
"YzVzRpq25TFhGRRUk+F6YqdWR6W+sI0uvv58aXDv50aXD6Vytr6v1ddLzI8GZV2yK22afoq2RT3UZw4symr42mrCLBa03ZRoa4Uy"
"kq0wLCt9AlT6+tqG5tbc19u1WNeEI9r6/wBfTS1lHhKdtWz1Jqm0Ymi7nxpNaq3htRVv05WsW2iMajdiUffrmQa+qt77tkRbpE+p"
"ltQn6adPhoavI1XKn6jtW7GR0ZPEDyrKmBIpfSaSXAnVla/TxToW2XqFhi+YoIr1rZHTrjaoXiD/ABKiemtmz5PeTPoIOnuX5YFd"
"Hck6Sbpp0N6+l9nqSxJFWzX/APqOlnCXXImWjDHmR/0fHAx4YGBjrgY6sntUf548MDAx1qrQ6tcnUqjY6YGPFg9qz8sdMdcDAx5M"
"ntWf5+GPowLC276Cy7wvXFn6tK6pVhnyR+DRbX9PRsYiTo+U1NhCV+LU3FZ+r3jXc1GoGpzSv55+WOke1mxWnbee+UmU/McfsJcl"
"pE2Q3GZkOxnJNxOlNjAwMDAwMD/8wMDAwMDAwMDAwMDAwMDAwMDaMdMDAwMDAwMDAwMDHTAwMDAwMDAwCGBgYGOmBgY6Y6YGOmBg"
"YGBgF0wMDHXH048f/wA8u4e4u4e4e4d4u+lcPdyTcblyGnHpL0lTrzj6vPH8bA2jaNo2DaNo2jaNo2DYOMbBsG0bBsGwbBsGwcY4"
"xxmOMxxmOMcRjjMcRjiMcJjhMcJjhMcJjhMcJjgMcBjgMcBjhMcJjhMcJjiMcRjjMcZjjMcY4xxmOMcY4xsGwbBsGwbBsGwbBsGw"
"bRtGwbBtG0bRtG0bRtG0bRsG0bRtG0bRtG0bRtG0bRtG0bRtG0bRtG0bRtG0bRj+LgYGBj+FgRIEiaqNpJZknTNeke3K0e3K0e3K"
"0e3K0e3Kwe3K0e3K0e3K0e3a0e3q0e3q0e3q0e3a0e3a0e3a0e360e360e360e364egVw9Arh6BXD0GuHoVcPQq8eh149Drx6JXj"
"0WvHo0AejQB6PAHpEEekQR6TBHpEEekwR6TBHpMEelQR6VBHpMEekQR6NBHokAeiQB6HAHoVePQq8ehV49Brx6DXj0GvHoNePb9e"
"Pb9ePb9ePb9ePb1ePbtePbtePbtePblePblePblePblePblePblePbdePbdePbdePbdePbdePbdePbdePbdePbdePbdePbVePbde"
"PbcAe2oA9tV49tV49t149t149t149tV49tV49tV49tV49t149t149t149t149t149tV49t149tV49t149t149tVw9tV49s14f0m0"
"ZT6yTXq+3AwMDAwMDaDSDSMDAwMfcRCp03vJKktIM8/RKnxoQe1TDQC1O8+9/Cz0yMjIyMjIyMjIyMjIyMjP++Pa4i7q/TZP2YGB"
"gYG0EkE2FsYCmwaAaRgYGPt07TltWvef0264ZRVfnSo5LPwVNjoURkovqkzWIhR5bMtHhnpnpLuYcJcOzjTxkZGRnxz5yZ0eGI8l"
"qU35yZbMRDN/Afc/iyZbENDF7CkOtzYzrj9lEjL7lrhYlMyU+Dz7cduPYxZa/qu2O5qvpwMDaCSNo2gkAmwhnIRGCO1nB+CpsKYw"
"FNg0A0jaDIYGPppq/wBQmuKLzW4hssjIs7hqvSSZdxKbaraIoFW03P63Vs7IfTp6ebdC1ORLGeuRnruwMjVLuZVA3xVeek2QcWJT"
"W82dNBngZFnJOHBq69VpKratusLPXIz1z5ZGRqd7fOo0cNZnyyLeUudYQ9ONxHsjIz1kagmnM6Z6ZwM9c+WRMfctbKNpxqMdZp+R"
"Gm3LvPaWtY9JgUdY7Xp8NTvbIOlG/gZ+mR/h+eBgEQJIJIJAJAS0EsBqKZhisUYQ2xHCV4EW2WgiajTUvwVIC2MBTQNINIwMDH0a"
"dj9rXdc9MifZs16HFzbp+BdPwFWWoEkiuq37NxzhrapxanF6V/MZBj+pGlxL2JJBmSUwn35NjbSOGv02t52XJ9XsZEmNNrHKiWqZ"
"ByJdg8qbNj2brenbB3uLt3ntJpyIdX6XbyRW2UiFL1GiUUmFEmPhSp8CmVU20gqaxfjzLwpZSoUOc+iwtnK+MVfZSWqS1ebk6imO"
"Jmm9YWLVmt2I036pNiw7GRCdlt2S0aamurctnLKRMl10+CnT1i7KbyLy5OMaINi82465Kes7FNTGbh2doVZZSIEvImTEQo6pFjcv"
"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"
"8Dy73dXQnhpqeqBPDzlGzZOlenpQsLU0aWzytR21MlQqvgnwKNHbjpJYaaleDKUHFWkyWGnuaoiwslBonhpOmoIeGlr1I8nLSeVq"
"O2pjw1RSvBkMI9LTFhaj9s3wJ0av6XwKFHbjYsVZaY3HxdxIUSNMjTS4sniUuFM0yqfUQp2LZpiZCpYU0znzJ0yUcqFZSVsqivFp"
"FDCzjNOR5WpruPC1HU1FXC1JTbRFWVvVOEZq0hJJWX7ROtGC4lWq6jEiMCNPuKdvpQ6bl9QqSQo53zTExSI1BVUSgpcicLHI3p9z"
"fn3N+fc359zfn3N+fc359zfn3N6fc3p9zen3N6fc359zen3N6fc3p9zen3N6fc3p9zen3N+fc3p9zen3N6fc3p9zen3N6fc3p9ze"
"n3N+fc3p9zen3N6fc3pdzel3N2Xc3Zdzen3N6fc3p9zen3N6fc359zfn3N6fc3p9zfn3N6fc3p9zen3N6fc3p9zen3OYokaZGHY2"
"+/quX9Fy5cUhTNy/MlDsNfuiRCnfkQo25iSRfO5cuXLl/XcuXNQ5X5jj+4WEiMG+RCilzE7cjUXLly5cuXLly/x3L5Nft0VcjSXU"
"XAuXLly5cuXLl87n/8QAPREAAQMCAwUGAwcBCQEBAAAAAQACAwQRBRIhEBMVMVEUIDAyQVIiQnEjM0BQYZGhBhYkNENigbHB8OFT"
"/9oACAECAQE/AVdXV0XLMsyzoyIyp03oFDQvk1k0CjibGMrR+dkolOKe9XV0XIuRejIjInTJ9QoKeWfXkFTUkcPLn+Pssqyqw2XV"
"1dXV/wAISiU5yfIpZ7K6LkXp0idKjMnTpjJJeSpsOa3V+pTRb8gurqSdkfndZS41TM9bqT+oPYxPx2oPLRHFKp/zI1NUeZK7RP1K"
"7XN7kK+cfMo8anbzUGPNOkgUNQyUXYfHKJTnKSRTVCZCXm7lmTnJ8ifKnTIBz+Sp6K+pUUIagPxdtltl1PXwxedyfjLn6U7Lox4l"
"Uc9B+ybgDnayPTMCpx5rlMwylbyYm00TeTQg0DZYJ0EbvM0KTCqV/Nqn/p4c4XfuqijlgNpAoKh8JuwrDsQFS2x5+KUSnOUsqlmL"
"jZqhpr6lRwgIvT5FJKgHPNgm0zIvvNT0UUBfq7l0TI7IDwgj3BsfKG6eqGdNd6eDdXUkrWC7zZOq5H/cMv8AqdAnUU8338n+wUWG"
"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"
"38YytKjRL3cmNpcVJKc3uLtKg9dgSFqzSD8ywtMniudB7WhYiI/lWtZ4z2Fa1mPc5a0UoXKkb2tXtIHa0rC1ReK1Zoz+ZYEFZaBe"
"40a3ElPk6TiUHDMYqRgycBKOGQjlQm/os+Yf0RVll6Ly3Rmm3NQCtL/jp4YaElseNWLAdq6yjE06kAuDt28OZXLd4oAPco7xxeS+"
"m4KiFnYdSzi737dOBtKhpvnuUr9laDRjHXVTv2XqDuVun3Mu6Mbd7gpR0KN0ot0euVLJvdo2WyD3GXndqjPRBKkdvcdBrd5ojFLa"
"XNe3ML2p/gvan+H+y9pk8P8AZe0SeH+y9ok8P9lz8nh/suel/wCdy56T/ncudl/53LnJf+dykdAZDIWkNrwWqfbKbo0oLMMoY/qq"
"JllZ7RML0p0TaLQ+5C36q5Y2CGPftXpJ5Hd+jZLN7xF93/O/Rtc21/oxpUH4vBzh3rVtEo/MsLS/vxXLY7tasY4T3K7I4BnRbww1"
"OTuLPYUW7uB8LspGlqfE7NhLdBpTlN/23Nfoud03UV45NBcnP6RroQWb3qX39qmtTv3bcO3Yi52ZxOjG+VjwzsV5nIpq9imtTv3Y"
"1esoucauOJ07XbD7jLo0rVaj+7Zh28Fs63aMPzhWqvSrpWy2bT6NujG3rU5rgDdHcv8A6yndp0IvmCtFd9fp62xWfaRfP/O/RjHX"
"VTv+KgUIPJZrnuUr+ug7NBrd5ohZGYRwjLr0oYek7HsTqZM1Ro2Sz7XekP8Azv8A7pLekMO0KOYfvGg8AduKc8DVmAeNBnaon9ON"
"pVri6UR0bOzfVytcn/bu+OhGHc3Hru7k56gsYOLvSv8A5aNnbIKtL8lPexugOHViouxRWNp5Ou/t9REz3pzfPZ/ymk1m2d9eC2xb"
"c/pohwzGKZ9p2dt4XaSgbNGkEJcOlsCisAeHyA3n00Z7T/hMKJO1RfFVqkHXos+0oG1IF2Vo2dfqr9x1zpUw4Ioh77gFdGTG00bR"
"af8ACjPjwWqTox6MZPSVoDtrrw7NKa2PGpEygPWid+g1u80RYMomhv4PVaSsIiubb5wsovOFyoPOuegHevaYPqsbXD4L22Pyr21n"
"kXt38H+69u/gXtp8i9sd5V7W7yr2t3lXth8i9tPkXtx8i9u/g/3RlYRPGMy3Z3cDX7ii3/Cf9Dw2e0ga0TrjtAHcrM7dVv1QHSwT"
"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"
"5AyWXDkslksll/mu7BC5/XsCrabQ1nUzFa0krvzLOXzrOXzrOXzrOXzrOTzrOTzr9751+886/eeZfvPMv3nmX7zzL955l+88y/ee"
"ZfvPMv3nmX7zzL955l+88y9/zL3/ADL3/Mvf8yyd5lk7zLJ3mXJPiuS7xXJd4rknxXJPiuSfFck+K5J8VyT4rknxXJPiuSfFck+K"
"5J8VkfFZO8V73ive8V73ivf8y9/zL3/Mvf8AMvf8y9/zL3/Mvf8AMs5PMs5PMs5PMs5PMuVJ5lypPMuVJ5lypPMuVL5lypfMuVL5"
"lypfMuVL5lypfMuVL5ly5fMuXL5ly5fMuXL5ly5fMuXL5ly5fMuVL5ly5fMuXL5ly5fMuXL5ly5fMuXL5ly5fMuXL5ly5fMuXL5l"
"y5fMuXL5ly5fMuXL5lzkvmXLl8y5cvmXLl8y5yXzLnJfMuXL5ly5fMucl8y5cvmXLl8y5cvmXOS+Zf2e0kHc8VXpo9XY8ZH+6RPb"
"tVmyPae1COFgYwZAepHHyhlcl6Nksn0TI4rOxt5wGJr/AJhMczQ9jsCCtXGF+LD/AC/ucW+0tw/dtP6+rP3yhHuj3u5GlaKzj4q6"
"N108QO68qg1HV6sGeVrL2VVfheHtBpUepuSya/RaKo8Q+pGYI/AN4+UMvZVXGQvD21pX1F+aQMb1oRtkdeJoKtz/AA1+eQMHXtQi"
"ZI6840FW5rimTxuf0QVxc07WO3FcfxjeLpW8VehkbIOrRMkrrrG5lFkEwe4CuHq5elFrj8J6M3H9ErEfgWxnm26z+xXW4Nbp1e4N"
"2Ynhuij5jk3d2rbI87djQmif0078zStAvvdlka+z3TTHI7tB1mgcRE03cPfKv3GA9EuxRF50cTOcadvV6uGLosr4qL4qu4ZZui3D"
"tQileCy6SaNGhLM3lAUb2osLyABec7NSBjy+/tI/ANjrhGz9VAOlrePqH7QHXGBRTulc57MSKYaT44XtDL91uqsfX4HlOuMG4Jz2"
"zPdJcLRUYAkZpk07mBsZqLpzU9Mda6FDZ7OR6KmrvwUjpiL7/dGzRbH/AIj1aJexvq7RXK4f0/A5KrtULVF47+C7L6VnXmqwOx6J"
"WI9eZzy5se7Tq/F55LBtRo10hHutyauJtAc+MYUPKarljNXOHL6KvuJbHXWkO1Susd0XW4OzqUXvcXOOZKtDuwaFSNeN9aFUeeJf"
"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"
"iL6rmIvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL"
"6rmYvquZi+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmovquZi+q5mL6rmovquZi+q5qL6rmovquai+q5qL6rmovquai+q5qL6r"
"movquai+q5qL6rmovquai+q5qL6rmovquai+q5qL6rmYvquZh+q5mH6rmYvquah+q5mH6rmYvquZi+q5qH6rmovquah+q5mH6rmo"
"fquai+q5mL6rmovquai+q5qL6rmofquah+q5qL6rmofquai+q5mL6rmYvquZi+q5mL6rmYvquZi+q5mL6rmovquai+q5qH6rmYvq"
"uai+q5qL6rmofquai+q5uH6rV4tnY1elne4btmnqt79irKb7tyowXR+Nuv129arC66eiVRwp/nPVbhvKrJ6R27YqN1R1f3DdkF4K"
"sLu4qhFP831DaN3la3pX/Rbh1f3LSQXlWM16lQj+4LI+OGNjiW1IbidXgstpmsMct5rRyBVPdY4vu87eqicxwoWmhU4miZIAz3hX"
"anx/9JYbjrvJanvY261ziQNyc2WNkjeLJo4V3K0ta0NaJXAAdvBBDaIYjNMwmrm4qSJ2bHFvDHLPFxsbTizepp2fZ0bRFmCxuKay"
"y2IWdwdUmgTe1RCT7Oik4yvJY1RtstjFnLTjgMUGgYnAJj7XEJ7Q/qrj1J0rI/u9pbg1obif9uBnGwRlz7wv3cc02yWljX3SagjA"
"4K0sja1jQ7AAdSjs7TS9mdwX3RliEzm8s0BP1Q+1Ps9txubmDglmMMZlo7Xu458Aa3Ek0CjNogFotL94qpJLLCLPaY9lKKhzTnTc"
"zFmOkV93Fga6EYF4YE/7je4nZVRA4gvH6qziGKOMFprcbTgtFstbGOiZqi+Kq9GwNjlbUADAH8dWl1u8rLjH9azw/umjwqsxGjyV"
"jDXvWNkr+ZY2D+NY/Ztf/sX7K/8AIv2T/wCRfsf/AMi/Y/8A5F+x/wDyL9j/APkX7H/8i/Y/8a/Y/wDGv2P/ABr9j/xr9j/xr9j/"
"AMa/Y/8AGv2P/Gv2P/Gv2P8Axp7Y/soseRg6/loWPtb/AOvBY/yforQ8ci6B3q0ubkZXfqrT8g/VSsd9l3nBxBNBieB/+kf1Ctf+"
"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"
"QjI+hGRmgyMj6EZGajoaD6GgyHkyMjIyMjM6GoNR0IzOhGRmo6Go6Go6Go6Go6GgzUdDUGgyMjIyMjIyMzoRmdDUGo6Go6Gg+hqO"
"h/ANd0NZ0P5h/MNZ0NR0NQRmdDUGgzQZGRkZH0NB9DUEZGRkZGRkZH0IyPoaDNBkZhGRmgzQZGYRmEPJmoIyPoRmdCMzoQ8mQ8mQ"
"8mKyYhypV2MDViGo4vwMDtpLBckhLcGlHvAhD9WCEKFTheMiW7GGHukBllliSSSRMTEFtnENWIimgVETcdmR6JdDIdvM1RhJ0fIQ"
"Ja42T7Mh8vkP9j5Hr+R6/ket5Hp+R7vkej5Hq+R6vken5H9fyP6Pkf1fI/q+R7/ke35H9vyPb8j2/I/t+R/f8j0/I9PyPT8j0/I9"
"vyPZ8j1fI9XyPV8j3fI9XyPV8j1fI93yPd8j1fI9XyPR8j0fI93yPd8j3fI9fyPR8j0fI9/yPV8j0/I9PyPT8j0/I9vyPZ8j2/I9"
"vyPf8j1/I9vyPZ8j2fI9PyPX8j0/I9XyPc8j2PI9nyPS8j2PI9HyPR8j0vI9nyPe8h+4+z2vI9/yPV8j3/I9fyPb8j3vI97yPX8j"
"+V5Hr+R6vkej5Hq+R7vke75Hq+R6vke/5Hv+R63ke75Hr+R7/kfyvI/k+R/G8hZCa0nyLI1kjoEFuLWsb12sWoggWhNiiReCJMRh"
"hhhnV31Ge4kkT2EFsKDBo3MpJfgEDUEkh2va2P8A8DJJO5P++CBIS2jKOeBDT8siMZ2wtllhzxGHsWWWWWZj2Bh7Fh7ckkkkiYmI"
"IIIoagyaMo617iFqFJs2uxYaIII/2RskRsgjdjdhkEEDWyCNkbkbY2wRtjZBGyP9MEECQtwcieQtCVOgzs5C6E9IMvYMce2ZYYZZ"
"YZe0v8CSdhMWwWzRRa0pwyk1MxKuIzXGKAxhoa/BH+RYkDQ1lUXYlUbW20Sm1eoudhVQeEpUaZOCRGTQmplpLg+IahhjNVIcZGmo"
"gTdijWEaTOYUeECEkKETxiXWpo9E0U83jk9qBjZxJ26mKs01E0I7JKmVDpQpTVIkHEMoERGfEcYG3S4RoTgnpCxZqumrPFB0SWZI"
"GUATNYo9RiQqE6CNSTnQitFZJMocCapqMlRgQ9LTl92JSpKVBxdzFuIISFFpjBpiQlLIWSPGMQ9DIzbMiEpJ4xNEkZRSEqwTijTz"
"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")
@app.get("/logo-ideia-shop.jpg")
def logo_ideia_shop():
 return Response(base64.b64decode(LOGO_IDEIA_SHOP_B64),media_type="image/jpeg",
  headers={"Cache-Control":"public, max-age=604800, immutable"})

@app.post("/api/login")
def login(b:Login,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time()
 attempts[ip]=[t for t in attempts[ip] if agora-t<900]
 if len(attempts[ip])>=10:raise HTTPException(429,"Muitas tentativas. Aguarde 15 minutos.")
 with Session() as s:
  ident=b.username.strip().lower()
  u=s.query(User).filter((User.username==ident)|((User.email==ident)&(User.email!=""))).first() if ident else None
  senha_ok=bool(u) and (cp(b.password,u.password_hash) or cp(b.password.strip(),u.password_hash))
  if not u or not senha_ok or (PRODUCAO and u.role=="Administrador" and b.password.strip()=="admin123"):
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

ELETRONICO_TERMOS=("eletronico","eletrônico","celular","smartphone","iphone","samsung","xiaomi","motorola","fone","headphone","airpods","tv ","televis","notebook","computador","tablet","smartwatch","relogio inteligente","relógio inteligente","caixa de som","carregador","console","playstation","xbox","gamer","informatica","informática","teclado","mouse","monitor","camera","câmera","drone","power bank","bateria portatil","bateria portátil","cabo usb","adaptador","roteador","impressora","ar-condicionado","ar condicionado","geladeira","micro-ondas","microondas","air fryer","eletrodomestico","eletrodoméstico")
def _eh_eletronico(o):
 texto=((o.category or "")+" "+(o.title or "")+" "+(o.description or "")).lower()
 return any(t in texto for t in ELETRONICO_TERMOS)
def _eh_promocao(o,preco=None,antigo=None):
 preco=o.price if preco is None else preco; antigo=o.old_price if antigo is None else antigo
 return bool((antigo and antigo>preco) or o.flash or (o.coupon or "").strip())

def _imagens_oferta(o):
 try:lista=json.loads(getattr(o,"images","") or "[]")
 except Exception:lista=[]
 lista=[x for x in lista if isinstance(x,str) and x]
 if o.image_url and o.image_url not in lista:lista.insert(0,o.image_url)
 return lista[:8]
def _sanitizar_imagens(lista,image_url=""):
 saida=[]
 for x in list(lista or [])+([image_url] if image_url else []):
  x=str(x or "").strip()
  if not x or x in saida:continue
  if x.startswith(("https://","http://")) and len(x)<=2000:saida.append(x)
  elif x.startswith(("data:image/jpeg;base64,","data:image/png;base64,","data:image/webp;base64,")) and len(x)<=900000:saida.append(x)
  if len(saida)>=8:break
 return saida
def offer_dict(o,clicks=0):
 titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
 disc=round((1-preco/antigo)*100) if antigo and antigo>preco else 0
 return {"id":o.id,"title":titulo,"description":o.description,"category":o.category,"marketplace":o.marketplace,"price":preco,"old_price":antigo,"freight":o.freight or 0,"total_com_frete":round(preco+(o.freight or 0),2),"coupon":o.coupon,"image_url":o.image_url,"images":_imagens_oferta(o),"group_key":o.group_key,"featured":bool(o.featured),"flash":bool(o.flash),"discount":disc,"clicks":clicks,"updated_at":o.updated_at.isoformat() if o.updated_at else None,"commission_rate":o.commission_rate or 0,"estimated_commission":round(preco*(o.commission_rate or 0)/100,2),"rating":o.rating or 0,"sales_count":o.sales_count or 0,"favorite":bool(o.favorite),"source":o.source or "manual","divulgavel":_oferta_divulgavel(o),"external_id":o.external_id or "","stock_status":o.stock_status or "disponível","ultima_sincronizacao":o.last_sync_at.isoformat() if getattr(o,"last_sync_at",None) else None,"sincronizacao_status":getattr(o,"last_sync_status","") or "","sincronizacao_detalhe":getattr(o,"last_sync_detail","") or "","valid_until":o.valid_until.isoformat() if o.valid_until else None,"affiliate_url":"/ir/"+str(o.id),"offer_path":"/oferta/"+str(o.id),"art_url":"/api/arte-publicacao/"+str(o.id)+".jpg","story_url":"/api/arte-publicacao/"+str(o.id)+".jpg?canal=Story&formato=story","share_path":"/?loja=","buy_label":"Comprar agora","eletronico":_eh_eletronico(o),"promocao":_eh_promocao(o,preco,antigo),"compra_segura":"🔒 Compre seguro: você finaliza a compra no "+(o.marketplace or "marketplace")+", com pagamento e entrega pela plataforma.","affiliate_disclosure":"Link de afiliado: podemos receber comissão, sem custo extra para você."}
@app.get("/api/vitrine/{slug}")
def vitrine(slug:str,q:str="",category:str="",marketplace:str="",secao:str=""):
 with Session() as s:
  u=s.query(User).filter_by(slug=slug).first()
  if not u:raise HTTPException(404,"Loja não encontrada")
  tid=0 if u.role=="Administrador" else u.id
  rows=[o for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all() if _oferta_divulgavel(o)]
  if q:rows=[o for o in rows if q.lower() in (o.title+" "+o.description).lower()]
  if category:rows=[o for o in rows if o.category==category]
  if marketplace:rows=[o for o in rows if o.marketplace==marketplace]
  total_eletronicos=sum(1 for o in rows if _eh_eletronico(o));total_promocoes=sum(1 for o in rows if _eh_promocao(o))
  if secao=="eletronicos":rows=[o for o in rows if _eh_eletronico(o)]
  elif secao=="promocoes":rows=[o for o in rows if _eh_promocao(o)]
  rows.sort(key=lambda o:(-(o.flash or 0),-(o.featured or 0),-((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),-(o.sales_count or 0)))
  return {"loja":u.company,"slug":slug,"theme":u.theme,"categorias":sorted(set(o.category for o in rows)),"marketplaces":MARKETS,"secao":secao,"total_eletronicos":total_eletronicos,"total_promocoes":total_promocoes,"ofertas":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in rows]}
@app.get("/api/comparador/{slug}/{group_key}")
def comparador(slug:str,group_key:str):
 with Session() as s:
  u=s.query(User).filter_by(slug=slug).first();tid=0 if u and u.role=="Administrador" else (u.id if u else -1)
  rows=[o for o in s.query(Offer).filter_by(tenant_id=tid,group_key=group_key,active=1).all() if _oferta_divulgavel(o)];rows.sort(key=lambda o:o.price+(o.freight or 0))
  return {"items":[offer_dict(o) for o in rows],"menor_preco":rows[0].price if rows else None,"menor_total_com_frete":round(rows[0].price+(rows[0].freight or 0),2) if rows else None}
@app.get("/ir/{offer_id}")
def ir(offer_id:int,origem:str="vitrine",campanha:str=""):
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id,active=1).first()
  if not o or not _oferta_divulgavel(o):raise HTTPException(404,"Oferta indisponível ou link de afiliado pendente de revisão.")
  origem=re.sub(r"[^A-Za-z0-9 _.-]","",origem)[:80] or "vitrine";campanha=re.sub(r"[^A-Za-z0-9 _.-]","",campanha)[:160]
  s.add(Click(offer_id=o.id,tenant_id=o.tenant_id,origin=origem,campaign=campanha));s.commit();return RedirectResponse(o.affiliate_url)
@app.get("/oferta/{offer_id}")
def oferta_publica(offer_id:int):
 """Pagina publica da oferta: Open Graph com a arte nova para o cartao
 clicavel (WhatsApp/Telegram/Facebook compartilhado) e, ao abrir, a
 imagem inteira e o botao levam para /ir/{id}, que redireciona
 exatamente para o link de afiliado cadastrado (rastreamento e
 comissao preservados). Sem redirecionamento automatico: quem clica
 na imagem/botao e que vai ao marketplace."""
 base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com").rstrip("/")
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id,active=1).first()
  if not o or not _oferta_divulgavel(o):raise HTTPException(404,"Oferta indisponível ou link de afiliado pendente de revisão.")
  titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
  mercado=(o.marketplace or "Marketplace").strip() or "Marketplace"
  desconto=round((1-float(preco)/float(antigo))*100) if antigo and float(antigo)>float(preco) else 0
  arte=f"{base}/api/arte-publicacao/{o.id}.jpg?canal=Vitrine&v={VERSAO}"
  destino=f"/ir/{o.id}?origem=oferta-publica"
  desc=f"{_brl(preco)} no {mercado}"+(f" ({desconto}% OFF, de {_brl(antigo)})" if desconto>=1 else "")+". Toque na imagem ou no botão para comprar. Publicidade de afiliado: podemos receber comissão, sem custo extra para você. Confira o preço ao acessar a oferta."
  html=f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{hesc(titulo)} — {_brl(preco)} no {hesc(mercado)} · Ideia Shop</title>
<meta name="description" content="{hesc(desc)}">
<link rel="canonical" href="{base}/oferta/{o.id}">
<meta property="og:type" content="product"><meta property="og:site_name" content="Ideia Shop">
<meta property="og:title" content="{hesc(titulo)} — {_brl(preco)} no {hesc(mercado)}">
<meta property="og:description" content="{hesc(desc)}">
<meta property="og:url" content="{base}/oferta/{o.id}">
<meta property="og:image" content="{arte}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1080">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{hesc(titulo)} — {_brl(preco)}">
<meta name="twitter:description" content="{hesc(desc)}"><meta name="twitter:image" content="{arte}">
<style>*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;background:#f4f6fb;color:#031940}}
main{{max-width:640px;margin:0 auto;padding:14px}}h1{{font-size:clamp(20px,5.4vw,30px);line-height:1.2;margin:10px 2px}}
.preco{{font-size:clamp(34px,9vw,54px);font-weight:900;line-height:1.05}}.antigo{{color:#777;text-decoration:line-through;font-size:19px}}
.off{{background:#009600;color:#fff;border-radius:10px;padding:4px 12px;font-weight:900;font-size:19px;vertical-align:middle}}
a.arte{{display:block;border-radius:18px;overflow:hidden;box-shadow:0 8px 28px #03194026}}a.arte img{{display:block;width:100%;height:auto}}
a.botao{{display:block;text-align:center;background:linear-gradient(90deg,#0438c8,#0b63ff);color:#fff;text-decoration:none;font-weight:900;
font-size:clamp(19px,5.4vw,27px);padding:18px 12px;border-radius:16px;margin:14px 0 8px;box-shadow:0 6px 18px #0b63ff55}}
a.botao small{{display:block;font-size:15px;letter-spacing:.4px}}p{{line-height:1.45}}.rodape{{color:#445;font-size:14px;text-align:center}}</style>
</head><body><main>
<a class="arte" href="{destino}" rel="sponsored nofollow noopener" aria-label="Comprar {hesc(titulo)} no {hesc(mercado)}"><img src="{arte}" alt="{hesc(titulo)} — {_brl(preco)} no {hesc(mercado)}"></a>
<h1>{hesc(titulo)}</h1>
<div class="antigo">{_brl(antigo) if antigo and float(antigo)>float(preco) else ''}</div>
<div class="preco">{_brl(preco)} {f'<span class="off">{desconto}% OFF</span>' if desconto>=1 else ''}</div>
<a class="botao" href="{destino}" rel="sponsored nofollow noopener">CLIQUE AQUI<small>E COMPRE NO {hesc(mercado.upper())}</small></a>
<p class="rodape">Ideia Shop • Publicidade de afiliado<br>Confira o preço ao acessar a oferta. Pagamento e entrega são da plataforma do produto.</p>
</main></body></html>"""
 return Response(html,media_type="text/html; charset=utf-8",headers={"Cache-Control":"public, max-age=300"})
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
def _ler_produto_ml(url):
 """Lê preço/foto/disponibilidade públicos do link oficial do Mercado
 Livre (mesmo leitor da importação, sem senha). Usado na importação e na
 sincronização automática de preços."""
 url=(url or "").strip()
 if not _ml_url_ok(url):raise HTTPException(400,"Link fora do Mercado Livre oficial (meli.la ou mercadolivre.com.br).")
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
  dados={"title":str(item.get("title") or "")[:240],"description":" · ".join(atributos)[:1000],"category":_categoria_ml(item) or _categoria_titulo(item.get("title") or ""),"marketplace":"Mercado Livre","price":float(item.get("price") or 0),"old_price":float(item.get("original_price") or 0),"freight":0,"coupon":"","image_url":str(imagem),"affiliate_url":url,"commission_rate":_comissao_fonte(item),"rating":0,"sales_count":int(item.get("sold_quantity") or 0),"stock_status":"disponível" if str(item.get("status") or "active")=="active" and int(item.get("available_quantity") or 0)>0 else "indisponível","external_id":str(item.get("id") or item_id),"source":"mercado-livre-link"}
 elif isinstance(produto,dict) and produto.get("name"):
  fotos=produto.get("pictures") or [];imagem=(fotos[0].get("url") if fotos and isinstance(fotos[0],dict) else "") or ""
  vencedor=produto.get("buy_box_winner") or {}
  dados={"title":str(produto.get("name") or "")[:240],"description":"","category":_categoria_titulo(produto.get("name") or ""),"marketplace":"Mercado Livre","price":float(vencedor.get("price") or 0),"old_price":float(vencedor.get("original_price") or 0),"freight":0,"coupon":"","image_url":str(imagem),"affiliate_url":url,"commission_rate":_comissao_fonte(produto),"rating":0,"sales_count":0,"stock_status":"disponível" if vencedor.get("price") else "indisponível","external_id":item_id,"source":"mercado-livre-link"}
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
 if dados.get("stock_status")=="consultar" and re.search(r"produto indispon[ií]vel|an[uú]ncio pausado|n[aã]o est[aá] dispon[ií]vel|publica[cç][aã]o finalizada",html or "",re.I):
  dados["stock_status"]="indisponível"
 return dados
@app.post("/api/ofertas/importar-link")
def importar_link_oferta(b:LinkImportIn,authorization:str|None=Header(None)):
 p=auth(authorization);url=b.url.strip()
 if not _ml_url_ok(url):raise HTTPException(400,"Cole um link oficial do Mercado Livre (meli.la ou mercadolivre.com.br).")
 chave=f"importar-link:{p.get('uid')}"
 agora=time.time();attempts[chave]=[t for t in attempts[chave] if agora-t<600]
 if len(attempts[chave])>=30:raise HTTPException(429,"Muitas importações seguidas. Aguarde alguns minutos.")
 attempts[chave].append(agora)
 dados=_ler_produto_ml(url)
 dados["aviso"]="Produto preenchido pelo link. Confira preço e foto antes de salvar."
 if not dados["price"]:dados["aviso"]="Preenchi o que o Mercado Livre liberou, mas faltou o preço: digite o preço antes de salvar."
 if dados.get("commission_rate") is None:dados["aviso"]+=" A comissão não vem no link público: confira o percentual mostrado no app de afiliados."
 return dados

# ---------- Sincronização automática de preços (2.8.7) ----------
# Promoção alterna no marketplace: o cadastro acompanha a fonte pelo link
# já cadastrado. Nunca inventa preço: fonte fora = mantém o último preço
# conhecido, marca desatualizado e a publicação automática não sai com
# preço velho sem aviso no log.
def _sincronizar_preco_oferta(s,o,origem="manual"):
 antes={"price":float(o.price or 0),"old_price":float(o.old_price or 0),
  "image_url":o.image_url or "","stock_status":o.stock_status or ""}
 base={"id":o.id,"title":o.title,"marketplace":o.marketplace,
  "preco_antes":antes["price"],"preco_depois":antes["price"]}
 if (o.marketplace or "")!="Mercado Livre" or not _ml_url_ok(o.affiliate_url or ""):
  return {**base,"status":"sem_fonte","detalhe":"Sem fonte automática para este produto (sincroniza pelo link oficial do Mercado Livre ou pela API oficial do marketplace quando conectada)."}
 try:dados=_ler_produto_ml(o.affiliate_url)
 except Exception as e:
  detalhe=str(getattr(e,"detail",e))[:300]
  o.last_sync_at=now();o.last_sync_status="erro — preço pode estar desatualizado"
  o.last_sync_detail=f"Fonte não respondeu ({origem}): {detalhe} Mantido o último preço conhecido {_brl(antes['price'])}."
  s.add(o);s.flush()
  return {**base,"status":"erro","detalhe":o.last_sync_detail}
 indisponivel=dados.get("stock_status")=="indisponível"
 preco=float(dados.get("price") or 0)
 if not indisponivel and preco<=0:
  o.last_sync_at=now();o.last_sync_status="erro — preço pode estar desatualizado"
  o.last_sync_detail=f"A fonte não liberou o preço agora ({origem}). Mantido o último preço conhecido {_brl(antes['price'])}."
  s.add(o);s.flush()
  return {**base,"status":"erro","detalhe":o.last_sync_detail}
 if dados.get("title"):o.title=str(dados["title"])[:240]
 if preco>0:o.price=round(preco,2)
 o.old_price=round(float(dados.get("old_price") or 0),2)  # promoção acabou = antigo some
 if o.old_price and o.old_price<=o.price:o.old_price=0
 if dados.get("image_url"):
  o.image_url=str(dados["image_url"])
  imgs=_imagens_oferta(o)
  o.images=json.dumps(([o.image_url]+[x for x in imgs if x!=o.image_url])[:8])
 if dados.get("external_id") and not o.external_id:o.external_id=str(dados["external_id"])[:160]
 if dados.get("sales_count"):o.sales_count=int(dados["sales_count"])
 pausadas=0
 if indisponivel:
  o.stock_status="indisponível"
  pendentes=s.query(Publication).filter(Publication.offer_id==o.id,
   Publication.status.in_(["agendada","aguardando aprovação","aguardando conexão","erro"])).all()
  for r in pendentes:
   r.status="pausada";r.error="Produto indisponível no Mercado Livre na sincronização de preços — publicação pausada."
   _pub_log(s,r,"pausada por indisponibilidade","Sincronização de preços encontrou o produto indisponível; histórico, cliques e comissão preservados.")
   pausadas+=1
 elif dados.get("stock_status")=="disponível":
  o.stock_status="disponível"
 mudou=(abs(float(o.price or 0)-antes["price"])>0.004 or abs(float(o.old_price or 0)-antes["old_price"])>0.004
  or (o.image_url or "")!=antes["image_url"] or (o.stock_status or "")!=antes["stock_status"])
 if indisponivel:
  detalhe=f"Produto indisponível no Mercado Livre: oferta marcada indisponível e {pausadas} publicação(ões) pausada(s), sem apagar histórico/cliques/comissão."
  status="indisponível"
 elif mudou:
  detalhe=f"Preço atualizado de {_brl(antes['price'])} para {_brl(o.price)}"+(f" (antigo {_brl(o.old_price)})" if o.old_price else " (sem promoção no momento)")+"."
  status="atualizado"
 else:
  detalhe=f"Sem mudança: continua {_brl(o.price)}"+(f" (antigo {_brl(o.old_price)})" if o.old_price else "")+"."
  status="sem mudança"
 o.last_sync_at=now();o.last_sync_status=status;o.last_sync_detail=detalhe
 s.add(o);s.flush()
 return {**base,"preco_depois":float(o.price or 0),"status":status,"detalhe":detalhe,"publicacoes_pausadas":pausadas}
def _sincronizar_precos_tenant(s,tid,origem="manual",limite=60):
 ofertas=[o for o in s.query(Offer).filter_by(tenant_id=tid,active=1).order_by(Offer.id).all()
  if (o.marketplace or "")=="Mercado Livre" and _ml_url_ok(o.affiliate_url or "")][:limite]
 resultados=[]
 for o in ofertas:
  resultados.append(_sincronizar_preco_oferta(s,o,origem))
  time.sleep(0.4)  # respeita a fonte: um produto por vez, sem rajada
 return resultados
@app.post("/api/ofertas/sincronizar-precos")
def sincronizar_precos(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  resultados=_sincronizar_precos_tenant(s,tid,"botão Sincronizar preços agora")
  _audit(s,p,"sincronizar preços",f"{len(resultados)} produto(s) Mercado Livre");s.commit()
  return {"ok":True,"resultados":resultados,"quando":now().isoformat(),
   "aviso":"Preços conferidos na fonte pelo link cadastrado. Produto indisponível pausa a publicação sem apagar histórico. No servidor gratuito que dorme, a sincronização automática roda ao acordar e antes de publicar."}
@app.get("/api/ofertas")
def ofertas(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[offer_dict(o,s.query(Click).filter_by(offer_id=o.id).count()) for o in s.query(Offer).filter_by(tenant_id=tenant(p)).all()]}
@app.post("/api/ofertas",status_code=201)
def criar_oferta(b:OfferIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.marketplace not in MARKETS:raise HTTPException(400,"Marketplace inválido")
 if not b.affiliate_url.startswith(("https://","http://")):raise HTTPException(400,"Link afiliado inválido")
 dados=b.model_dump();_imgs=_sanitizar_imagens(dados.pop("images",[]),dados.get("image_url",""));dados["images"]=json.dumps(_imgs);dados["image_url"]=_imgs[0] if _imgs else ""
 dados["title"],dados["price"],dados["old_price"]=_normalizar_oferta_ml(dados["title"],dados["price"],dados["old_price"],dados["affiliate_url"])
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
  r.status="aguardando validação oficial" if r.credentials_enc else "link manual"
  s.add(r);s.commit();return {"ok":True,"status":r.status}
@app.get("/api/financeiro")
def financeiro(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=s.query(Finance).filter_by(tenant_id=tenant(p)).all()
  return {"items":[{"id":r.id,"kind":r.kind,"marketplace":r.marketplace,"description":r.description,"amount":float(r.amount or 0),"status":r.status,"source":r.source} for r in rows],"comissoes_recebidas":sum(float(r.amount or 0) for r in rows if r.kind=="comissao" and r.status=="recebida"),"comissoes_pendentes":sum(float(r.amount or 0) for r in rows if r.kind=="comissao" and r.status=="pendente"),"cliques":s.query(Click).filter_by(tenant_id=tenant(p)).count()}
@app.post("/api/financeiro",status_code=201)
def criar_financeiro(b:FinanceIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=Finance(tenant_id=tenant(p),**b.model_dump());s.add(r);s.commit();return {"id":r.id}

# ---------- Painel de Afiliados 2.7.5 ----------
# Quem paga a comissão é cada plataforma, na conta de afiliado do dono
# (Mercado Pago no Mercado Livre, conta do programa nas demais). Não é
# preciso API do Mercado Pago na Central para receber: a Central acompanha
# ofertas, cliques e os valores importados/registrados, e abre o painel
# oficial de cada plataforma, onde a venda é confirmada e o pagamento cai.
AFILIADOS_INFO={
"Mercado Livre":{"portal":"https://www.mercadolivre.com.br/afiliados",
 "como_paga":"A comissão cai na sua conta Mercado Pago vinculada ao programa de afiliados, depois que a compra pelo seu link é confirmada e passa o prazo de devolução.",
 "como_saber":"No painel oficial de afiliados do Mercado Livre (botão abaixo) você vê cliques, vendas e comissões; o Mercado Livre também avisa pelo app/e-mail da sua conta.",
 "quando":"Após a confirmação da compra e o prazo de devolução, conforme as regras do programa mostradas no painel oficial.",
 "comunicacao":"Painel de afiliados + app/e-mail da sua conta Mercado Livre. A Central não recebe esse aviso sozinha: sem API pública de afiliado, confira no painel oficial e registre aqui o que caiu."},
"Shopee":{"portal":"https://affiliate.shopee.com.br/",
 "como_paga":"A comissão é paga pela Shopee na forma cadastrada no programa de afiliados, após a validação do pedido.",
 "como_saber":"No portal oficial Shopee Afiliados, em relatórios/conversões. Com as credenciais da API salvas em Marketplaces automáticos, a Central importa as conversões sozinha.",
 "quando":"Depois da validação do pedido, no ciclo de pagamento do programa (regras no portal oficial).",
 "comunicacao":"Portal oficial e e-mail da conta Shopee; com a API conectada, a Central sincroniza conversões a cada 30 minutos."},
"Amazon":{"portal":"https://associados.amazon.com.br/",
 "como_paga":"A Amazon paga na conta bancária (ou forma escolhida) cadastrada no programa Associados, após o envio/confirmação dos pedidos.",
 "como_saber":"No painel Associados da Amazon, em relatórios de ganhos. A API de produtos exige elegibilidade (vendas qualificadas).",
 "quando":"No ciclo mensal do programa, após confirmação dos pedidos e valor mínimo, conforme as regras no painel oficial.",
 "comunicacao":"Painel Associados e e-mail da conta Amazon."},
"AliExpress":{"portal":"https://portals.aliexpress.com/",
 "como_paga":"A comissão fica no saldo da sua conta AliExpress Portals e o saque segue as formas do programa.",
 "como_saber":"No AliExpress Portals, em relatórios de pedidos/comissões. Com a API conectada, a Central importa produtos e links.",
 "quando":"Após a confirmação/recebimento do pedido pelo comprador, conforme as regras do Portals.",
 "comunicacao":"Portals oficial e e-mail da conta AliExpress."},
"Magazine Luiza":{"portal":"https://www.parceiromagalu.com.br/",
 "como_paga":"A comissão é paga pelo Parceiro Magalu na forma cadastrada na sua conta de parceiro.",
 "como_saber":"Na sua loja/painel do Parceiro Magalu você vê vendas e comissões.",
 "quando":"Após a confirmação da venda e o prazo do programa, conforme as regras no painel do parceiro.",
 "comunicacao":"Painel Parceiro Magalu e e-mail da conta. Sem API pública: link oficial colado na Central."},
"Americanas":{"portal":"https://www.americanas.com.br/especial/afiliados",
 "como_paga":"O programa de afiliados Americanas é operado pela rede Awin: a comissão cai na sua conta Awin.",
 "como_saber":"No painel da Awin (transações) e na página oficial do programa Americanas.",
 "quando":"Após validação da venda pela loja, no ciclo de pagamento da Awin.",
 "comunicacao":"Painel Awin e e-mail da conta; com a API Awin conectada, a Central importa transações."},
"SHEIN":{"portal":"https://m.shein.com/br/affiliate/recruit",
 "como_paga":"A comissão é paga pela SHEIN na forma cadastrada no programa de afiliados (app/site oficial).",
 "como_saber":"Na área de afiliado da SHEIN, em comissões/relatórios.",
 "quando":"Após a confirmação do pedido, no ciclo do programa.",
 "comunicacao":"App/site oficial da SHEIN e e-mail da conta."},
"Awin":{"portal":"https://www.awin.com/br/afiliados",
 "como_paga":"A Awin paga na conta bancária cadastrada na sua conta de publisher, somando as lojas aprovadas.",
 "como_saber":"No painel Awin, em transações/comissões. Com a API conectada, a Central importa sem duplicar.",
 "quando":"Após a loja validar a venda, no ciclo de pagamento da Awin.",
 "comunicacao":"Painel Awin e e-mail da conta."},
"Hotmart":{"portal":"https://hotmart.com/pt-br/afiliados",
 "como_paga":"A comissão cai no saldo da sua conta Hotmart e o saque vai para a conta cadastrada.",
 "como_saber":"No painel Hotmart, em vendas/comissões. Com a API conectada, a Central importa o histórico.",
 "quando":"Após o prazo de garantia do produto, conforme as regras da Hotmart.",
 "comunicacao":"Painel Hotmart e e-mail da conta."},
"Eduzz":{"portal":"https://www.eduzz.com/",
 "como_paga":"A comissão cai no saldo da sua conta Eduzz, com saque para a conta cadastrada.",
 "como_saber":"No painel Eduzz, em vendas/comissões.",
 "quando":"Após o prazo de garantia, conforme as regras da Eduzz.",
 "comunicacao":"Painel Eduzz e e-mail da conta."},
"Monetizze":{"portal":"https://www.monetizze.com.br/",
 "como_paga":"A comissão cai no saldo da sua conta Monetizze, com saque para a conta cadastrada.",
 "como_saber":"No painel Monetizze, em vendas/comissões.",
 "quando":"Após o prazo de garantia, conforme as regras da Monetizze.",
 "comunicacao":"Painel Monetizze e e-mail da conta."}}
class AfiliadoStatusIn(BaseModel):status_cadastro:str;affiliate_id:str=""
class PagamentoAfiliadoIn(BaseModel):marketplace:str;amount:float;description:str="";transaction_id:str=""
def _painel_afiliados(s,tid):
 rows={r.marketplace:r for r in s.query(Integration).filter_by(tenant_id=tid).all()}
 ofertas=s.query(Offer).filter_by(tenant_id=tid,active=1).all()
 cliques={}
 for c in s.query(Click).filter_by(tenant_id=tid).all():cliques[c.offer_id]=cliques.get(c.offer_id,0)+1
 fin=s.query(Finance).filter_by(tenant_id=tid,kind="comissao").all()
 repasses=s.query(Finance).filter_by(tenant_id=tid,kind="repasse").all()
 items=[]
 for m,info in AFILIADOS_INFO.items():
  ofs=[o for o in ofertas if o.marketplace==m and _oferta_divulgavel(o)]
  fs=[r for r in fin if r.marketplace==m]
  soma=lambda st:round(sum(float(r.amount or 0) for r in fs if r.status==st),2)
  r=rows.get(m);status=(r.status if r else "") or ""
  teste=_auto_status(s,tid,m) if m in AUTO_MARKETS else None
  if teste and teste["semaforo"]=="verde":semaforo,cadastro="verde","🟢 API oficial testada — confirme vendas no portal"
  elif ofs:semaforo,cadastro="amarelo","🟡 Link em uso — atribuição de afiliado não validada"
  elif r and r.credentials_enc:semaforo,cadastro="amarelo","🟡 Credenciais salvas — aguardando teste/aprovação"
  elif status and status!="não conectado":semaforo,cadastro="amarelo","🟡 "+status
  else:semaforo,cadastro="vermelho","🔴 Sem cadastro registrado na Central"
  items.append({"marketplace":m,**MARKET_INFO.get(m,{}),**info,
   "status_cadastro":cadastro,"semaforo":semaforo,"affiliate_id":r.affiliate_id if r else "",
   "credenciais_salvas":bool(r and r.credentials_enc),
   "ofertas_ativas":len(ofs),"cliques":sum(cliques.get(o.id,0) for o in ofs),
   "estimada_catalogo":round(sum(float(o.price or 0)*float(o.commission_rate or 0)/100 for o in ofs),2),
   "pendentes":soma("pendente"),"aprovadas":soma("aprovada"),
   "recebidas":soma("recebida"),"canceladas":soma("cancelada"),"repasses_nao_conciliados":round(sum(float(z.amount or 0) for z in repasses if z.marketplace==m),2),
   "ultimo_erro":(r.last_error if r else "") or "",
   "conciliacao":("estimativas + fechamentos validados (informe Validation ID)" if m=="Shopee" else
    "transações, validações e ajustes por API" if m=="Awin" else "relatório CSV com ID da transação"),
   "api_credencial":bool(teste and teste["credenciais_salvas"])})
 tot=lambda k:round(sum(i[k] for i in items),2)
 return {"items":items,"resumo":{"pendentes":tot("pendentes"),"aprovadas":tot("aprovadas"),
  "recebidas":tot("recebidas"),"canceladas":tot("canceladas"),"repasses_nao_conciliados":tot("repasses_nao_conciliados"),
  "estimada_catalogo":tot("estimada_catalogo"),"cliques":sum(i["cliques"] for i in items),
  "ofertas_ativas":sum(i["ofertas_ativas"] for i in items)},
  "aviso":"Quem paga é cada plataforma, direto na sua conta de afiliado dela (no Mercado Livre, na conta Mercado Pago vinculada). Não precisa cadastrar API do Mercado Pago na Central para receber. A plataforma confirma a venda e avisa no painel oficial dela (e por app/e-mail); aqui você acompanha ofertas, cliques e os valores importados ou registrados, sem simulação."}
@app.get("/api/painel-afiliados")
def painel_afiliados(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return _painel_afiliados(s,tenant(p))
@app.put("/api/painel-afiliados/{marketplace}")
def painel_afiliados_status(marketplace:str,b:AfiliadoStatusIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if marketplace not in AFILIADOS_INFO:raise HTTPException(400,"Plataforma inválida")
 mapa={"aguardando":"aguardando aprovação da plataforma","aprovado":"aprovado — link manual",
       "nao_cadastrado":"não conectado"}
 if b.status_cadastro not in mapa:raise HTTPException(400,"Situação inválida")
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),marketplace=marketplace).first() or Integration(tenant_id=tenant(p),marketplace=marketplace)
  if r.status!="conectado":r.status=mapa[b.status_cadastro]
  if b.affiliate_id.strip():r.affiliate_id=b.affiliate_id.strip()[:160]
  s.add(r);s.commit();return {"ok":True,"status_cadastro":r.status}
@app.post("/api/painel-afiliados/pagamento",status_code=201)
def painel_afiliados_pagamento(b:PagamentoAfiliadoIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.marketplace not in AFILIADOS_INFO:raise HTTPException(400,"Plataforma inválida")
 if not math.isfinite(b.amount) or b.amount<=0:raise HTTPException(400,"Informe o valor que caiu na sua conta.")
 with Session() as s:
  tid=tenant(p);ext=b.transaction_id.strip();valor=_valor_comissao(b.amount)
  if valor is None:raise HTTPException(400,"Valor inválido.")
  if ext:
   _travar_repasse(s,tid,b.marketplace)
   rows=s.query(Finance).filter_by(tenant_id=tid,kind="comissao",marketplace=b.marketplace,external_id=ext).all()
   if len(rows)!=1:raise HTTPException(409,"Localize o ID exato em um relatório antes de registrar o recebimento.")
   r=rows[0]
   if r.status not in ("aprovada","recebida") or _valor_comissao(r.amount)!=valor:
    raise HTTPException(409,"Pagamento não corresponde à comissão aprovada; confira o extrato e o relatório.")
   r.status="recebida";_audit(s,p,"recebimento conciliado",f"{b.marketplace}: {ext}");s.commit()
   return {"id":r.id,"ok":True,"conciliado":True}
  # A deposit without transaction ID is a pending allocation, not a new sale.
  r=Finance(tenant_id=tid,kind="repasse",marketplace=b.marketplace,
   description=(b.description.strip() or f"Repasse sem conciliação — {b.marketplace}")[:240],
   amount=round(float(b.amount),2),status="recebida",source="manual-painel-afiliados")
  s.add(r);s.commit();return {"id":r.id,"ok":True,"conciliado":False}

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
# cliente/tenant; o Rafael LÊ o texto do print (OCR português no aparelho,
# Tesseract.js) e responde pelo que está na tela, citando o que leu.
# Sem texto legível, diz honestamente e o administrador vê a imagem.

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
            "ocr_texto": getattr(a, "ocr_text", "") or "",
            "url": f"/api/minha-ideia/anexos/{a.id}"}



def _limpar_ocr(ocr):
    linhas=[]
    for linha in re.split(r"[\r\n]+", ocr or ""):
        linha=re.sub(r"\s+"," ",linha).strip(" |•·")
        if len(linha)>=3 and linha not in linhas:
            linhas.append(linha[:160])
    return linhas[:60]

_TELAS_PRINT=[
 (("criar divulgacao","divulgar todos","falta compartilhar","log de envio"),
  "a tela Criar divulgação",
  "Nela você marca as plataformas, toca em GERAR ANÚNCIOS DE TODOS E AGENDAR e toca nos cartões ✅ Enviados · 🟡 Na fila · 🟠 Falta compartilhar · ⚪ Cancelados/pausados para ver as divulgações de cada um, e confere o log de envio. Só conta como enviado quando a rede confirma ou você toca em Já compartilhei. Em ✅ Enviados, 🗑️ Remover e republicar apaga a antiga do Facebook e republica com arte/preço atuais; no Instagram a API não apaga do feed, então arquive/apague no app e confirme, ou republice já e arquive a antiga depois."),
 (("minhas ofertas","cole aqui o link","adicionar produto","salvar na vitrine"),
  "a tela Minhas ofertas",
  "É aí que adiciona produto: cole o link de afiliado no campo do topo, toque em Preencher automaticamente, confira preço/comissão e toque em Salvar na vitrine."),
 (("marketplaces automaticos","shopee","aliexpress","testar conexao","sincronizar"),
  "a tela de marketplaces/plataformas automáticas",
  "Aí cadastra as credenciais oficiais da plataforma aprovada, toca em Testar conexão real e depois em Importar/sincronizar agora; a sincronização repete a cada 30 minutos sem duplicar."),
 (("comecar a ganhar","painel","plataformas integradas"),
  "o Painel da Central",
  "No painel você toca na logo da plataforma para conectar, em Criar divulgação para divulgar e acompanha ganhos/fila. Me diga o que quer fazer que eu te guio."),
 (("entrar","login","senha","nao sou cliente","demo"),
  "a tela de entrada/login",
  "Entre com seu usuário/e-mail e senha (olhinho mostra a senha) ou toque em NÃO SOU CLIENTE para o DEMO de 14 dias. Não mande senha aqui no chat."),
 (("meus ganhos","comissao","financeiro","pendentes","aprovadas"),
  "a tela de ganhos/financeiro",
  "Comissão só vira recebida quando o marketplace confirma a venda; pendente/aprovada/cancelada aparece aí separada, sem estimativa fingindo recebimento."),
 (("vitrine","comprar oferta","ofertas do dia"),
  "a vitrine de ofertas",
  "Na vitrine o cliente clica em Comprar Oferta e compra no marketplace pelo seu link de afiliado; compartilhe o link da sua vitrine nas redes."),
]

def _analise_print(ocr):
    linhas=_limpar_ocr(ocr); texto=" ".join(linhas); t=_sem_acento(texto)
    tela=orientacao=""
    for chaves,nome,ajuda in _TELAS_PRINT:
        if any(k in t for k in chaves): tela,orientacao=nome,ajuda; break
    erro=any(k in t for k in ("erro","travou","nao funciona","falha","nao abre","tela branca","nao salva","nao carrega","invalid","negado"))
    # trechos citáveis: linhas com letras, sem repetir o próprio chat longo
    trechos=[l for l in linhas if sum(c.isalpha() for c in l)>=4][:6]
    return {"linhas":linhas,"texto":texto,"tela":tela,"orientacao":orientacao,"erro":erro,"trechos":trechos}

def _prefixo_anexo(anexo, ocr=""):
    fmt = {"image/jpeg": "JPG", "image/png": "PNG",
           "image/webp": "WebP"}[anexo["content_type"]]
    kb = max(1, round(anexo["size"] / 1024))
    a=_analise_print(ocr)
    if a["trechos"]:
        citados="; ".join("“"+x+"”" for x in a["trechos"][:5])
        tela=f" Você está em {a['tela']}." if a["tela"] else ""
        return (f"👀 Li seu print ({fmt} {anexo['width']}×{anexo['height']}, {kb} KB). "
                f"Na imagem aparece: {citados}.{tela} ")
    return (f"📷 Recebi seu print ({fmt} {anexo['width']}×{anexo['height']}, {kb} KB), "
            "mas não consegui ler texto nele (foto sem texto, borrada ou leitura indisponível neste aparelho), "
            "então não vou fingir que li. O print ficou guardado para o administrador Renilson ver. Pelo seu texto: ")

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
                   "alcancar", "pessoas", "anuncio", "vitrine", "plataforma",
                   "shopee", "aliexpress", "amazon", "awin", "hotmart",
                   "magalu", "americanas", "shein", "automatico",
                   "automatica", "sincroniz", "descricao", "chat", "rafael",
                   "envio", "enviado", "enviada", "enviar", "mercado livre",
                   "mercadolivre", "fila", "log", "agend", "compartilh",
                   "publica", "postar", "postagem", "venda", "ganho",
                   "financeiro", "painel", "tela", "botao", "menu",
                   "clicar", "toque", "tocar", "abrir", "fechar", "salvar",
                   "cadastrar", "importar", "exportar", "relatorio",
                   "dashboard", "estoque", "pedido", "cliente", "conta",
                   "acesso", "entrar", "sair", "atualizar", "versao",
                   "facebook", "tiktok", "telegram", "youtube", "pinterest",
                   "threads", "rede", "canal", "campanha", "piloto",
                   "anuncio", "divulgacao", "ofertas", "produtos")
    saudacao = t.strip() in ("oi", "ola", "bom dia", "boa tarde",
                             "boa noite", "oi rafael", "ola rafael",
                             "obrigado", "obrigada", "valeu")
    if not contexto and not saudacao:
        # Regra do Renilson: só estrutura do sistema (formulário/
        # programação/coisa diferente) vai ao administrador; o resto
        # o Rafael responde aqui na hora.
        return ("Posso ajudar aqui mesmo: uso do sistema, envio e "
                "divulgação de ofertas, cadastro nas plataformas, "
                "comissões, vitrine e configurações da sua conta. "
                "Me conte o que você quer fazer ou em qual tela está "
                "— pode mandar foto/print pelo clipe 📎. Só mudança "
                "de estrutura do sistema (formulário, programação ou "
                "função nova) precisa da autorização do administrador "
                "Renilson.", "duvida", None)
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
    # ensinar plataformas automaticas (Shopee/AliExpress/Amazon/Awin/Hotmart)
    if tem("plataformas automaticas", "marketplaces automaticos",
           "shopee automatica", "aliexpress automatico",
           "amazon automatica", "importar automatico",
           "produtos automaticamente", "sincronizar automatico",
           "como funciona a shopee", "como conectar a shopee",
           "conectar shopee", "conectar aliexpress", "conectar amazon"):
        return ("Plataformas automáticas, passo a passo: 1) Toque na "
                "logo da plataforma no painel ou abra Marketplaces "
                "automáticos. 2) Faça o cadastro de afiliado no site "
                "oficial (Shopee, AliExpress, Amazon, Awin ou Hotmart) "
                "e aguarde a aprovação deles — esse cadastro inicial é "
                "do dono da conta, não tem atalho. 3) Aprovado, cole "
                "na Central as credenciais oficiais (ex.: Shopee App "
                "ID e App Secret); ficam cifradas só no servidor. "
                "4) Toque em Testar conexão real e depois em "
                "Importar/sincronizar agora: produtos, fotos, preços "
                "e comissões entram sozinhos e a sincronização repete "
                "a cada 30 minutos no servidor, sem duplicar. "
                "Mercado Livre e Magalu não têm API pública de "
                "afiliado: neles cole o link oficial no topo de Minhas ofertas "
                "que preenche sozinho. Depois, em Criar divulgação, "
                "o botão IA preenche a descrição e o Divulgar TODOS "
                "agenda todos de uma vez. Se travar em alguma tela, "
                "mande foto/print pelo clipe 📎 que eu resolvo com "
                "você.", "duvida", None)
    # envio/divulgacao: pergunta de sistema, responde com status/log
    if tem("envio", "enviado", "enviada", "foi enviado", "ja foi",
           "saber se", "como sei", "como fico sabendo", "status do envio",
           "log de envio", "na fila", "falta compartilhar"):
        return ("Isso é do sistema, eu respondo aqui: abra Criar "
                "divulgação e veja o resumo no topo — ✅ Enviados, "
                "🟡 Na fila e 🟠 Falta compartilhar — e o log de envio "
                "logo abaixo. Só conta como enviado quando a rede "
                "social confirma a publicação ou você toca em Já "
                "compartilhei depois de postar; na fila ou falta "
                "compartilhar = ainda não foi. O produto do Mercado "
                "Livre é divulgado nas redes que você marcou "
                "(Instagram, Facebook, WhatsApp etc.); a compra acontece "
                "no Mercado Livre pelo seu link de afiliado. Se algum "
                "anúncio estiver parado, me mande foto/print pelo clipe "
                "📎 que eu confiro com você.", "duvida", None)
    if tem("facebook", "instagram") and tem("automatico", "automatica", "conectar", "postar", "publicar", "token", "pagina"):
        return ("Facebook + Instagram automático é pela conexão oficial Meta: "
                "abra Redes sociais e use o cartão azul 📘📸 no topo. "
                "1) Instagram precisa ser profissional e estar vinculado à "
                "Página do Facebook no Meta Business Suite. 2) No celular, "
                "use o token de usuário do sistema: Configurações da "
                "empresa > Usuários > Usuários do sistema, atribua app, "
                "Página e Instagram, gere o token sem expiração com as "
                "permissões do cartão e cole só dentro da Central. "
                "Também existem Conectar com Facebook (OAuth) e o token "
                "manual da Página. Verde só "
                "quando a Meta confirma Página e Instagram. Depois disso, "
                "Divulgar TODOS agenda e a Central posta sozinha no "
                "horário; o log mostra enviado ou o erro exato. Status do "
                "WhatsApp está desconectado por segurança: somente "
                "conexão oficial; compartilhe manualmente pelo link "
                "wa.me. Sem QR/bot/conector não-oficial. "
                "Se travar, mande print pelo clipe 📎 sem mostrar o token.",
                "duvida", None)
    # vendedor: ajuda pratica de divulgacao, resposta na hora
    if tem("como divulgar", "divulgar", "alcancar", "mais pessoas",
           "redes sociais", "instagram", "whatsapp"):
        return ("Para divulgar: salve o produto na vitrine, va em Criar "
                "divulgacao, escolha o produto e o canal e toque no botao "
                "IA acima da descricao: ela preenche o texto sozinha. "
                "Para todos de uma vez, use Divulgar TODOS no topo da "
                "mesma tela, que gera e agenda todos em fila. Depois compartilhe o link da "
                "sua vitrine nos Reels/TikTok, status do WhatsApp, grupos "
                "que permitem ofertas e na bio das redes. WhatsApp esta "
                "desconectado por seguranca (somente conexao oficial): "
                "compartilhe manualmente pelo botao Compartilhar agora "
                "(link wa.me), so para quem autorizou receber. "
                "Anuncio pago so com "
                "autorizacao do administrador Renilson.", "duvida", None)
    if tem("importar", "colar o link", "link do produto", "meli.la",
           "preencher automatico", "preenche sozinho"):
        return ("Para importar sem digitar um por um: copie o link de "
                "afiliado no app do marketplace, va em Minhas ofertas (campo no topo), "
                "cole no campo 'Cole aqui o link do Mercado Livre' e toque em Preencher automaticamente. Produto, "
                "preco e foto preenchem sozinhos; confira e toque em "
                "Salvar na vitrine.", "duvida", None)
    if tem("comissao", "quanto ganho", "quanto vou ganhar", "painel de afiliados",
           "como eles pagam", "como paga", "mercado pago"):
        return ("Quem paga a comissao e cada plataforma, direto na sua conta "
                "de afiliado dela (no Mercado Livre, na conta Mercado Pago "
                "vinculada) — nao precisa API do Mercado Pago na Central. "
                "A plataforma confirma a venda e avisa no painel oficial "
                "dela. Abra o menu Painel de Afiliados: la tem, por "
                "plataforma, como paga, como saber, quando cai, o botao do "
                "painel oficial e os valores pendentes/aprovados/recebidos "
                "acompanhados aqui, sem simulacao.", "duvida", None)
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
    return ("Respondo aqui: dúvida de uso, envio, divulgação, "
            "plataformas e configuração da sua conta eu resolvo na "
            "hora; tema claro da sua conta eu faço já e erro/bug é "
            "reparo automático. Só mudança de estrutura do sistema "
            "(formulário, programação ou função nova) aguarda a "
            "autorização do administrador Renilson. Me conte em qual "
            "tela você está ou mande foto/print pelo clipe 📎.",
            "duvida", None)


@app.post("/api/minha-ideia", status_code=201)
def minha_ideia(b: IdeaIn, authorization: str | None = Header(None)):
    p = auth(authorization)
    # Administrador também conversa na janela da bolinha; Rafael responde
    # igual, sem criar ideia pendente para ele mesmo aprovar.
    if len(b.texto.strip()) < 3 and not b.anexo_base64.strip():
        raise HTTPException(400, "Escreva, fale ou anexe uma foto/print primeiro.")
    anexo = _decodificar_anexo(b.anexo_base64, b.anexo_nome)
    with Session() as s:
        u = s.query(User).filter_by(username=p["sub"]).first()
        texto = b.texto.strip()
        ocr = (b.anexo_ocr or "").strip()[:12000] if anexo else ""
        analise = _analise_print(ocr) if anexo else None
        if anexo and len(texto) < 3:
            texto = "📷 Foto/print anexado (sem texto)."
            if analise and analise["erro"]:
                resp = (_prefixo_anexo(anexo, ocr) +
                        "🔧 Pelo texto do print isso é erro/bug: reparo automático, "
                        "sem autorização do administrador. Já registrei em reparo e o "
                        "Renilson é avisado; quando concluir, você é avisado aqui.")
                tipo, tema = "reparo", None
            elif analise and analise["tela"]:
                resp = (_prefixo_anexo(anexo, ocr) + analise["orientacao"] +
                        " Se travar em algum botão dessa tela, me diga qual que eu resolvo com você.")
                tipo, tema = "duvida", None
            elif analise and analise["trechos"]:
                resp = (_prefixo_anexo(anexo, ocr) +
                        "Me diga o que você quer fazer nessa tela (ou o que deu errado) "
                        "que eu respondo pelo que está no print. O administrador Renilson também pode ver a imagem.")
                tipo, tema = "duvida", None
            else:
                resp = (_prefixo_anexo(anexo, ocr) +
                        "me conte em qual tela você está e o que aconteceu "
                        "(erro, dúvida ou ideia). Registrei como pendente "
                        "para o administrador Renilson ver a imagem e "
                        "decidir; se for erro/bug, é reparo automático sem "
                        "autorização.")
                tipo, tema = "ideia", None
        else:
            resp, tipo, tema = rafael(texto)
            if anexo:
                resp = _prefixo_anexo(anexo, ocr) + resp
                if analise and analise["orientacao"] and tipo == "duvida":
                    resp += " " + analise["orientacao"]
                if analise and analise["erro"] and tipo == "duvida":
                    resp += (" No print também aparece sinal de erro: se travou, "
                             "me confirme que deixo em reparo automático sem autorização.")
        ideia = None
        if (tipo in ("ideia", "fora", "reparo", "feito") or (anexo and not ocr)) and p["role"] != "Administrador":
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
                data=anexo["data"], ocr_text=ocr)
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
def _anuncio_texto(o,channel=""):
 """Texto de divulgação (IA local, dados reais): legenda + hashtags."""
 tags="#"+slugify(o.category or "ofertas").replace("-","")+" #ofertas #promocao #"+slugify(o.marketplace).replace("-","")
 return _offer_text(o,channel)+"\n\n"+tags
def _pub_estado(r):
 """Resposta simples p/ 'o anúncio foi?': só 'foi' com publicação confirmada
 ou marcada pelo vendedor; fila/agendamento nunca vira 'enviado'."""
 st=r.status or ""
 if st in ("publicada","publicada manualmente","enviada"):
  return {"foi":True,"rotulo":"✅ Enviado / publicado","resultado":"Foi: anúncio publicado.","proximo_passo":"Nada a fazer."}
 if _eh_whatsapp(r.channel) and not WHATSAPP_AUTOMATICO and st not in ("cancelada","removida","removida e republicada"):
  return {"foi":False,"rotulo":"🟠 Falta compartilhar — WhatsApp manual","resultado":WHATSAPP_STATUS+".","proximo_passo":"Toque em Compartilhar agora (abre o WhatsApp com o texto pronto), poste e depois em Já compartilhei. Nada é enviado sozinho."}
 if st=="agendada":
  return {"foi":False,"rotulo":"🟡 Na fila — ainda não foi","resultado":"Ainda não foi: está agendado na fila.","proximo_passo":"Aguardar o horário; a rede oficial conectada envia."}
 if st in ("aguardando aprovação","manual assistida","aguardando conexão"):
  return {"foi":False,"rotulo":"🟠 Falta compartilhar — ainda não foi","resultado":"Ainda não foi: a plataforma não está conectada oficialmente.","proximo_passo":"Toque em Compartilhar, poste e depois em Já compartilhei."}
 if st=="cancelada":return {"foi":False,"rotulo":"⚪ Cancelado — não foi","resultado":"Não foi: cancelado.","proximo_passo":"Nada a fazer."}
 if st in ("removida","removida e republicada"):return {"foi":False,"rotulo":"🗑️ Removida — substituída","resultado":"Publicação antiga removida/substituída; o histórico fica guardado.","proximo_passo":"Veja a publicação nova em ✅ Enviados."}
 if st=="pausada":return {"foi":False,"rotulo":"⏸️ Pausado — ainda não foi","resultado":"Ainda não foi: pausado.","proximo_passo":"Retome quando quiser."}
 if st=="erro":return {"foi":False,"rotulo":"🔴 Erro — não foi","resultado":"Não foi: deu erro.","proximo_passo":r.error or "Tente de novo."}
 return {"foi":False,"rotulo":"⚪ Rascunho — ainda não foi","resultado":"Ainda não foi: rascunho.","proximo_passo":"Agende ou compartilhe."}
def _pub_log(s,r,action,detail=""):
 s.add(PublicationLog(tenant_id=r.tenant_id,publication_id=r.id,title=r.title,channel=r.channel,action=action,detail=str(detail)[:500]))
def _log_dict(x):
 return {"id":x.id,"publication_id":x.publication_id,"title":x.title,"channel":x.channel,"action":x.action,"detail":x.detail,
 "created_at":x.created_at.isoformat() if x.created_at else None}
def _pub_grupo(r):
 """Grupo dos 4 cartões clicáveis do resumo de envio (área verde)."""
 if _pub_estado(r)["foi"]:return "enviados"
 if _eh_whatsapp(r.channel) and not WHATSAPP_AUTOMATICO and r.status not in ("cancelada","removida","removida e republicada"):return "falta_compartilhar"
 if r.status=="agendada":return "na_fila"
 if r.status in ("aguardando aprovação","manual assistida","aguardando conexão"):return "falta_compartilhar"
 if r.status in ("cancelada","pausada","removida","removida e republicada"):return "cancelados_pausados"
 return "outros"
def _pub_resumo(rows):
 return {"total":len(rows),
 "enviados":sum(1 for r in rows if _pub_grupo(r)=="enviados"),
 "na_fila":sum(1 for r in rows if _pub_grupo(r)=="na_fila"),
 "falta_compartilhar":sum(1 for r in rows if _pub_grupo(r)=="falta_compartilhar"),
 "cancelados_pausados":sum(1 for r in rows if _pub_grupo(r)=="cancelados_pausados")}
def _pub_dict(r,logs=None,meta_canais=None):
 base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com").rstrip("/")
 with Session() as _s:
  _o=_s.query(Offer).filter_by(id=r.offer_id).first()
  _mercado=(_o.marketplace if _o else "") or ""
 _ml=_mercado.strip()=="Mercado Livre"
 # Mercado Livre: compartilhamento manual (WhatsApp/Telegram/etc.) vai
 # para a pagina publica da oferta, cujo cartao Open Graph usa a arte
 # nova e cuja imagem/botao levam ao /ir (afiliado preservado). Os
 # demais marketplaces mantem o destino anterior (/ir direto).
 _destino=f"{base}/oferta/{r.offer_id}" if _ml else f"{base}/ir/{r.offer_id}"
 d={"id":r.id,"offer_id":r.offer_id,"channel":r.channel,"title":r.title,"content":r.content,"media_url":r.media_url,
 "status":r.status,"scheduled_at":r.scheduled_at.isoformat() if r.scheduled_at else None,
 "published_at":r.published_at.isoformat() if r.published_at else None,"error":r.error,"campaign":r.campaign,
 "created_at":r.created_at.isoformat() if r.created_at else None,"external_id":getattr(r,"external_id","") or "","external_url":getattr(r,"external_url","") or "",
  "share_url":_share_links(r.channel,r.content,_destino),"marketplace":_mercado,
  "offer_url":f"{base}/oferta/{r.offer_id}" if _ml else "",
  "story_url":f"{base}/api/arte-publicacao/{r.offer_id}.jpg?canal=Story&formato=story&v={VERSAO}" if _ml else "",
  "story_link":f"{base}/ir/{r.offer_id}?origem=instagram-story" if _ml else "",
  "grupo":_pub_grupo(r),"meta_conectado":bool(meta_canais and r.channel in meta_canais and not _eh_whatsapp(r.channel)),"whatsapp_automatico":WHATSAPP_AUTOMATICO if _eh_whatsapp(r.channel) else None,"whatsapp_status":WHATSAPP_STATUS if _eh_whatsapp(r.channel) else "",**_pub_estado(r)}
 if logs is not None:d["log"]=[_log_dict(x) for x in logs]
 return d
def _campaign_dict(r):
 roi=round((r.conversions-r.spent)/r.spent*100,2) if r.spent else None
 return {"id":r.id,"name":r.name,"channel":r.channel,"kind":r.kind,"budget":r.budget,"spent":r.spent,"clicks":r.clicks,
 "conversions":r.conversions,"status":r.status,"authorized":bool(r.authorized),"source":r.source,
 "cpc":round(r.spent/r.clicks,2) if r.clicks else None,"roi_percent":roi}
def _finance_rows(s,tid):return s.query(Finance).filter_by(tenant_id=tid).order_by(Finance.created_at.desc()).all()
def _dashboard(s,tid):
 rows=_finance_rows(s,tid);today=now().date();month=(today.year,today.month)
 def dsum(pred):return round(sum(float(r.amount or 0) for r in rows if pred(r)),2)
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
 "comissoes_estimadas_catalogo":round(sum(float(o.price or 0)*(o.commission_rate or 0)/100 for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all()),2),"conversoes":sales,"roi_geral_percent":round((dsum(lambda r:com(r) and r.status=="recebida")-dsum(lambda r:r.kind=="despesa"))/dsum(lambda r:r.kind=="despesa")*100,2) if dsum(lambda r:r.kind=="despesa") else None,"vendas_confirmadas":sales,"cliques":clicks,"anuncios_ativos":s.query(Offer).filter_by(tenant_id=tid,active=1).count(),
 "publicacoes_agendadas":sum(1 for r in pubs if r.status in ("agendada","aguardando aprovação","aguardando conexão")),
 "publicacoes_total":len(pubs),"taxa_conversao":round(sales/clicks*100,2) if clicks else None,
 "aviso":"Cliques não são vendas. Comissão só é aprovada/recebida após confirmação oficial do parceiro."}
class ProfileIn(BaseModel):
 display_name:str="";niche:str="";categories:list[str]=[];bio:str="";logo_url:str="";banner_url:str=""
class OnboardingIn(BaseModel):step:int=1;done:list[int]=[];data:dict={}
class SocialIn(BaseModel):platform:str;handle:str="";credentials:str="";consent:int=0
class PublicationIn(BaseModel):
 offer_id:int;channel:str="Instagram";channels:list[str]=[];content:str="";media_url:str="";scheduled_at:str="";campaign:str="";status:str="rascunho"
class AiIn(BaseModel):offer_id:int;channel:str="Instagram";tone:str="direto"
class DivulgarTodosIn(BaseModel):
 channel:str="Instagram";channels:list[str]=[];interval_minutes:int=60;scheduled_at:str="";campaign:str="Divulgação em massa";horario_automatico:int=0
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
ETAPAS_ONBOARDING=[
 ("Configurar perfil","Preencha nome público, nicho e descrição da vitrine."),
 ("Escolher categorias de produtos","Escolha as categorias que você quer divulgar."),
 ("Cadastrar-se nos programas de afiliados","Abra o portal oficial de cada marketplace e faça seu cadastro de afiliado."),
 ("Conectar marketplaces","Salve as credenciais oficiais cifradas e teste a conexão real."),
 ("Importar produtos","Importe pela API oficial ou cole o link oficial do produto."),
 ("Conectar redes sociais","Conecte só com app/conta oficial aprovada; sem aprovação, compartilhe manualmente."),
 ("Criar anúncios","A IA gera o texto com dados reais; você edita e aprova."),
 ("Configurar automação","Ative o piloto automático com horários, limites e aprovação."),
 ("Acompanhar vendas e comissões","Veja cliques, vendas confirmadas e comissões pendentes/aprovadas/recebidas.")]
@app.get("/api/onboarding")
def onboarding_get(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Onboarding).filter_by(tenant_id=tid).first()
  prof=s.query(AffiliateProfile).filter_by(tenant_id=tid).first()
  auto={"perfil":bool(prof and prof.display_name),
  "categorias":bool(prof and _json_list(prof.categories)),
  "afiliados":s.query(Integration).filter_by(tenant_id=tid).count()>0,
  "marketplaces":s.query(Integration).filter(Integration.tenant_id==tid,Integration.status=="conectado").count()>0,
  "produtos":s.query(Offer).filter_by(tenant_id=tid,active=1).count()>0,
  "redes":s.query(SocialAccount).filter_by(tenant_id=tid).count()>0,
  "anuncios":s.query(Publication).filter_by(tenant_id=tid).count()>0 or s.query(AiUsage).filter_by(tenant_id=tid).count()>0,
  "automacao":bool(s.query(Automation).filter_by(tenant_id=tid,enabled=1).first()),
  "resultados":s.query(Click).filter_by(tenant_id=tid).count()>0 or s.query(Finance).filter_by(tenant_id=tid).count()>0}
  try:dados=json.loads(r.data or "{}") if r else {}
  except Exception:dados={}
  if not isinstance(dados,dict):dados={}
  return {"step":r.step if r and r.step else 1,"done":_json_list(r.done) if r else [],"data":dados,"detectado":auto,
  "etapas":[e[0] for e in ETAPAS_ONBOARDING],
  "instrucoes":[{"titulo":e[0],"instrucao":e[1]} for e in ETAPAS_ONBOARDING]}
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
   r=rows.get(m);status=(r.status or "não conectado") if r else "não conectado"
   cor="amarelo" if r and (r.credentials_enc or r.affiliate_id) else "vermelho"
   if m in AUTO_MARKETS:
    auto=_auto_status(s,tenant(p),m);cor=auto["semaforo"];status=auto["status"]
   items.append({"marketplace":m,**MARKET_INFO[m],"affiliate_id":r.affiliate_id if r else "",
   "credenciais_salvas":bool(r and r.credentials_enc),"status":status,"semaforo":cor,
   "manual":"Sem API aprovada, cadastre o link oficial manualmente em Minhas ofertas.",
   "solucao":"Verde só após validação oficial. Amarelo: aguarde aprovação/credencial. Vermelho: cadastre-se como afiliado e salve ID/link oficial; nunca informe senha pessoal.",
   "token_expira_em":r.token_expires_at.isoformat() if r and r.token_expires_at else None,"ultimo_erro":(r.last_error or "") if r else ""})
  return {"items":items}
@app.post("/api/integracoes/{marketplace}/testar")
def testar_integracao(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization)
 if marketplace not in MARKETS:raise HTTPException(400,"Marketplace inválido")
 if marketplace in AUTO_MARKETS and AUTO_MARKETS[marketplace]["campos"]:
  return auto_testar(marketplace,authorization)
 if marketplace in ("Mercado Livre","Magazine Luiza"):
  return {"ok":False,"semaforo":"amarelo","status":"manual honesto",
  "mensagem":marketplace+" não tem API pública de afiliado: gere o link oficial no app/painel e cole no topo de Minhas ofertas. Nada é simulado."}
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),marketplace=marketplace).first()
  if not r or (not r.credentials_enc and not r.affiliate_id):
   return {"ok":False,"semaforo":"vermelho","status":"não conectado","mensagem":"Cadastre o ID/link oficial ou as credenciais oficiais primeiro."}
  r.status="aguardando validação oficial" if r.credentials_enc else "link manual";r.last_test_at=now();r.last_error=""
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

class MetaIn(BaseModel):
 page_id:str="";page_name:str="";ig_user_id:str="";handle:str="";page_access_token:str="";consent:int=1
class MetaAppIn(BaseModel):
 app_id:str="";app_secret:str=""
class MetaEscolherIn(BaseModel):
 page_id:str=""
class MetaTokenSistemaIn(BaseModel):
 token:str=""
META_REDIRECT_URI="https://central-ofertas-ideia.onrender.com/api/meta/callback"
META_SCOPES=["pages_manage_posts","pages_read_engagement","pages_show_list","instagram_basic","instagram_content_publish","business_management"]
META_GUIA=[
 "1) No app Meta, em Login do Facebook para empresas > Configurações, cadastre o Redirect URI mostrado no cartão (copie e cole exatamente).",
 "2) Cole aqui o App ID e o App Secret do seu app Meta (só aqui dentro, nunca no chat/print). O Secret fica cifrado só no servidor.",
 "3) Toque em Conectar com Facebook, entre na sua conta e autorize a Página Ideia Shop e o Instagram profissional vinculado.",
 "4) Se houver mais de uma Página, escolha a certa na lista. A Central testa na Graph API e só marca verde quando a Meta confirma.",
 "5) Conectado: em Criar divulgação marque Facebook/Instagram e use Divulgar TODOS — a Central agenda e posta sozinha no horário, com log de enviado/erro. Instagram exige foto pública do produto.",
 "Alternativa manual: os campos de ID/token da Página continuam abaixo, para quem já tem token da Página.",
 "WhatsApp desconectado por segurança — somente conexão oficial; compartilhe manualmente (1 toque seu no link wa.me). Sem QR/bot/conector não-oficial."]
META_GUIA_TOKEN_SISTEMA=[
 "Configurações da empresa → Usuários → Usuários do sistema → adicionar Ideia Shop.",
 "Atribuir o app Ideia Shop, a Página Ideia Shop e o Instagram conexcell_cx ao usuário do sistema.",
 "Gerar token sem expiração com pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic, instagram_content_publish e business_management.",
 "Copiar o token e colar aqui dentro da Central (nunca no chat/print). Ele fica cifrado só no servidor."]
def _meta_row(s,tid,platform):
 return s.query(SocialAccount).filter_by(tenant_id=tid,platform=platform).first()
def _meta_cred(s,tid):
 for platform in ("Facebook","Instagram"):
  r=_meta_row(s,tid,platform)
  if r and r.credentials_enc:
   try:
    raw=FERNET.decrypt(r.credentials_enc.encode()).decode();d=json.loads(raw)
    if isinstance(d,dict) and d:return d
   except Exception:pass
 return {}
def _meta_estado(s,tid):
 fb=_meta_row(s,tid,"Facebook");ig=_meta_row(s,tid,"Instagram");cred=_meta_cred(s,tid)
 def d(r):return {"status":(r.status or "não conectado") if r else "não conectado",
  "external_id":(getattr(r,"external_id","") or "") if r else "",
  "account_name":(getattr(r,"account_name","") or "") if r else "",
  "handle":(r.handle or "") if r else "","ultimo_erro":(r.last_error or "") if r else "",
  "last_test_at":r.last_test_at.isoformat() if r and getattr(r,"last_test_at",None) else None}
 pend=(cred.get("oauth_pending") or {}).get("pages") or []
 return {"facebook":d(fb),"instagram":d(ig),"credenciais_salvas":bool(cred.get("page_access_token")),
 "page_id":cred.get("page_id",""),"ig_user_id":cred.get("ig_user_id",""),
 "app_id":cred.get("app_id","") or ("2329442354295050" if tid==0 else ""),"app_secret_salvo":bool(cred.get("app_secret")),
 "token_sistema_salvo":bool(cred.get("system_user_token")),"guia_token_sistema":META_GUIA_TOKEN_SISTEMA,
 "redirect_uri":META_REDIRECT_URI,"oauth_paginas":[{"id":str(x.get("id","")),"name":x.get("name",""),
  "instagram":((x.get("instagram_business_account") or {}).get("username") or "")} for x in pend],
 "conectado":bool(fb and fb.status=="conectado"),"instagram_conectado":bool(ig and ig.status=="conectado"),
 "guia":META_GUIA,"permissoes":META_SCOPES,
 "links":{"business_suite":"https://business.facebook.com/","apps_meta":"https://developers.facebook.com/apps/",
 "graph_explorer":"https://developers.facebook.com/tools/explorer/"}}
def _meta_graph(method,path,token,params=None):
 ver=os.environ.get("META_GRAPH_VERSION","v21.0");params=dict(params or {});params["access_token"]=token
 url=f"https://graph.facebook.com/{ver}/{path.lstrip('/')}"
 if method=="GET":status,data=_http_json(url+"?"+urlencode(params))
 elif method=="DELETE":status,data=_http_json(url+"?"+urlencode(params),"DELETE")
 else:status,data=_http_json(url,"POST",urlencode(params),{"Content-Type":"application/x-www-form-urlencoded"})
 if status>=400 or (isinstance(data,dict) and data.get("error")):
  err=(data.get("error") or {}) if isinstance(data,dict) else {}
  msg=err.get("message") or f"HTTP {status}";code=err.get("code","")
  raise HTTPException(502,f"A Meta recusou: {msg}"+(f" (código {code})" if code else "")+". Confira token da Página, permissões e vínculo Página/Instagram.")
 return data if isinstance(data,dict) else {}
def _meta_canais_conectados(s,tid):
 return {x for x in ("Facebook","Instagram") if (r:=_meta_row(s,tid,x)) and r.status=="conectado"}
def _reclassificar_publicacoes_meta(s,tid):
 """Facebook/Instagram conectados: itens criados antes da conexão saem de
 'falta compartilhar' para a fila agendada. Horário futuro é mantido;
 horário passado/sem horário vai para os próximos 09:00/12:00/19:00
 (America/Fortaleza), um por horário em cada rede, sem disparar fora de hora.
 Threads e outras redes sem conexão não são tocados."""
 canais=_meta_canais_conectados(s,tid)
 if not canais:return 0
 rows=s.query(Publication).filter(Publication.tenant_id==tid,Publication.channel.in_(sorted(canais)),
  Publication.status.in_(["aguardando aprovação","manual assistida","aguardando conexão"])).all()
 if not rows:return 0
 rows.sort(key=lambda r:(_aware(r.scheduled_at) if r.scheduled_at else _aware(r.created_at) if r.created_at else now(),r.id))
 slots=_slots_horario_automatico(now()+timedelta(minutes=1),400);idx={c:0 for c in canais};n=0
 for r in rows:
  r.status="agendada";r.error=""
  if not r.scheduled_at or _aware(r.scheduled_at)<=now():
   r.scheduled_at=slots[idx[r.channel]];idx[r.channel]+=1
  s.add(r);s.flush()
  _pub_log(s,r,"reclassificado para fila Meta",f"{r.channel} conectado oficialmente: saiu de falta compartilhar para a fila agendada.")
  n+=1
 s.flush();return n
def _meta_testar(s,tid):
 cred=_meta_cred(s,tid)
 if not cred.get("page_id") or not cred.get("page_access_token"):
  raise HTTPException(400,"Cole primeiro o ID da Página e o token de acesso da Página no cartão Facebook + Instagram e salve.")
 data=_meta_graph("GET",cred["page_id"],cred["page_access_token"],
  {"fields":"id,name,instagram_business_account{id,username,name}"})
 if str(data.get("id") or "")!=str(cred["page_id"]):
  raise HTTPException(502,"A Meta respondeu outra Página. Confira o ID da Página e se o token é dessa Página.")
 ig_data=data.get("instagram_business_account") or {};ig_id=str(ig_data.get("id") or cred.get("ig_user_id") or "")
 cred["page_name"]=data.get("name") or cred.get("page_name","")
 if ig_id:cred["ig_user_id"]=ig_id
 enc=FERNET.encrypt(json.dumps(cred).encode()).decode()
 for platform,ext,name,handle,status,erro in [
  ("Facebook",str(data.get("id")),data.get("name") or "","", "conectado",""),
  ("Instagram",ig_id,ig_data.get("name") or "",("@"+ig_data["username"]) if ig_data.get("username") else "",
   "conectado" if ig_id else "aguardando vincular Instagram profissional à Página",
   "" if ig_id else "A Página respondeu, mas nenhum Instagram profissional vinculado foi encontrado. Vincule no Meta Business Suite e teste de novo.")]:
  r=_meta_row(s,tid,platform) or SocialAccount(tenant_id=tid,platform=platform)
  r.credentials_enc=enc;r.external_id=ext;r.account_name=name;r.status=status;r.last_error=erro
  r.last_test_at=now();r.consent=1
  if handle:r.handle=handle
  s.add(r)
 s.flush();_reclassificar_publicacoes_meta(s,tid);return _meta_estado(s,tid)
ARTE_FONTE_BOLD_B64=(
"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"
"8F7cZ/A2LKYKQ="
)
ARTE_FONTE_REGULAR_B64=(
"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"
)
# ---------- 2.8.5 arte padrão plataforma (2.8.4 arte composta) de publicação (Facebook/Instagram) ----------
# Foto crua do produto não chama atenção nem mostra preço. A publicação
# automática passa a usar arte 1080x1080 gerada com os dados reais do
# cadastro: foto grande, logo Ideia Shop, nome curto, preço atual grande
# em verde, preço antigo riscado, % OFF, selo do marketplace e chamada
# (link na bio no Instagram / link na descrição no Facebook). Sem foto ou
# sem preço cadastrado, nada é inventado: a publicação para com aviso.
ARTE_MARKET_CORES={"Mercado Livre":("#FFE600","#101014"),"Shopee":("#EE4D2D","#ffffff"),
 "Amazon":("#FF9900","#101014"),"AliExpress":("#E62E04","#ffffff"),
 "Magazine Luiza":("#0086FF","#ffffff"),"Americanas":("#E60014","#ffffff"),
 "SHEIN":("#101014","#ffffff"),"KaBuM!":("#FF6500","#ffffff")}
_arte_fontes={}
def _arte_fonte(tamanho,negrito=True):
 chave=(tamanho,negrito)
 if chave in _arte_fontes:return _arte_fontes[chave]
 from PIL import ImageFont
 candidatos=(["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
  "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"] if negrito else
  ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
   "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"])
 fonte=None
 for caminho in candidatos:
  try:fonte=ImageFont.truetype(caminho,tamanho);break
  except Exception:continue
 if fonte is None:
  bruto=zlib.decompress(base64.b64decode(ARTE_FONTE_BOLD_B64 if negrito else ARTE_FONTE_REGULAR_B64))
  fonte=ImageFont.truetype(io.BytesIO(bruto),tamanho)
 _arte_fontes[chave]=fonte;return fonte
def _brl(v):
 return "R$ "+f"{float(v):,.2f}".replace(",","X").replace(".",",").replace("X",".")
def _arte_candidatas_alta_resolucao(url):
 """Variantes em maior resolução da MESMA foto na plataforma de origem
 (padrão para todos os produtos, sem configurar um a um). Só troca o
 tamanho pedido à CDN da própria plataforma; imagem nunca é inventada."""
 url=(url or "").strip();candidatas=[]
 host=(urlparse(url).hostname or "").lower()
 if "mlstatic.com" in host:  # Mercado Livre: -F é a foto grande original
  for suf in ("-F","-O","-W"):
   candidatas.append(re.sub(r"-[A-Z]\.(webp|jpg|jpeg|png)(\?.*)?$",suf+r".\1\2",url,flags=re.I))
  candidatas.append(url.replace("D_NQ_NP_","D_NQ_NP_2X_"))
 elif "shopee" in host or "susercontent" in host:  # Shopee: _tn é miniatura
  candidatas.append(re.sub(r"_tn(\?.*)?$",r"\1",url))
 elif "media-amazon" in host:  # Amazon: pede o maior lado disponível
  candidatas.append(re.sub(r"\._[^.]+_\.(jpg|jpeg|png|webp)",r"._AC_SL1500_.\1",url,flags=re.I))
 elif "mlcdn" in host or "magazineluiza" in host:  # Magalu: sobe o tamanho no caminho
  candidatas.append(re.sub(r"/\d+x\d+(/|$)","/1200x900\\1",url))
 candidatas.append(url)
 vistas=[]
 for u in candidatas:
  if u and u not in vistas:vistas.append(u)
 return vistas
def _arte_baixar_foto(url):
 url=(url or "").strip()
 if not url.startswith(("https://","http://")):
  raise HTTPException(400,"Este anúncio está sem foto pública do produto. Cadastre a foto em Minhas ofertas para publicar com arte.")
 host=(urlparse(url).hostname or "").lower()
 if host in ("localhost","127.0.0.1","0.0.0.0","::1") or host.endswith(".local"):
  raise HTTPException(400,"A foto do produto precisa estar num endereço público para a Meta buscar.")
 from PIL import Image
 melhor=None
 for candidata in _arte_candidatas_alta_resolucao(url):
  req=UrlRequest(candidata,headers={"User-Agent":"Mozilla/5.0 (IdeiaShop arte publicacao)","Accept":"image/*"})
  try:
   with urlopen(req,timeout=20) as resp:
    dados=resp.read(12*1024*1024+1)
   if len(dados)>12*1024*1024:continue
   foto=Image.open(io.BytesIO(dados));foto.load();foto=foto.convert("RGB")
  except Exception:
   continue
  if melhor is None or foto.width*foto.height>melhor.width*melhor.height:
   melhor=foto
  if melhor.width>=1000:break  # já é a foto grande da plataforma
 if melhor is None:
  raise HTTPException(502,"Não consegui baixar a foto do produto para montar a arte. Confira a foto cadastrada e tente de novo.")
 return melhor
def _arte_quebrar(desenho,texto,fonte,largura,max_linhas=2):
 palavras=str(texto or "").split();linhas=[];atual=""
 for p in palavras:
  teste=(atual+" "+p).strip()
  if desenho.textlength(teste,font=fonte)<=largura:atual=teste
  else:
   if atual:linhas.append(atual)
   atual=p
   if len(linhas)>=max_linhas:break
 if atual and len(linhas)<max_linhas:linhas.append(atual)
 if len(linhas)==max_linhas and palavras:
  junto=" ".join(linhas)
  if len(junto)<len(" ".join(palavras)):
   while linhas[-1] and desenho.textlength(linhas[-1]+"…",font=fonte)>largura:
    linhas[-1]=linhas[-1][:-1].rstrip()
   linhas[-1]+="…"
 return linhas

# ---------- 2.9.0 padrao oficial Mercado Livre (SOMENTE Mercado Livre) ----------
# Referencia visual do dono (28/12): topo amarelo ondulado com simbolo +
# "mercado livre" e IDEIA SHOP, titulo em destaque, foto original do
# link em alta resolucao, antigo riscado, preco enorme, selo verde
# % OFF, botao azul "CLIQUE AQUI / E COMPRE NO MERCADO LIVRE" com
# maozinha e rodape de publicidade de afiliado. A tarja azul so entra
# onde o clique e de verdade ou na previa/Story/vitrine/cartao
# compartilhado: no Facebook a foto NAO leva tarja nem maozinha (o
# clique vai no link bem visivel no inicio da legenda) e no feed do
# Instagram tambem nao (a foto nao e clicavel; a chamada e link na
# bio). Os demais marketplaces mantem a arte 2.8.5 sem mudanca.
_ML_NAVY=(3,25,64);_ML_AMARELO=(255,230,0);_ML_VERDE=(0,150,0)
def _eh_ml(o):return (getattr(o,"marketplace","") or "").strip()=="Mercado Livre"
def _arte_ml_onda(d,L,y_base,amp,cor):
 pontos=[(0,0),(L,0)]
 for x in range(L,-1,-24):
  pontos.append((x,y_base+amp*math.sin((x/L)*math.pi*1.15-0.35)))
 d.polygon(pontos,fill=cor)
def _arte_ml_curva(p0,p1,p2,p3,n=28):
 pontos=[]
 for i in range(n+1):
  t=i/n;u=1-t
  pontos.append((u**3*p0[0]+3*u*u*t*p1[0]+3*u*t*t*p2[0]+t**3*p3[0],
                 u**3*p0[1]+3*u*u*t*p1[1]+3*u*t*t*p2[1]+t**3*p3[1]))
 return pontos
def _arte_ml_simbolo(img,cx,cy,larg,alt):
 # Aperto de maos desenhado em 4x e reduzido (antialiasing), dentro da
 # elipse: bracos curvos entrando pelos lados, punhos e dedos embaixo.
 from PIL import Image,ImageDraw
 S=4;W,H=int(larg*S),int(alt*S)
 camada=Image.new("RGBA",(W,H),(0,0,0,0));d=ImageDraw.Draw(camada)
 def P(x,y):return (x*W,y*H)
 def faixa(pontos,cor,largura):
  d.line(pontos,fill=cor,width=int(largura*S),joint="curve")
  r=largura*S/2
  for x,y in (pontos[0],pontos[-1]):d.ellipse([x-r,y-r,x+r,y+r],fill=cor)
 navy=_ML_NAVY+(255,);branco=(255,255,255,255)
 # antebracos como mangas preenchidas entrando pelos lados da elipse
 def manga(topo,base):
  forma=topo+base
  d.polygon(forma,fill=branco)
  d.line(forma+[forma[0]],fill=navy,width=5*S,joint="curve")
 manga(_arte_ml_curva(P(.98,.35),P(.75,.28),P(.58,.34),P(.45,.47)),
       _arte_ml_curva(P(.45,.60),P(.60,.62),P(.80,.60),P(.98,.57)))
 manga(_arte_ml_curva(P(.02,.35),P(.25,.28),P(.42,.34),P(.55,.47)),
       _arte_ml_curva(P(.55,.60),P(.40,.62),P(.20,.60),P(.02,.57)))
 # costuras dos punhos
 faixa([P(.275,.325),P(.31,.59)],navy,5)
 faixa([P(.725,.325),P(.69,.59)],navy,5)
 # palma central sobreposta
 palma=[P(.33,.50),P(.43,.37),P(.58,.38),P(.69,.51),P(.64,.68),P(.53,.78),P(.42,.74),P(.33,.61)]
 d.polygon(palma,fill=branco)
 d.line(palma+[palma[0]],fill=navy,width=5*S,joint="curve")
 # polegares cruzados
 faixa(_arte_ml_curva(P(.39,.46),P(.47,.52),P(.54,.58),P(.61,.62)),navy,7)
 faixa(_arte_ml_curva(P(.62,.46),P(.55,.53),P(.48,.59),P(.42,.63)),navy,7)
 # dedos curvados embaixo da palma (U branco com contorno navy)
 for fx in (.415,.48,.545,.605):
  dedo=_arte_ml_curva(P(fx-.027,.66),P(fx-.032,.82),P(fx+.032,.84),P(fx+.03,.68),20)
  faixa(dedo,navy,19);faixa(dedo,branco,11)
 # recorta tudo dentro da elipse e desenha o contorno por cima
 mascara=Image.new("L",(W,H),0)
 ImageDraw.Draw(mascara).ellipse([3*S,3*S,W-3*S,H-3*S],fill=255)
 fundo=Image.new("RGBA",(W,H),_ML_AMARELO+(255,))
 fundo.paste(camada,(0,0),camada)
 simbolo=Image.new("RGBA",(W,H),(0,0,0,0))
 simbolo.paste(fundo,(0,0),mascara)
 ImageDraw.Draw(simbolo).ellipse([3*S,3*S,W-3*S,H-3*S],outline=navy,width=6*S)
 simbolo=simbolo.resize((int(larg),int(alt)),Image.LANCZOS)
 img.paste(simbolo,(int(cx-larg/2),int(cy-alt/2)),simbolo)
def _arte_ml_maozinha(img,cx,cy,tam):
 # Cursor de mao apontando, desenhado em 4x para ficar limpo e inteiro.
 from PIL import Image,ImageDraw
 S=4;lado=int(tam*1.7);W=lado*S
 camada=Image.new("RGBA",(W,W),(0,0,0,0));d=ImageDraw.Draw(camada)
 u=tam/100.0*S;ox=oy=W/2
 pts=[(-4,-48),(10,-48),(10,-18),(20,-34),(33,-29),(31,-10),(44,-18),(53,-8),(45,8),(56,13),(47,31),(28,49),(0,49),(-18,32),(-31,7),(-23,-6),(-7,7),(-4,-10)]
 pontos=[(ox+x*u,oy+y*u) for x,y in pts]
 d.polygon(pontos,fill=(255,255,255,255))
 d.line(pontos+[pontos[0]],fill=_ML_NAVY+(255,),width=max(4,int(5*u)),joint="curve")
 for ang in (-150,-105,-60):
  a=math.radians(ang);cx2,cy2=ox+3*u,oy-30*u
  d.line([cx2+math.cos(a)*34*u,cy2+math.sin(a)*34*u,
          cx2+math.cos(a)*50*u,cy2+math.sin(a)*50*u],
         fill=(255,255,255,255),width=max(4,int(7*u)))
 camada=camada.resize((lado,lado),Image.LANCZOS)
 img.paste(camada,(int(cx-lado/2),int(cy-lado/2)),camada)
def _arte_ml_setas(d,cx,cy,tam):
 # Duas setas/chevrons para baixo, inteiras dentro da faixa amarela.
 for dy in (-tam*0.34,tam*0.30):
  d.line([(cx-tam*.52,cy+dy-tam*.24),(cx,cy+dy+tam*.26),(cx+tam*.52,cy+dy-tam*.24)],
         fill=_ML_NAVY,width=max(8,int(tam*.20)),joint="curve")
def _arte_ml_titulo(d,titulo,L,y,story=False):
 # Titulo em destaque: primeira linha maior, continuacao menor, como
 # na referencia; encolhe ate caber em no maximo 2 linhas (3 no limite).
 for tam in ((68,62,56,50) if not story else (72,66,60,54)):
  linhas=_arte_quebrar(d,titulo,_arte_fonte(tam),L-(70 if story else 100),3)
  if len(linhas)<=2 or tam in (50,54):
   for i,linha in enumerate(linhas):
    fonte=_arte_fonte(tam if i==0 else max(42,tam-18))
    d.text((L/2,y),linha,font=fonte,fill=_ML_NAVY,anchor="ma")
    y+=int((tam if i==0 else max(42,tam-18))*1.10)
   return y
 return y
def _gerar_arte_ml(o,canal="Instagram",foto=None,formato="feed"):
 titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
 if not preco or float(preco)<=0:
  raise HTTPException(400,"Este anúncio está sem preço cadastrado. Confira o preço em Minhas ofertas antes de publicar — a arte não inventa preço.")
 if foto is None:
  if not (o.image_url or '').strip():
   raise HTTPException(400,"Este anúncio está sem foto pública do produto. Cadastre a foto em Minhas ofertas para publicar com arte.")
  foto=_arte_baixar_foto(o.image_url)
 from PIL import Image,ImageDraw,ImageOps,ImageFilter,ImageChops
 try:
  caixa=ImageChops.difference(foto.convert("RGB"),Image.new("RGB",foto.size,(255,255,255))).convert("L").point(lambda v:255 if v>14 else 0).getbbox()
  if caixa:
   margem=int(max(foto.size)*0.02)
   foto=foto.crop((max(0,caixa[0]-margem),max(0,caixa[1]-margem),min(foto.width,caixa[2]+margem),min(foto.height,caixa[3]+margem)))
 except Exception:
  pass
 story=str(formato or "").lower()=="story"
 canal_norm=str(canal or "").strip().lower()
 # Botao azul "CLIQUE AQUI" (primeira referencia): Facebook (o clique
 # de verdade vai no link destacado logo abaixo da foto, no inicio da
 # legenda), Story (figurinha por cima), vitrine/pagina da oferta e
 # cartao compartilhado (WhatsApp/Telegram). Feed do Instagram leva a
 # faixa amarela "CLIQUE NO LINK ABAIXO" da ultima referencia; o
 # clique real do Instagram e o link na bio/vitrine (legenda avisa).
 com_tarja=story or canal_norm in ("facebook","story","vitrine","whatsapp","telegram","whatsapp business","previa","prévia")
 faixa_amarela=(not story) and canal_norm=="instagram"
 L=1080;H=1920 if story else 1080
 img=Image.new("RGB",(L,H),(255,255,255));d=ImageDraw.Draw(img)
 # topo amarelo ondulado + cantos inferiores amarelos
 _arte_ml_onda(d,L,164 if story else 136,18,_ML_AMARELO)
 d.polygon([(0,H),(0,H-58),(300,H)],fill=_ML_AMARELO)
 d.polygon([(L,H),(L,H-58),(L-300,H)],fill=_ML_AMARELO)
 # logomarca Mercado Livre + IDEIA SHOP
 topo_y=86 if story else 70
 _arte_ml_simbolo(img,252,topo_y,238,112);d=ImageDraw.Draw(img)
 d.text((392,topo_y-52),"mercado",font=_arte_fonte(64),fill=_ML_NAVY,anchor="la")
 d.text((392,topo_y+8),"livre",font=_arte_fonte(64),fill=_ML_NAVY,anchor="la")
 d.line([742,topo_y-48,742,topo_y+52],fill=_ML_NAVY,width=4)
 d.text((782,topo_y-50),"IDEIA",font=_arte_fonte(50),fill=_ML_NAVY,anchor="la")
 d.text((782,topo_y+2),"SHOP",font=_arte_fonte(50),fill=_ML_NAVY,anchor="la")
 d.arc([786,topo_y+34,920,topo_y+78],start=15,end=165,fill=_ML_NAVY,width=6)
 y=_arte_ml_titulo(d,titulo,L,198 if story else 154,story)
 extras=[]
 if getattr(o,"rating",0) and float(o.rating)>0:extras.append("★ "+f"{float(o.rating):.1f}".replace(".",","))
 if getattr(o,"sales_count",0) and int(o.sales_count)>0:extras.append(f"+{int(o.sales_count)} vendidos")
 if extras:
  d.text((L/2,y+2),"  ·  ".join(extras),font=_arte_fonte(34,False),fill=_ML_VERDE,anchor="ma");y+=48
 # foto original grande do link, fundo branco limpo
 foto_topo=max(y+6,330 if story else 272)
 foto_base=1300 if story else 698
 area=(36,foto_topo,L-36,foto_base)
 foto_area=ImageOps.contain(foto,(area[2]-area[0],area[3]-area[1]),method=Image.LANCZOS)
 if foto_area.width<foto.width:
  foto_area=foto_area.filter(ImageFilter.UnsharpMask(radius=2,percent=60,threshold=2))
 px=area[0]+(area[2]-area[0]-foto_area.width)//2
 py_foto=area[1]+(area[3]-area[1]-foto_area.height)//2
 d.ellipse([px+30,py_foto+foto_area.height-16,px+foto_area.width-30,py_foto+foto_area.height+14],fill=(232,236,244))
 img.paste(foto_area,(px,py_foto))
 # precos: antigo riscado, atual enorme, selo verde % OFF
 desconto=round((1-float(preco)/float(antigo))*100) if antigo and float(antigo)>float(preco) else 0
 py=1352 if story else 706
 if antigo and float(antigo)>float(preco):
  texto_antigo=_brl(antigo);fonte_a=_arte_fonte(38,False)
  d.text((92,py),texto_antigo,font=fonte_a,fill=(105,105,105),anchor="la")
  larg_a=d.textlength(texto_antigo,font=fonte_a)
  d.line([88,py+24,96+larg_a,py+24],fill=(105,105,105),width=4)
  py+=50
 texto_preco=_brl(preco)
 tam_preco=118 if story else 100
 while tam_preco>72 and d.textlength(texto_preco,font=_arte_fonte(tam_preco))>620:tam_preco-=6
 d.text((86,py-10),texto_preco,font=_arte_fonte(tam_preco),fill=_ML_NAVY,anchor="la")
 if desconto>=1:
  larg_p=d.textlength(texto_preco,font=_arte_fonte(tam_preco))
  selo_x=min(86+larg_p+28,L-292);selo_y=py+14
  d.rounded_rectangle([selo_x,selo_y,selo_x+250,selo_y+80],radius=20,fill=_ML_VERDE)
  d.text((selo_x+125,selo_y+40),f"{desconto}% OFF",font=_arte_fonte(50),fill=(255,255,255),anchor="mm")
 infos=[]
 if getattr(o,"freight",0) and float(o.freight)>0:infos.append("Frete "+_brl(o.freight))
 if (getattr(o,"coupon","") or "").strip():infos.append("Cupom: "+str(o.coupon).strip())
 if infos:
  d.text((92,py+108),"  ·  ".join(infos),font=_arte_fonte(30,False),fill=_ML_VERDE,anchor="la")
 # chamada final conforme o canal + rodape inteiro com margem
 if story:
  by0,by1,rodape_y=1585,1775,1808
 elif infos:
  by0,by1,rodape_y=884,982,990
 else:
  by0,by1,rodape_y=858,962,970
 if com_tarja:
  grad=Image.new("RGB",(L-88,by1-by0),(4,56,200));gd=ImageDraw.Draw(grad)
  for i in range(by1-by0):
   t=i/max(1,by1-by0-1)
   gd.line([0,i,L-88,i],fill=(int(4+7*t),int(56+43*t),int(200+55*t)))
  mascara=Image.new("L",(L-88,by1-by0),0)
  ImageDraw.Draw(mascara).rounded_rectangle([0,0,L-89,by1-by0-1],radius=34,fill=255)
  img.paste(grad,(44,by0),mascara);d=ImageDraw.Draw(img)
  centro_x=(L-130)/2
  d.text((centro_x,by0+(34 if story else 10)),"CLIQUE AQUI",font=_arte_fonte(88 if story else 64),fill=(255,255,255),anchor="ma")
  d.text((centro_x,by0+(140 if story else 72)),"E COMPRE NO MERCADO LIVRE",font=_arte_fonte(38 if story else 27),fill=(255,255,255),anchor="ma")
  _arte_ml_maozinha(img,L-148,by0+(112 if story else 58),122 if story else 76)
  d=ImageDraw.Draw(img)
 elif faixa_amarela:
  # faixa amarela inclinada da nova referencia, com setas para baixo
  d.polygon([(24,by1),(92,by0),(L-24,by0),(L-24,by1)],fill=_ML_AMARELO)
  chamada="CLIQUE NO LINK ABAIXO"
  tam_chamada=64
  while tam_chamada>44 and d.textlength(chamada,font=_arte_fonte(tam_chamada))>800:tam_chamada-=4
  d.text((468,by0+5),chamada,font=_arte_fonte(tam_chamada),fill=_ML_NAVY,anchor="ma")
  d.text((468,by0+70),"E COMPRE NO MERCADO LIVRE",font=_arte_fonte(30),fill=_ML_NAVY,anchor="ma")
  _arte_ml_setas(d,L-92,(by0+by1)/2,64)
 # rodape de publicidade de afiliado, inteiro e com margem inferior
 d.text((L/2,rodape_y),"Ideia Shop • Publicidade de afiliado",font=_arte_fonte(32),fill=_ML_NAVY,anchor="ma")
 d.text((L/2,rodape_y+38),"Confira o preço ao acessar a oferta.",font=_arte_fonte(28,False),fill=_ML_NAVY,anchor="ma")
 saida=io.BytesIO();img.save(saida,"JPEG",quality=92,optimize=True)
 return saida.getvalue()

# Identidade da plataforma de origem (uso nominativo de afiliado: a arte
# diz "oferta no X" e o rodapé identifica a Ideia Shop/link de afiliado,
# sem se passar pela plataforma). Padrão para TODOS os produtos.
ARTE_PLATAFORMA={
 "Mercado Livre":{"fundo":(255,230,0),"texto":(43,50,117),"nome":"mercado livre"},
 "Shopee":{"fundo":(238,77,45),"texto":(255,255,255),"nome":"Shopee"},
 "Amazon":{"fundo":(19,25,33),"texto":(255,153,0),"nome":"amazon"},
 "Magazine Luiza":{"fundo":(0,134,255),"texto":(255,255,255),"nome":"magalu"},
 "AliExpress":{"fundo":(230,46,4),"texto":(255,255,255),"nome":"AliExpress"},
 "Americanas":{"fundo":(230,0,20),"texto":(255,255,255),"nome":"americanas"},
 "SHEIN":{"fundo":(16,16,20),"texto":(255,255,255),"nome":"SHEIN"},
 "KaBuM!":{"fundo":(255,101,0),"texto":(255,255,255),"nome":"KaBuM!"},
}
def _gerar_arte_publicacao(o,canal="Instagram",foto=None,formato="feed"):
 """Arte padrão 1080x1080 estilo página do produto da plataforma de
 origem: foto original em maior resolução, fundo branco, cabeçalho com
 a identidade da plataforma, título, preço grande, antigo riscado,
 % OFF e chamada. Avaliação/vendidos/frete/cupom só se reais do
 cadastro. Sem foto/preço, aviso em português — nada inventado.
 Mercado Livre usa o padrão oficial 2.9.0; os demais marketplaces
 mantêm esta arte sem alteração."""
 if _eh_ml(o):
  return _gerar_arte_ml(o,canal,foto,formato)
 titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
 if not preco or float(preco)<=0:
  raise HTTPException(400,"Este anúncio está sem preço cadastrado. Confira o preço em Minhas ofertas antes de publicar — a arte não inventa preço.")
 if foto is None:
  if not (o.image_url or '').strip():
   raise HTTPException(400,"Este anúncio está sem foto pública do produto. Cadastre a foto em Minhas ofertas para publicar com arte.")
  foto=_arte_baixar_foto(o.image_url)
 from PIL import Image,ImageDraw,ImageOps,ImageFilter
 L=1080;img=Image.new("RGB",(L,L),(255,255,255));d=ImageDraw.Draw(img)
 mercado=(o.marketplace or "Marketplace").strip() or "Marketplace"
 ident=ARTE_PLATAFORMA.get(mercado,{"fundo":(255,121,0),"texto":(255,255,255),"nome":mercado})
 # cabeçalho na cor da plataforma, com o nome dela em destaque
 d.rectangle([0,0,L,124],fill=ident["fundo"])
 d.text((48,62),ident["nome"],font=_arte_fonte(62),fill=ident["texto"],anchor="lm")
 rotulo=f"oferta no {mercado}"
 d.text((L-48,62),rotulo,font=_arte_fonte(36),fill=ident["texto"],anchor="rm")
 # título como na página do produto
 y=150
 for linha in _arte_quebrar(d,titulo,_arte_fonte(46,False),L-96,2):
  d.text((48,y),linha,font=_arte_fonte(46,False),fill=(51,51,51));y+=58
 # avaliação/vendidos somente se reais do cadastro
 extras=[]
 if getattr(o,"rating",0) and float(o.rating)>0:
  extras.append("★ "+f"{float(o.rating):.1f}".replace(".",","))
 if getattr(o,"sales_count",0) and int(o.sales_count)>0:
  extras.append(f"+{int(o.sales_count)} vendidos")
 if extras:
  d.text((48,y+4),"  ·  ".join(extras),font=_arte_fonte(34,False),fill=(0,166,80));y+=50
 # foto original grande, fundo branco limpo
 area=(24,max(y+16,272),L-24,748)
 foto_area=ImageOps.contain(foto,(area[2]-area[0],area[3]-area[1]),method=Image.LANCZOS)
 if foto_area.width<foto.width:
  foto_area=foto_area.filter(ImageFilter.UnsharpMask(radius=2,percent=60,threshold=2))
 img.paste(foto_area,(area[0]+(area[2]-area[0]-foto_area.width)//2,
  area[1]+(area[3]-area[1]-foto_area.height)//2))
 d.line([48,764,L-48,764],fill=(238,238,238),width=3)
 # preços no padrão da plataforma: antigo riscado, atual grande, % OFF verde
 desconto=round((1-float(preco)/float(antigo))*100) if antigo and float(antigo)>float(preco) else 0
 py=782
 if antigo and float(antigo)>float(preco):
  texto_antigo=_brl(antigo);fonte_a=_arte_fonte(38,False)
  d.text((48,py),texto_antigo,font=fonte_a,fill=(153,153,153))
  larg_a=d.textlength(texto_antigo,font=fonte_a)
  d.line([46,py+24,50+larg_a,py+24],fill=(153,153,153),width=4)
  py+=50
 texto_preco=_brl(preco)
 d.text((44,py-8),texto_preco,font=_arte_fonte(92),fill=(51,51,51))
 if desconto>=1:
  larg_p=d.textlength(texto_preco,font=_arte_fonte(92))
  d.text((64+larg_p,py+34),f"{desconto}% OFF",font=_arte_fonte(46),fill=(0,166,80))
 py+=112
 infos=[]
 if getattr(o,"freight",0) and float(o.freight)>0:infos.append("Frete "+_brl(o.freight))
 if (getattr(o,"coupon","") or "").strip():infos.append("Cupom: "+str(o.coupon).strip())
 if infos:
  d.text((48,py-6),"  ·  ".join(infos),font=_arte_fonte(32,False),fill=(0,166,80))
 # botão de compra + rodapé discreto Ideia Shop/afiliado
 chamada=("Compre pelo link na bio" if canal=="Instagram" else "Comprar agora · link na descrição")
 d.rounded_rectangle([48,L-118,L-48,L-52],radius=14,fill=(52,131,250))
 d.text((L/2,L-85),chamada,font=_arte_fonte(40),fill=(255,255,255),anchor="mm")
 try:
  logo=Image.open(io.BytesIO(base64.b64decode(LOGO_IDEIA_SHOP_B64))).convert("RGB")
  logo.thumbnail((110,40));img.paste(logo,(48,L-46))
 except Exception:
  pass
 d.text((170,L-26),"Ideia Shop · link de afiliado · confira o preço ao abrir",
  font=_arte_fonte(27,False),fill=(140,140,140),anchor="lm")
 saida=io.BytesIO();img.save(saida,"JPEG",quality=92,optimize=True)
 return saida.getvalue()
def _arte_url_publica(offer_id,canal,formato="feed"):
 base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com").rstrip("/")
 extra="&formato=story" if str(formato).lower()=="story" else ""
 return f"{base}/api/arte-publicacao/{offer_id}.jpg?canal={quote(canal)}{extra}&v={VERSAO}"
@app.get("/api/arte-publicacao/{offer_id}.jpg")
def arte_publicacao(offer_id:int,canal:str="Instagram",formato:str="feed"):
 """Arte pública que a Meta busca ao publicar (e prévia para conferir).
 Só oferta ativa/divulgável; sem foto/preço responde o aviso, sem fingir.
 Mercado Livre: padrão oficial 2.9.0 (Facebook com botão azul e link
 clicável no início da legenda; feed do Instagram com faixa amarela
 CLIQUE NO LINK ABAIXO e clique real pelo link na bio; Story 9:16
 com botão azul para a figurinha de link)."""
 c=str(canal or "").strip().lower()
 canal=("Facebook" if c.startswith("face") else "Story" if c.startswith("story") else
  "WhatsApp" if c.startswith("whats") else "Telegram" if c.startswith("tele") else
  "Vitrine" if c.startswith("vitr") else "Instagram")
 formato="story" if str(formato or "").lower()=="story" or canal=="Story" else "feed"
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id).first()
  if not o or not _oferta_divulgavel(o):
   raise HTTPException(404,"Oferta indisponível para arte de publicação.")
  dados=_gerar_arte_publicacao(o,canal,formato=formato)
 return Response(dados,media_type="image/jpeg",
  headers={"Cache-Control":"public, max-age=3600"})
def _meta_caption(r,o=None):
 # Legenda sempre com preço atual do cadastro, link de afiliado e
 # identificação de afiliado (o texto guardado pode estar desatualizado).
 base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com").rstrip("/")
 link=f"{base}/ir/{r.offer_id}"
 texto=(_anuncio_texto(o,r.channel) if o is not None else (r.content or r.title or "")).strip()
 if "Link de afiliado" not in texto:
  texto+="\nLink de afiliado: podemos receber comissão, sem custo extra para você."
 if r.channel=="Facebook" and o is not None and _eh_ml(o):
  # Foto do Facebook nao aceita clique: a arte ML leva o botao azul
  # da referencia e o link clicavel vai logo abaixo da foto, no
  # inicio da legenda, direto para a rota rastreada que preserva o
  # afiliado.
  texto="🛒 CLIQUE AQUI E COMPRE NO MERCADO LIVRE: "+link+"?origem=Facebook\n\n"+texto
 elif r.channel=="Instagram" and o is not None and _eh_ml(o):
  texto+="\n\n🛒 CLIQUE NO LINK DA BIO E COMPRE NO MERCADO LIVRE: "+link
 elif r.channel=="Instagram":
  texto+="\n\n🛒 Compre pelo link na bio: "+link
 elif link not in texto:
  texto+="\n\n🛒 Comprar oferta: "+link
 return texto[:2200]
def _conferir_preco_antes_publicar(s,r,o):
 """Antes de cada publicação automática confere o preço na fonte e usa
 preço/foto atualizados na arte/legenda. Indisponível pausa; fonte fora
 adia com aviso no log — nunca publica com preço velho em silêncio."""
 if (o.marketplace or "")=="Mercado Livre" and _ml_url_ok(o.affiliate_url or ""):
  res=_sincronizar_preco_oferta(s,o,"conferência antes de publicar")
  _pub_log(s,r,"sincronização de preço",res["detalhe"])
  if res["status"]=="indisponível":
   r.status="pausada";r.error="Produto indisponível no Mercado Livre — publicação pausada na conferência de preço."
   raise HTTPException(409,r.error)
  if res["status"]=="erro":
   raise HTTPException(502,"Não consegui conferir o preço no Mercado Livre agora; publicação adiada para não sair com preço velho. "+res["detalhe"])
 elif (o.marketplace or "") in ("Shopee","AliExpress","Amazon"):
  # Mesmo princípio onde já há API oficial conectada: sincroniza o
  # marketplace (no máximo a cada 30 min) antes de publicar.
  try:
   row,cfg=_config_auto(s,r.tenant_id,o.marketplace)
   if not row.last_sync_at or _aware(row.last_sync_at)<=now()-timedelta(minutes=30):
    _sincronizar_auto(s,r.tenant_id,o.marketplace,"conferência antes de publicar")
    s.refresh(o)
    _pub_log(s,r,"sincronização de preço",f"Preço conferido na API oficial da {o.marketplace}: {_brl(o.price)}.")
   if (o.stock_status or "")=="indisponível":
    r.status="pausada";r.error=f"Produto indisponível na {o.marketplace} — publicação pausada."
    raise HTTPException(409,r.error)
  except HTTPException as e:
   if r.status=="pausada":raise
   _pub_log(s,r,"sincronização de preço",f"API da {o.marketplace} não respondeu ({str(e.detail)[:200]}); mantido o último preço conhecido {_brl(o.price)}.")
   raise HTTPException(502,f"Não consegui conferir o preço na {o.marketplace} agora; publicação adiada para não sair com preço velho.")
def _publicar_meta(s,r):
 """Publica de verdade via Graph API oficial. Só marca publicada com ID
 devolvido pela Meta; erro fica registrado sem fingir envio."""
 o=s.query(Offer).filter_by(id=r.offer_id,tenant_id=r.tenant_id).first()
 if not o:raise HTTPException(400,"Oferta não encontrada.")
 _conferir_preco_antes_publicar(s,r,o)
 if not _oferta_divulgavel(o):raise HTTPException(400,"Oferta indisponível ou link de afiliado pendente de revisão.")
 cred=_meta_cred(s,r.tenant_id)
 if not cred.get("page_access_token") or not cred.get("page_id"):
  raise HTTPException(400,"Facebook/Instagram sem credenciais Meta salvas. Abra Redes sociais e conecte no cartão azul.")
 token=cred["page_access_token"];caption=_meta_caption(r,o)
 # Arte composta 1080x1080 (foto + preço + desconto + logo), gerada dos
 # dados reais; valida foto/preço antes de chamar a Meta.
 _gerar_arte_publicacao(o,r.channel)
 media=_arte_url_publica(o.id,r.channel)
 if r.channel=="Facebook":
  if media.startswith("http"):
   data=_meta_graph("POST",f"{cred['page_id']}/photos",token,{"url":media,"caption":caption})
   ext=str(data.get("post_id") or data.get("id") or "")
  else:
   base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com").rstrip("/")
   data=_meta_graph("POST",f"{cred['page_id']}/feed",token,{"message":caption,"link":f"{base}/ir/{r.offer_id}"})
   ext=str(data.get("id") or "")
  if not ext:raise HTTPException(502,"A Meta não devolveu o ID da publicação do Facebook.")
  r.external_url=f"https://www.facebook.com/{ext}"
 elif r.channel=="Instagram":
  ig_id=cred.get("ig_user_id") or ""
  if not ig_id:raise HTTPException(400,"Instagram ainda não vinculado/testado. Vincule o Instagram profissional à Página e toque em Testar conexão real.")
  if not media.startswith("http"):
   raise HTTPException(400,"Instagram exige foto pública do produto para publicar automático. Este anúncio está sem foto.")
  # Carrossel quando há mais fotos cadastradas: arte de preço primeiro,
  # fotos do produto depois. Imagem do feed do Instagram não é clicável
  # (regra da plataforma): a compra vai pelo link na bio da legenda.
  fotos=[x for x in _imagens_oferta(o) if x.startswith("http")][:9]
  def _ig_esperar(cid):
   for _ in range(6):
    st=_meta_graph("GET",cid,token,{"fields":"status_code"})
    code=st.get("status_code") or ""
    if code=="FINISHED":return
    if code in ("ERROR","EXPIRED"):raise HTTPException(502,f"O Instagram recusou a foto (status {code}). Confira se a foto é pública e em formato aceito.")
    time.sleep(2)
  if len(fotos)>1:
   filhos=[]
   for url_foto in [media]+fotos:
    filho=_meta_graph("POST",f"{ig_id}/media",token,{"image_url":url_foto,"is_carousel_item":"true"})
    fid=str(filho.get("id") or "")
    if not fid:raise HTTPException(502,"A Meta não devolveu uma foto do carrossel do Instagram.")
    _ig_esperar(fid);filhos.append(fid)
   cont=_meta_graph("POST",f"{ig_id}/media",token,
    {"media_type":"CAROUSEL","children":",".join(filhos),"caption":caption})
  else:
   cont=_meta_graph("POST",f"{ig_id}/media",token,{"image_url":media,"caption":caption})
  cid=str(cont.get("id") or "")
  if not cid:raise HTTPException(502,"A Meta não devolveu o contêiner de mídia do Instagram.")
  _ig_esperar(cid)
  data=_meta_graph("POST",f"{ig_id}/media_publish",token,{"creation_id":cid})
  ext=str(data.get("id") or "")
  if not ext:raise HTTPException(502,"A Meta não devolveu o ID da publicação do Instagram.")
  try:
   perma=_meta_graph("GET",ext,token,{"fields":"permalink"});r.external_url=perma.get("permalink") or ""
  except Exception:r.external_url=""
 else:raise HTTPException(400,"Publicação automática Meta é só Facebook/Instagram.")
 r.external_id=ext;r.status="publicada";r.published_at=now();r.error="";r.next_retry_at=None
 _pub_log(s,r,"publicado automático Meta",f"{r.channel} confirmou a publicação (ID {ext}).")
 return r
def _tentar_publicar_meta(s,r):
 try:_publicar_meta(s,r);return True
 except Exception as e:
  detalhe=str(getattr(e,"detail",e))[:900]
  if r.status=="pausada":  # indisponível na conferência: pausa, sem erro
   r.error=detalhe;_pub_log(s,r,"pausada por indisponibilidade",detalhe);return False
  r.status="erro";r.error=detalhe
  r.attempts=(r.attempts or 0)+1;r.next_retry_at=now()+timedelta(hours=1)
  _pub_log(s,r,"erro ao publicar Meta",detalhe)
  if "Meta recusou" in detalhe:
   row=_meta_row(s,r.tenant_id,r.channel)
   if row:row.status="erro na conexão Meta";row.last_error=detalhe;row.last_test_at=now();s.add(row)
  return False

def _meta_salvar_cred(s,tid,cred,status=None):
 enc=FERNET.encrypt(json.dumps(cred).encode()).decode()
 for platform in ("Facebook","Instagram"):
  r=_meta_row(s,tid,platform) or SocialAccount(tenant_id=tid,platform=platform)
  r.credentials_enc=enc;r.consent=1
  if status and r.status!="conectado":r.status=status
  s.add(r)
 s.flush()
def _meta_oauth_state(p,tid,nonce):
 payload={"sub":p.get("sub"),"uid":p.get("uid"),"tid":tid,"nonce":nonce,"exp":int(time.time())+1800}
 b=base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
 return b+"."+hmac.new(SECRET.encode(),("meta-oauth:"+b).encode(),hashlib.sha256).hexdigest()
def _meta_oauth_validar(state):
 try:
  b,sig=str(state or "").split(".",1)
  if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),("meta-oauth:"+b).encode(),hashlib.sha256).hexdigest()):return None
  d=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
  if float(d.get("exp") or 0)<time.time():return None
  return d
 except Exception:return None
def _meta_token_url(params):
 ver=os.environ.get("META_GRAPH_VERSION","v21.0")
 status,data=_http_json(f"https://graph.facebook.com/{ver}/oauth/access_token?"+urlencode(params))
 if status>=400 or not isinstance(data,dict) or data.get("error") or not data.get("access_token"):
  err=(data.get("error") or {}) if isinstance(data,dict) else {}
  raise HTTPException(502,"A Meta recusou a troca do código de autorização: "+str(err.get("message") or f"HTTP {status}")+". Confira App ID, App Secret e o Redirect URI cadastrado no app Meta.")
 return str(data["access_token"])
def _meta_finalizar_pagina(s,tid,cred,page):
 ig=page.get("instagram_business_account") or {}
 cred.pop("oauth_pending",None);cred.pop("oauth_nonce_hash",None)
 cred.update({"page_id":str(page.get("id") or ""),"page_name":page.get("name") or "",
  "page_access_token":str(page.get("access_token") or ""),"ig_user_id":str(ig.get("id") or "")})
 if not cred["page_id"] or not cred["page_access_token"]:
  raise HTTPException(502,"A Meta não devolveu o token da Página escolhida. Conecte de novo e autorize a Página.")
 _meta_salvar_cred(s,tid,cred,"credenciais salvas — aguardando teste real")
 if ig.get("username"):
  r=_meta_row(s,tid,"Instagram");r.handle="@"+str(ig["username"]);s.add(r);s.flush()
 return _meta_testar(s,tid)
def _meta_callback_html(titulo,mensagem,ok=False):
 cor="#15803d" if ok else "#b91c1c"
 return Response(content=f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><body style='font-family:system-ui;margin:24px;color:#10233f'><h2 style='color:{cor}'>{hesc(titulo)}</h2><p>{hesc(mensagem)}</p><p><a href='/?meta=retorno' style='display:inline-block;background:#1877f2;color:#fff;padding:14px 20px;border-radius:10px;text-decoration:none;font-weight:700'>Voltar para a Central</a></p><p><small>Depois de voltar, abra 📱 Redes sociais para ver o cartão Facebook + Instagram.</small></p></body></html>",media_type="text/html")
@app.get("/api/redes-sociais")
def redes_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows={r.platform:r for r in s.query(SocialAccount).filter_by(tenant_id=tenant(p)).all()}
  items=[]
  for x in SOCIALS:
   r=rows.get(x)
   item={"platform":x,**SOCIAL_INFO[x],"handle":r.handle if r else "",
   "credenciais_salvas":bool(r and r.credentials_enc),"consent":bool(r and r.consent),
   "status":(r.status or "não conectado") if r else "não conectado",
   "semaforo":"verde" if r and r.status=="conectado" else ("amarelo" if r and r.credentials_enc else "vermelho"),
   "solucao":"Verde só com app oficial aprovado. Amarelo: aguardando aprovação. Vermelho: abra o cadastro oficial ou use compartilhamento manual assistido.",
   "ultimo_erro":(r.last_error or "") if r else "",
   "external_id":(getattr(r,"external_id","") or "") if r else "",
   "account_name":(getattr(r,"account_name","") or "") if r else "",
   "last_test_at":r.last_test_at.isoformat() if r and getattr(r,"last_test_at",None) else None}
   if _eh_whatsapp(x) and not WHATSAPP_AUTOMATICO:
    # Kill-switch: mesmo que exista cadastro antigo, WhatsApp aparece
    # desconectado e nenhuma credencial antiga é usada/enviada.
    item.update({"status":WHATSAPP_STATUS,"semaforo":"vermelho","credenciais_salvas":False,
     "solucao":WHATSAPP_STATUS+" (botão Compartilhar agora abre o wa.me com o texto pronto).",
     "whatsapp_automatico":False,"ultimo_erro":""})
   items.append(item)
  return {"items":items,"meta":_meta_estado(s,tenant(p)),
   "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS}}
@app.put("/api/redes-sociais")
def redes_put(b:SocialIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.platform not in SOCIALS:raise HTTPException(400,"Rede social inválida")
 if _eh_whatsapp(b.platform) and not WHATSAPP_AUTOMATICO:
  raise HTTPException(400,WHATSAPP_STATUS+". Não conecte token/QR/bot aqui; use Compartilhar agora (wa.me) na fila de divulgação.")
 if b.platform in ("Facebook","Instagram"):raise HTTPException(400,"Facebook/Instagram conectam no cartão azul 📘📸 Meta no topo de Redes sociais (ID da Página + token da Página).")
 with Session() as s:
  r=s.query(SocialAccount).filter_by(tenant_id=tenant(p),platform=b.platform).first() or SocialAccount(tenant_id=tenant(p),platform=b.platform)
  r.handle=b.handle[:160];r.consent=1 if b.consent else 0
  if b.credentials:r.credentials_enc=FERNET.encrypt(b.credentials.encode()).decode()
  r.status="credenciais salvas — aguardando aprovação oficial" if r.credentials_enc else "compartilhamento manual assistido"
  s.add(r);_audit(s,p,"rede social",b.platform);s.commit();return {"ok":True,"status":r.status,"semaforo":"amarelo"}
@app.put("/api/redes-sociais/meta")
def meta_put(b:MetaIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  cred=_meta_cred(s,tid)
  page_id=re.sub(r"\D","",b.page_id or cred.get("page_id",""))
  if not page_id:raise HTTPException(400,"Informe o ID numérico da Página do Facebook.")
  token=(b.page_access_token or "").strip() or cred.get("page_access_token","")
  if not token:raise HTTPException(400,"Cole o token de acesso da Página (só aqui dentro, nunca no chat).")
  cred.update({"page_id":page_id,"page_name":b.page_name.strip() or cred.get("page_name",""),
   "ig_user_id":re.sub(r"\D","",b.ig_user_id or cred.get("ig_user_id","")),"page_access_token":token})
  enc=FERNET.encrypt(json.dumps(cred).encode()).decode()
  for platform in ("Facebook","Instagram"):
   r=_meta_row(s,tid,platform) or SocialAccount(tenant_id=tid,platform=platform)
   r.credentials_enc=enc;r.consent=1 if b.consent else 0
   if platform=="Facebook":r.external_id=page_id;r.account_name=cred.get("page_name","")
   if platform=="Instagram" and b.handle.strip():r.handle=b.handle.strip()[:160]
   if r.status!="conectado":r.status="credenciais salvas — aguardando teste real"
   r.last_error="";s.add(r)
  _audit(s,p,"meta credenciais","facebook/instagram");s.commit()
  return {"ok":True,"status":"credenciais salvas cifradas — aguardando teste real","meta":_meta_estado(s,tid)}

@app.put("/api/redes-sociais/meta/app")
def meta_app_put(b:MetaAppIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  cred=_meta_cred(s,tid)
  app_id=re.sub(r"\D","",b.app_id or cred.get("app_id","") or ("2329442354295050" if tid==0 else ""))
  if not app_id:raise HTTPException(400,"Informe o App ID do seu app Meta (só números).")
  secret=(b.app_secret or "").strip() or cred.get("app_secret","")
  if not secret:raise HTTPException(400,"Cole o App Secret do seu app Meta só aqui dentro (nunca no chat/print).")
  cred.update({"app_id":app_id,"app_secret":secret})
  _meta_salvar_cred(s,tid,cred,"app Meta salvo — aguardando conectar com Facebook")
  _audit(s,p,"meta app oauth","app_id salvo; secret cifrado");s.commit()
  return {"ok":True,"status":"App Meta salvo cifrado — agora toque em Conectar com Facebook","meta":_meta_estado(s,tid)}
@app.post("/api/redes-sociais/meta/token-sistema")
def meta_token_sistema(b:MetaTokenSistemaIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);token=(b.token or "").strip()
 if not token:raise HTTPException(400,"Cole o token de usuário do sistema da Meta só aqui dentro (nunca no chat/print).")
 with Session() as s:
  cred=_meta_cred(s,tid)
  try:
   _meta_graph("GET","me",token,{"fields":"id,name"})
   contas=_meta_graph("GET","me/accounts",token,
    {"fields":"id,name,access_token,tasks,instagram_business_account{id,username,name}","limit":"100"})
  except HTTPException as e:
   detalhe=str(e.detail)
   if "código 190" in detalhe or "invalid" in detalhe.lower() or "inválid" in detalhe.lower():
    msg="Token de usuário do sistema inválido ou vencido. Gere um novo token sem expiração na Meta e cole aqui dentro."
   elif any(x in detalhe for x in ("código 10","código 200","código 294","permission","permiss")):
    msg="O token do sistema não tem permissão suficiente. Atribua app, Página e Instagram ao usuário do sistema e gere o token com todas as permissões do cartão."
   else:
    msg="A Meta não aceitou o token de usuário do sistema. Confira se ele foi gerado para o app Ideia Shop, com a Página e o Instagram atribuídos. Detalhe: "+detalhe
   for platform in ("Facebook","Instagram"):
    r=_meta_row(s,tid,platform)
    if r and r.status!="conectado":r.status="erro na conexão Meta";r.last_error=msg[:900];r.last_test_at=now();s.add(r)
   s.commit();raise HTTPException(502,msg)
  pages=[x for x in (contas.get("data") or []) if x.get("id")]
  if not pages:
   raise HTTPException(502,"Nenhuma Página do Facebook está atribuída a esse usuário do sistema. Atribua a Página Ideia Shop e gere o token de novo.")
  pages=[x for x in pages if x.get("access_token")]
  if not pages:
   raise HTTPException(502,"A Meta não devolveu o token da Página. O usuário do sistema está sem permissão na Página; atribua a Página Ideia Shop com acesso total e gere o token de novo.")
  sem_permissao=[x for x in pages if x.get("tasks") and not ({"CREATE_CONTENT","MANAGE"} & set(x.get("tasks") or []))]
  if len(sem_permissao)==len(pages):
   raise HTTPException(502,"O usuário do sistema não tem permissão para publicar na Página. Atribua a Página Ideia Shop com acesso total e gere o token com pages_manage_posts.")
  cred["system_user_token"]=token
  if len(pages)>1:
   cred["oauth_pending"]={"pages":pages,"expires":int(time.time())+1800,"origem":"token_sistema"}
   _meta_salvar_cred(s,tid,cred,"aguardando escolher a Página do Facebook")
   _audit(s,p,"meta token sistema","token cifrado; aguardando escolha da pagina");s.commit()
   return {"ok":True,"escolher_pagina":True,"mensagem":"Token aceito ✅ Escolha abaixo a Página certa para concluir a conexão.","meta":_meta_estado(s,tid)}
  try:estado=_meta_finalizar_pagina(s,tid,cred,pages[0])
  except HTTPException as e:
   for platform in ("Facebook","Instagram"):
    r=_meta_row(s,tid,platform)
    if r and r.status!="conectado":r.status="erro na conexão Meta";r.last_error=str(e.detail)[:900];r.last_test_at=now();s.add(r)
   s.commit();raise
  _audit(s,p,"meta token sistema","conectado; token cifrado");s.commit()
  return {"ok":True,"escolher_pagina":False,"mensagem":("✅ Meta confirmou: Página "+(estado["facebook"]["account_name"] or estado["page_id"])+
   (" e Instagram "+(estado["instagram"]["handle"] or estado["ig_user_id"])+" conectados. Já pode divulgar automático." if estado["instagram_conectado"] else
    " conectada. Instagram ainda não apareceu vinculado à Página — vincule o Instagram profissional à Página e teste de novo.")),"meta":estado}
@app.post("/api/redes-sociais/meta/oauth/iniciar")
def meta_oauth_iniciar(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  cred=_meta_cred(s,tid)
  if not cred.get("app_id") or not cred.get("app_secret"):
   raise HTTPException(400,"Salve primeiro o App ID e o App Secret no cartão Facebook + Instagram.")
  nonce=secrets.token_urlsafe(24)
  cred["oauth_nonce_hash"]=hashlib.sha256(nonce.encode()).hexdigest()
  _meta_salvar_cred(s,tid,cred);s.commit()
  ver=os.environ.get("META_GRAPH_VERSION","v21.0")
  url=f"https://www.facebook.com/{ver}/dialog/oauth?"+urlencode({
   "client_id":cred["app_id"],"redirect_uri":META_REDIRECT_URI,
   "state":_meta_oauth_state(p,tid,nonce),"scope":",".join(META_SCOPES),"response_type":"code"})
  return {"ok":True,"url":url,"redirect_uri":META_REDIRECT_URI}
@app.get("/api/meta/callback")
def meta_callback(code:str="",state:str="",error:str="",error_description:str=""):
 if error:
  return _meta_callback_html("Conexão cancelada","A Meta informou: "+(error_description or error)+". Volte e toque em Conectar com Facebook para tentar de novo.")
 d=_meta_oauth_validar(state)
 if not d or not code:
  return _meta_callback_html("Link de conexão inválido","O código de segurança (state) está inválido ou vencido. Volte à Central, abra Redes sociais e toque em Conectar com Facebook de novo.")
 tid=int(d.get("tid") or 0)
 with Session() as s:
  u=s.query(User).filter_by(id=d.get("uid"),username=d.get("sub")).first()
  if not u or not u.active or tenant({"role":u.role,"tenant_id":u.tenant_id})!=tid:
   return _meta_callback_html("Sessão não confere","O usuário/empresa deste link não confere mais. Entre na Central e conecte de novo.")
  cred=_meta_cred(s,tid)
  if not cred.get("app_id") or not cred.get("app_secret"):
   return _meta_callback_html("App Meta não salvo","Salve o App ID e o App Secret no cartão Facebook + Instagram e conecte de novo.")
  if not hmac.compare_digest(str(cred.get("oauth_nonce_hash") or ""),hashlib.sha256(str(d.get("nonce") or "").encode()).hexdigest()):
   return _meta_callback_html("Link já usado","Este link de conexão já foi usado ou foi substituído. Volte à Central e toque em Conectar com Facebook de novo.")
  cred.pop("oauth_nonce_hash",None);_meta_salvar_cred(s,tid,cred);s.commit()
  try:
   curto=_meta_token_url({"client_id":cred["app_id"],"client_secret":cred["app_secret"],
    "redirect_uri":META_REDIRECT_URI,"code":code})
   longo=_meta_token_url({"grant_type":"fb_exchange_token","client_id":cred["app_id"],
    "client_secret":cred["app_secret"],"fb_exchange_token":curto})
   contas=_meta_graph("GET","me/accounts",longo,
    {"fields":"id,name,access_token,instagram_business_account{id,username,name}","limit":"100"})
   pages=[x for x in (contas.get("data") or []) if x.get("id") and x.get("access_token")]
   if not pages:
    raise HTTPException(502,"Nenhuma Página do Facebook foi autorizada. Conecte de novo e marque a Página Ideia Shop na autorização da Meta.")
   if len(pages)>1:
    cred["oauth_pending"]={"pages":pages,"expires":int(time.time())+1800}
    _meta_salvar_cred(s,tid,cred,"aguardando escolher a Página do Facebook");s.commit()
    return _meta_callback_html("Escolha a Página","A Meta autorizou mais de uma Página. Volte à Central, abra Redes sociais e toque na Página certa da lista.",True)
   estado=_meta_finalizar_pagina(s,tid,cred,pages[0]);s.commit()
   return _meta_callback_html("Facebook conectado ✅","A Meta confirmou a Página "+(estado["facebook"]["account_name"] or estado["page_id"])+(" e o Instagram "+(estado["instagram"]["handle"] or estado["ig_user_id"])+"." if estado["instagram_conectado"] else ". O Instagram ainda não apareceu vinculado à Página."),True)
  except HTTPException as e:
   for platform in ("Facebook","Instagram"):
    r=_meta_row(s,tid,platform)
    if r and r.status!="conectado":r.status="erro na conexão Meta";r.last_error=str(e.detail)[:900];r.last_test_at=now();s.add(r)
   s.commit()
   return _meta_callback_html("Não conectou",str(e.detail))
@app.post("/api/redes-sociais/meta/oauth/escolher")
def meta_oauth_escolher(b:MetaEscolherIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  cred=_meta_cred(s,tid);pend=cred.get("oauth_pending") or {}
  if float(pend.get("expires") or 0)<time.time():
   raise HTTPException(400,"A escolha da Página venceu. Conecte de novo pelo token do sistema ou pelo Facebook.")
  page=next((x for x in (pend.get("pages") or []) if str(x.get("id"))==str(b.page_id)),None)
  if not page:raise HTTPException(400,"Página não encontrada na autorização da Meta. Conecte de novo pelo token do sistema ou pelo Facebook.")
  try:estado=_meta_finalizar_pagina(s,tid,cred,page)
  except HTTPException as e:
   for platform in ("Facebook","Instagram"):
    r=_meta_row(s,tid,platform)
    if r:r.status="erro na conexão Meta";r.last_error=str(e.detail)[:900];r.last_test_at=now();s.add(r)
   s.commit();raise
  _audit(s,p,"meta oauth escolher pagina",estado["facebook"]["account_name"]);s.commit()
  return {"ok":True,"mensagem":"✅ Meta confirmou a Página "+(estado["facebook"]["account_name"] or estado["page_id"])+".","meta":estado}
@app.post("/api/redes-sociais/meta/testar")
def meta_testar(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  try:estado=_meta_testar(s,tid)
  except HTTPException as e:
   for platform in ("Facebook","Instagram"):
    r=_meta_row(s,tid,platform)
    if r:r.status="erro na conexão Meta";r.last_error=str(e.detail)[:900];r.last_test_at=now();s.add(r)
   s.commit();raise
  _audit(s,p,"meta testar","facebook/instagram");s.commit()
  return {"ok":True,"mensagem":("✅ Meta confirmou: Página "+(estado["facebook"]["account_name"] or estado["page_id"])+
   (" e Instagram "+(estado["instagram"]["handle"] or estado["ig_user_id"])+" conectados. Já pode divulgar automático." if estado["instagram_conectado"] else
    " conectada. Instagram ainda não apareceu vinculado à Página — vincule no Meta Business Suite e teste de novo.")),"meta":estado}
@app.post("/api/redes-sociais/meta/desconectar")
def meta_desconectar(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  for platform in ("Facebook","Instagram"):
   r=_meta_row(s,tid,platform)
   if r:r.credentials_enc="";r.status="não conectado";r.last_error="";s.add(r)
  _audit(s,p,"meta desconectar","facebook/instagram");s.commit();return {"ok":True,"meta":_meta_estado(s,tid)}
@app.get("/api/publicacoes")
def publicacoes_get(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  tid=tenant(p);reclassificadas=_reclassificar_publicacoes_meta(s,tid)
  if reclassificadas:s.commit()
  rows=s.query(Publication).filter_by(tenant_id=tid).order_by(Publication.created_at.desc()).limit(200).all()
  todas=s.query(Publication).filter_by(tenant_id=tid).all()
  logs=s.query(PublicationLog).filter_by(tenant_id=tid).order_by(PublicationLog.id.desc()).limit(100).all()
  por_pub={}
  for x in reversed(logs):por_pub.setdefault(x.publication_id,[]).append(x)
  canais=_meta_canais_conectados(s,tid)
  return {"items":[_pub_dict(r,por_pub.get(r.id,[]),canais) for r in rows],"resumo":_pub_resumo(todas),
  "reclassificadas_meta":reclassificadas,"meta":_meta_estado(s,tid),
  "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS},
  "log":[_log_dict(x) for x in logs]}
class TesteMetaIn(BaseModel):republicar:int=0;offer_id:int=0
@app.post("/api/publicacoes/teste-meta")
def publicacao_teste_meta(b:TesteMetaIn=TesteMetaIn(),authorization:str|None=Header(None)):
 """Publica 1 produto de teste de verdade no Facebook + Instagram.
 Prefere Brinox panelas na fila; marca Enviado só com ID da Meta e
 devolve resultado honesto por rede (sucesso parcial não vira sucesso total)."""
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  _reclassificar_publicacoes_meta(s,tid);s.flush()
  canais=_meta_canais_conectados(s,tid)
  if canais!={"Facebook","Instagram"}:
   s.commit();raise HTTPException(400,"Facebook e Instagram ainda não estão os dois conectados. Abra Redes sociais, conecte/teste o cartão Meta e tente de novo.")
  pendentes=("agendada","aguardando aprovação","manual assistida","aguardando conexão","erro")
  rows=[r for r in s.query(Publication).filter(Publication.tenant_id==tid,
   Publication.channel.in_(["Facebook","Instagram"])).all() if r.status in pendentes or _pub_estado(r)["foi"]]
  por_oferta={}
  for r in rows:por_oferta.setdefault(r.offer_id,[]).append(r)
  def chave(oid):
   itens=por_oferta[oid];titulo=(itens[0].title or "").casefold()
   brinox=0 if ("brinox" in titulo and "panela" in titulo) else 1
   quando=min((_aware(r.scheduled_at) if r.scheduled_at else now()) for r in itens)
   return (brinox,quando,oid)
  candidatos=[oid for oid,itens in por_oferta.items() if any(r.status in pendentes for r in itens)]
  oferta=None;base=None
  if b.republicar:
   alvo=b.offer_id or next((oid for oid in sorted(por_oferta,key=chave)
    if "brinox" in (por_oferta[oid][0].title or "").casefold()),0)
   oferta=s.query(Offer).filter_by(id=alvo,tenant_id=tid).first() if alvo else None
   if oferta:base=(por_oferta.get(oferta.id) or [None])[0]
  if not oferta and candidatos:
   oid=sorted(candidatos,key=chave)[0];oferta=s.query(Offer).filter_by(id=oid,tenant_id=tid).first();base=por_oferta[oid][0]
  if not oferta:
   ofertas=[o for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all() if _oferta_divulgavel(o)]
   ofertas.sort(key=lambda o:(0 if ("brinox" in (o.title or "").casefold() and "panela" in (o.title or "").casefold()) else 1,o.id))
   if not ofertas:
    s.commit();raise HTTPException(400,"Nenhum produto ativo na fila/vitrine para o teste. Cadastre um produto primeiro.")
   oferta=ofertas[0]
  resultados=[];itens=[]
  for canal in ("Facebook","Instagram"):
   r=None if b.republicar else next((x for x in por_oferta.get(oferta.id,[]) if x.channel==canal and x.status in pendentes),None)
   ja=None if b.republicar else next((x for x in por_oferta.get(oferta.id,[]) if x.channel==canal and _pub_estado(x)["foi"]),None)
   if ja and not r:
    itens.append(ja);resultados.append({"canal":canal,"ok":True,"ja_enviado":True,"status":ja.status,
     "external_id":ja.external_id or "","external_url":ja.external_url or "",
     "mensagem":f"{canal}: já estava enviado (ID {ja.external_id})." if ja.external_id else f"{canal}: já estava marcado enviado."});continue
   if not r:
    r=Publication(tenant_id=tid,offer_id=oferta.id,channel=canal,title=oferta.title,
     content=(base.content if base else _anuncio_texto(oferta,canal)),
     media_url=(base.media_url if base else oferta.image_url),status="agendada",scheduled_at=now(),
     dedupe_key=hashlib.sha256(f"teste-meta|{tid}|{oferta.id}|{canal}|{time.time_ns()}".encode()).hexdigest(),
     campaign="Teste Facebook + Instagram")
    s.add(r);s.flush();_pub_log(s,r,"teste Meta criado",f"Produto de teste criado para publicar agora no {canal}.")
   ok=_tentar_publicar_meta(s,r);itens.append(r)
   resultados.append({"canal":canal,"ok":bool(ok and r.external_id),"ja_enviado":False,"status":r.status,
    "external_id":r.external_id or "","external_url":r.external_url or "",
    "mensagem":(f"{canal}: enviado ✅ ID {r.external_id}." if ok and r.external_id else
     f"{canal}: NÃO foi. {r.error or 'A Meta não confirmou a publicação.'}")})
  _audit(s,p,"teste meta facebook instagram",f"{oferta.title[:120]}|"+",".join(f"{x['canal']}:{'ok' if x['ok'] else 'erro'}" for x in resultados))
  todas=s.query(Publication).filter_by(tenant_id=tid).all();resumo=_pub_resumo(todas);s.commit()
  sucesso=all(x["ok"] for x in resultados)
  return {"ok":sucesso,"produto":oferta.title,"offer_id":oferta.id,"resultados":resultados,
   "items":[_pub_dict(r,None,canais) for r in itens],"resumo":resumo,
   "mensagem":(f"✅ Teste enviado no Facebook e no Instagram: {oferta.title}." if sucesso else
    f"⚠️ Teste parcial/não enviado: {oferta.title}. Veja o resultado de cada rede abaixo — só conta Enviado onde a Meta confirmou.")}
@app.post("/api/publicacoes",status_code=201)
def publicacoes_post(b:PublicationIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  o=s.query(Offer).filter_by(id=b.offer_id,tenant_id=tid,active=1).first()
  if not o or not _oferta_divulgavel(o):raise HTTPException(404,"Produto indisponível ou link de afiliado pendente de revisão.")
  when=None
  if b.scheduled_at:
   try:when=datetime.fromisoformat(b.scheduled_at.replace("Z","+00:00"))
   except Exception:raise HTTPException(400,"Data de agendamento inválida")
   if when.tzinfo is None:when=when.replace(tzinfo=timezone.utc)
  canais=[c for c in dict.fromkeys(b.channels or [b.channel]) if c in SOCIALS]
  if not canais:raise HTTPException(400,"Selecione pelo menos uma plataforma")
  criadas=[]
  for canal in canais:
   social=s.query(SocialAccount).filter_by(tenant_id=tid,platform=canal).first()
   conectado=bool(canal in ("Facebook","Instagram") and social and social.status=="conectado")
   status="manual assistida" if _eh_whatsapp(canal) and not WHATSAPP_AUTOMATICO else (b.status if b.status in ("rascunho","aguardando aprovação") else ("agendada" if when and conectado else "aguardando aprovação"))
   content=b.content.strip() or _offer_text(o,canal)
   dedupe=hashlib.sha256(f"{tid}|{o.id}|{canal}|{when}|{content}".encode()).hexdigest()
   r=s.query(Publication).filter_by(dedupe_key=dedupe).first()
   if not r:
    r=Publication(tenant_id=tid,offer_id=o.id,channel=canal,title=o.title,content=content,
    media_url=b.media_url or o.image_url,status=status,scheduled_at=when,dedupe_key=dedupe,campaign=b.campaign[:160])
    s.add(r);s.flush();_pub_log(s,r,"criado",_pub_estado(r)["resultado"])
   else:_pub_log(s,r,"não duplicado","Já existia; não foi criado de novo.")
   criadas.append(r)
  _audit(s,p,"publicação criada",",".join(canais));s.commit()
  base=os.environ.get("PUBLIC_BASE_URL","https://central-ofertas-ideia.onrender.com")
  return {**_pub_dict(criadas[0]),"canais":canais,"criadas":len(criadas),"items":[_pub_dict(r) for r in criadas],
  "share_url":_pub_dict(criadas[0])["share_url"],
  "aviso":f"{len(criadas)} publicação(ões) criada(s) para: {', '.join(canais)}. Publicação automática só após conexão oficial aprovada; até lá use o compartilhamento manual assistido."+(" "+WHATSAPP_STATUS+"." if any(_eh_whatsapp(c) for c in canais) else ""),"whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS}}
HORARIOS_AUTOMATICOS=[(9,0),(12,0),(19,0)]
def _slots_horario_automatico(inicio,qtd=400):
 """Horários automáticos de divulgação: 09:00, 12:00 e 19:00
 (America/Fortaleza), a partir do início pedido, dia após dia."""
 tz=ZoneInfo("America/Fortaleza");base=_aware(inicio).astimezone(tz)
 slots=[];dia=base.date()
 while len(slots)<qtd:
  for hh,mm in HORARIOS_AUTOMATICOS:
   slot=datetime(dia.year,dia.month,dia.day,hh,mm,tzinfo=tz)
   if slot>=base:slots.append(slot.astimezone(timezone.utc))
  dia=dia+timedelta(days=1)
 return slots[:qtd]
@app.post("/api/publicacoes/divulgar-todos",status_code=201)
def divulgar_todos(b:DivulgarTodosIn,authorization:str|None=Header(None)):
 """Um toque: gera anúncio de TODOS os produtos ativos nas plataformas
 selecionadas (caixinhas) e agenda em fila, sem duplicar produto já na
 fila do mesmo canal; respeita limite/dia do plano. Status honesto por
 canal: 'agendada' só com rede oficial conectada; senão 'aguardando
 aprovação' para compartilhar manualmente."""
 p=auth(authorization);tid=tenant(p)
 canais=[c for c in dict.fromkeys(b.channels or [b.channel]) if c in SOCIALS]
 if not canais:raise HTTPException(400,"Selecione pelo menos uma plataforma")
 intervalo=max(5,min(1440,b.interval_minutes))
 with Session() as s:
  ofertas=[o for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all()
   if _oferta_divulgavel(o)]
  ofertas.sort(key=lambda o:(-bool(o.featured),-(o.commission_rate or 0),
   -((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),o.price,o.id))
  if not ofertas:raise HTTPException(400,"Nenhum produto ativo na vitrine. Cadastre/importe produtos primeiro.")
  inicio=now()
  if b.scheduled_at:
   try:inicio=datetime.fromisoformat(b.scheduled_at.replace("Z","+00:00"))
   except Exception:raise HTTPException(400,"Data de início inválida")
   if inicio.tzinfo is None:inicio=inicio.replace(tzinfo=timezone.utc)
  por_dia=max(1,PLAN_LIMITS[_plan_key(_user(s,p))]["publicacoes_dia"])
  no_dia={}
  for r in s.query(Publication).filter(Publication.tenant_id==tid,
   Publication.status.in_(["agendada","aguardando aprovação","aguardando conexão"])).all():
   if r.scheduled_at:no_dia[_aware(r.scheduled_at).date()]=no_dia.get(_aware(r.scheduled_at).date(),0)+1
  criadas=[];ja_na_fila=0;resumo={}
  for canal in canais:
   social=s.query(SocialAccount).filter_by(tenant_id=tid,platform=canal).first()
   conectado=bool(canal in ("Facebook","Instagram") and social and social.status=="conectado")
   status="manual assistida" if _eh_whatsapp(canal) and not WHATSAPP_AUTOMATICO else ("agendada" if conectado else "aguardando aprovação")
   pendentes={r.offer_id for r in s.query(Publication).filter(
    Publication.tenant_id==tid,Publication.channel==canal,
    Publication.status.in_(["agendada","aguardando aprovação","aguardando conexão","manual assistida"])).all()}
   slot=inicio;feitas=0;ja=0;horarios_canal=[]
   slots_auto=_slots_horario_automatico(inicio) if b.horario_automatico else []
   idx_auto=0
   for o in ofertas:
    if o.id in pendentes:ja+=1;continue
    if slots_auto:
     slot=slots_auto[idx_auto]
     while no_dia.get(slot.date(),0)>=por_dia:
      idx_auto+=1;slot=slots_auto[idx_auto]
    else:
     while no_dia.get(slot.date(),0)>=por_dia:
      slot=(slot+timedelta(days=1)).replace(hour=inicio.hour,minute=inicio.minute,second=0,microsecond=0)
    content=_anuncio_texto(o,canal)
    dedupe=hashlib.sha256(f"todos|{tid}|{o.id}|{canal}|{slot.isoformat()}".encode()).hexdigest()
    if s.query(Publication).filter_by(dedupe_key=dedupe).first():ja+=1;continue
    r=Publication(tenant_id=tid,offer_id=o.id,channel=canal,title=o.title,content=content,
     media_url=o.image_url,status=status,scheduled_at=slot,dedupe_key=dedupe,
     campaign=(b.campaign or "Divulgação em massa")[:160])
    s.add(r);s.flush();_pub_log(s,r,"entrou na fila",_pub_estado(r)["resultado"]
     +(" Horário automático 09:00/12:00/19:00." if b.horario_automatico else ""))
    criadas.append(r);feitas+=1;horarios_canal.append(slot.isoformat())
    no_dia[slot.date()]=no_dia.get(slot.date(),0)+1
    if slots_auto:idx_auto+=1
    else:slot=slot+timedelta(minutes=intervalo)
   resumo[canal]={"criadas":feitas,"ja_na_fila":ja,"status":status,
    "rede_conectada":conectado,"whatsapp_status":WHATSAPP_STATUS if _eh_whatsapp(canal) else "","horarios":horarios_canal,
    "primeiro_horario":horarios_canal[0] if horarios_canal else None}
   ja_na_fila+=ja
  _audit(s,p,"divulgar todos",f"{','.join(canais)}/{len(criadas)}/{ja_na_fila}")
  todas=s.query(Publication).filter_by(tenant_id=tid).all();resumo_fila=_pub_resumo(todas)
  logs=s.query(PublicationLog).filter_by(tenant_id=tid).order_by(PublicationLog.id.desc()).limit(30).all()
  s.commit()
  return {"ok":True,"canal":canais[0],"canais":canais,"total_produtos":len(ofertas),
   "criadas":len(criadas),"ja_na_fila":ja_na_fila,"intervalo_minutos":intervalo,
   "limite_dia_plano":por_dia,"resumo":resumo,
   "horario_automatico":bool(b.horario_automatico),
   "horarios_automaticos":["09:00","12:00","19:00"] if b.horario_automatico else [],
   "paginas":[{"canal":c,"criadas":resumo[c]["criadas"],"ja_na_fila":resumo[c]["ja_na_fila"],
    "status":resumo[c]["status"],"rede_conectada":resumo[c]["rede_conectada"],"whatsapp_status":resumo[c].get("whatsapp_status",""),
    "horarios":resumo[c]["horarios"]} for c in canais],
   "status":resumo[canais[0]]["status"],"rede_conectada":resumo[canais[0]]["rede_conectada"],
   "items":[_pub_dict(r) for r in criadas],"resumo_fila":resumo_fila,"log":[_log_dict(x) for x in logs],
   "resultado_envio":(f"{len(criadas)} anúncio(s) entraram na fila. Ainda NÃO foram enviados: "
    +("rede sem conexão oficial — falta compartilhar." if resumo_fila["falta_compartilhar"] else "aguardando o horário agendado."))
   if criadas else f"Nada novo entrou: {ja_na_fila} já estava(m) na fila e não duplicou.",
   "aviso":(f"{len(criadas)} anúncio(s) gerado(s) para {', '.join(canais)}, um a cada {intervalo} min em cada plataforma. "
    "Plataforma sem conexão oficial fica aguardando aprovação para compartilhar manualmente — nada é publicado fingindo conexão.")
   +(" Produtos já na fila não foram duplicados." if ja_na_fila else "")
   +(" "+WHATSAPP_STATUS+" — os itens de WhatsApp ficam em Falta compartilhar para você enviar pelo wa.me." if any(_eh_whatsapp(c) for c in canais) else ""),
   "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS}}

class RemoverRepublicarIn(BaseModel):modo:str=""
@app.post("/api/publicacoes/{pid}/remover-republicar")
def publicacao_remover_republicar(pid:int,b:RemoverRepublicarIn=RemoverRepublicarIn(),authorization:str|None=Header(None)):
 """Remove/substitui publicação já enviada e republica com arte atual e
 preço sincronizado. Facebook: apaga via Graph API e só republica depois
 da confirmação. Instagram: a API oficial não apaga mídia do feed — nunca
 finge remoção; o vendedor arquiva/apaga no app e confirma, ou republica
 já e arquiva a antiga depois. Enviado só com ID novo da Meta."""
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Publication).filter_by(id=pid,tenant_id=tid).first()
  if not r:raise HTTPException(404,"Publicação não encontrada")
  if r.channel not in ("Facebook","Instagram"):
   raise HTTPException(400,"Remover e republicar automático é só Facebook/Instagram.")
  if not _pub_estado(r)["foi"]:
   raise HTTPException(400,"Este item ainda não foi enviado. Use Publicar automático agora na fila.")
  if not (r.external_id or ""):
   raise HTTPException(400,"Esta publicação não tem ID da Meta guardado (foi marcada manualmente), então não dá para remover automaticamente. Apague/arquive na rede e gere uma divulgação nova.")
  cred=_meta_cred(s,tid)
  if not cred.get("page_access_token") or r.channel not in _meta_canais_conectados(s,tid):
   raise HTTPException(400,f"{r.channel} não está conectado. Abra Redes sociais, conecte/teste o cartão Meta e tente de novo.")
  oferta=s.query(Offer).filter_by(id=r.offer_id,tenant_id=tid).first()
  if not oferta:raise HTTPException(404,"Produto não encontrado.")
  antigo_id,antigo_url=r.external_id,r.external_url or ""
  removida=False;detalhe_remocao=""
  if r.channel=="Facebook":
   try:
    data=_meta_graph("DELETE",antigo_id,cred["page_access_token"])
   except HTTPException as e:
    _pub_log(s,r,"erro ao remover Facebook",str(e.detail)[:500]);s.commit()
    raise HTTPException(502,"Não consegui apagar a publicação antiga do Facebook, então NÃO republicei para não duplicar. "+str(e.detail))
   if not (data.get("success") is True or data.get("success")=="true"):
    _pub_log(s,r,"erro ao remover Facebook",f"A Meta não confirmou a remoção do ID {antigo_id}.");s.commit()
    raise HTTPException(502,"A Meta não confirmou a remoção da publicação antiga do Facebook, então NÃO republicei para não duplicar.")
   removida=True;detalhe_remocao=f"Facebook confirmou a remoção da publicação antiga (ID {antigo_id})."
   _pub_log(s,r,"removida Facebook",detalhe_remocao)
  else:
   if b.modo not in ("confirmou-arquivou","republicar-agora"):
    raise HTTPException(400,"Instagram: a API oficial não apaga publicação do feed. Arquive/apague no app do Instagram e confirme, ou escolha republicar já e arquivar a antiga depois.")
   if b.modo=="confirmou-arquivou":
    detalhe_remocao=f"Vendedor confirmou que arquivou/apagou a publicação antiga do Instagram no app (ID {antigo_id}); a Central não apaga mídia do Instagram pela API oficial."
    _pub_log(s,r,"antiga arquivada pelo vendedor Instagram",detalhe_remocao)
   else:
    detalhe_remocao=f"Republicando já no Instagram; a publicação antiga (ID {antigo_id}) continua no feed até o vendedor arquivar/apagar no app — a API oficial não apaga mídia do feed."
    _pub_log(s,r,"republicar sem apagar Instagram",detalhe_remocao)
  nova=Publication(tenant_id=tid,offer_id=oferta.id,channel=r.channel,title=oferta.title,
   content=_anuncio_texto(oferta,r.channel),media_url=oferta.image_url,status="agendada",
   scheduled_at=now(),campaign="Remover e republicar",
   dedupe_key=hashlib.sha256(f"remover-republicar|{tid}|{r.id}|{time.time_ns()}".encode()).hexdigest())
  s.add(nova);s.flush()
  _pub_log(s,nova,"republicação criada",f"Substitui a publicação {r.id} ({r.channel}, ID antigo {antigo_id}) com arte padrão atual e preço sincronizado antes de publicar.")
  ok=_tentar_publicar_meta(s,nova)
  if ok and nova.external_id:
   r.status="removida e republicada" if (removida or b.modo=="confirmou-arquivou") else "removida"
   if r.channel=="Instagram" and b.modo=="republicar-agora":r.status="publicada"
   _pub_log(s,r,"substituída",f"Nova publicação {nova.id} confirmada pela Meta (ID {nova.external_id}).")
   mensagem=f"✅ Removida e republicada no {r.channel}: {oferta.title}. Novo ID {nova.external_id}."
   if r.channel=="Instagram" and b.modo=="republicar-agora":
    mensagem+=" A antiga continua no feed: arquive/apague no app do Instagram."
  else:
   mensagem=f"⚠️ A antiga foi tratada, mas a nova NÃO foi confirmada no {r.channel}: {nova.error or 'a Meta não confirmou.'} Veja o log e tente Publicar automático agora no item novo."
   if r.channel=="Facebook" and removida:r.status="removida"
   if r.channel=="Instagram" and b.modo=="confirmou-arquivou":r.status="removida"
  _audit(s,p,"remover e republicar",f"{r.channel}|antiga {r.id}/{antigo_id}|nova {nova.id}/{nova.external_id or 'sem id'}")
  todas=s.query(Publication).filter_by(tenant_id=tid).all();resumo=_pub_resumo(todas);s.commit()
  canais=_meta_canais_conectados(s,tid)
  return {"ok":bool(ok and nova.external_id),"canal":r.channel,"produto":oferta.title,
   "removida":removida,"detalhe_remocao":detalhe_remocao,"antiga_id":antigo_id,"antiga_url":antigo_url,
   "external_id":nova.external_id or "","external_url":nova.external_url or "","mensagem":mensagem,
   "item_antigo":_pub_dict(r,None,canais),"item_novo":_pub_dict(nova,None,canais),"resumo":resumo}
@app.post("/api/publicacoes/{pid}/acao")
def publicacao_acao(pid:int,body:dict,authorization:str|None=Header(None)):
 p=auth(authorization);acao=body.get("acao","")
 with Session() as s:
  r=s.query(Publication).filter_by(id=pid,tenant_id=tenant(p)).first()
  if not r:raise HTTPException(404,"Publicação não encontrada")
  if acao in ("aprovar","publicar-agora") and _eh_whatsapp(r.channel) and not WHATSAPP_AUTOMATICO:
   if acao=="publicar-agora":raise HTTPException(400,WHATSAPP_STATUS+". Toque em Compartilhar agora (wa.me) e depois em Já compartilhei.")
   r.status="manual assistida";r.error=WHATSAPP_STATUS
  elif acao in ("aprovar","publicar-agora"):
   social=s.query(SocialAccount).filter_by(tenant_id=r.tenant_id,platform=r.channel).first()
   if r.channel in ("Facebook","Instagram") and social and social.status=="conectado":
    if acao=="aprovar" and r.scheduled_at and _aware(r.scheduled_at)>now():r.status="agendada"
    else:_tentar_publicar_meta(s,r)
   elif acao=="publicar-agora":
    raise HTTPException(400,f"{r.channel} ainda não está conectado oficialmente. Conecte/teste em Redes sociais ou compartilhe manualmente.")
   else:r.status="agendada" if r.scheduled_at and _aware(r.scheduled_at)>now() else "aguardando conexão"
  elif acao=="pausar":r.status="pausada"
  elif acao=="manual":r.status="manual assistida"
  elif acao=="publicada-manualmente":r.status="publicada manualmente";r.published_at=now()
  elif acao=="cancelar":r.status="cancelada"
  else:raise HTTPException(400,"Ação inválida")
  _pub_log(s,r,acao,_pub_estado(r)["resultado"]);_audit(s,p,"publicação "+acao,pid);s.commit()
  logs=s.query(PublicationLog).filter_by(publication_id=r.id).order_by(PublicationLog.id).all()
  return _pub_dict(r,logs)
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
  "per_day":3,"times":["09:00","15:00","19:00"],"interval_minutes":180,"budget_limit":0,"approval":"manual","last_run":None,
  "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS}}
  return {"enabled":bool(r.enabled),"paused":bool(r.paused),"marketplaces":_json_list(r.marketplaces),
  "categories":_json_list(r.categories),"channels":[c for c in _json_list(r.channels) if not _eh_whatsapp(c)],"min_commission":r.min_commission,
  "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS},
  "per_day":r.per_day,"times":_json_list(r.times),"interval_minutes":r.interval_minutes,"budget_limit":r.budget_limit,
  "approval":r.approval,"last_run":r.last_run.isoformat() if r.last_run else None}
@app.put("/api/piloto-automatico")
def piloto_put(b:AutomationIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Automation).filter_by(tenant_id=tid).first() or Automation(tenant_id=tid)
  r.enabled=1 if b.enabled else 0;r.paused=1 if b.paused else 0;r.marketplaces=json.dumps(b.marketplaces)
  r.categories=json.dumps(b.categories);r.channels=json.dumps([c for c in b.channels if not _eh_whatsapp(c)])  # piloto nunca inclui WhatsApp (kill-switch);r.min_commission=max(0,b.min_commission)
  u=_user(s,p);r.per_day=max(1,min(b.per_day,PLAN_LIMITS[_plan_key(u)]["publicacoes_dia"]))
  r.times=json.dumps(sorted(set(x for x in b.times if re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",x)))[:10] or ["09:00"])
  r.interval_minutes=max(15,b.interval_minutes);r.budget_limit=max(0,b.budget_limit)
  r.approval=b.approval if b.approval in ("manual","automatica") else "manual"
  s.add(r);_audit(s,p,"piloto automático",f"{r.enabled}/{r.paused}");s.commit();return {"ok":True}
def _run_autopilot(s,tid,force=False):
 cfg=s.query(Automation).filter_by(tenant_id=tid).first()
 if not cfg or not cfg.enabled or cfg.paused:return {"criadas":0,"motivo":"desligado ou pausado"}
 tz=ZoneInfo("America/Fortaleza");today=now().astimezone(tz).date();created=0
 inicio=datetime(today.year,today.month,today.day,tzinfo=tz).astimezone(timezone.utc)
 existing=s.query(Publication).filter(Publication.tenant_id==tid,Publication.created_at>=inicio).count()
 offers=s.query(Offer).filter_by(tenant_id=tid,active=1).all()
 markets=_json_list(cfg.marketplaces);cats=_json_list(cfg.categories);channels=[c for c in _json_list(cfg.channels) if not _eh_whatsapp(c)]  # sem padrão WhatsApp: piloto não gera fila WhatsApp
 offers=[o for o in offers if (not markets or o.marketplace in markets) and (not cats or o.category in cats)
 and (o.commission_rate or 0)>=(cfg.min_commission or 0) and _oferta_divulgavel(o)]
 offers.sort(key=lambda o:(-bool(o.featured),-(o.commission_rate or 0),o.price))
 for o in offers:
  if existing+created>=cfg.per_day:break
  for channel in channels:
   if existing+created>=cfg.per_day:break
   content=_offer_text(o,channel);dedupe=hashlib.sha256(f"auto|{tid}|{today}|{o.id}|{channel}".encode()).hexdigest()
   if s.query(Publication).filter_by(dedupe_key=dedupe).first():continue
   social=s.query(SocialAccount).filter_by(tenant_id=tid,platform=channel).first()
   status="aguardando aprovação" if cfg.approval=="manual" else ("agendada" if channel in ("Facebook","Instagram") and social and social.status=="conectado" else "aguardando conexão")
   s.add(Publication(tenant_id=tid,offer_id=o.id,channel=channel,title=o.title,content=content,media_url=o.image_url,
   status=status,scheduled_at=now(),dedupe_key=dedupe,campaign="Piloto automático"));created+=1
 cfg.last_run=now();s.commit();return {"criadas":created,"motivo":"fila criada sem duplicar; publicação externa depende de conexão oficial. "+WHATSAPP_STATUS+"." if not WHATSAPP_AUTOMATICO else "fila criada sem duplicar; publicação externa depende de conexão oficial"}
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
  n=s.query(Publication).filter(Publication.tenant_id==tid,Publication.status.in_(["agendada","aguardando conexão","erro"])).update({"status":"pausada"},synchronize_session=False)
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
    if r.kind=="comissao":out[getattr(r,field) or "Sem identificação"]=round(out.get(getattr(r,field) or "Sem identificação",0)+float(r.amount or 0),2)
   return out
  periodos={}
  for nome,dias in (("diario",1),("semanal",7),("mensal",30)):
   desde=now()-timedelta(days=dias);fr=[r for r in rows if r.created_at and _aware(r.created_at)>=desde]
   cliques=s.query(Click).filter(Click.tenant_id==tid,Click.created_at>=desde).count()
   conv=len([r for r in fr if r.kind=="comissao"])
   periodos[nome]={"dias":dias,"cliques":cliques,"conversoes":conv,"taxa_conversao_percent":round(conv/cliques*100,2) if cliques else 0,
    "estimadas_pendentes":round(sum(float(r.amount or 0) for r in fr if r.kind=="comissao" and r.status=="pendente"),2),
    "confirmadas_aprovadas_recebidas":round(sum(float(r.amount or 0) for r in fr if r.kind=="comissao" and r.status in ("aprovada","recebida")),2),
    "canceladas":round(sum(float(r.amount or 0) for r in fr if r.kind=="comissao" and r.status=="cancelada"),2),
    "despesas":round(sum(float(r.amount or 0) for r in fr if r.kind=="despesa"),2)}
  origens={}
  for c in s.query(Click).filter_by(tenant_id=tid).all():origens[c.origin or "vitrine"]=origens.get(c.origin or "vitrine",0)+1
  return {"resumo":dash,"periodos":periodos,"cliques_por_origem":origens,"por_marketplace":group("marketplace"),"por_produto":group("product"),"por_campanha":group("campaign"),
  "items":[{"id":r.id,"kind":r.kind,"marketplace":r.marketplace,"description":r.description,"amount":float(r.amount or 0),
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
   if kind=="comissao" and ext and market in AFILIADOS_INFO:
    if _valor_comissao(amount) is None or status not in ("pendente","aprovada","recebida","cancelada"):ignored+=1;continue
    novo=_upsert_financeiro_auto(s,tid,market,ext,desc,amount,status,product,fonte="relatório importado")
    created+=int(novo);duplicados+=int(not novo);continue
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
  "relatorios":{k:{"cliques":s.query(Click).filter(Click.tenant_id==tid,Click.created_at>=now()-timedelta(days=v)).count(),
   "publicacoes":len([r for r in pubs if r.created_at and _aware(r.created_at)>=now()-timedelta(days=v)])} for k,v in (("diario",1),("semanal",7),("mensal",30))}}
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
  if PRODUCAO and u.role=="Administrador" and not _senha_admin_forte(b.new):raise HTTPException(400,"Administrador: use pelo menos 12 caracteres, com letras e números.")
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
 ("Como receber pagamentos","Quem paga é cada plataforma, direto na sua conta de afiliado dela (Mercado Livre: conta Mercado Pago vinculada). Não precisa API do Mercado Pago na Central. Acompanhe por plataforma no menu Painel de Afiliados e confirme no painel oficial de cada uma.")]
 return {"titulo":"APRENDA A GANHAR DINHEIRO COM AFILIADOS","topicos":[{"titulo":a,"texto":b} for a,b in topics],
 "aviso":"Sem promessa de venda ou lucro garantido."}
def _diagnostico(s,p):
 tid=tenant(p);verde=[];amarelo=[];vermelho=[];detalhes=[]
 def item(nome,cor,problema="",ultima=None):
  detalhes.append({"nome":nome,"semaforo":cor,"problema":problema,
   "ultima_execucao":ultima.isoformat() if ultima else None})
  (verde if cor=="verde" else amarelo if cor=="amarelo" else vermelho).append(nome+(f" — {problema}" if problema else ""))
 try:
  s.execute(text("SELECT 1"));item("Banco de dados","verde")
  insp=inspect(engine);faltando=[]
  for tabela in Base.metadata.sorted_tables:
   try:cols={c["name"] for c in insp.get_columns(tabela.name,schema=SCHEMA if DB.startswith("postgresql") else None)}
   except Exception:cols=set()
   faltando += [f"{tabela.name}.{c.name}" for c in tabela.columns if c.name not in cols]
  item("Estrutura do banco (migrações)","verde" if not faltando else "vermelho",
       "" if not faltando else "colunas faltando: "+", ".join(faltando[:10]))
 except Exception as e:item("Banco de dados","vermelho",f"erro de leitura: {type(e).__name__}")
 for rota,fn in [("Dashboard",lambda:_dashboard(s,tid))]:
  try:fn();item(rota,"verde")
  except Exception as e:item(rota,"vermelho",f"erro ao executar: {type(e).__name__}")
 for m in MARKETS:
  r=s.query(Integration).filter_by(tenant_id=tid,marketplace=m).first()
  if m in AUTO_MARKETS:
   auto_status=_auto_status(s,tid,m)
   item(f"Marketplace {m}",auto_status["semaforo"],"" if auto_status["semaforo"]=="verde" else auto_status["status"],r.last_test_at if r else None)
  elif r and r.status=="conectado" and r.last_test_at:item(f"Marketplace {m}","verde","",r.last_test_at)
  elif r and (r.credentials_enc or r.affiliate_id):
   item(f"Marketplace {m}","amarelo",r.last_error or "credencial/link salvo, aguardando validação oficial",r.last_test_at)
  elif m in ("Mercado Livre","Magazine Luiza"):
   item(f"Marketplace {m}","amarelo","manual honesto: sem API pública de afiliado; use o link oficial")
  else:item(f"Marketplace {m}","vermelho","sem cadastro/credencial oficial ainda")
 for x in SOCIALS:
  r=s.query(SocialAccount).filter_by(tenant_id=tid,platform=x).first()
  if r and r.status=="conectado":item(f"Rede {x}","verde","",getattr(r,"last_test_at",None))
  elif r and r.credentials_enc:item(f"Rede {x}","amarelo",r.last_error or "aguardando aprovação oficial do app",getattr(r,"last_test_at",None))
  else:item(f"Rede {x}","amarelo","sem conexão oficial; compartilhamento manual assistido disponível")
 auto=s.query(Automation).filter_by(tenant_id=tid).first()
 item("Piloto automático","verde" if auto and auto.enabled and not auto.paused and auto.last_run else "amarelo",
      ("aguardando primeira execução" if auto and auto.enabled and not auto.paused and not auto.last_run else "" if auto and auto.enabled and not auto.paused else "desligado ou pausado nesta conta"),
      auto.last_run if auto else None)
 pendentes=sum(1 for o in s.query(Offer).filter_by(tenant_id=tid,active=1).all() if not _oferta_divulgavel(o))
 if pendentes:item("Ofertas pendentes de revisão","amarelo",f"{pendentes} oferta(s) vencida(s), indisponível(is) ou com link de afiliado não rastreável")
 item("Servidor sempre acordado","amarelo","plano gratuito do Render dorme; tarefas recuperadas ao acordar, sem garantia de horário")
 item("Backup automático externo","amarelo","backup manual em Configurações; externo depende de plano de produção")
 return {"versao":VERSAO,"verde":verde,"amarelo":amarelo,"vermelho":vermelho,"detalhes":detalhes,
 "migracao_250":MIGRACAO_250,
 "regra":"Verde só com teste real aprovado. Amarelo: aguardando configuração/credencial/aprovação. Vermelho: erro ou pendência real."}
@app.get("/api/status-v2")
def status_v2(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return _diagnostico(s,p)
@app.get("/api/diagnostico")
def diagnostico(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return _diagnostico(s,p)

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
try:
 Base.metadata.create_all(engine);MIGRACAO_250=MIGRACAO_250+_migrar_colunas()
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
"Amazon":{"icone":"🟧","portal":"https://associados.amazon.com.br/","api":"Amazon Creators API (OAuth 2.0)",
 "campos":[["credential_id","Credential ID (Creators API)"],["credential_secret","Credential Secret"],["credential_version","Versão (3.1, 3.2 ou 3.3)"],["partner_tag","Partner Tag Brasil"]],
 "capacidades":["Buscar produtos, foto e preço (SearchItems / OffersV2)","Link oficial com sua Partner Tag","Sincronizar a cada 30 minutos"],
 "permissao":"PA-API 5 foi descontinuada. Crie novas credenciais da Creators API no Amazon Associados; requer aprovação. Comissão não vem na API de catálogo."},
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
 "permissao":"Manual honesto: o Mercado Livre não libera API pública de afiliado. Gere o link no app e cole no topo de Minhas ofertas."},
"Magazine Luiza":{"icone":"🔵","portal":"https://www.parceiromagalu.com.br/","api":"Sem API pública de afiliado",
 "campos":[],"capacidades":["Link oficial do Parceiro Magalu colado na Central"],
 "permissao":"Manual honesto: o Magalu não libera API pública de afiliado. Gere o link no painel do parceiro e cole no topo de Minhas ofertas."}}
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
   try:return resp.status,(json.loads(raw) if raw.strip() else {})
   except ValueError:raise HTTPException(502,"O parceiro retornou uma resposta inválida.")
 except HTTPError as e:
  raw=e.read(500000).decode("utf-8","replace") if e.fp else ""
  try:parsed=json.loads(raw) if raw.strip() else {}
  except Exception:parsed={"raw":raw[:500]}
  return e.code,parsed
def _num(v):
 try:
  n=float(str(v).replace("%","").replace(",","."))
  return n if math.isfinite(n) else 0.0
 except Exception:return 0.0
def _comissao_pct(v,unidade="fracao"):
 # Shopee commissionRate é fracionário; AliExpress commission_rate é percentual.
 # O símbolo % sempre prevalece. 0,5% jamais pode virar 50%.
 n=_num(v)
 if not math.isfinite(n):return 0.0
 if unidade=="fracao" and "%" not in str(v) and 0<n<=1:n*=100
 return round(min(max(n,0),100),2)
def _url_parceiro(url,marketplace,afiliado=False,tag=""):
 try:
  p=urlparse(str(url or "").strip());host=(p.hostname or "").lower()
  if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or not p.path:return False
  if marketplace=="Shopee":
   links={"s.shopee.com.br","shope.ee"}
   return host in links if afiliado else host in links|{"shopee.com.br","www.shopee.com.br"}
  if marketplace=="AliExpress":
   links={"s.click.aliexpress.com","a.aliexpress.com"}
   return host in links if afiliado else host in links|{"aliexpress.com","www.aliexpress.com","pt.aliexpress.com","m.aliexpress.com"}
  if marketplace=="Amazon":
   tags=parse_qs(p.query).get("tag",[])
   return host in {"amazon.com.br","www.amazon.com.br"} and bool(tags and tags[0]) and (not tag or tags==[tag])
 except (ValueError,TypeError):pass
 return False
def _oferta_divulgavel(o):
 if not o.active or (o.stock_status or "") in ("indisponível","expirada/indisponível"):return False
 if o.valid_until and _aware(o.valid_until)<=now():return False
 # Ofertas manuais continuam disponíveis ao lojista. Importações oficiais
 # antigas com link não rastreável ficam no cadastro, mas não são promovidas.
 if (o.source or "") in ("Shopee API oficial","AliExpress API oficial","Amazon PA-API oficial","Amazon Creators API oficial"):
  return _url_parceiro(o.affiliate_url,o.marketplace,afiliado=True)
 return True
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
def _valor_comissao(v):
 # Never coerce absent or malformed values to zero. A decimal point or
 # decimal comma is accepted without guessing thousands separators.
 try:
  raw=str(v).strip().replace(",",".")
  if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,8})?",raw):return None
  n=Decimal(raw)
  if not n.is_finite() or n<0 or n>Decimal("1000000000"):return None
  return n.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
 except (InvalidOperation,TypeError,ValueError):return None
def _travar_repasse(s,tid,marketplace):
 # One ledger writer for each tenant+marketplace in PostgreSQL, including
 # API scheduler and CSV/manual reconciliation. No change to shared tables.
 if s.get_bind().dialect.name=="postgresql":
  chave=int.from_bytes(hashlib.sha256(f"finance|{tid}|{marketplace}".encode()).digest()[:8],"big",signed=True)
  s.execute(text("SELECT pg_advisory_xact_lock(:chave)"),{"chave":chave})
def _dedupe_comissao(tid,marketplace,ext):
 return hashlib.sha256(f"{tid}|{marketplace}|{ext}".encode()).hexdigest()
def _upsert_financeiro_auto(s,tid,marketplace,ext,descricao,valor,status,produto="",fonte=None):
 ext=str(ext or "").strip()
 valor=_valor_comissao(valor)
 if not ext or len(ext)>160 or valor is None or status not in ("pendente","aprovada","recebida","cancelada"):
  raise HTTPException(422,"Comissão sem ID, valor ou status válido.")
 _travar_repasse(s,tid,marketplace)
 dedupe=_dedupe_comissao(tid,marketplace,ext)
 linhas=s.query(Finance).filter_by(tenant_id=tid,kind="comissao",marketplace=marketplace,external_id=ext).all()
 if len(linhas)>1:raise HTTPException(409,"Há lançamentos duplicados antigos para este ID. Revise-os antes de conciliar.")
 r=linhas[0] if linhas else None;novo=r is None
 if novo:r=Finance(tenant_id=tid,kind="comissao",marketplace=marketplace,dedupe_key=dedupe,external_id=ext)
 else:r.dedupe_key=dedupe
 # Do not downgrade validated/received balances after an estimate, and
 # preserve explicit cancellation against a stale approved snapshot.
 if not novo and (r.status in ("aprovada","recebida","cancelada") and status=="pendente" or
    r.status=="recebida" and status=="aprovada" or r.status=="cancelada" and status=="aprovada"):return False
 r.description=str(descricao)[:240];r.amount=float(valor);r.status=status
 r.source=fonte or f"{marketplace} API oficial";r.product=str(produto or "")[:240];s.add(r);s.flush()
 return novo
class ConciliarRelatorioIn(BaseModel):
 marketplace:str;csv:str=Field(max_length=1000000);confirmar:bool=False
@app.post("/api/painel-afiliados/conciliar")
def conciliar_relatorio(b:ConciliarRelatorioIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if b.marketplace not in AFILIADOS_INFO:raise HTTPException(400,"Marketplace inválido.")
 raw=b.csv.lstrip("\ufeff").strip()
 if not raw:raise HTTPException(400,"Selecione o relatório CSV.")
 # Explicit normalized layout; no guessing partner headers or currencies.
 sep=";" if ";" in raw.splitlines()[0] else ","
 reader=csv.DictReader(io.StringIO(raw),delimiter=sep)
 campos={"id_transacao","valor","status","moeda"}
 if not campos.issubset(set(reader.fieldnames or [])):raise HTTPException(400,"Use o modelo: id_transacao;valor;status;moeda")
 registros={};erros=[]
 for i,row in enumerate(reader,2):
  if i>5001:raise HTTPException(400,"Limite de 5.000 transações por relatório.")
  ext=str(row.get("id_transacao") or "").strip();valor=_valor_comissao(row.get("valor"))
  st=str(row.get("status") or "").strip().lower();moeda=str(row.get("moeda") or "").strip().upper()
  if not ext or len(ext)>160 or valor is None or moeda!="BRL" or st not in ("pendente","aprovada","recebida","cancelada") or None in row:
   erros.append(f"Linha {i}: ID, valor, status ou moeda inválido.");continue
  item=(valor,st)
  if ext in registros and registros[ext]!=item:erros.append(f"Linha {i}: mesmo ID com informações conflitantes.");continue
  registros[ext]=item
 if erros:raise HTTPException(422,"Relatório não importado. "+" ".join(erros[:8]))
 if not registros:raise HTTPException(400,"O relatório não contém transações.")
 with Session() as s:
  novos=existentes=0
  for ext,(valor,st) in registros.items():
   dedupe=_dedupe_comissao(tid,b.marketplace,ext)
   if s.query(Finance).filter_by(tenant_id=tid,kind="comissao",marketplace=b.marketplace,external_id=ext).first():existentes+=1
   else:novos+=1
  if b.confirmar:
   _travar_repasse(s,tid,b.marketplace)
   for ext,(valor,st) in sorted(registros.items()):
    _upsert_financeiro_auto(s,tid,b.marketplace,ext,"Comissão conciliada por relatório informado pelo usuário",valor,st,fonte="relatório importado")
   _audit(s,p,"conciliar relatório",f"{b.marketplace}: {len(registros)} transações");s.commit()
  return {"ok":True,"confirmado":b.confirmar,"registros":len(registros),"novos":novos,"existentes":existentes,
   "aviso":"Conciliação por ID; valores de relatório fornecido pelo usuário, não verificação bancária automática."}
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
  data=_shopee_graphql(cred,q);conn=data.get("productOfferV2")
  if not isinstance(conn,dict) or not isinstance(conn.get("nodes"),list) or not isinstance(conn.get("pageInfo"),dict):
   raise HTTPException(502,"A Shopee não retornou uma lista de produtos válida.")
  lote=conn["nodes"];nodes.extend(lote)
  if not (conn.get("pageInfo") or {}).get("hasNextPage") or not lote:completo=True;break
  page+=1;time.sleep(0.35)
 return nodes[:limite],completo
def _shopee_importar(s,tid,cred,cfg,limite=50):
 nodes,completo=_shopee_produtos(cred,cfg,limite)
 criados=atualizados=ignorados=0;vistos=set()
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"))
 min_d=_num(cfg.get("min_discount"));min_c=_num(cfg.get("min_commission"))
 for n in nodes:
  preco=_num(n.get("priceMin"));desconto=_comissao_pct(n.get("priceDiscountRate"),"fracao")
  comissao=_comissao_pct(n.get("commissionRate"))
  link=str(n.get("offerLink") or "")
  if not n.get("productName") or not math.isfinite(preco) or preco<=0 or not n.get("shopId") or not n.get("itemId"):ignorados+=1;continue
  if not _url_parceiro(link,"Shopee",afiliado=True):ignorados+=1;continue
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
 # A busca de catálogo não é uma prova de indisponibilidade. Preserva
 # ofertas ausentes/filtradas; só vencimento explícito desativa oferta.
 return {"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"expiradas":0,"recebidos":len(nodes)}

def _shopee_relatorio(cred,operacao,argumentos,campos):
 scroll="";vistos=set();rows=[]
 for _ in range(50):
  args=argumentos+",limit:100"+(",scrollId:"+_gql_str(scroll) if scroll else "")
  q="{ "+operacao+"("+args+") { nodes { "+campos+" } pageInfo { scrollId hasNextPage } } }"
  data=_shopee_graphql(cred,q);conn=data.get(operacao)
  if not isinstance(conn,dict) or not isinstance(conn.get("nodes"),list) or not isinstance(conn.get("pageInfo"),dict):
   raise HTTPException(502,"A Shopee não retornou um relatório válido.")
  rows.extend(conn["nodes"]);info=conn["pageInfo"]
  if not info.get("hasNextPage"):return rows
  scroll=str(info.get("scrollId") or "")
  if not scroll or scroll in vistos:raise HTTPException(502,"Paginação incompleta no relatório Shopee.")
  vistos.add(scroll)
 raise HTTPException(502,"Relatório Shopee ultrapassou limite seguro de páginas; reduza o período.")
def _shopee_conversoes(s,tid,cred,dias=30):
 fim=int(time.time());inicio=fim-dias*86400
 rows=_shopee_relatorio(cred,"conversionReport",f"purchaseTimeStart:{inicio},purchaseTimeEnd:{fim}","conversionId totalCommission")
 criados=atualizados=0;vistos={}
 for n in rows:
  ext=str(n.get("conversionId") or "").strip();valor=_valor_comissao(n.get("totalCommission"))
  if not ext or valor is None:raise HTTPException(502,"Conversão Shopee sem ID ou comissão estimada válida.")
  if ext in vistos and vistos[ext]!=valor:raise HTTPException(502,"Conversões Shopee com IDs conflitantes.")
  vistos[ext]=valor
 for ext,valor in sorted(vistos.items()):
  novo=_upsert_financeiro_auto(s,tid,"Shopee",ext,"Comissão Shopee estimada — aguardando validação",valor,"pendente")
  criados+=int(novo);atualizados+=int(not novo)
 return {"criados":criados,"atualizados":atualizados}
def _shopee_validadas(s,tid,cred,ids):
 criados=atualizados=0;vistos={}
 for validation_id in ids:
  if not str(validation_id).isdigit() or len(str(validation_id))>19:raise HTTPException(400,"Validation ID da Shopee deve ser numérico.")
  rows=_shopee_relatorio(cred,"validatedReport",f"validationId:{int(validation_id)}","conversionId netCommission")
  for n in rows:
   ext=str(n.get("conversionId") or "").strip();valor=_valor_comissao(n.get("netCommission"))
   if not ext or valor is None:raise HTTPException(502,"Relatório validado sem ID ou valor líquido confirmado.")
   if ext in vistos and vistos[ext]!=valor:raise HTTPException(502,"Relatórios validados conflitantes; confira os fechamentos.")
   vistos[ext]=valor
 for ext,valor in sorted(vistos.items()):
  novo=_upsert_financeiro_auto(s,tid,"Shopee",ext,"Comissão validada no fechamento oficial Shopee",valor,"aprovada")
  criados+=int(novo);atualizados+=int(not novo)
 return {"criados":criados,"atualizados":atualizados,"fechamentos":len(ids)}
def _shopee_link(cred,url,sub_ids):
 subs=[re.sub(r"[^A-Za-z0-9]","",str(x))[:50] for x in (sub_ids or []) if re.sub(r"[^A-Za-z0-9]","",str(x))][:5]
 arg=f"originUrl:{_gql_str(url)}"+(f",subIds:{json.dumps(subs)}" if subs else "")
 data=_shopee_graphql(cred,"mutation { generateShortLink(input:{"+arg+"}) { shortLink } }")
 link=((data.get("generateShortLink") or {}).get("shortLink") or "")
 if not _url_parceiro(link,"Shopee",afiliado=True):raise HTTPException(502,"A Shopee não devolveu um link de afiliado válido.")
 return link

# ---------- AliExpress Affiliate API oficial ----------
def _ali_assinatura(secret,params):
 base="".join(f"{k}{params[k]}" for k in sorted(params))
 return hashlib.md5(f"{secret}{base}{secret}".encode()).hexdigest().upper()
def _ali_chamada(cred,method,extra):
 app_key=str(cred.get("app_key") or "").strip();secret=str(cred.get("app_secret") or "").strip()
 if not app_key or not secret or not str(cred.get("tracking_id") or "").strip():raise HTTPException(400,"Cadastre App Key, App Secret e Tracking ID do AliExpress antes de conectar.")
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
 if not isinstance(resp,dict) or not isinstance(resp.get("result"),dict) or str(resp.get("resp_code","200"))!="200":
  raise HTTPException(502,"O AliExpress não retornou uma consulta válida de produtos. Confira a permissão e o Tracking ID.")
 result=resp["result"]
 produtos=((result.get("products") or {}).get("product")) or []
 return produtos if isinstance(produtos,list) else [produtos]
def _ali_importar(s,tid,cred,cfg,limite=50):
 produtos=_ali_produtos(cred,cfg,limite);criados=atualizados=ignorados=0
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"));min_c=_num(cfg.get("min_commission"));min_d=_num(cfg.get("min_discount"))
 for n in produtos:
  preco=_num(n.get("target_sale_price") or n.get("sale_price"))
  comissao=_comissao_pct(n.get("commission_rate"),"percentual")
  link=str(n.get("promotion_link") or "")
  if not n.get("product_title") or not math.isfinite(preco) or preco<=0 or not n.get("product_id"):ignorados+=1;continue
  if not _url_parceiro(link,"AliExpress",afiliado=True):ignorados+=1;continue
  antigo=_num(n.get("target_original_price") or n.get("original_price"))
  desconto=(1-preco/antigo)*100 if antigo>preco else 0
  if preco<min_p or (max_p and preco>max_p) or comissao<min_c or desconto<min_d:ignorados+=1;continue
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
 if not _url_parceiro(link,"AliExpress",afiliado=True):raise HTTPException(502,"O AliExpress não devolveu um link de promoção válido. Confira o Tracking ID.")
 return link
# ---------- Amazon Creators API: OAuth 2.0 e OffersV2 ----------
# Referência: https://affiliate-program.amazon.com/creatorsapi/docs/en-us/get-started/using-curl
def _amazon_busca(cred,cfg,limite):
 cid=str(cred.get("credential_id") or "").strip();secret=str(cred.get("credential_secret") or "").strip()
 version=str(cred.get("credential_version") or "").strip();tag=str(cred.get("partner_tag") or "").strip()
 endpoints={"3.1":"https://api.amazon.com/auth/o2/token","3.2":"https://api.amazon.co.uk/auth/o2/token","3.3":"https://api.amazon.co.jp/auth/o2/token"}
 if not cid or not secret or not tag or version not in endpoints:
  raise HTTPException(400,"Cadastre novas credenciais Creators API: Credential ID, Credential Secret, versão 3.1/3.2/3.3 e Partner Tag Brasil. PA-API 5 não é mais suportada.")
 try:
  status,data=_http_json(endpoints[version],"POST",{"grant_type":"client_credentials","client_id":cid,"client_secret":secret,"scope":"creatorsapi::default"},{"Content-Type":"application/json"})
  token=data.get("access_token") if isinstance(data,dict) else None
  if status>=400 or not token:raise HTTPException(502,"A Amazon recusou a autenticação Creators API. Confira ID, Secret e versão.")
  status,data=_http_json("https://creatorsapi.amazon/catalog/v1/searchItems","POST",{
   "marketplace":"www.amazon.com.br","partnerTag":tag,"keywords":str(cfg.get("keyword") or "ofertas"),
   "itemCount":max(1,min(10,limite)),"resources":["images.primary.large","itemInfo.title","offersV2.listings.price","offersV2.listings.availability","offersV2.listings.isBuyBoxWinner"]},
   {"Authorization":f"Bearer {token}","Content-Type":"application/json","x-marketplace":"www.amazon.com.br"})
 except (URLError,TimeoutError,OSError,ValueError):raise HTTPException(502,"Não consegui consultar a Creators API da Amazon agora.")
 if status>=400 or not isinstance(data,dict) or data.get("errors"):
  raise HTTPException(502,f"A Creators API recusou a consulta (HTTP {status}). Confira elegibilidade e Partner Tag.")
 result=data.get("searchResult")
 if not isinstance(result,dict) or not isinstance(result.get("items"),list):
  raise HTTPException(502,"A Creators API não retornou uma lista válida de produtos.")
 return result["items"]
def _amazon_importar(s,tid,cred,cfg,limite=10):
 itens=_amazon_busca(cred,cfg,limite);criados=atualizados=ignorados=0
 min_p=_num(cfg.get("min_price"));max_p=_num(cfg.get("max_price"));min_d=_num(cfg.get("min_discount"))
 if _num(cfg.get("min_commission"))>0:
  return {"criados":0,"atualizados":0,"ignorados":len(itens),"expiradas":0,"recebidos":len(itens),"aviso":"Comissão não informada pela API de catálogo."}
 for n in itens:
  titulo=(((n.get("itemInfo") or {}).get("title") or {}).get("displayValue") or "")
  listings=((n.get("offersV2") or {}).get("listings")) or []
  listing=next((x for x in listings if x.get("isBuyBoxWinner")),listings[0] if listings else {})
  price=listing.get("price") or {};money=price.get("money") or {};base=((price.get("savingBasis") or {}).get("money") or {})
  preco=_num(money.get("amount"));antigo=_num(base.get("amount")) if base.get("currency")=="BRL" else 0
  imagem=((((n.get("images") or {}).get("primary") or {}).get("large") or {}).get("url") or "")
  link=str(n.get("detailPageURL") or "");asin=str(n.get("asin") or "")
  if not titulo or not asin or money.get("currency")!="BRL" or price.get("violatesMAP") or not math.isfinite(preco) or preco<=0 or not _url_parceiro(link,"Amazon",afiliado=True,tag=cred.get("partner_tag")):ignorados+=1;continue
  desconto=(1-preco/antigo)*100 if antigo>preco else 0
  if preco<min_p or (max_p and preco>max_p) or desconto<min_d:ignorados+=1;continue
  _,novo=_upsert_oferta_auto(s,tid,"Amazon",{
   "title":str(titulo)[:240],"description":"Oferta Amazon Associados (Creators API)",
   "category":str(cfg.get("category_name") or "Amazon")[:100],"price":round(preco,2),
   "old_price":round(antigo,2) if antigo>preco else 0,"image_url":str(imagem),"affiliate_url":link,
   "commission_rate":0,"rating":0,"sales_count":0,"stock_status":"disponível",
   "external_id":asin,"source":"Amazon Creators API oficial"})
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"expiradas":0,"recebidos":len(itens),
  "aviso":"Creators API não informa comissão: sem estimativas inventadas."}
# ---------- Awin Publisher API ----------
def _awin_chamada(cred,caminho):
 pub=str(cred.get("publisher_id") or "").strip();token_api=str(cred.get("api_token") or cred.get("token") or "").strip()
 if not pub or not token_api:raise HTTPException(400,"Cadastre Publisher ID e token da API Awin antes de conectar.")
 try:status,data=_http_json(f"https://api.awin.com/publishers/{quote(pub,safe='')}{caminho}",
  headers={"Authorization":f"Bearer {token_api}","Accept":"application/json"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a API da Awin agora: {e}")
 if status>=400:raise HTTPException(502,f"A Awin recusou a chamada (HTTP {status}). Confira Publisher ID e token.")
 return data
def _awin_transacoes(cred,dias=30):
 fim=now();inicio=fim-timedelta(days=min(30,max(1,dias)))
 common="/transactions/?"+_urlencode({"startDate":inicio.strftime("%Y-%m-%dT00:00:00"),"endDate":fim.strftime("%Y-%m-%dT%H:%M:%S"),"timezone":"UTC"})
 dados={}
 for tipo in ("transaction","validation","amendment"):
  transacoes=_awin_chamada(cred,common+"&dateType="+tipo)
  if isinstance(transacoes,dict):transacoes=transacoes.get("transactions")
  if not isinstance(transacoes,list):raise HTTPException(502,"A Awin não retornou uma lista de transações válida.")
  for row in transacoes:
   ext=str(row.get("id") or row.get("transactionId") or "").strip()
   if not ext:raise HTTPException(502,"Awin retornou transação sem identificador.")
   dados[ext]=row
 return dados
def _awin_sincronizar(s,tid,cred,dias=30):
 programas=_awin_chamada(cred,"/programmes?relationship=joined")
 if not isinstance(programas,list):raise HTTPException(502,"Awin não retornou a lista de programas.")
 dados=_awin_transacoes(cred,dias);criados=atualizados=ignorados=0
 for ext,t in sorted(dados.items()):
  moeda=t.get("commissionAmount") or {};valor=_valor_comissao(moeda.get("amount"))
  bruto=str(t.get("commissionStatus") or "").lower()
  status={"pending":"pendente","approved":"aprovada","declined":"cancelada","deleted":"cancelada"}.get(bruto)
  if moeda.get("currency")!="BRL" or valor is None or not status:ignorados+=1;continue
  novo=_upsert_financeiro_auto(s,tid,"Awin",ext,
   f"Comissão Awin oficial (anunciante {t.get('advertiserId') or ''})",valor,status,str(t.get("productId") or ""))
  criados+=int(novo);atualizados+=int(not novo)
 return {"programas_aprovados":len(programas),"criados":criados,"atualizados":atualizados,"ignorados":ignorados,"parcial":bool(ignorados)}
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
      f"&end_date={fim}&max_results=100&commission_as=AFFILIATE")
 try:status,data=_http_json(url,headers={"Authorization":f"Bearer {token_api}","Accept":"application/json"})
 except (URLError,TimeoutError,OSError) as e:raise HTTPException(502,f"Não consegui falar com a Hotmart agora: {e}")
 if status>=400:raise HTTPException(502,f"A Hotmart recusou o histórico de vendas (HTTP {status}).")
 itens=data.get("items") if isinstance(data,dict) else None
 if not isinstance(itens,list):raise HTTPException(502,"A Hotmart não retornou histórico válido.")
 criados=atualizados=ignorados=0
 for item in itens:
  compra=item.get("purchase") or {};produto=(item.get("product") or {}).get("name") or ""
  ext=str(compra.get("transaction") or "")
  if not ext:continue
  comissao=compra.get("commission")
  # Histórico de vendas nem sempre inclui a comissão individual do afiliado:
  # não transformar ausência em uma comissão oficial de R$ 0.
  if compra.get("commission_as")!="AFFILIATE" or not isinstance(comissao,dict) or _valor_comissao(comissao.get("value")) is None or comissao.get("currency_code",comissao.get("currency_value",""))!="BRL":ignorados+=1;continue
  valor=_num(comissao["value"])
  bruto=str(compra.get("status") or "").upper()
  status="aprovada" if bruto in ("APPROVED","COMPLETE","COMPLETED") else (
   "cancelada" if bruto in ("CANCELED","CANCELLED","REFUNDED","CHARGEBACK") else "pendente")
  novo=_upsert_financeiro_auto(s,tid,"Hotmart",ext,
   "Comissão Hotmart oficial (histórico de vendas)",valor,status,str(produto))
  criados+=1 if novo else 0;atualizados+=0 if novo else 1
 return {"criados":criados,"atualizados":atualizados,"vendas_lidas":len(itens),"ignorados":ignorados,"parcial":bool(ignorados or (data.get("page_info") or {}).get("next_page_token")),"aviso":"Histórico não comprova pagamentos; use relatório de comissões com ID para conciliar."}

# ---------- Endpoints dos marketplaces automáticos ----------
class CredAutoIn(BaseModel):campos:dict={}
class ConfigAutoIn(BaseModel):
 auto_sync:int=0;interval_minutes:int=30;keyword:str="";category_id:str="";category_name:str=""
 min_price:float=0;max_price:float=0;min_discount:float=0;min_commission:float=0;limit:int=50;sort_type:int=2;validation_ids:list[str]|None=None
class LinkAutoIn(BaseModel):url:str=Field(max_length=2000);sub_ids:list[str]=[]
class DivulgarMelhoresIn(BaseModel):channel:str="WhatsApp Business";quantity:int=3;scheduled_at:str=""
def _auto_status(s,tid,marketplace):
 info=AUTO_MARKETS[marketplace];cred,r=_credenciais(s,tid,marketplace)
 cfg_row,cfg=_config_auto(s,tid,marketplace)
 manual=not info["campos"]
 tem_cred=bool(cred) and all(str(cred.get(c[0]) or "").strip() for c in info["campos"])
 status=((r.status or "não conectado") if r else "não conectado")
 if marketplace=="Amazon" and not tem_cred and cred:status="migração Creators API pendente — gere novas credenciais"
 semaforo="amarelo" if manual else ("verde" if tem_cred and r and r.last_test_at and status=="conectado" else ("amarelo" if tem_cred or cred else "vermelho"))
 logs=s.query(SyncLog).filter_by(tenant_id=tid,marketplace=marketplace).order_by(SyncLog.id.desc()).limit(10).all()
 return {"marketplace":marketplace,**info,"manual":manual,"credenciais_salvas":tem_cred,
  "status":("manual honesto — sem API pública de afiliado" if manual else status),"semaforo":semaforo,
  "ultimo_erro":(r.last_error or "") if r else "","ultimo_teste":r.last_test_at.isoformat() if r and r.last_test_at else None,
  "auto_sync":bool(cfg_row.auto_sync),"interval_minutes":cfg_row.interval_minutes or 30,
  "config":{k:cfg.get(k,"") for k in ("keyword","category_id","category_name","min_price","max_price",
   "min_discount","min_commission","limit","sort_type","validation_ids")},
  "ultima_sincronizacao":cfg_row.last_sync_at.isoformat() if cfg_row.last_sync_at else None,
  "proxima_sincronizacao":cfg_row.next_sync_at.isoformat() if cfg_row.next_sync_at else None,
  "ultimo_status_sync":cfg_row.last_status or "nunca sincronizado",
  "historico":[{"quando":x.created_at.isoformat() if x.created_at else None,"tipo":x.kind,
   "status":x.status or "","detalhe":x.detail or "","criados":x.created or 0,"atualizados":x.updated or 0,
   "ignorados":x.ignored or 0,"expiradas":x.expired or 0} for x in logs]}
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
  r.status="credenciais salvas — aguardando teste";r.last_error="";s.add(r)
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
  if b.validation_ids is not None and marketplace=="Shopee":
   ids=list(dict.fromkeys(str(x).strip() for x in b.validation_ids if str(x).strip()))
   if len(ids)>12 or any(not x.isdigit() or len(x)>19 for x in ids):raise HTTPException(400,"Informe até 12 Validation IDs numéricos da Shopee.")
   cfg["validation_ids"]=ids
  row.config=json.dumps(cfg);row.auto_sync=1 if b.auto_sync else 0
  row.interval_minutes=max(30,min(1440,b.interval_minutes))
  if row.auto_sync and not row.next_sync_at:row.next_sync_at=now()+timedelta(minutes=row.interval_minutes)
  s.add(row);_audit(s,p,"config marketplace automático",marketplace);s.commit()
  return {"ok":True,"auto_sync":bool(row.auto_sync),"interval_minutes":row.interval_minutes,
   "aviso":"Sincronização automática a cada "+str(row.interval_minutes)+" min no servidor (plano gratuito dorme e roda ao acordar)."}
def _testar_auto(s,tid,marketplace):
 cred,r=_credenciais(s,tid,marketplace)
 if marketplace=="Shopee":
  _shopee_produtos(cred,{"keyword":"teste"},1);detalhe="Catálogo productOfferV2 respondeu. A validar: conversões e fechamentos no painel financeiro."
 elif marketplace=="AliExpress":
  _ali_produtos(cred,{"keyword":"teste"},1);detalhe="aliexpress.affiliate.product.query respondeu na API oficial."
 elif marketplace=="Amazon":
  _amazon_busca(cred,{"keyword":"teste"},1);detalhe="SearchItems da Creators API respondeu com sua Partner Tag."
 elif marketplace=="Awin":
  programas=_awin_chamada(cred,"/programmes?relationship=joined")
  if not isinstance(programas,list):raise HTTPException(502,"A Awin não retornou programas válidos.")
  transacoes=_awin_transacoes(cred,1)
  detalhe=f"API Awin respondeu: {len(programas)} programa(s) e consulta de transações autorizada ({len(transacoes)} resultado(s))."
 elif marketplace=="Hotmart":
  _hotmart_token(cred);detalhe="OAuth da Hotmart aceitou Client ID/Secret; isso não comprova acesso às comissões."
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
  except Exception as e:
   s.rollback();detalhe=str(e.detail)[:500] if isinstance(e,HTTPException) else "Resposta inválida do parceiro. Tente novamente."
   cred,r=_credenciais(s,tid,marketplace)
   if r:r.status="erro na validação oficial";r.last_test_at=now();r.last_error=detalhe;s.add(r)
   _log_sync(s,tid,marketplace,"teste de conexão","erro",detalhe);s.commit()
   if isinstance(e,HTTPException):raise
   raise HTTPException(502,detalhe)
  _audit(s,p,"teste marketplace automático",marketplace);s.commit()
  return {"ok":True,"semaforo":"verde","status":"conectado","mensagem":"✅ Conectado de verdade. "+detalhe}
def _sincronizar_auto(s,tid,marketplace,kind="sincronização"):
 cred,r=_credenciais(s,tid,marketplace);row,cfg=_config_auto(s,tid,marketplace)
 limite=max(1,min(200,int(cfg.get("limit") or 50)))
 if marketplace=="Shopee":
  out=_shopee_importar(s,tid,cred,cfg,limite)
  try:
   with s.begin_nested():conv=_shopee_conversoes(s,tid,cred)
   out["conversoes"]=conv
  except HTTPException:
   out["conversoes"]={"status":"erro","aviso":"Relatório de conversões não validado; confira permissão na Shopee."}
   out["parcial"]=True
  ids=cfg.get("validation_ids") or []
  if ids:
   try:
    with s.begin_nested():out["validadas"]=_shopee_validadas(s,tid,cred,ids)
   except HTTPException:
    out["validadas"]={"status":"erro","aviso":"Verifique o Validation ID e a permissão do relatório validado."};out["parcial"]=True
  else:
   out["validadas"]={"status":"pendente","aviso":"Informe o Validation ID do fechamento Shopee para aprovar comissões."};out["parcial"]=True
 elif marketplace=="AliExpress":out=_ali_importar(s,tid,cred,cfg,limite)
 elif marketplace=="Amazon":out=_amazon_importar(s,tid,cred,cfg,min(10,limite))
 elif marketplace=="Awin":
  out=_awin_sincronizar(s,tid,cred);out.setdefault("ignorados",0);out.setdefault("expiradas",0)
 elif marketplace=="Hotmart":
  out=_hotmart_sincronizar(s,tid,cred);out.setdefault("ignorados",0);out.setdefault("expiradas",0)
 else:raise HTTPException(400,f"{marketplace} é manual honesto: cole o link oficial no topo de Minhas ofertas.")
 if r:
  r.status="parcial — relatórios pendentes" if out.get("parcial") else "conectado"
  r.last_test_at=now();r.last_error="Relatório de conversões não validado." if out.get("parcial") else "";s.add(r)
 row.last_sync_at=now();row.last_status="parcial" if out.get("parcial") else "ok"
 row.next_sync_at=now()+timedelta(minutes=max(30,row.interval_minutes or 30));s.add(row)
 _log_sync(s,tid,marketplace,kind,row.last_status,json.dumps(out,ensure_ascii=False)[:900],
  out.get("criados",0),out.get("atualizados",0),out.get("ignorados",0),out.get("expiradas",0))
 return out
@app.post("/api/marketplaces-auto/{marketplace}/sincronizar")
def auto_sincronizar(marketplace:str,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in AUTO_MARKETS:raise HTTPException(400,"Marketplace inválido")
 with Session() as s:
  try:out=_sincronizar_auto(s,tid,marketplace,"sincronização manual")
  except Exception as e:
   s.rollback()
   detalhe=str(e.detail)[:500] if isinstance(e,HTTPException) else "Falha interna na sincronização. Tente novamente."
   row,cfg=_config_auto(s,tid,marketplace);row.last_status="erro";row.last_sync_at=now();s.add(row)
   cred,r=_credenciais(s,tid,marketplace)
   if r:r.status="erro na sincronização oficial";r.last_error=detalhe;s.add(r)
   _log_sync(s,tid,marketplace,"sincronização manual","erro",detalhe);s.commit()
   if isinstance(e,HTTPException):raise
   raise HTTPException(502,detalhe)
  _audit(s,p,"sincronizar marketplace",marketplace);s.commit()
  return {"ok":True,"semaforo":"amarelo" if out.get("parcial") else "verde",**out,
   "aviso":"Dados parciais. Confira os relatórios, permissões e histórico de sincronização." if out.get("parcial") else "Dados vindos da API oficial. Comissão pendente só vira aprovada após validação do parceiro."}
@app.post("/api/marketplaces-auto/{marketplace}/link")
def auto_link(marketplace:str,b:LinkAutoIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 if marketplace not in ("Shopee","AliExpress"):
  raise HTTPException(400,"Geração automática de link está disponível na Shopee e no AliExpress. "
   "Nos demais, use o link oficial do painel do programa.")
 if not _url_parceiro(b.url,marketplace):raise HTTPException(400,"Cole um link HTTPS do marketplace selecionado.")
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
  def soma(status):return round(sum(float(x.amount or 0) for x in fin if x.status==status),2)
  melhores=sorted([o for o in ofertas if _oferta_divulgavel(o)],key=lambda o:(-(o.commission_rate or 0),
   -((1-o.price/o.old_price) if o.old_price and o.old_price>o.price else 0),-(o.sales_count or 0)))[:10]
  return {"marketplace":marketplace,"ofertas_ativas":sum(1 for o in ofertas if _oferta_divulgavel(o)),"ofertas_pendentes_revisao":sum(1 for o in ofertas if o.active and not _oferta_divulgavel(o)),
   "ofertas_expiradas":sum(1 for o in ofertas if not o.active or "expirada" in (o.stock_status or "")),
   "cliques":s.query(Click).join(Offer,Click.offer_id==Offer.id).filter(Click.tenant_id==tid,Offer.tenant_id==tid,Offer.marketplace==marketplace).count(),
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
   if _oferta_divulgavel(o)]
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
   status="manual assistida" if _eh_whatsapp(b.channel) and not WHATSAPP_AUTOMATICO else ("agendada" if when and b.channel in ("Facebook","Instagram") and social and social.status=="conectado" else "aguardando aprovação")
   s.add(Publication(tenant_id=tid,offer_id=o.id,channel=b.channel,title=o.title,content=content,
    media_url=o.image_url,status=status,scheduled_at=when,dedupe_key=dedupe,
    campaign=f"{marketplace} automático"));criadas+=1
  _audit(s,p,"divulgar melhores",marketplace);s.commit()
  return {"ok":True,"criadas":criadas,
   "aviso":"Textos gerados com dados reais e identificação de link de afiliado. "
   "Publicação automática só com rede social oficial conectada; senão fica aguardando aprovação/manual assistida."
   +(" "+WHATSAPP_STATUS+"." if _eh_whatsapp(b.channel) else ""),
   "whatsapp":{"automatico":WHATSAPP_AUTOMATICO,"status":WHATSAPP_STATUS}}
_sync_em_andamento=set()
def _rodar_sync_agendado(tid,marketplace):
 chave=(tid,marketplace)
 if chave in _sync_em_andamento:return
 _sync_em_andamento.add(chave)
 try:
  with Session() as s:
   try:_sincronizar_auto(s,tid,marketplace,"sincronização automática 30 min")
   except Exception as e:
    s.rollback()
    cred,r=_credenciais(s,tid,marketplace)
    if r:r.status="erro na sincronização oficial";r.last_error=str(e.detail)[:500] if isinstance(e,HTTPException) else "Falha interna na sincronização.";s.add(r)
    row,cfg=_config_auto(s,tid,marketplace);row.last_status="erro";row.last_sync_at=now()
    row.next_sync_at=now()+timedelta(minutes=max(30,row.interval_minutes or 30));s.add(row)
    _log_sync(s,tid,marketplace,"sincronização automática 30 min","erro",
     str(e.detail)[:900] if isinstance(e,HTTPException) else "Falha interna na sincronização.")
   s.commit()
 finally:_sync_em_andamento.discard(chave)

def _piloto_horario_pendente(cfg,instante=None):
 instante=_aware(instante or now());local=instante.astimezone(ZoneInfo("America/Fortaleza"))
 for hhmm in reversed(sorted(_json_list(cfg.times))):
  if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",hhmm):continue
  hh,mm=map(int,hhmm.split(":"))
  slot=local.replace(hour=hh,minute=mm,second=0,microsecond=0)
  if slot<=local:
   return not cfg.last_run or _aware(cfg.last_run)<slot
 return False
_sync_precos_em_andamento=set()
def _rodar_sync_precos(tid):
 if tid in _sync_precos_em_andamento:return
 _sync_precos_em_andamento.add(tid)
 try:
  with Session() as s:
   _sincronizar_precos_tenant(s,tid,"sincronização automática de preços");s.commit()
 except Exception as e:print(f"[sync-precos] falha: {type(e).__name__}",flush=True)
 finally:_sync_precos_em_andamento.discard(tid)
def _scheduler():
 # Testa filas imediatamente ao início do processo (retoma após suspensão).
 while True:
  try:
   with Session() as s:
    for cfg in s.query(Automation).filter_by(enabled=1,paused=0).all():
     if _piloto_horario_pendente(cfg):_run_autopilot(s,cfg.tenant_id)
    # Preços Mercado Livre: confere 1x por hora por produto (servidor
    # gratuito dorme: roda ao acordar e sempre antes de publicar).
    tids_precos={o.tenant_id for o in s.query(Offer).filter(Offer.active==1,Offer.marketplace=="Mercado Livre").all()
     if _ml_url_ok(o.affiliate_url or "") and (not o.last_sync_at or _aware(o.last_sync_at)<=now()-timedelta(minutes=60))}
    for tid_precos in tids_precos:
     threading.Thread(target=_rodar_sync_precos,args=(tid_precos,),daemon=True).start()
    for cfg_auto in s.query(MarketplaceConfig).filter_by(auto_sync=1).all():
     if not cfg_auto.next_sync_at or _aware(cfg_auto.next_sync_at)<=now():
      threading.Thread(target=_rodar_sync_agendado,args=(cfg_auto.tenant_id,cfg_auto.marketplace),daemon=True).start()
    for oferta_vencida in s.query(Offer).filter(Offer.active==1,Offer.valid_until.isnot(None),Offer.valid_until<=now()).all():
     oferta_vencida.active=0;oferta_vencida.stock_status="expirada/indisponível"
    due=s.query(Publication).filter(Publication.status.in_(["agendada","aguardando conexão"]),Publication.scheduled_at<=now()).all()
    due=[r for r in due if not r.next_retry_at or _aware(r.next_retry_at)<=now()]
    due+= [r for r in s.query(Publication).filter(Publication.status=="erro",Publication.next_retry_at.isnot(None),Publication.next_retry_at<=now()).all() if (r.attempts or 0)<3]
    for r in due:
     if _eh_whatsapp(r.channel) and not WHATSAPP_AUTOMATICO:
      # Fila WhatsApp pausada por segurança: não envia, não tenta de
      # novo, não apaga. Fica manual assistida p/ compartilhar (wa.me).
      if r.status!="manual assistida" or r.error!=WHATSAPP_STATUS:
       r.status="manual assistida";r.error=WHATSAPP_STATUS;r.next_retry_at=None
       _pub_log(s,r,"whatsapp pausado por segurança",WHATSAPP_STATUS)
      continue
     social=s.query(SocialAccount).filter_by(tenant_id=r.tenant_id,platform=r.channel).first()
     if r.channel in ("Facebook","Instagram") and social and social.status=="conectado":
      _tentar_publicar_meta(s,r)
     elif not social or social.status!="conectado":
      r.status="aguardando conexão";r.attempts=(r.attempts or 0)+1;r.next_retry_at=now()+timedelta(hours=1)
      r.error="Fila persistente recuperada após reinício. Conexão oficial ainda não aprovada; use compartilhamento manual assistido."
    s.commit()
  except Exception as e:print(f"[scheduler] falha: {type(e).__name__}",flush=True)
  time.sleep(60)
if os.environ.get("DISABLE_SCHEDULER")!="1":
 threading.Thread(target=_scheduler,daemon=True,name="central-scheduler").start()


# ---------- 2.7.0 auditoria: recuperação de senha + arte IA ----------
class PasswordForgotIn(BaseModel):email:str
class PasswordResetIn(BaseModel):token:str;new:str;repeat:str
def _smtp_configurado():return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))
def _enviar_email_reset(destino,link):
 if not _smtp_configurado():return False
 msg=EmailMessage();msg["Subject"]="Recuperar senha — Ideia Shop";msg["From"]=os.environ["SMTP_FROM"];msg["To"]=destino
 msg.set_content(f"Você pediu para recuperar a senha da Ideia Shop.\n\nAbra este link em até 1 hora:\n{link}\n\nSe não foi você, ignore este e-mail.")
 with smtplib.SMTP(os.environ["SMTP_HOST"],int(os.environ.get("SMTP_PORT","587")),timeout=20) as smtp:
  if os.environ.get("SMTP_TLS","1")!="0":smtp.starttls()
  if os.environ.get("SMTP_USER"):smtp.login(os.environ["SMTP_USER"],os.environ.get("SMTP_PASSWORD",""))
  smtp.send_message(msg)
 return True
@app.post("/api/senha/esqueci")
def senha_esqueci(b:PasswordForgotIn,request:Request):
 email=b.email.strip().lower();enviado=False
 with Session() as s:
  u=s.query(User).filter((User.email==email)|(User.username==email)).first()
  if u and u.active:
   bruto=secrets.token_urlsafe(32)
   s.add(PasswordReset(user_id=u.id,token_hash=hashlib.sha256(bruto.encode()).hexdigest(),expires_at=now()+timedelta(hours=1)));s.commit()
   base=os.environ.get("PUBLIC_BASE_URL",str(request.base_url)).rstrip("/")
   try:enviado=_enviar_email_reset(u.email or email,f"{base}/?reset={bruto}")
   except Exception:enviado=False
 return {"ok":True,"email_configurado":_smtp_configurado(),"enviado":enviado,
  "aviso":("Se o e-mail estiver cadastrado, o link de recuperação foi enviado e vale por 1 hora." if enviado else
   "Se o e-mail estiver cadastrado, o pedido foi registrado. O envio automático depende do e-mail (SMTP) configurado pelo administrador; sem ele, peça a redefinição ao administrador.")}
@app.post("/api/senha/redefinir")
def senha_redefinir(b:PasswordResetIn):
 if len(b.new)<8 or not any(c.isalpha() for c in b.new) or not any(c.isdigit() for c in b.new):raise HTTPException(400,"A senha precisa ter pelo menos 8 caracteres, com letras e números.")
 if b.new!=b.repeat:raise HTTPException(400,"As senhas não conferem.")
 th=hashlib.sha256(b.token.strip().encode()).hexdigest()
 with Session() as s:
  r=s.query(PasswordReset).filter_by(token_hash=th).first()
  if not r or r.used_at or not r.expires_at or _aware(r.expires_at)<now():raise HTTPException(400,"Link inválido ou vencido. Peça um novo.")
  u=s.query(User).filter_by(id=r.user_id,active=1).first()
  if not u:raise HTTPException(400,"Conta indisponível.")
  if PRODUCAO and u.role=="Administrador" and not _senha_admin_forte(b.new):raise HTTPException(400,"Administrador: use pelo menos 12 caracteres, com letras e números.")
  u.password_hash=hp(b.new);r.used_at=now();s.commit()
 return {"ok":True,"aviso":"Senha redefinida. Entre com a nova senha."}
@app.get("/api/ia/arte/{offer_id}.svg")
def ia_arte(offer_id:int,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  o=s.query(Offer).filter_by(id=offer_id,tenant_id=tid).first()
  if not o:raise HTTPException(404,"Oferta não encontrada na sua conta")
  titulo,preco,antigo=_normalizar_oferta_ml(o.title,o.price,o.old_price,o.affiliate_url)
  def brl(v):return "R$ "+f"{v:,.2f}".replace(",","X").replace(".",",").replace("X",".")
  linhas=[];palavra=""
  for w in titulo.split():
   if len(palavra+" "+w)>28 and palavra:linhas.append(palavra);palavra=w
   else:palavra=(palavra+" "+w).strip()
  if palavra:linhas.append(palavra)
  texto="".join(f'<text x="60" y="{300+i*58}" font-size="46" font-weight="700" fill="#ffffff" font-family="Arial">{hesc(l[:34])}</text>' for i,l in enumerate(linhas[:4]))
  desc=round((1-preco/antigo)*100) if antigo and antigo>preco else 0
  svg=f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101014"/><stop offset="1" stop-color="#3a2a12"/></linearGradient></defs>
<rect width="1080" height="1080" fill="url(#g)"/><rect x="0" y="0" width="1080" height="150" fill="#FF7900"/>
<text x="60" y="95" font-size="58" font-weight="900" fill="#101014" font-family="Arial">IDEIA SHOP</text>
<text x="60" y="205" font-size="34" fill="#FFB02E" font-family="Arial">{hesc(o.marketplace)} · oferta de afiliado</text>{texto}
{f'<text x="60" y="590" font-size="42" fill="#C0C0C0" font-family="Arial" text-decoration="line-through">{brl(antigo)}</text>' if antigo else ''}
<text x="60" y="700" font-size="104" font-weight="900" fill="#FFB02E" font-family="Arial">{brl(preco)}</text>
{f'<rect x="60" y="740" width="300" height="76" rx="18" fill="#22C55E"/><text x="92" y="792" font-size="42" font-weight="800" fill="#ffffff" font-family="Arial">{desc}% OFF</text>' if desc else ''}
<text x="60" y="930" font-size="34" fill="#ffffff" font-family="Arial">Link na bio / na vitrine · confira o preço ao abrir</text>
<text x="60" y="985" font-size="26" fill="#C0C0C0" font-family="Arial">Pagamento e entrega no marketplace. Link de afiliado identificado.</text></svg>"""
  s.add(AiUsage(tenant_id=tid,kind="arte"));s.commit()
 return Response(svg,media_type="image/svg+xml",headers={"Content-Disposition":f"attachment; filename=ideia-shop-oferta-{offer_id}.svg"})
