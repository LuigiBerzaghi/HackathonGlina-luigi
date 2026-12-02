# Revisão do portal — 02/12/2026

- Beneficiários: formulário dinâmico inicializado com instrução vigente, percentuais em duas casas decimais, remoção e adição, representante obrigatório para menores, observações e canais preservados. A API continua validando a regra e auditando as versões.
- Navegação: início distinto do catálogo no sandbox; rodapé e acessibilidade revistos.
- Prazos: a página inicial e a ajuda mostram só os prazos das regras fictícias (contestação de 15 dias em Aurora, 30 em Bruma e 45 em Cora; busca ativa depois de 7 dias sem resposta). As estimativas antigas por etapa ("22 a 52 dias") saíram em 03/12: não tinham fonte.
- Cadastro local: e-mail de teste, senha com PBKDF2/SHA-256 e salt, vínculo a uma persona existente. Armazenamento no localStorage do navegador; sessão por sandbox. Não é autenticação de servidor, não cria nova pessoa na base nem verifica identidade. O backend permanece demonstrativo e usa X-Persona; não utilizar dados reais. A banca pode acessar sem cadastro: "Experimentar agora" na página inicial ou as contas de teste prontas na tela de acesso. Não há recuperação de senha nem e-mail real.
- Testes: node frontend/tests/startup.mjs (DOM/API simulados). Também testar visualmente contraste, ampliação, cadastro/sair/entrar e salvar instrução com Luca/Marco no navegador com backend.

A regressão inclui cadastro/login, senha incorreta, papel incorreto e duplicidade. O teste Node usa WebCrypto real; na revisão remota a lógica foi executada com provedor criptográfico simulado. Sessões antigas sem cadastro local retornam ao portal.
