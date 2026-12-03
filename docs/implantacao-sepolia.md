# Implantação em Sepolia — Meu Cartório

A rede Sepolia (chain ID 11155111) é uma rede de teste Ethereum. A publicação ainda não foi executada. Endereços só podem ser divulgados depois de transações confirmadas.

1. Crie uma carteira exclusiva de teste e obtenha ETH de Sepolia em um faucet. Não use uma carteira de patrimônio real.
2. Na fork ou repositório oficial, em Settings → Secrets and variables → Actions, crie os secrets `SEPOLIA_RPC_URL` (endpoint RPC Sepolia) e `ANCORA_PRIVATE_KEY` (chave privada da carteira de teste). Nunca envie a chave por chat, commit ou issue.
3. Após integrar este roteiro à main, abra Actions → Implantar contratos Sepolia → Run workflow, escolha main e informe SEPOLIA. O workflow roda os testes Foundry antes de publicar.
4. Baixe o artefato `sepolia-implantacao` da execução. Ele lista os cinco endereços, as transações confirmadas e a ancoragem sintética. Confira que a execução terminou com sucesso; um relatório parcial não comprova a implantação completa.
5. Inclua os links públicos no README. Para habilitar a âncora da API no Render, configure `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` (a mesma carteira) e `ANCORA_CONTRATO` (endereço real de AncoraAuditoria) em Environment. Faça o redeploy e confira GET /api/auditoria/ancora. A demo web continua espelhando o mercado localmente.
6. Para a jornada completa do mercado em rede de teste, use o roteiro existente `contracts/demo/demo-rede-de-teste.sh` (ele cria outros contratos e executa operações aprovadas e bloqueadas). O deploy acima não comprova essa jornada completa.

Alternativa local, com Foundry e jq instalados: configure as duas variáveis de ambiente em terminal seguro e execute `bash contracts/demo/implantar-sepolia.sh`. O relatório fica em `contracts/demo/sepolia-implantacao.md`. Não repita o deploy sem conferir o relatório e o saldo: cada execução bem-sucedida ou parcial pode consumir gás de teste.
