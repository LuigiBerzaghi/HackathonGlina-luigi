# Como testar o mercado secundário (ponte com o D-9)

Este passo a passo vale para qualquer pessoa do time. Os passos 1 a 3 levam uns 10 minutos; o 4 e o 5 são opcionais. Tudo é FICTÍCIO e só roda em rede de teste.

**O que estamos provando, nas palavras do D-9:**
1. Um titular só transfere se as **duas carteiras** estiverem na lista de aprovados e se as regras permitirem.
2. A **cotação de tela**, o **spread** da estrutura e a **penalidade de saída antecipada** aparecem no preço, e o motivo para vender em vez de resgatar fica explicado.
3. Cada regra **bloqueia** o que deve bloquear e **permite** o que deve permitir, com testes automatizados.
4. **Nenhum dado pessoal vai para a rede:** uma carteira aprovada é só um endereço com um sim ou um não.

## 0. Preparar (uma vez)

Os comandos abaixo estão primeiro para o **Windows (PowerShell)**, que é o que a maior parte do time usa. Em Linux ou Mac, use o bloco "Linux/Mac".

> **Atenção no Windows:** não copie comandos de Linux como `source`, `export`, `VAR=valor comando` ou `curl … | bash`. O PowerShell não os reconhece.

### 0.1 Baixar o código

```powershell
git clone https://github.com/dugrossi/HackathonGlina.git
cd HackathonGlina
git checkout main
git pull
```

O repositório oficial do time é **dugrossi/HackathonGlina**, branch **main** (é o que vai para o Render). Se você já tinha clonado, basta `git checkout main` e `git pull`. Se ainda tem um clone antigo de um fork, troque a origem com `git remote set-url origin https://github.com/dugrossi/HackathonGlina.git`. A API fica na **raiz** do repositório: não existe mais `cd backend`.

### 0.2 Python e dependências (Windows, PowerShell)

```powershell
python --version                        # precisa ser 3.11 ou mais novo; se não achar, use "py" no lugar de "python"
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass   # só se o próximo comando der erro de "scripts desabilitados"
.\.venv\Scripts\Activate.ps1              # o terminal passa a mostrar (.venv) no começo da linha
python -m pip install -r requirements-dev.txt
```

Linux/Mac:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

### 0.3 Foundry: só para os passos 1 e 5 (Windows, PowerShell)

```powershell
Invoke-WebRequest https://github.com/foundry-rs/foundry/releases/download/stable/foundry_stable_win32_amd64.zip -OutFile $env:TEMP\foundry.zip
Expand-Archive $env:TEMP\foundry.zip -DestinationPath $HOME\.foundry\bin -Force
$env:Path += ";$HOME\.foundry\bin"                     # vale para este terminal
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\.foundry\bin", "User")   # deixa fixo para os próximos
forge --version                                         # tem que mostrar a versão
```

Linux/Mac:

```bash
curl -L https://foundry.paradigm.xyz | bash && foundryup
```

## 1. Testes dos contratos (Foundry), cerca de 1 minuto

```powershell
cd contracts
forge test
cd ..
```

**Esperado:** `90 tests passed, 0 failed`. As dependências (OpenZeppelin e forge-std) já estão em `contracts/lib`, então não precisa de `forge install`. Na primeira vez, o forge baixa o compilador Solidity 0.8.24 sozinho.

Para ver uma parte de cada vez (dentro da pasta `contracts`):

| Comando | O que mostra |
|---|---|
| `forge test --match-contract RegistroCarteiras -vv` | Só o gestor mexe na lista, e cada carteira é 1 bit no storage (`test_na_rede_cada_carteira_e_so_um_sim_ou_um_nao`) |
| `forge test --match-contract CotaLinaTest -vv` | Cada regra tem um teste `R1…R8` que **permite** e um que **bloqueia**, com o código e o motivo. Inclui o "Faltam 12 dias…" |
| `forge test --match-test exemplo_numerico -vvv` | A venda da Sofia na rede: ela recebe US$ 28.947,50; resgatando, receberia US$ 28.490 |
| `forge test --match-contract InvariantesTest` | Ações aleatórias (~7.700 chamadas por invariante): ninguém fora da lista movimenta, nada se cria nem some, cada quinhão executa uma vez |
| `forge test --gas-report` | Custo de gás de cada função |

## 2. Testes do backend (pytest), cerca de 2 minutos

Na raiz do repositório, com o `(.venv)` ativo:

```powershell
python -m pytest tests/test_mercado_regras.py tests/test_mercado_secundario.py tests/test_mercado_api.py tests/test_mercado_paridade.py -v
```

**Esperado:** tudo `PASSED`.

| Arquivo | O que prova |
|---|---|
| `test_mercado_regras.py` | Cada regra permite e bloqueia; só a analista mexe na lista; a trilha e a lista pública não têm nome nem país; a consulta e a transferência real concordam em 120 passos aleatórios |
| `test_mercado_secundario.py` | A regra de preço (Sofia +US$ 457,50; Chiara −US$ 21,58); a venda do quinhão de ponta a ponta; prova de vida cancelando a oferta; menor que não vende; cada quinhão movendo cotas uma vez só |
| `test_mercado_api.py` | O mesmo, pela API |
| `test_mercado_paridade.py` | Lê os arquivos `.sol` e confere que o backend usa os mesmos códigos, motivos, ordem de regras e números dos contratos |

Para rodar a suíte inteira, com as invariantes do mercado nas sequências aleatórias: `python -m pytest` (296 testes).

## 3. Testar na mão pela API (Swagger)

Suba a API, na raiz do repositório, com o `(.venv)` ativo.

Windows (PowerShell):

```powershell
$env:SANDBOX_LIMITE_POR_HORA = "1000"
python -m uvicorn app.main:app --reload
```

Linux/Mac:

```bash
SANDBOX_LIMITE_POR_HORA=1000 python -m uvicorn app.main:app --reload
```

Deixe esse terminal aberto.

Abra http://localhost:8000/docs no navegador. Em cada chamada, clique em **Try it out**, preencha os cabeçalhos `X-Sandbox` (o id do passo a) e `X-Persona` (quem está agindo) e clique em **Execute**.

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

Com a API do passo 3 rodando, abra **outro** terminal na raiz do repositório e ative o ambiente (`.\.venv\Scripts\Activate.ps1`):

```powershell
python api_tester.py --only mercado          # só o mercado (~80 checagens)
python api_tester.py --include-destructive   # tudo (649 checagens)
```

**Esperado:** `0 FALHAS`. O relatório sai em `report.md`.

O bloco `mercado` conta a história completa:
1. Otto bloqueado; propostas abaixo do piso e acima da tela bloqueadas.
2. A Inês propõe US$ 9,75, a Sofia aceita, e o executor liquida.
3. A Sofia recebe US$ 28.947,50, e a Inês herda a carência.
4. O mercado comum entre clientes funciona, com histórico e cancelamentos.

Depois da demo no Render, troque a URL: `--base-url https://<demo>.onrender.com`.

## 5. Ver na blockchain (opcional; o Loui faz na Sepolia)

**Local, sem gastar nada.** Você vai usar dois terminais do PowerShell.

Terminal 1: suba o nó de teste local e deixe a janela aberta.

```powershell
anvil
```

Terminal 2: na pasta do repositório, rode o roteiro. O script é `bash`, mas dá para chamá-lo direto do PowerShell com o `bash` que vem junto com o Git, sem abrir o Git Bash.

```powershell
cd contracts
$env:RPC_URL = "http://127.0.0.1:8545"
$env:CHAVE_GESTOR = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
& "C:\Program Files\Git\bin\bash.exe" demo/demo-rede-de-teste.sh
```

Se aparecer "não encontra o caminho", o Git está instalado em outra pasta. Rode `where.exe git` e use o mesmo caminho, trocando `cmd\git.exe` por `bin\bash.exe`.

Linux/Mac:

```bash
cd contracts
RPC_URL=http://127.0.0.1:8545 CHAVE_GESTOR=0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80 bash demo/demo-rede-de-teste.sh
```

A chave acima é a primeira conta padrão do anvil, só para teste local.

**Esperado:** 13 linhas ✅ e 9 linhas ⛔, cada bloqueio com o código e o motivo. No fim: `Sofia recebeu US$ 28.947,50`. O relatório fica em `contracts/demo/ultima-demo.md`.

**Na Sepolia:** use uma carteira **só de teste**, com cerca de 0,05 ETH de faucet. Troque `$env:RPC_URL` pelo nó da Sepolia e `$env:CHAVE_GESTOR` pela chave dessa carteira, e nunca a coloque num arquivo do repositório. Os links do Etherscan saem no relatório e vão para o README.

## Se algo falhar

| Mensagem | O que fazer |
|---|---|
| `O termo 'source' / 'export' / 'curl' não é reconhecido` | É comando de Linux. Use a versão PowerShell do passo |
| `a execução de scripts foi desabilitada neste sistema` (ao ativar o `.venv`) | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, depois ative de novo |
| `python` não é reconhecido / abre a Microsoft Store | Use `py` no lugar de `python`, ou instale o Python em python.org marcando "Add python.exe to PATH" |
| `uvicorn` ou `pytest` não é reconhecido | Use `python -m uvicorn …` e `python -m pytest …`, com o `(.venv)` ativo |
| `bash.exe` não encontrado (passo 5) | `where.exe git` mostra onde o Git está; use `…\Git\bin\bash.exe` dessa pasta |
| `forge` / `anvil` não é reconhecido | Feche e abra o terminal (ou rode de novo a linha `$env:Path += …` do passo 0.3) |
| `No such file or directory` com `backend/` | A API foi para a raiz: rode os comandos na pasta principal do repositório, sem `cd backend` |
| `429 limite_excedido` no testador | Suba a API com `SANDBOX_LIMITE_POR_HORA` = 1000 (passo 3) |
| Erro de banco depois de atualizar o código | Apague o `cartorio.db` antigo (o esquema mudou) |
| Um teste vermelho | Mande no grupo o nome do teste e as últimas 20 linhas da saída |

A explicação completa (regras, regra econômica, privacidade e gás) está em [`docs/mercado-secundario.md`](mercado-secundario.md).
