# IDEIA TECNOLOGIA — Central de Ofertas
Slogan: Todas as ofertas. Um só lugar.
Versão 1.2.0 — interface padrão linha PRO (modelo DJ ACABAMENTOS).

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
Rafael confere formato/dimensões/tamanho e o texto, sem fingir visão
externa da imagem. Tema individual por conta.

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
