Versão 2.9.0 — padrão oficial de publicação SOMENTE Mercado Livre, fiel à imagem de referência do dono: topo amarelo ondulado com símbolo + mercado livre e IDEIA SHOP, título em destaque, foto original do link em alta resolução, preço anterior riscado quando real, preço atual enorme, selo verde com % OFF real, rodapé Ideia Shop • Publicidade de afiliado / Confira o preço ao acessar a oferta. Facebook usa a primeira referência, com botão azul CLIQUE AQUI / E COMPRE NO MERCADO LIVRE e mãozinha, e o clique de verdade vai no link bem destacado logo abaixo da foto, no início da legenda (🛒 CLIQUE AQUI E COMPRE NO MERCADO LIVRE: /ir/{id}?origem=Facebook); feed do Instagram usa a última referência, com faixa amarela inclinada CLIQUE NO LINK ABAIXO / E COMPRE NO MERCADO LIVRE e setas, deixando claro na legenda que o clique real é no link da bio/vitrine (foto e legenda do Instagram não clicam), com carrossel preservado; Story 9:16 com tarja para baixar e colocar a figurinha de link no app (API oficial não adiciona a figurinha), com botão copiar link da figurinha em Criar divulgação. Página pública /oferta/{id} com Open Graph da arte nova: imagem inteira e botão levam para /ir/{id}, que redireciona exatamente para o link de afiliado cadastrado, preservando rastreamento/comissão e abrindo app oficial ou navegador conforme o dispositivo/link. Vitrine Mercado Livre com imagem clicável e botão CLIQUE AQUI; WhatsApp continua manual por wa.me (automático desligado por segurança) e Telegram por compartilhamento, ambos com prévia clicável da página da oferta. Shopee, Amazon, Magalu, AliExpress e demais marketplaces mantêm a arte 2.8.5 sem alteração. Sincronização de preço antes de publicar, fila, remover/republicar, logs, histórico, cliques e comissões preservados.
Versão 2.8.9 — SEGURANÇA WhatsApp: kill-switch fixo no código (WHATSAPP_AUTOMATICO=False, sem variável para religar). Nunca houve QR/bot/conector não-oficial nem envio automático de WhatsApp nesta Central (o agendador só publica Facebook/Instagram oficiais); agora o canal WhatsApp fica explicitamente desligado: WhatsApp desconectado por segurança — somente conexão oficial; compartilhe manualmente (botão Compartilhar agora abre o wa.me). Fila WhatsApp existente pausada/manual assistida sem apagar histórico e sem retry; conectar token/QR recusado; piloto automático não cria fila WhatsApp. Facebook/Instagram oficiais inalterados.
Versão 2.8.7 — sincronização automática de preços: produtos Mercado Livre conferidos pelo link cadastrado 1x por hora e antes de cada publicação automática FB/IG (preço atual/antigo/% OFF/foto/disponibilidade atualizam cadastro, arte e legenda; promoção acabou = preço novo sem antigo; indisponível pausa publicação e marca oferta sem apagar histórico/cliques/comissão; fonte fora mantém último preço conhecido marcado desatualizado e adia a publicação com aviso no log, nunca inventa preço). Botão '⟳ Sincronizar preços agora' em Minhas ofertas com última sincronização e resultado por produto (mudou de X para Y/sem mudança/erro). Shopee/AliExpress/Amazon: mesmo princípio pela API oficial quando conectada. Servidor gratuito dorme: sincroniza ao acordar e sempre antes de publicar.
Versão 2.8.6 — botão 'Republicar panelas Brinox com a arte nova' em Criar divulgação: cria publicações novas no Facebook + Instagram com a arte padrão 2.8.5, sem apagar a postagem antiga; Enviado só com ID da Meta.
Versão 2.8.5 — arte padrão profissional da plataforma de origem para TODOS os produtos publicados (Facebook/Instagram e fila agendada, sem configurar produto a produto): foto original em maior resolução da CDN da plataforma (Mercado Livre -F, Shopee sem _tn, Amazon _AC_SL1500_, Magalu tamanho maior), fundo branco estilo página do produto, cabeçalho com identidade da plataforma (Mercado Livre amarelo, Shopee laranja, Amazon, Magalu azul etc., uso nominativo 'oferta no X'), título, preço grande, antigo riscado, % OFF verde, avaliação/vendidos/frete/cupom somente se reais do cadastro, botão de compra e rodapé discreto 'Ideia Shop · link de afiliado'. Prévia v2 das panelas Brinox gerada para aprovação antes de republicar; nada real republicado nesta versão.
Versão 2.8.4 — arte composta de publicação Facebook/Instagram 1080x1080: foto do produto grande, logo Ideia Shop, nome curto, preço atual grande em verde, preço antigo riscado, selo % OFF, selo do marketplace e chamada (link na bio no Instagram / link na descrição no Facebook), gerada dos dados reais do cadastro em /api/arte-publicacao/{id}.jpg; sem foto ou sem preço a publicação para com aviso em português, nada inventado. Facebook: arte/preço + link de afiliado clicável no texto. Instagram: imagem do feed não é clicável (regra da plataforma), arte com preço grande + legenda com preço e link na bio; havendo mais fotos cadastradas, carrossel com a arte primeiro e as fotos do produto depois. Legenda com preço atual, link de afiliado e identificação de afiliado.

Versão 2.8.3 — fila Meta corrigida após conectar: publicações Facebook/Instagram criadas antes da conexão saem automaticamente de Falta compartilhar para Na fila/agendadas ao conectar/testar (OAuth, token do sistema ou manual) e ao carregar a fila, mantendo horário futuro e reagendando horário passado para 09:00/12:00/19:00 America/Fortaleza sem disparar fora de hora; Threads e outras redes sem conexão continuam Falta compartilhar. No topo de Criar divulgação/ENVIO EM MASSA, com Facebook+Instagram conectados, botão grande “🚀 Publicar 1 produto de teste agora (Facebook + Instagram)” publica o próximo da fila (preferindo Brinox panelas) nos dois via Graph API, com resultado honesto por rede, ID/link quando a Meta confirma e Enviado só com confirmação. Itens Facebook/Instagram conectados mostram Publicar automático agora como ação principal, sem Compartilhar manual.

Versão 2.8.2 — conexão Meta por token de usuário do sistema: alternativa recomendada no celular quando a Meta não deixa copiar o App Secret. No cartão Facebook + Instagram, instrução curta (Configurações da empresa → Usuários → Usuários do sistema → adicionar Ideia Shop → atribuir app/Página/Instagram → gerar token sem expiração com as seis permissões), campo do token e botão Conectar com token do sistema. O servidor valida na Graph API, lista as Páginas, permite escolher pelo nome sem expor tokens, obtém o token da Página, descobre o Instagram profissional vinculado, guarda tudo cifrado e só marca conectado após teste real. OAuth App ID/Secret e alternativa manual preservados.

Versão 2.8.1 — cartões do resumo de envio clicáveis: na área verde de Criar divulgação/ENVIO EM MASSA (e na fila), ✅ Enviados, 🟡 Na fila, 🟠 Falta compartilhar e ⚪ Cancelados/pausados são botões grandes; tocar abre logo abaixo as divulgações daquele status com contagem real, produto, rede/página, horário/status e as ações existentes (Compartilhar agora/Já compartilhei/Cancelar/Publicar automático quando aplicável); tocar de novo ou em Ver todas limpa o filtro; status vazio mostra mensagem clara. API /api/publicacoes passa a trazer o campo grupo de cada publicação, mesma regra das contagens do resumo.

Versão 2.8.0 — conexão oficial Meta por OAuth: no cartão Facebook + Instagram, Redirect URI copiável https://central-ofertas-ideia.onrender.com/api/meta/callback, App ID/App Secret (secret cifrado só no servidor), botão Conectar com Facebook com state anti-CSRF de uso único ligado ao usuário/empresa, escopos pages_manage_posts/pages_read_engagement/pages_show_list/instagram_basic/instagram_content_publish/business_management, callback /api/meta/callback troca o código, estende o token, lista as Páginas autorizadas para escolher (uma só conecta direto), descobre o Instagram profissional vinculado e só marca conectado após teste real na Graph API. Campos manuais de ID/token da Página preservados como alternativa. Nada é simulado: sem App Secret/redirect cadastrado e autorização do dono, não conecta.
## Versão 2.7.7 — conciliação por transação
- Painel de Afiliados: importe CSV normalizado (`id_transacao;valor;status;moeda`, BRL) com prévia e confirmação. Use IDs e valores dos relatórios oficiais; novas importações conciliam o mesmo ID. Não informe "recebida" sem comprovante. Repasse sem ID fica separado.
- Shopee: separa conversão estimada e fechamento validado, com Validation IDs informados pelo afiliado. Awin: consultas por transação, validação e ajuste. O acesso e os campos retornados dependem da autorização real do parceiro; os demais marketplaces podem usar CSV.
- /health verifica também a conexão com o banco. Não altera nem apaga as ofertas existentes.
- Não há conciliação bancária automática; credenciais, programa aprovado e relatórios reais são necessários para validar as integrações em produção.

## Versão 2.7.6 — reparo de integrações e automação (28/12/2026)

- Mantém o painel de afiliados 2.7.5, eletrônicos, múltiplas fotos e demais módulos.
- Corrige percentuais explícitos (0,5% = 0,5%) e unidades por parceiro. Shopee/AliExpress: importações automáticas exigem link de afiliado retornado pela API em domínio reconhecido; links comuns são ignorados. Ofertas automáticas legadas inválidas são preservadas no cadastro para revisão, mas não são divulgadas.
- Amazon: migra de PA-API 5 para [Creators API](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/migrating-to-creatorsapi-from-paapi), OAuth e OffersV2. Exige credenciais novas, versão (3.1 para Brasil), Partner Tag e elegibilidade. Credenciais antigas não são apagadas nem marcadas como conectadas.
- Status diferencia link manual de API validada, erro e sincronização parcial. Relatórios de conversões da Shopee são estimativas até confirmação oficial; não rebaixam registros confirmados. O catálogo fica disponível mesmo se faltarem permissões do relatório. A conciliação final e validação de APIs externas ainda precisam de credenciais reais e relatórios dos parceiros.
- Piloto retoma o último horário devido do dia em America/Fortaleza ao reiniciar, sem fila retroativa de dias anteriores. Render gratuito não executa enquanto suspenso; disponibilidade contínua depende de infraestrutura apropriada. Verificar DATABASE_URL persistente e backup antes de publicar.
- Em produção (RENDER=true ou APP_ENV=production), configurar SECRET_KEY estável com pelo menos 32 caracteres; não rotacionar sem estratégia de migração das credenciais cifradas. ADMIN_PASSWORD forte (12+ caracteres com letras e números) é necessário para provisionar um novo administrador ou substituir apenas a senha padrão insegura de uma instalação existente. Senhas já seguras permanecem como estão. Não colocar segredos no GitHub.
- Testes locais com SQLite e respostas de APIs controladas: `python -m pytest -q`. Não são testes de credenciais, pagamentos, banco Postgres ou publicação externa em produção.

Versão 2.7.5 — Painel de Afiliados (menu 🤝 Painel de Afiliados): um cartão por plataforma (Mercado Livre, Shopee, Amazon, AliExpress, Magalu, Americanas, SHEIN, Awin, Hotmart, Eduzz, Monetizze) com logo, situação real do cadastro, como paga / como fico sabendo / quando cai / como eles se comunicam, botão do painel oficial de afiliados, ofertas/cliques e comissões pendentes/aprovadas/recebidas/canceladas por plataforma, salvar minha situação (aprovado/aguardando/não cadastrado + ID) e registrar pagamento recebido. Quem paga é cada plataforma na conta de afiliado do dono (Mercado Livre: Mercado Pago vinculado); não precisa API do Mercado Pago na Central e nada é simulado. Versão 2.7.4 — botão + verde no painel de Eletrônicos abre janela de cadastro: colar link do marketplace sincroniza preço/foto, várias fotos do produto (do aparelho, por endereço ou do link, até 8, com galeria clicável no cartão da loja), preço antigo/comissão e salvar direto na seção Eletrônicos. Versão 2.7.3 — painel de Eletrônicos: menu 📱 Eletrônicos no sistema e aba 📱 Eletrônicos + 🔥 Promoções na loja pública (?loja=<slug>&secao=eletronicos, link para transmissão/clientes), banner Eletrônicos em promoção, valores com preço antigo/% OFF, logo da plataforma (Mercado Livre e demais inseridas) em cada produto e botão 🔒 Comprar seguro no <plataforma> que direciona ao link de afiliado para finalizar a compra na plataforma (pagamento/entrega por ela). Eletrônico = categoria Eletrônicos ou nome de celular/fone/TV/notebook etc.; promoção = desconto/cupom/relâmpago. Versão 2.7.2 — envio em massa: campo de campanha, bolinha gerando com as páginas marcadas, horário automático 09:00/12:00/19:00 (America/Fortaleza), resultado por página onde foi anunciado (toque abre as divulgações daquela página na fila, com filtro e log dela). Versão 2.7.1 — cartões do Painel clicáveis: comissões/pendentes/aprovadas/ROI/vendas/cliques abrem Meus ganhos, Estimada no catálogo e Anúncios ativos abrem Minhas ofertas (todos os anúncios do catálogo), Publicações agendadas abre Agendamentos e Taxa de conversão abre Relatórios, com dica “Ver … ›” em cada cartão. Versão 2.7.0 — auditoria profissional: clique rastreado com origem/campanha, financeiro diário/semanal/mensal real (cliques, conversões, taxa, pendentes estimadas x confirmadas, canceladas, despesas, origem), arte promocional SVG gerada por oferta (🎨 Arte IA em Minhas ofertas), vitrine ordenada relâmpago/destaque/desconto com Compartilhar oferta e Comprar agora, recuperação de senha segura (token hash 1h uso único; envio só com SMTP configurado, sem fingir). Marketplaces/redes/piloto/IA/SaaS existentes preservados; integrações sem credencial/aprovação continuam amarelas/vermelhas honestas. # IDEIA TECNOLOGIA — Central de Ofertas
Slogan: Conecte. Divulgue. Venda. Ganhe comissões.
Versão 2.6.0 — Facebook + Instagram automático oficial (Meta Graph API): cartão guiado no topo de Redes sociais (Instagram profissional vinculado à Página, app Meta, permissões pages_manage_posts/pages_read_engagement/instagram_basic/instagram_content_publish, token de acesso da Página cifrado só no servidor e nunca devolvido), teste real que só marca conectado quando a Meta confirma Página/Instagram, publicação automática na fila/agendador e botão Publicar automático agora (Facebook foto/feed; Instagram contêiner+publish com foto pública), log com ID/link ou erro exato, retry limitado. Status do WhatsApp não é liberado pela Meta para postagem automática e continua manual, sem conexão não-oficial. Anterior 2.5.0 — manutenção corretiva: migração aditiva automática de todas as colunas em tabelas antigas (Postgres), rotas dashboard/marketplaces-auto/integracoes-v2/redes-sociais/onboarding robustas a token inválido (401, não 500) e dados nulos, erro 500 em português com código de incidente sem expor segredo, diagnóstico real 🟢🟡🔴 em /api/diagnostico (verde só com teste real), assistente 9 etapas na ordem perfil→categorias→afiliados→marketplaces→produtos→redes→anúncios→automação→resultados, frontend resiliente (Promise.allSettled + cartão de erro com tentar de novo). Anterior 2.4.7 — Rafael LÊ o print anexado no chat (OCR português no aparelho, Tesseract.js): cita o que aparece na imagem, reconhece a tela (divulgação, Minhas ofertas, plataformas, login, ganhos), responde/orienta pelo conteúdo e erro legível entra em reparo automático. Sem texto legível, diz honestamente que não leu e o administrador vê a imagem. Texto lido guardado junto do anexo isolado.

Versão 2.4.6 — campo do link do Mercado Livre no topo de Minhas ofertas (➕ Adicionar produto do Mercado Livre); tela Criar divulgação mantida como antes.

Versão 2.4.2 — importação automática pelo link de afiliado — interface padrão linha PRO (modelo DJ ACABAMENTOS).

Login primeiro (usuário/e-mail + senha com olhinho; sessão só na aba, igual DJ),
botão NÃO SOU CLIENTE com DEMO 14 dias sem valores dos planos, cadastro
nome/empresa/e-mail/WhatsApp com máscara Brasil/senha 2x com olhinho/desejo
com microfone, entrar com digital/rosto WebAuthn só neste aparelho (cadastrar
em Configurações após entrar com a senha; servidor guarda só a chave pública,
sem foto/digital, sem padrão de outro dispositivo), voltar só nas telas
secundárias, MINHA IDEIA Rafael só sistema/configuração/programação: tema individual
claro ele faz na hora só na conta do cliente (registra feita p/ avisar o
Renilson); erro/bug é reparo automático sem autorização (status reparo,
Renilson avisado, ao concluir marca feita e cliente é avisado);
autorização só para mudança de formulário/programação/coisa diferente.
Foto/print pelo botão + 📎 (JPG/PNG/WebP até 3 MB, prévia, magic bytes e
dimensões conferidos no servidor, guardado no banco isolado por
cliente/tenant — só dono e administrador veem, outro cliente 403);
Rafael lê o texto do print (OCR português no aparelho) e responde pelo
conteúdo da tela; sem texto legível, avisa sem fingir leitura. Tema individual por conta.

Vitrine pública por loja `?loja=<slug>` (cliente vê sem login), busca/
categorias/marketplaces/cupons, comparador por grupo, alerta de preço, clique
rastreado para link oficial de afiliado, painel de ofertas, integrações com
credenciais cifradas (sem validar/simular), financeiro manual/oficial,
cliente isolado. Link de teste: `?teste=1` abre o cadastro DEMO.

Admin inicial definido por ADMIN_PASSWORD no servidor (trocar antes do uso
real; senha nunca no chat/repositório).
Rodar: `uvicorn app.main:app --port 8790`
Sem scraping violando regras, sem venda/comissão simulada: integração só com
credenciais oficiais e comissão só quando confirmada pelo parceiro.

## Central de Ofertas 2.0
Assistente COMEÇAR A GANHAR DINHEIRO em 9 etapas, dashboard com dados reais,
marketplaces/programas (Mercado Livre, Shopee, Amazon, AliExpress, Magalu,
Awin, Hotmart, Eduzz, Monetizze e outros), redes sociais com compartilhamento
manual assistido, produtos com filtros/favoritos/importação CSV autorizada,
IA local editável, piloto automático com fila anti-duplicação e pausa total,
vitrine pública, financeiro com importação/exportação PDF/Excel/CSV,
campanhas, análise inteligente, planos Básico/Profissional/Premium com
limites, DEMO 14 dias, MFA TOTP, auditoria e backup manual.

Status honesto: APIs/publicação automática/pagamento só após credenciais e
aprovação oficial. Nada de conexão, venda, comissão ou publicação simulada.

## Atualização profissional 2.1.0
Painel com 4 botões principais (Conectar plataformas, Encontrar produtos,
Divulgar ofertas, Acompanhar ganhos), SHEIN entre os marketplaces, status
verde/amarelo/vermelho com solução em cada integração/rede, importação
monetária corrigida (19.90 e 19,90 = R$ 19,90; formato brasileiro ou
internacional selecionável), financeiro sem duplicar em reimportação,
comissão estimada do catálogo separada da confirmada, ROI geral, comparador
pelo total com frete e fila persistente no banco com recuperação após
reinício e horários America/Fortaleza. Integração automática só com
credenciais/aprovação oficiais; sem isso, link e compartilhamento manuais.

## Importação pelo link 2.2.4
Em Minhas ofertas, colar link oficial Mercado Livre (`meli.la` ou
`mercadolivre.com.br`) preenche automaticamente produto, descrição,
categoria, preço, preço antigo, foto, disponibilidade e ID externo, sem
senha do marketplace e preservando o link de afiliado original. A comissão
do afiliado não é publicada na página/API pública do produto; quando a fonte
não informa o percentual, o campo fica para conferência com o valor mostrado
no app de afiliados, sem inventar comissão.

Correção 2.2.2: quando o link curto cai em página sem ID do anúncio na URL
final, a importação também lê ID, título, preço, preço antigo, categoria e
avaliação do estado público embutido na página e mescla com a API. O botão
Salvar tenta importar de novo se título/preço estiverem vazios e aponta o
campo exato que faltou, sem bloquear com mensagem genérica.

Correção 2.2.4: título importado não guarda o preço no nome; quando a página
social traz o preço atual no título (ex.: "- R$ 289,99") e o preço cheio no
campo de preço, o atual fica em verde e o cheio vira preço antigo riscado.
A oferta já salva das panelas Brinox é corrigida na abertura do sistema
(atual R$ 289,99, antigo R$ 899,99), sem duplicar nem apagar cliques.


## Sem duplicar oferta 2.2.5

Salvar o mesmo link de afiliado (ou o mesmo ID externo no mesmo marketplace)
atualiza a oferta existente em vez de criar outra igual na vitrine. Na
abertura, duplicadas antigas são mescladas em uma só, transferindo cliques,
alertas e publicações para a oferta que fica.


## Chat com Rafael 2.2.6

Botão flutuante **💬 CHAT COM RAFAEL** e item no menu para o vendedor
conversar com o Rafael: solicitar, pedir mudança na própria conta, anexar
foto/print (+ 📎) e receber resposta na hora (divulgação, importar pelo
link, comissão, uso do sistema). Tema individual claro ele faz só na conta
de quem pediu; erro/bug é reparo automático sem autorização, com aviso ao
administrador; mudança de formulário/programação/coisa diferente aguarda
autorização do administrador Renilson, que vê e responde as conversas em
**💬 Conversas dos vendedores**.

## Marketplaces automáticos oficiais 2.3.0
Menu **🛒 Marketplaces automáticos**: Shopee Affiliate Open API (GraphQL
assinado SHA-256: productOfferV2, generateShortLink, conversionReport),
AliExpress Affiliate API, Amazon PA-API 5, Awin Publisher API e Hotmart
API (OAuth), cada um com as credenciais oficiais do próprio afiliado
guardadas cifradas (Fernet) só no servidor e nunca devolvidas ao
navegador. Teste de conexão real, importação de produtos/comissões,
filtros (palavra-chave, categoria, preço, desconto, comissão),
duplicados atualizados sem duplicar, ofertas que somem da Shopee em
sincronização completa marcadas expiradas, seleção/divulgação das
melhores ofertas com texto de IA e identificação de link de afiliado,
agendamento nas redes já existentes, dashboard de comissões
pendentes/aprovadas/recebidas/canceladas, histórico de sincronização e
erros, e sincronização automática a cada 30 minutos no servidor
(plano gratuito dorme e roda ao acordar; sempre ligado exige produção
paga). Mercado Livre e Magazine Luiza são **manuais honestos**: não têm
API pública de afiliado, então o link oficial é gerado no app/painel e
colado/importado na Central — nada de conexão, venda ou comissão
simulada. Sem aprovação/credencial oficial, status amarelo/vermelho
com a solução escrita.


## Sem tarja 2.3.1
Tarja amarela EM CONSTRUÇÃO retirada somente da Central de Ofertas; os demais sistemas mantêm a tarja.


## Plataformas integradas no painel 2.3.2
Faixa **🔗 Plataformas integradas** logo abaixo do botão COMEÇAR A GANHAR
DINHEIRO, com as logos de Mercado Livre, Shopee, Amazon, Magalu,
Americanas, SHEIN e AliExpress (modelo da foto do Renilson). Tocar numa
logo abre a integração daquela plataforma já no cartão dela, com o botão
de cadastro oficial: Shopee/Amazon/AliExpress/Mercado Livre/Magalu em
**Marketplaces automáticos** e Americanas (programa pela Awin) e SHEIN
(programa no app/site oficial) em **Marketplaces**. Nada é simulado:
conexão só com credencial/aprovação oficial.


## Logomarca Ideia Shop 2.3.3
Logomarca **Ideia Shop** enviada pelo Renilson inserida na tela de login,
no menu lateral, no topo do painel e na vitrine pública, servida em
`/logo-ideia-shop.jpg` (também favicon). Página oficial e cartão da pasta
IDEIA Sistemas exibem a mesma logomarca.


## Divulgar todos de uma vez 2.4.0
Botão **🚀 GERAR ANÚNCIOS DE TODOS E AGENDAR** no topo de Criar divulgação
(atalho 🚀 Divulgar TODOS no painel): gera o texto de anúncio de todos os
produtos ativos (dados reais + hashtags + identificação de link de afiliado)
e agenda em fila no canal escolhido, um a cada 15 min–3 h, começando agora
ou no horário marcado. Produto já na fila do mesmo canal não duplica;
excedente do limite de publicações/dia do plano vai para os dias seguintes.
Status honesto: agendada só com rede oficial conectada; senão aguardando
aprovação para compartilhar manualmente em Agendamentos.

## Botão IA na descrição 2.4.1

Em Criar divulgação, logo acima do campo de descrição, o botão **🤖 IA — PREENCHER DESCRIÇÃO AUTOMATICAMENTE** gera o texto do produto e canal selecionados (preço real, marketplace, hashtags e identificação de link de afiliado) e preenche o campo na hora, editável, sem sair da tela.

## Bolinha do chat Rafael 2.4.2

Bolinha redonda flutuante 💬 **Rafael** com ponto verde de online, visível em todas as telas para vendedor e administrador (vendedor abre o chat; administrador abre as conversas dos vendedores). Clipe 📎 de anexo destacado no chat e atalhos que ensinam plataformas automáticas (Shopee/AliExpress/Amazon/Awin/Hotmart, credenciais cifradas, sincronização 30 min; Mercado Livre/Magalu pelo link) e divulgar todos + IA na descrição.

## Remover e republicar 2.8.8

Em **Criar divulgação → ✅ Enviados**, cada publicação Facebook/Instagram
com ID da Meta ganha **🗑️ Remover e republicar**. Facebook: apaga a
publicação antiga da Página via Graph API e só republica depois da
confirmação, com arte padrão atual e preço sincronizado, mostrando ID/link
novos; se apagar falhar, não republica para não duplicar. Instagram: a API
oficial não apaga mídia do feed — a tela mostra os dois caminhos honestos
(arquivar/apagar no app e confirmar, ou republicar já e arquivar a antiga
depois), sem fingir remoção. Histórico e log de remoção/republicação ficam
guardados; Enviado só com ID novo confirmado pela Meta.
