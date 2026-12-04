# Implantação em Sepolia — Meu Cartório

A rede Sepolia (chain ID 11155111) é uma rede de teste Ethereum. A publicação ainda não foi executada. Endereços só podem ser divulgados depois de transações confirmadas.

1. Crie uma carteira exclusiva de teste e obtenha ETH de Sepolia em um faucet. Não use uma carteira de patrimônio real.
2. Na fork ou repositório oficial, em Settings → Secrets and variables → Actions, crie os secrets `SEPOLIA_RPC_URL` (endpoint RPC Sepolia) e `ANCORA_PRIVATE_KEY` (chave privada da carteira de teste). Nunca envie a chave por chat, commit ou issue.
3. Após integrar este roteiro à main, abra Actions → Implantar contratos Sepolia → Run workflow, escolha main e informe SEPOLIA. O workflow roda os testes Foundry antes de publicar.
4. Baixe o artefato `sepolia-implantacao` da execução. Ele lista os cinco endereços, as transações confirmadas e a ancoragem sintética. Confira que a execução terminou com sucesso; um relatório parcial não comprova a implantação completa.
5. Inclua os links públicos no README. Para habilitar a âncora da API no Render, configure `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` (a mesma carteira) e `ANCORA_CONTRATO` (endereço real de AncoraAuditoria, que aparece no relatório como `ANCORA_CONTRATO`) em Environment. O Render reinicia sozinho. Confira:
   - `GET /api/auditoria/ancora` com qualquer sandbox: `"ativa": true` e `"automatica": {"ligada": true, ...}`. Na tela de Auditoria, o cartão "Âncora pública" passa para "Ativa" e o botão "Ancorar hash agora" é liberado. O front não muda.
   - Rode uma jornada no tour (a da Sofia executa o quinhão no passo 23). Uns 15 a 30 segundos depois, a trilha mostra "Hash da trilha ancorado na rede de teste", e `GET /api/auditoria/ancora` traz a ancoragem com o link do Etherscan. No Etherscan, o evento `Ancorado` mostra o mesmo hash e o rótulo `sb-…` do sandbox (o id do sandbox nunca vai para a rede).
   - Se nada aparecer, `automatica.ultima_falha` diz o motivo (nó fora do ar, saldo de ETH de teste, teto por hora atingido).
   A demo web continua espelhando o mercado localmente: só a trilha é ancorada.
6. Para a jornada completa do mercado em rede de teste, use o roteiro existente `contracts/demo/demo-rede-de-teste.sh` (ele cria outros contratos e executa operações aprovadas e bloqueadas). O deploy acima não comprova essa jornada completa.

**Validação local (03/12/2026):** este roteiro e a API foram executados contra uma rede local com o mesmo chainId da Sepolia (anvil `--chain-id 11155111`): os cinco contratos e as seis transações de configuração foram confirmados; com a API ligada nessa rede, as jornadas da Sofia e dos Moretti ancoraram a trilha sozinhas (hash na rede igual ao da trilha, transação confirmada, rótulo no lugar do id do sandbox), o botão manual também ancorou, as três jornadas do teste de navegador passaram sem erro e, com a rede desligada, a jornada inteira continuou funcionando. Isso não substitui a publicação na Sepolia, que gera os links públicos.

Alternativa local, com Foundry e jq instalados: configure as duas variáveis de ambiente em terminal seguro e execute `bash contracts/demo/implantar-sepolia.sh`. O relatório fica em `contracts/demo/sepolia-implantacao.md`. Não repita o deploy sem conferir o relatório e o saldo: cada execução bem-sucedida ou parcial pode consumir gás de teste.
