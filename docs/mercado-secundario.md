# Mercado secundário: a ponte com o desafio D-9

Tudo aqui é FICTÍCIO e roda só em **rede de teste**. Nada disto é recomendação financeira.

O nível Difícil do D-6 pede "portabilidade da posição e resgate com penalidade ligados ao mercado secundário do desafio 9". O D-9 descreve esse mercado assim: um mercado fechado às carteiras que passaram pelo cadastro, em que **um titular só transfere se as duas carteiras estiverem na lista de aprovados e se as regras permitirem**, com uma regra de preço que junta **cotação de tela, spread da estrutura e penalidade de saída antecipada**, testes que provam que **cada regra bloqueia o que deve e permite o que deve**, e **nenhum dado pessoal na rede: uma carteira aprovada é um endereço com um sim ou um não**.

Este documento mostra como fizemos cada parte.

## Onde está cada coisa

| Parte | Rede de teste (Solidity, Foundry) | Cartório (Python, FastAPI) |
|---|---|---|
| Lista de aprovados (endereço → sim/não) | `contracts/src/RegistroCarteiras.sol` | `Carteira.aprovada`, `servicos/mercado.py` |
| Cota que só se move pelas regras | `contracts/src/CotaLina.sol` (ERC-20 permissionado, inspirado no ERC-3643) | `mercado.mover_cotas` |
| Dólar tokenizado de teste | `contracts/src/DolarTeste.sol` | `Carteira.centavos`, `mercado.mover_dolares` |
| Oferta, proposta, aceite e liquidação | `contracts/src/MercadoSecundario.sol` | `mercado.ofertar/propor/aceitar/liquidar` |
| Códigos e motivos em português | `contracts/src/Bloqueios.sol` | `motor/mercado.py` (o mesmo texto) |
| Testes | `contracts/test/*.t.sol` (90 testes, com fuzz e invariantes) | `tests/test_mercado_*.py` e `test_invariantes.py` |

O backend é o **espelho** dos contratos para a demo sem carteira: mesmos códigos, mesma ordem de checagem, mesmos motivos e mesmos parâmetros. O teste `tests/test_mercado_paridade.py` lê os arquivos `.sol` e falha se um lado mudar sem o outro.

## A ligação com o cartório

1. **Identidade verificada → carteira aprovada.** Quando o cartório verifica a identidade de um beneficiário adulto, o endereço dele entra na lista (um "sim"). A carteira de um menor nunca entra: ele só recebe em custódia.
2. **Evento comunicado → carteira do titular bloqueada.** A partir daí, as cotas do titular só se movem pelo cartório. Uma venda "por fora" é bloqueada com o código 4.
3. **Prova de vida ou arquivamento → desbloqueio.** As ofertas de sucessão do caso são canceladas e as cotas reservadas voltam ao saldo livre.
4. **Escolha "vender no secundário" → oferta do cartório.** O cartório põe à venda o quinhão, a partir da carteira bloqueada do titular. Quem recebe o dinheiro é a carteira aprovada do beneficiário (ou o custodiante, se ele for menor). Assim a regra de Bruma, que veda receber cotas na carteira própria, continua valendo.
5. **Execução do quinhão = movimento na carteira.** Cada saída vira um movimento, com a referência do quinhão (um hash) usada uma única vez:

| Saída | Movimento |
|---|---|
| Portabilidade própria | Cotas da carteira do titular para a carteira aprovada do beneficiário (que herda a carência) |
| Portabilidade a custodiante e custódia do menor | Cotas para a carteira do custodiante habilitado |
| Resgate | Cotas queimadas; o fundo paga em dólar de teste na carteira do beneficiário |
| Venda no secundário | Liquidação da proposta aceita: cotas para quem compra, dólares para o beneficiário e para a estrutura |

A venda só liquida quando o executor executa o quinhão, ou seja, depois do parecer APROVA, da revisão e do prazo de contestação. Antes disso, nem quem compra nem o beneficiário conseguem liquidar (código 28).

## As regras de transferência

Toda movimentação de cotas, inclusive as do mercado e do cartório, passa por estas regras, nesta ordem. O primeiro bloqueio encontrado é o informado:

| # | Regra | Código | Exemplo de bloqueio |
|---|---|---|---|
| 1 | Quantidade maior que zero | 8 | transferir 0 cota |
| 2 | Contrato não pausado pelo gestor | 3 | gestor pausou as transferências |
| 3 | **Carteira de origem na lista de aprovados** | 1 | carteira desaprovada tenta enviar |
| 4 | **Carteira de destino na lista de aprovados** | 2 | o Otto, sem cadastro, tenta comprar |
| 5 | Nenhuma das duas bloqueada por caso de sucessão (só o cartório movimenta a do titular) | 4 | o titular tenta vender por fora |
| 6 | Prazo mínimo de permanência (30 dias) desde a última entrada de cotas | 5 | "Faltam 12 dias do prazo mínimo de permanência…" |
| 7 | Saldo livre suficiente (o que está reservado em ofertas não conta) | 6 | vender a mesma cota duas vezes |
| 8 | Limite de concentração: nenhuma carteira comum passa de 10% das cotas | 7 | comprar acima do limite |

Na sucessão valem também: caso de sucessão aberto (código 10), referência do quinhão não vazia (11) e usada uma única vez (9).

No mercado valem também: preço entre o piso e a cotação de tela (20 e 21), cotação de tela publicada há menos de um dia (22), oferta e proposta no estado certo (23 e 24), comprador diferente de quem vende (25), dólares suficientes (26), venda que cubra spread e tarifa (27) e só as partes agindo (28).

Cada bloqueio volta com o código e um motivo em português que já diz o próximo passo, na rede (`Bloqueado(uint8 codigo, string motivo)`, no estilo do ERC-1404) e na API (`{"erro": "regra_violada", "codigo_bloqueio": 2, "mensagem": "…", "regra": "mercado:destinatario_nao_aprovado"}`). A consulta `verificarTransferencia` / `POST /api/mercado/verificar` diz antes se a transferência passaria.

**A carência não bloqueia a venda.** Ela viaja com as cotas: quem compra herda a data em que a carência acaba e, com ela, a penalidade que falta. É por isso que a penalidade entra no preço.

## A regra econômica

Valores em dólar por cota. Parâmetros iguais no `regras/estrutura.yaml` e nos contratos.

```
cotação de tela (T)      = US$ 10,00          publicada pelo oráculo
penalidade residual (p)  = 8% × carência que falta / 24 meses
piso                     = T × (1 − p)        o valor de resgate de hoje
teto                     = T                  a cotação de tela
referência               = (piso + teto) / 2  a penalidade evitada é dividida meio a meio
quem compra paga         = P × cotas
a estrutura recebe       = spread (1% de P × cotas) + tarifa (US$ 10,00)
quem vende recebe        = P × cotas − spread − tarifa
```

### Como cada componente aparece no preço

- **Cotação de tela:** é o teto. Ninguém paga mais do que a tela, então comprar no secundário nunca sai mais caro do que subscrever cotas novas.
- **Penalidade de saída antecipada:** define o piso. Abaixo do valor de resgate, quem vende prefere resgatar; e quem compra herda a carência, então um preço abaixo do piso seria arbitragem contra o vendedor. A faixa de preço é exatamente "a penalidade que ainda falta", e ela encolhe conforme a carência passa, até sumir.
- **Spread da estrutura:** é a receita da estrutura no secundário, descontada de quem vende, mais a tarifa fixa por liquidação.

### Exemplo numérico: a Sofia

A Sofia tem 3.000 cotas. Faltam 15 dos 24 meses de carência, então p = 8% × 15/24 = **5%**.

| | Valor |
|---|---|
| Piso (resgate de hoje) | US$ 10,00 × 95% = **US$ 9,50** |
| Teto (tela) | **US$ 10,00** |
| Referência (meio da faixa) | **US$ 9,75** |
| Inês paga | 3.000 × US$ 9,75 = **US$ 29.250,00** |
| Spread da estrutura (1%) | US$ 292,50 |
| Tarifa | US$ 10,00 |
| **Sofia recebe** | **US$ 28.947,50** |
| Se resgatasse hoje | 30.000 − 5% (1.500) − 10 = **US$ 28.490,00** |
| **Diferença** | **US$ 457,50 a mais vendendo** |
| A estrutura recebe | US$ 302,50, sem o fundo perder caixa |

O mesmo exemplo roda de ponta a ponta na rede de teste (`test_exemplo_numerico_da_sofia_de_ponta_a_ponta`), no backend (`test_venda_do_quinhao_da_sofia_de_ponta_a_ponta`), na API (`test_venda_do_quinhao_pela_api`) e no roteiro da demo.

### Quando vender perde para o resgate

Com o preço de referência, vender compensa quando **metade da penalidade que falta passa do spread** (p/2 ≳ 1%). Na prática, a venda ganha com **6 meses ou mais** de carência pela frente e perde com 5 ou menos.

| Beneficiário | Cotas | Carência que falta | p | Preço de referência | Venda líquida | Resgate líquido | Diferença |
|---|---|---|---|---|---|---|---|
| Sofia | 3.000 | 15 de 24 | 5% | US$ 9,75 | US$ 28.947,50 | US$ 28.490,00 | **+US$ 457,50** |
| Pedro | 2.000 | 15 de 24 | 5% | US$ 9,75 | US$ 19.295,00 | US$ 18.990,00 | **+US$ 305,00** |
| Chiara | 600 | 4 de 24 | 1,33% | US$ 9,93 | US$ 5.888,42 | US$ 5.910,00 | **−US$ 21,58** |
| Depois da carência | qualquer | 0 | 0% | US$ 10,00 | tela − 1% − tarifa | tela − tarifa | resgatar é melhor |

O simulador (`GET /api/quinhoes/{id}/simulacao`) mostra isso para cada beneficiário, com a conta escrita.

### Por que alguém prefere vender ali a resgatar

No resgate, o fundo devolve caixa antes do prazo. A penalidade existe para compensar quem fica pelo custo dessa liquidez antecipada. Na venda, o caixa vem de quem compra: o fundo não perde liquidez, então a estrutura cobra só o spread. Quem vende troca a penalidade cheia por metade dela mais o spread. Quem compra leva cotas abaixo da tela, em troca de herdar a carência que falta.

### Por que o secundário não drena a captação

- **A oferta só nasce de saídas.** Cada venda no secundário é uma saída que não virou resgate: o dinheiro fica no fundo. Uma venda substitui um resgate seguido de uma subscrição nova, sem o fundo pagar a liquidez.
- **O desconto tem limite e acaba.** O deságio nunca passa da penalidade que falta e diminui com o tempo. Depois da carência, o preço é a tela, o mesmo de uma cota nova.
- **Prazo mínimo de permanência.** Quem compra só revende depois de 30 dias, o que evita usar o secundário como balcão paralelo de distribuição.
- **Limite de concentração.** Nenhuma carteira comum passa de 10% das cotas.
- **A estrutura ganha nos dois caminhos.** Spread e tarifa no secundário, taxa normal na subscrição.

## Numeração dos códigos de bloqueio

Os códigos de `Bloqueios.sol` (e de `app/motor/mercado.py`) ficam em dois blocos:

| Faixa | O que cobre |
|---|---|
| **1 a 11** | Regras de transferência de cotas: carteira não aprovada, mercado pausado, sucessão, permanência, saldo, concentração, quantidade e referência de sucessão |
| **20 a 28** | Regras do mercado secundário: preço fora da faixa, cotação desatualizada, oferta ou proposta indisponível, mesma carteira, saldo em dólares, valor menor que os custos e "só as partes" |

Os números de **12 a 19 não são usados**: o salto separa os dois grupos e deixa espaço para novas regras de cada bloco. Os valores são parte do contrato (o teste de paridade os confere), então não se renumera. `GET /api/mercado/codigos` devolve os 20 códigos existentes.

## Limites para ofertar cotas (tela do Mercado)

Antes de publicar uma oferta, a tela mostra o intervalo permitido naquele momento e só deixa enviar uma quantidade dentro dele:

- **Máximo:** as cotas livres da carteira (total menos as já reservadas em outras ofertas).
- **Mínimo:** a menor quantidade em que o valor da venda, mesmo no **menor preço da faixa (o piso)**, ainda cobre o spread e a tarifa. Com os parâmetros da demo (spread de 1% e tarifa de US$ 10,00), o mínimo é 2 cotas. Com 1 cota, qualquer proposta seria recusada com o código 27 (valor menor que os custos).
- Sem oferta possível (carteira não aprovada, em sucessão, permanência não cumprida ou sem cotas livres), o campo e o botão ficam desabilitados e a tela explica o motivo.

A regra também vale no back end e no contrato: `POST /api/mercado/ofertas` (e `MercadoSecundario.ofertar`) recusa com o código **27** uma oferta comum abaixo do mínimo, antes de reservar qualquer cota, e a resposta traz `minimo_cotas`. `GET /api/mercado/minha-carteira` informa o mínimo atual em `oferta_minima_cotas` (zero significa que não existe quantidade economicamente viável). A oferta de sucessão (`ofertarPorSucessao`) não tem esse mínimo: o quinhão tem o tamanho que tem, e a recusa continua na proposta.

## Nenhum dado pessoal na rede

- **Na rede ficam** endereços, sim/não da lista, saldos, datas de carência e de entrada, e uma referência por quinhão (`bytes32`, o hash de `sandbox:quinhao:id`).
- **Fora da rede ficam** nome, país, documentos, biometria, parecer e os motivos. Isso fica no cartório, com acesso controlado.
- O teste `test_na_rede_cada_carteira_e_so_um_sim_ou_um_nao` lê o storage do `RegistroCarteiras` e mostra que cada carteira é um bit (0 ou 1).
- **A jurisdição não vai para a rede:** país de residência é dado pessoal. O motor de jurisdições decide fora da rede (o parecer), e a rede só recebe a referência do quinhão. Por isso, diferente do ERC-3643, o `RegistroCarteiras` não guarda código de país.
- Na trilha do cartório, a aprovação registra só `{endereco, aprovada, motivo}`, e o motivo é um código curto. A API recusa texto livre, como um nome ou um número de documento.

## Papéis e segregação (AccessControl da OpenZeppelin)

| Papel | Contrato | Na demo |
|---|---|---|
| `GESTOR_ROLE` | Lista, cota e mercado: aprova e desaprova, pausa e muda parâmetros dentro de limites | Analista (Ana) |
| `CARTORIO_ROLE` | Cota e mercado: bloqueia o titular, oferta, liquida e executa o quinhão | Executor (Eduardo), na execução |
| `ORACULO_ROLE` | Mercado: publica a cotação de tela | Fixa no YAML |
| `EMISSOR_ROLE` | Cota e dólar: emite | Seeds |
| `MERCADO_ROLE` | Cota: reserva e liquida o que o mercado manda | O contrato do mercado |

O cartório não mexe na lista, e o gestor não executa sucessão. Os parâmetros têm travas que nem o gestor passa: spread até 5%, tarifa até US$ 100, penalidade até 20%, permanência até 180 dias e concentração entre 1% e 100%. Cada mudança emite um evento com o valor anterior e o novo.

## Testes: cada regra bloqueia e permite

- **Foundry, 90 testes** (`cd contracts && forge test`):
  - a **Interface de Sucessão** (`ISucessao`, [`interface-sucessao.md`](interface-sucessao.md)): uma sucessão inteira chamando só a interface, o anúncio pelo ERC-165 e nenhum atalho de permissão;
  - por regra, um teste que permite e um que bloqueia, conferindo o código e o motivo;
  - o exemplo numérico de ponta a ponta;
  - **fuzz**:
    - consulta e execução sempre concordam;
    - qualquer preço fora da faixa é bloqueado;
    - a liquidação conserva valor;
    - comprar e resgatar na hora nunca dá lucro;
  - **teste de invariantes** com um ator que faz ações aleatórias (128 rodadas × 60 ações, ~7.700 chamadas por invariante). Ele confere que ninguém fora da lista movimenta, que o titular em sucessão só se move pelo cartório, que cada quinhão executa uma vez, que o preço fica sempre na faixa, que a concentração é respeitada, que tudo se conserva e que as reservas ficam cobertas.
- **Backend:**
  - `test_mercado_regras.py`: cada regra, permite e bloqueia, mais consulta e execução em 120 passos aleatórios;
  - `test_mercado_secundario.py`: a ponte com o cartório e a regra de preço;
  - `test_mercado_api.py`: a API;
  - `test_mercado_paridade.py`: o backend igual ao Solidity;
  - `test_invariantes.py`: as invariantes 9 a 11 conferidas depois de cada ação aleatória, com o mercado incluído.

## Custo de gás (forge test --gas-report)

| Operação | Gás (mediana) | Gás (máximo) |
|---|---|---|
| Aprovar uma carteira | 26.413 | 47.775 |
| Transferir cotas (8 regras conferidas) | 44.248 | 126.888 |
| Consultar se uma transferência passa | 8.430 | 30.619 |
| Ofertar | 46.131 | 187.896 |
| Ofertar um quinhão (cartório) | 45.556 | 257.161 |
| Propor | 39.618 | 215.857 |
| Aceitar | 27.096 | 95.107 |
| Liquidar (cotas e dois pagamentos) | 32.239 | 244.347 |
| Implantar os 4 contratos | 8,6 milhões no total | |

As medianas baixas são das chamadas bloqueadas nos testes de fuzz, que param na primeira regra. Uma liquidação completa custa perto de 245 mil de gás: na Sepolia, isso é uma fração de centavo em ETH de teste.

## Ver na rede de teste

```bash
cd contracts
export RPC_URL="https://..."     # nó da Sepolia
export CHAVE_GESTOR="0x..."      # carteira SÓ de teste, com ETH de faucet
bash demo/demo-rede-de-teste.sh
```

O roteiro implanta os 4 contratos e conta a história da Sofia: 13 operações aprovadas e 9 bloqueadas. As bloqueadas são enviadas com gás fixo para ficarem no explorador como "Fail", com o motivo em português. O relatório com os links do Etherscan sai em `contracts/demo/ultima-demo.md`. Um exemplo da saída, rodado num nó local (anvil), está em [`contracts/demo/exemplo-saida-anvil.md`](../contracts/demo/exemplo-saida-anvil.md).

## Limites conhecidos

- A cotação de tela é fixa na demo (o "oráculo" é o YAML). No contrato, ela é publicada pelo papel de oráculo e vence em 1 dia.
- No backend, a carência conta em meses inteiros. No contrato, conta em segundos (24 meses de 30 dias). A diferença é de centavos, e os testes conferem os dois lados nos mesmos pontos.
- O backend não chama os contratos a cada operação. A demo pública roda sem carteira, e o roteiro da rede de teste mostra as mesmas regras na Sepolia.
- Não implementamos a prova de reservas do D-9 (nível Difícil do D-9), que fica fora do escopo da ponte pedida pelo D-6.
