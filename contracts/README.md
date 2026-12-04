# Contratos na rede de teste (Sepolia)

Tudo é FICTÍCIO e só roda em **rede de teste**. Nenhum dado pessoal vai para a rede.

| Contrato | Para quê |
|---|---|
| `RegistroCarteiras.sol` | A lista de aprovados: cada carteira é um endereço com um **sim** ou um **não**, e mais nada. Só o `GESTOR_ROLE` mexe (AccessControl da OpenZeppelin). |
| `ISucessao.sol` | A **Interface de Sucessão**: as chamadas do cartório para a cota (abrir e encerrar a sucessão, transferir ou resgatar o quinhão). Qualquer cota permissionada que a implemente se liga ao cartório. Explicação em [`docs/interface-sucessao.md`](../docs/interface-sucessao.md). |
| `CotaLina.sol` | A cota tokenizada da Lina Global. É um ERC-20 permissionado, inspirado no ERC-3643: toda transferência confere as 8 regras abaixo. É a implementação de referência da `ISucessao` e a anuncia pelo ERC-165. |
| `DolarTeste.sol` | Dólar tokenizado de teste (2 casas), que só circula entre carteiras aprovadas. É a moeda do mercado. |
| `MercadoSecundario.sol` | Oferta → proposta → aceite → liquidação, com histórico. Inclui a regra de preço (cotação de tela, spread da estrutura e penalidade de saída antecipada) e as ofertas de sucessão feitas pelo cartório. |
| `Bloqueios.sol` | Os códigos de bloqueio e os motivos em português (estilo ERC-1404). O backend usa os mesmos (`app/motor/mercado.py`). |
| `AncoraAuditoria.sol` | Publica o hash da trilha de auditoria do cartório (âncora opcional). |

Explicação completa, com o exemplo numérico e os argumentos econômicos: [`docs/mercado-secundario.md`](../docs/mercado-secundario.md).

## Regras de toda transferência de cotas (CotaLina)

São checadas nesta ordem; o primeiro bloqueio é o informado, com código e motivo:

1. quantidade maior que zero (código 8);
2. contrato não pausado (3);
3. **carteira de origem aprovada** (1);
4. **carteira de destino aprovada** (2);
5. nenhuma das duas bloqueada por caso de sucessão (4);
6. prazo mínimo de permanência de 30 dias (5): "Faltam 12 dias do prazo mínimo de permanência…";
7. saldo livre (6): o que está reservado em ofertas não conta;
8. limite de concentração de 10% por carteira (7), com a infraestrutura isenta.

`verificarTransferencia(de, para, qtd)` e `explicarTransferencia` dizem antes se a transferência passaria. O erro é sempre `Bloqueado(uint8 codigo, string motivo)`.

## Testar (Foundry)

```bash
curl -L https://foundry.paradigm.xyz | bash && foundryup   # instala o forge
cd contracts
forge test                 # 90 testes
forge test --gas-report    # custo de gás por função
```

As dependências (OpenZeppelin 5.1.0 e forge-std 1.9.4, licença MIT) estão copiadas em `lib/`. Não precisa de `forge install` nem de `git submodule`.

| Arquivo | O que prova |
|---|---|
| `test/RegistroCarteiras.t.sol` | Só o gestor aprova; o cartório não mexe na lista; o storage guarda só um bit por carteira |
| `test/InterfaceSucessao.t.sol` | Uma sucessão inteira chamando só a interface (aprovar, abrir, transferir, resgatar, encerrar); eventos; ERC-165; ninguém sem o papel de cartório usa a interface |
| `test/CotaLina.t.sol` | Cada regra com um teste que **permite** e um que **bloqueia** (código e motivo); sucessão só pelo cartório, com as duas carteiras aprovadas e a referência usada uma vez; fuzz: a consulta e a execução sempre concordam |
| `test/MercadoSecundario.t.sol` | O exemplo da Sofia de ponta a ponta (US$ 28.947,50 contra US$ 28.490,00 no resgate); piso, teto e cotação vencida; quem pode aceitar, liquidar e cancelar; fuzz: conservação de valor, nenhuma arbitragem comprando e resgatando, preço fora da faixa sempre bloqueado |
| `test/Invariantes.t.sol` | Ações aleatórias (128 rodadas × 60): ninguém fora da lista movimenta; o titular em sucessão só se move pelo cartório; cada quinhão executa uma vez; o preço fica sempre na faixa; a concentração é respeitada; tudo se conserva; as reservas ficam cobertas |
| `test/AncoraAuditoria.t.sol` | Só o dono ancora; hash vazio é recusado |

## Ver as operações no explorador (Sepolia)

Use uma carteira **só de teste**, com ETH de faucet da Sepolia (cerca de 0,05 ETH basta). Nunca coloque a chave num arquivo do repositório.

```bash
export RPC_URL="https://..."          # nó da Sepolia
export CHAVE_GESTOR="0x..."           # chave da carteira de teste (só no seu terminal)
bash demo/demo-rede-de-teste.sh
```

O roteiro:
1. implanta os 4 contratos do mercado;
2. distribui gás de teste para as carteiras da demo (António, Sofia, Inês e Otto), cujas chaves são derivadas da sua;
3. conta a história da Sofia, com **13 operações aprovadas e 9 bloqueadas**.

As bloqueadas vão com gás fixo para aparecerem no Etherscan como "Fail", com o motivo em português no revert. O relatório com os links sai em `demo/ultima-demo.md`. A saída de um teste num nó local (anvil) está em `demo/exemplo-saida-anvil.md`. Para testar localmente antes, rode `anvil` em outro terminal e use `RPC_URL=http://127.0.0.1:8545` com a primeira chave que o anvil mostra.

## Âncora da trilha (opcional)

```bash
forge create src/AncoraAuditoria.sol:AncoraAuditoria \
  --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --broadcast
```

O comando mostra `Deployed to: 0x...`, que é o `ANCORA_CONTRATO`. No painel do Render (ou no terminal), defina `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` (a mesma conta que implantou) e `ANCORA_CONTRATO`.
- `POST /api/auditoria/ancorar` publica o último hash.
- Cada execução de quinhão também ancora a trilha sozinha, em segundo plano (`ANCORA_AUTOMATICA=0` desliga).
- O parâmetro `sandbox` do evento recebe um rótulo derivado (`sb-` + hash), nunca o id do sandbox, que dá acesso a ele.
- `GET /api/auditoria/ancora` mostra o histórico.

Sem as variáveis, as duas rotas respondem "âncora desativada".
