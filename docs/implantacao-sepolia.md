# Implantação em Sepolia — Meu Cartório

### Verificação de 3 de dezembro de 2026 (horário de São Paulo)

Os históricos do workflow na equipe e na fork indicavam zero execuções. Na consulta feita com um sandbox da demo pública, a API retornou `ativa: false`, `contrato: null` e as três variáveis de configuração ausentes. Nenhum endereço ou recibo público foi identificado nessa verificação.

Para conferir a configuração atual desta versão pelo navegador, abra [a consulta pública do Render](https://cartorio-digital-p2f1.onrender.com/api/publico/ancora). A consulta lê a configuração local. Para comprovar o deploy na Sepolia (chain ID 11155111), compare o endereço declarado com o do relatório e confira a transação no Etherscan. Uma resposta 404 indica que a rota ainda não está disponível naquela instância.

### Implantação e conferência

1. Crie uma carteira exclusiva de teste e obtenha ETH de Sepolia em um faucet. Não use uma carteira de patrimônio real.
2. Na fork ou repositório oficial, em Settings → Secrets and variables → Actions, crie os secrets `SEPOLIA_RPC_URL` (endpoint RPC Sepolia) e `ANCORA_PRIVATE_KEY` (chave privada da carteira de teste). Nunca envie a chave por chat, commit ou issue.
3. Após integrar este roteiro à main, abra Actions → Implantar contratos Sepolia → Run workflow, escolha main e informe SEPOLIA. O workflow roda os testes Foundry antes de publicar.
4. Abra o resumo da execução bem-sucedida para ver os endereços e links do Etherscan no navegador. Para guardar uma cópia, baixe o artefato `sepolia-implantacao` da execução. Ele lista os cinco endereços, as transações confirmadas e a ancoragem sintética. Confira que a execução terminou com sucesso; um relatório parcial não comprova a implantação completa.
5. Copie o link permanente da execução bem-sucedida para o README. Para habilitar a âncora da API no Render, configure `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` (a mesma carteira) e `ANCORA_CONTRATO` (endereço real de AncoraAuditoria, que aparece no relatório como `ANCORA_CONTRATO`) em Environment. O Render reinicia sozinho. Confira:
   - `GET /api/auditoria/ancora` com qualquer sandbox: `"ativa": true` e `"automatica": {"ligada": true, ...}`. Na tela de Auditoria, o cartão "Âncora pública" passa para "Configurada" e o botão "Ancorar hash agora" é liberado. O front não muda.
   - Rode uma jornada no tour (a da Sofia executa o quinhão no passo 23). Uns 15 a 30 segundos depois, a trilha mostra "Transação de ancoragem registrada", e `GET /api/auditoria/ancora` traz a ancoragem com o link do Etherscan. No Etherscan, o evento `Ancorado` mostra o mesmo hash e o rótulo `sb-…` do sandbox (o id do sandbox nunca vai para a rede).
   - Se nada aparecer, `automatica.ultima_falha` diz o motivo (nó fora do ar, saldo de ETH de teste, teto por hora atingido).
   A demo web continua espelhando o mercado localmente: só a trilha é ancorada.
6. Para a jornada completa do mercado em rede de teste, use o roteiro existente `contracts/demo/demo-rede-de-teste.sh` (ele cria outros contratos e executa operações aprovadas e bloqueadas). O deploy acima não comprova essa jornada completa.

**Validação local (03/12/2026):** este roteiro e a API foram executados contra uma rede local com o mesmo chainId da Sepolia (anvil `--chain-id 11155111`): os cinco contratos e as seis transações de configuração foram confirmados; com a API ligada nessa rede, as jornadas da Sofia e dos Moretti ancoraram a trilha sozinhas (hash na rede igual ao da trilha, transação confirmada, rótulo no lugar do id do sandbox), o botão manual também ancorou, as três jornadas do teste de navegador passaram sem erro e, com a rede desligada, a jornada inteira continuou funcionando. Isso não substitui a publicação na Sepolia, que gera os links públicos.

Alternativa local, com Foundry e jq instalados: configure as duas variáveis de ambiente em terminal seguro e execute `bash contracts/demo/implantar-sepolia.sh`. O relatório fica em `contracts/demo/sepolia-implantacao.md`. Não repita o deploy sem conferir o relatório e o saldo: cada execução bem-sucedida ou parcial pode consumir gás de teste.

### Recuperação da fila e comprovação pública

A execução do quinhão e a tarefa de ancoragem são gravadas na mesma transação SQLite. Os processos do servidor devem compartilhar o mesmo arquivo definido em `DATABASE_URL`. Para sobreviver à substituição do contêiner, esse arquivo precisa estar em um volume persistente. O blueprint de demonstração não provisiona esse volume.

A API busca tarefas ao iniciar e volta a consultar a fila após cada ciclo. Uma tarefa interrompida volta a ficar disponível após o prazo de reserva. Antes do envio automático, o servidor guarda a transação assinada e seu hash. Uma tentativa posterior pode consultar o recibo ou retransmitir os mesmos bytes. A reconciliação também verifica registros pendentes gerados por versões anteriores e pela rota manual. O resultado é anexado à trilha e aparece na tela de auditoria ao atualizar as verificações.

Na apresentação, confira o recibo no explorador, a rede Sepolia, o endereço do contrato e o evento emitido com o hash correspondente ao trecho da trilha. A inclusão no bloco documenta a ancoragem daquele trecho. A portabilidade e o resgate da demonstração web são registrados no sistema do cartório.
