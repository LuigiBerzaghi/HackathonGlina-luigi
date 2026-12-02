# Revisão do portal — 02/12/2026

- Beneficiários: formulário dinâmico inicializado com instrução vigente, percentuais em duas casas decimais, remoção e adição, representante obrigatório para menores, observações e canais preservados. A API continua validando a regra e auditando as versões.
- Navegação: início distinto do catálogo no sandbox; rodapé e acessibilidade revistos.
- Prazos: 1–2 dias comunicação, 2–7 confirmações, 3–10 análise, 15/30 contestação, 1–3 execução, total indicativo 22–52 dias corridos. Apenas a contestação é prazo normativo dos cenários A/B, e busca ativa após sete dias é configuração da estrutura. Demais prazos são metas estimadas não baseadas em estatísticas reais; casos complexos podem exceder.
- Cadastro local: e-mail de teste, senha com PBKDF2/SHA-256 e salt, vínculo a uma persona existente. Armazenamento no localStorage do navegador; sessão por sandbox. Não é autenticação de servidor, não cria nova pessoa na base nem verifica identidade. O backend permanece demonstrativo e usa X-Persona; não utilizar dados reais. A banca pode acessar o sandbox diretamente, sem cadastro. Não há recuperação de senha nem e-mail real.
- Testes: node frontend/tests/startup.mjs (DOM/API simulados). Também testar visualmente contraste, ampliação, cadastro/sair/entrar e salvar instrução com Luca/Marco no navegador com backend.

A regressão inclui cadastro/login, senha incorreta, papel incorreto e duplicidade. O teste Node usa WebCrypto real; na revisão remota a lógica foi executada com provedor criptográfico simulado. Sessões antigas sem cadastro local retornam ao portal.
