# Auditoria do front — correções

Alterações restritas a frontend/. A auditoria de 02/12 foi feita sobre a main do upstream; a branch front-end já continha a correção de beneficiários, representante legal, observações e canais.

- Código XX-XXXX; botão de copiar para o formulário; mercado com ofertas, propostas, aceites, cancelamentos, liquidação comum e movimentos; operações de carteira, simulação e códigos de bloqueio; Cora via YAML; prova de vida com caso ativo; equipe selecionada automaticamente no sandbox; parecer legível, discordâncias, detalhes da execução, seleção de casos, idioma, mobile, Marco, roteiro navegável (progresso de telas abertas, não execução), confirmação de revogação, navegação com histórico, formulário de discordância, trilha filtrada, busca ativa e máquinas de estados.
- Expiração: o front exibe expira_em quando a API fornecer; se ausente, informa que a data não foi enviada. Trata HTTP 410 criando outro ambiente e não repetindo operações. A API nesta branch ainda não envia expira_em nem bloqueia por TTL; nenhuma garantia de expiração pelo servidor é possível só com o front.
- Autenticação: sandbox sem login, X-Persona é simulação. Cadastro local não é segurança de produção. Em produção, código de uso único, identidade verificada e autorização no servidor. A adulteração é exposta só no sandbox e depende de DEMO_MODE no servidor. Não use dados reais.
- Contestação: usa /meus-casos e quinhões disponíveis; depende do backend para listar partes de versões anteriores, prazo individual de terceiros e protocolo do caso ativo do titular. Exibe o número do caso quando protocolo não fornecido.
- Testar todas as jornadas no navegador com API real, incluindo Cora, venda, custódia, falsos alarmes e contraste. O roteiro navega, mas não executa ações automaticamente.

Regressão expandida com respostas simuladas da API: código de 7 caracteres, propostas, prova de vida, parecer e execução, Cora, roteiro, máquinas e perfis. Não substitui teste integrado das jornadas.
