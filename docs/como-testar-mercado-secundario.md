# Como testar o mercado secundário (ponte com o D-9)

Este passo a passo vale para qualquer pessoa do time. Os passos 1 a 3 levam uns 10 minutos; o 4 e o 5 são opcionais. Tudo é FICTÍCIO e só roda em rede de teste.

**O que estamos provando, nas palavras do D-9:**
1. Um titular só transfere se as **duas carteiras** estiverem na lista de aprovados e se as regras permitirem.
2. A **cotação de tela**, o **spread** da estrutura e a **penalidade de saída antecipada** aparecem no preço, e o motivo para vender em vez de resgatar fica explicado.
3. Cada regra **bloqueia** o que deve bloquear e **permite** o que deve permitir, com testes automatizados.
4. **Nenhum dado pessoal vai para a rede:** uma carteira aprovada é só um endereço com um sim ou um não.

## 0. Preparar (uma vez)

```bash
git clone https://github.com/LuigiBerzaghi/HackathonGlina-luigi.git
cd HackathonGlina-luigi
git checkout backend-cartorio && git pull
```

- **Python 3.13** (o 3.11 ou mais novo também serve):
  ```bash
  cd backend
  python -m venv .venv
  source .venv/bin/activate        # Windows: .venv\Scripts\activate
  pip install -r requirements-dev.txt
  ```
- **Foundry**, só para os passos 1 e 5:
  ```bash
  curl -L https://foundry.paradigm.xyz | bash && foundryup
  ```
  No Windows, rode isso no **WSL** ou no **Git Bash**.

## 1. Testes dos contratos (Foundry), cerca de 1 minuto

```bash
cd contracts
forge test
```

**Esperado:** `86 tests passed, 0 failed`. As dependências (OpenZeppelin e forge-std) já estão em `contracts/lib`, então não precisa de `forge install`.

Para ver uma parte de cada vez:

| Comando | O que mostra |
|---|---|
| `forge test --match-contract RegistroCarteiras -vv` | Só o gestor mexe na lista, e cada carteira é 1 bit no storage (`test_na_rede_cada_carteira_e_so_um_sim_ou_um_nao`) |
| `forge test --match-contract CotaLinaTest -vv` | Cada regra tem um teste `R1…R8` que **permite** e um que **bloqueia**, com o código e o motivo. Inclui o "Faltam 12 dias…" |
| `forge test --match-test exemplo_numerico -vvv` | A venda da Sofia na rede: ela recebe US$ 28.947,50; resgatando, receberia US$ 28.490 |
| `forge test --match-contract InvariantesTest` | Ações aleatórias (~7.700 chamadas por invariante): ninguém fora da lista movimenta, nada se cria nem some, cada quinhão executa uma vez |
| `forge test --gas-report` | Custo de gás de cada função |

## 2. Testes do backend (pytest), cerca de 2 minutos

```bash
cd backend
pytest tests/test_mercado_regras.py tests/test_mercado_secundario.py tests/test_mercado_api.py tests/test_mercado_paridade.py -v
```

**Esperado:** tudo `PASSED`.

| Arquivo | O que prova |
|---|---|
| `test_mercado_regras.py` | Cada regra permite e bloqueia; só a analista mexe na lista; a trilha e a lista pública não têm nome nem país; a consulta e a transferência real concordam em 120 passos aleatórios |
| `test_mercado_secundario.py` | A regra de preço (Sofia +US$ 457,50; Chiara −US$ 21,58); a venda do quinhão de ponta a ponta; prova de vida cancelando a oferta; menor que não vende; cada quinhão movendo cotas uma vez só |
| `test_mercado_api.py` | O mesmo, pela API |
| `test_mercado_paridade.py` | Lê os arquivos `.sol` e confere que o backend usa os mesmos códigos, motivos, ordem de regras e números dos contratos |

Para rodar a suíte inteira, com as invariantes do mercado nas sequências aleatórias: `pytest` (219 testes).

## 3. Testar na mão pela API (Swagger)

Suba a API:

```bash
cd backend
SANDBOX_LIMITE_POR_HORA=1000 uvicorn app.main:app --reload
```

No Windows (PowerShell): `$env:SANDBOX_LIMITE_POR_HORA=1000; uvicorn app.main:app --reload`.

Abra http://localhost:8000/docs. Em cada chamada, preencha os cabeçalhos `X-Sandbox` (o id do passo a) e `X-Persona` (quem está agindo).

| # | Chamada | Persona | Corpo | Esperado |
|---|---|---|---|---|
| a | `POST /api/demo/sandbox` | — | — | Guarde o `sandbox`. Em `personas`, anote o `carteira.endereco` da **ines**, do **otto** e do **antonio** |
| b | `GET /api/mercado/carteiras` | — | — | Só `endereco` e `aprovada`, sem nenhum nome |
| c | `GET /api/mercado/simulacao` (vendedor = endereço do antonio, cotas = 3000) | — | — | `preco_por_cota_usd` 9,75, `liquido_venda_usd` 28947,5, `resgate_hoje_usd` 28490 |
| d | `POST /api/mercado/verificar` | — | `{"de": "<ines>", "para": "<otto>", "cotas": 10}` | `permitida: false`, `codigo: 2` (destino fora da lista) |
| e | `POST /api/mercado/transferencias` | `ines` | `{"para": "<otto>", "cotas": 10}` | **422**, `codigo_bloqueio: 2` e o motivo com o "Próximo passo" |
| f | `POST /api/mercado/carteiras/<otto>/aprovacao` | `eduardo` | `{"aprovada": true, "motivo": "cadastro_concluido"}` | **403**: o executor não mexe na lista |
| g | o mesmo | `ana` | `{"aprovada": true, "motivo": "Otto passaporte 123"}` | **422**: o motivo não pode ter dado pessoal |
| h | o mesmo | `ana` | `{"aprovada": true, "motivo": "cadastro_concluido"}` | 200, `aprovada: true` |
| i | `POST /api/mercado/transferencias` | `ines` | `{"para": "<otto>", "cotas": 10}` | 200: agora as duas carteiras estão na lista |
| j | `POST /api/mercado/transferencias` | `otto` | `{"para": "<ines>", "cotas": 10}` | **422**, código 5, "Faltam 30 dias do prazo mínimo de permanência…" |
| k | `GET /api/mercado/codigos` | — | — | Os 20 códigos de bloqueio, iguais aos do contrato |

**A venda do quinhão da Sofia** passa pelo cartório inteiro (evento, guardiões, identidade, revisão), então é melhor rodar pelo roteiro:
- `GET /api/demo/roteiro` → jornada `sofia`, do passo 14 em diante (simulação, escolha, propostas, aceite e execução); os passos 1 a 13 levam o caso até lá. Cada passo já traz a persona, a rota e o corpo prontos.
- Ou use o passo 4 abaixo, que roda tudo sozinho.

## 4. Testador automático do Edu contra a API no ar (opcional)

Com a API do passo 3 rodando, em outro terminal:

```bash
cd backend
python api_tester.py --only mercado        # só o mercado (~80 checagens)
python api_tester.py --include-destructive # tudo (561 checagens)
```

**Esperado:** `0 FALHAS`. O relatório sai em `report.md`.

O bloco `mercado` conta a história completa:
1. Otto bloqueado; propostas abaixo do piso e acima da tela bloqueadas.
2. A Inês propõe US$ 9,75, a Sofia aceita, e o executor liquida.
3. A Sofia recebe US$ 28.947,50, e a Inês herda a carência.
4. O mercado comum entre clientes funciona, com histórico e cancelamentos.

Depois da demo no Render, troque a URL: `--base-url https://<demo>.onrender.com`.

## 5. Ver na blockchain (opcional; o Loui faz na Sepolia)

**Local, sem gastar nada**, com dois terminais:

```bash
anvil                                   # terminal 1: nó de teste local
cd contracts                            # terminal 2:
RPC_URL=http://127.0.0.1:8545 \
CHAVE_GESTOR=0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80 \
bash demo/demo-rede-de-teste.sh
```

A chave acima é a primeira conta padrão do anvil, só para teste local.

**Esperado:** 13 linhas ✅ e 9 linhas ⛔, cada bloqueio com o código e o motivo. No fim: `Sofia recebeu 2894750 centavos`. O relatório fica em `contracts/demo/ultima-demo.md`.

**Na Sepolia:** use uma carteira **só de teste**, com cerca de 0,05 ETH de faucet. Troque `RPC_URL` pelo nó da Sepolia e `CHAVE_GESTOR` pela chave dessa carteira, e nunca a coloque num arquivo do repositório. Os links do Etherscan saem no relatório e vão para o README.

## Se algo falhar

- **`forge: command not found`:** rode `foundryup` de novo e abra outro terminal.
- **`429 limite_excedido` no testador:** suba a API com `SANDBOX_LIMITE_POR_HORA=1000`.
- **Erro de banco depois de atualizar o código:** apague o `backend/cartorio.db` antigo, porque o esquema mudou.
- **Um teste vermelho:** mande no grupo o nome do teste e as últimas 20 linhas da saída.

A explicação completa (regras, regra econômica, privacidade e gás) está em [`docs/mercado-secundario.md`](mercado-secundario.md).
