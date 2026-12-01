# Backend — guia rápido (frente P1)

O backend é feito em Python, com FastAPI e SQLite. Tudo o que o enunciado pede do lado do servidor já funciona e está testado: são **219 testes, que rodam em cerca de 2 minutos**, e o roteiro da demo é executado inteiro pelos testes.

## Rodar

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                      # pytest + eth-account; sem httpx (ver docs/licencas.md)
pytest                                                   # todos os testes
uvicorn app.main:app --reload                            # http://localhost:8000/docs
```

## Mapa do código (ler nesta ordem)

| Arquivo | O que tem | Por que importa no pitch |
|---|---|---|
| `app/dominio/estados.py` | As 3 máquinas de estados **como dados** | "Se a transição não está na tabela, ela não existe." |
| `app/servicos/transicoes.py` | `transicionar()`: a ÚNICA porta de mudança de estado | Muda o estado e grava a auditoria na mesma transação |
| `app/servicos/auditoria.py` | Trilha encadeada por SHA-256 | Adulterou → `verificar()` acusa |
| `regras/A.yaml`, `regras/B.yaml`, `regras/exemplos/C.yaml` | As regras fictícias | País novo = arquivo novo |
| `app/motor/regras.py` | Esquema, vigência e combinação "a mais exigente" | Regras de conexão no topo do arquivo |
| `app/motor/parecer.py` | Função **pura**: regra + fatos → APROVA, NEGA, PEDE_DOCUMENTOS ou PENDENTE, com a fala da Lina | Explicável e fácil de testar |
| `app/motor/penalidade.py` | Penalidade e simulação das saídas | `8% × meses restantes / 24` |
| `app/servicos/cartorio.py` | Todas as ações: permissão → condição → transição | O coração do sistema |
| `app/servicos/invariantes.py` | Verificador **independente** das 11 invariantes (3 do mercado) | "Provamos que nada sai fora das regras" |
| `app/motor/mercado.py` | Regras de transferência e de preço do mercado secundário, **espelho dos contratos** | Mesmo código e mesmo motivo na rede e no cartório |
| `app/servicos/mercado.py` | Carteiras aprovadas, ofertas, propostas, liquidação e a ponte com a sucessão | "Na rede, uma carteira aprovada é um endereço com um sim ou um não" |
| `app/servicos/documentos.py` | Documentos fictícios assinados (Ed25519) | Autenticidade ≠ validade ≠ autorização |
| `app/servicos/seeds.py` | As duas famílias e a "gaveta" de documentos de cada persona | Os dados da demo |
| `app/api/rotas.py` | Rotas REST | O contrato com o front |
| `app/api/erros_http.py` | Modelo único de erro e tratadores (422, 404, 500…) | "Todo erro fala português e nunca mostra stack trace" |
| `app/servicos/roteiro.py` | As jornadas da demo como dados (`GET /api/demo/roteiro`) | O tour guiado e o vídeo saem daqui |
| `app/servicos/sandboxes.py` | Limite por IP e limpeza dos sandboxes | Demo pública que aguenta a banca |
| `app/servicos/ancora.py` + `../contracts/` | Âncora opcional na Sepolia | "A trilha pode ser provada fora do nosso servidor" |
| `tests/cliente.py` | Cliente de testes ASGI sem dependências | Evita o `httpx` (certifi é MPL-2.0) |
| `app/db.py` | SQLite com `BEGIN IMMEDIATE` e gatilhos na trilha | Como a concorrência é resolvida |

## Decisões que valem pontos (para defender na banca)

- **Concorrência:** toda escrita abre a transação já com o lock de escrita (`BEGIN IMMEDIATE`). Por isso duas execuções nunca leem o mesmo estado antigo. Além disso:
  - índice único em `execucao.quinhao_id`;
  - chave de idempotência por pedido;
  - trava otimista (`lock_versao`).
- **Defesa em profundidade:** antes de executar, `condicoes_execucao()` refaz as 9 checagens (a última é a das regras de transferência do mercado), mesmo que o estado já seja PRONTO.
- **Recusas também vão para a trilha** (`recusado:<acao>`), sem dado pessoal: dizem quem tentou, o quê e qual regra barrou.
- **O sistema não decide disputa:** para decidir uma contestação, o analista precisa citar um documento externo (fictício).
- **Inatividade nunca transfere nada:** ela só abre um alerta de prova de vida. E a prova de vida revoga qualquer caso em andamento.
- **Privacidade:** a página pública "sou beneficiário" responde sempre a mesma coisa. Já o portal só mostra valores depois que a identidade é verificada.

## Contrato com o front (P2)

Cabeçalhos em toda chamada: `X-Sandbox` (vem de `POST /api/demo/sandbox`) e `X-Persona` (chave da pessoa: `sofia`, `ana`, `eduardo`…). A documentação interativa fica em `/docs`.

| Tela | Rotas |
|---|---|
| Início da demo | `GET /api/demo/roteiro`, `POST /api/demo/sandbox`, `GET /api/demo/personas`, `GET /api/demo/relogio`, `POST /api/demo/relogio/avancar`, `POST /api/demo/relogio/voltar` |
| Minha sucessão (titular) | `GET /api/titular/sucessao`, `POST /api/titular/instrucoes`, `POST /api/titular/prova-de-vida` |
| Comunicar falecimento | `POST /api/eventos`, `POST /api/casos/{id}/documentos` |
| Caixa de entrada | `GET /api/caixa-de-entrada` |
| Assessor (busca ativa) | `GET /api/assessor/fila`, `POST /api/quinhoes/{id}/contatos`, `POST /api/sistema/busca-ativa` |
| Portal do beneficiário | `POST /api/acesso`, `GET /api/quinhoes/{id}`, `POST .../identidade`, `POST .../documentos`, `GET .../simulacao`, `POST .../escolha` |
| Guardião | `GET /api/casos/{id}`, `POST /api/casos/{id}/confirmacoes`, `POST /api/casos/{id}/recusas` |
| Analista | `GET /api/analista/fila`, `POST /api/quinhoes/{id}/revisao`, `POST /api/contestacoes/{id}/decisao`, `POST /api/casos/{id}/arquivamento` |
| Executor | `GET /api/executor/fila` (com a lista de condições), `POST /api/quinhoes/{id}/executar` + `Idempotency-Key` |
| Mercado secundário | `GET /api/mercado`, `GET /api/mercado/carteiras`, `GET /api/mercado/minha-carteira`, `GET /api/mercado/ofertas/{id}`, `GET /api/mercado/simulacao`, `POST /api/mercado/verificar`, `POST /api/mercado/transferencias`, `POST /api/mercado/ofertas`, `POST /api/mercado/ofertas/{id}/propostas`, `POST /api/mercado/propostas/{id}/aceite`, `POST /api/mercado/propostas/{id}/liquidacao`, `POST .../cancelamento`, `POST /api/mercado/carteiras/{endereco}/aprovacao` (analista), `GET /api/mercado/codigos` |
| Trilha | `GET /api/auditoria`, `GET /api/auditoria/verificar`, `GET /api/auditoria/invariantes`, `POST /api/demo/simular-adulteracao`, `GET /api/auditoria/ancora`, `POST /api/auditoria/ancorar` |
| Regras | `GET /api/regras`, `GET /api/regras/exemplo-C`, `POST /api/regras` (analista), `POST /api/motor/simular` |
| Diagrama | `GET /api/maquinas` (as máquinas em JSON) |

### Detalhes do contrato

- **Instrução por beneficiário:** cada item de `indicacoes` em `POST /api/titular/instrucoes` aceita `observacao` (até 500 caracteres). Ela aparece no histórico do titular (`GET /api/titular/sucessao`) e, para o beneficiário ou o representante, em `GET /api/quinhoes/{id}` → `instrucao_do_titular`, **só depois da identidade verificada**. O texto nunca entra na trilha; só o hash da instrução o cobre.
- **Canais de aviso (e-mail, SMS, WhatsApp):** cada indicação aceita `canais` (padrão `["email", "sms"]`). O aviso discreto, e o reenvio do código na busca ativa, saem pelos canais que o **titular** cadastrou, para o beneficiário ou para o representante do menor. Nos seeds, a Sofia recebe por WhatsApp e e-mail. A caixa simulada (`GET /api/caixa-de-entrada`) mostra o `canal` de cada mensagem.

- **Guardião discorda do evento:** `POST /api/casos/{id}/recusas {motivo}`. Cada guardião se manifesta uma vez (confirma **ou** discorda). A recusa vai para a trilha (sem o motivo, que só o analista vê na fila), avisa os analistas e torna a revisão humana **obrigatória** em todos os quinhões, mesmo em A. Se as recusas tornarem impossível chegar a k confirmações, o caso vai para `ANALISE_HUMANA`: nada é executado, e o analista arquiva com `POST /api/casos/{id}/arquivamento {justificativa, documento_externo}` (caso `ARQUIVADO`) ou o titular prova que está vivo (caso `REVOGADO`). `GET /api/analista/fila` traz `recusas` e `impasses`; `GET /api/casos/{id}` traz `recusas` e `minha_manifestacao`.

- **Busca ativa:** quinhão `NOTIFICADO` há mais de `localizacao_dias` (7, em `regras/estrutura.yaml`) sem uso do código entra em `GET /api/assessor/fila`, com os dados de contato (do representante, se o beneficiário for menor). Roda dentro de `sincronizar()` (chamado ao avançar o relógio, escolher e executar) e na rota `POST /api/sistema/busca-ativa`. O assessor registra cada tentativa em `POST /api/quinhoes/{id}/contatos {canal, resultado, nota?}`; a trilha guarda canal e resultado, nunca a nota. `localizado` reenvia o código e conclui a busca; usar o código ou sair de `NOTIFICADO` também a conclui.

- **Mercado secundário (ponte com o D-9):** veja `../docs/mercado-secundario.md`.
  - **Carteiras.** Cada persona cliente tem uma carteira com endereço pseudônimo. `GET /api/demo/personas` traz `carteira: {endereco, aprovada}`. Titulares e a investidora Inês começam aprovados. O Otto nunca fez cadastro. Os beneficiários entram na lista quando o cartório verifica a identidade deles; o menor nunca entra.
  - **Sucessão.** O evento bloqueia a carteira do titular. A prova de vida e o arquivamento desbloqueiam e cancelam as ofertas.
  - **Venda.** Ao escolher `venda_secundario` (`POST /api/quinhoes/{id}/escolha`), o cartório cria a oferta do quinhão: `GET /api/quinhoes/{id}` → `oferta_no_mercado`, com `faixa` (piso, tela, referência) e `historico` de propostas. Quem compra propõe (`POST /api/mercado/ofertas/{id}/propostas {preco_por_cota_usd}`) e o beneficiário aceita (`POST /api/mercado/propostas/{id}/aceite`). A liquidação acontece na execução do quinhão (`POST /api/quinhoes/{id}/executar`), e os `detalhes` trazem o preço, o spread, a tarifa, o líquido e o comprador. Sem proposta aceita, a execução fica bloqueada com o motivo; o beneficiário pode mudar a escolha enquanto nada foi executado.
  - **Outras saídas.** A portabilidade move as cotas para a carteira aprovada do beneficiário; a custódia, para o custodiante; o resgate queima as cotas e paga em dólar de teste. Em todas, `detalhes.movimento` traz os endereços e a referência do quinhão.
  - **Bloqueios.** São 422 `regra_violada` com `codigo_bloqueio` (o mesmo número do contrato), `regra: "mercado:<nome>"` e a mensagem em português com o próximo passo. A lista completa está em `GET /api/mercado/codigos`.
  - **Simulador.** `GET /api/quinhoes/{id}/simulacao` mostra a venda pela referência (meio da faixa). Sofia: resgate US$ 28.490,00 × venda US$ 28.947,50. Chiara: resgate US$ 5.910,00 × venda US$ 5.888,42.
- **Âncora na Sepolia (opcional):** contrato `AncoraAuditoria` em `contracts/` (Solidity + testes Foundry; veja `contracts/README.md`). `GET /api/auditoria/ancora` mostra o estado e as ancoragens; `POST /api/auditoria/ancorar` (persona `auditoria` ou analista) publica o último hash da trilha. Só liga com `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` e `ANCORA_CONTRATO`; sem elas, responde "âncora desativada". Só assina se o nó for da Sepolia (chainId 11155111), recusa trilha adulterada e nunca expõe a chave. O RPC usa a biblioteca padrão; a assinatura usa `eth-account` (MIT), em `requirements-ancora.txt`.
- **Roteiro da demo:** `GET /api/demo/roteiro` devolve três jornadas como dados: `sofia` (caminho feliz com a venda no mercado secundário, bloqueios de carteira e de preço, adulteração), `moretti` (menor, v3 bloqueada, contestação) e `extras` (alarme falso, guardiões que discordam, Jurisdição C ao vivo). Cada passo traz `persona`, `persona_nome`, `metodo`, `rota`, `corpo` (com os documentos fictícios reais), `cabecalhos`, `espera` (status e campos), `guardar` (o que capturar para os passos seguintes, como o código da mensagem) e, nos momentos-chave, uma `fala` para o vídeo. O front monta o tour guiado a partir disso. `tests/test_roteiro.py` executa todos os passos pela API, então o roteiro nunca fica desatualizado.
- **Relógio da demo:** `GET /api/demo/relogio` devolve `agora_utc`, `agora_brasilia` (UTC−3) e `adiantado_em_dias`. `POST /api/demo/relogio/avancar {dias}` pula prazos; `POST /api/demo/relogio/voltar` zera o avanço e fica na trilha. A trilha nunca anda para trás: se algo já foi registrado com o relógio adiantado (por exemplo, um quinhão que virou `PRONTO`), o relógio volta só até esse registro e a resposta explica. Para recomeçar do zero, crie um sandbox novo.

### Demo pública: limite e limpeza

| Variável | Padrão | Efeito |
|---|---|---|
| `SANDBOX_LIMITE_POR_HORA` | `20` | Máximo de `POST /api/demo/sandbox` por IP por hora (429 `limite_excedido` acima disso) |
| `SANDBOX_TTL_HORAS` | `24` | Sandboxes mais velhos que isso são apagados no startup e em `POST /api/sistema/limpar-sandboxes` |
| `SANDBOX_SAL` | aleatório por processo | Sal do hash do IP. O IP em si nunca é guardado |
| `DEMO_MODE` | `1` | Com `1`, `POST /api/demo/simular-adulteracao` funciona (e fica marcado na trilha como simulação). Com qualquer outro valor, responde 403 |

O IP vem do último item de `X-Forwarded-For` (o que o proxy do Render viu). A trilha continua só-inserção: o gatilho só deixa apagar linhas de um sandbox inteiro marcado para retenção (`limpeza_autorizada`), e a marca é removida logo depois.

### Erros: um formato só

Toda resposta de erro tem o corpo `{"erro": codigo, "mensagem": texto em português, ...contexto}` (modelo `ErroOut`, em `app/api/erros_http.py`). Todas as rotas documentam no `/docs` as respostas 403, 404, 409 e 422.

| Status | `erro` | Quando |
|---|---|---|
| 403 | `permissao_negada` | A persona não pode fazer a ação |
| 404 | `nao_encontrado` | Pessoa, caso, quinhão, código ou rota inexistente |
| 405 | `metodo_nao_permitido` | Método HTTP errado na rota |
| 409 | `transicao_invalida`, `ja_executado` | A ação não existe no estado atual |
| 429 | `limite_excedido` | Muitas demos criadas pelo mesmo IP na última hora |
| 422 | `regra_violada` | Regra de negócio (vem com `regra`, às vezes `pendentes`) |
| 422 | `dados_invalidos` | Corpo ou cabeçalho fora do formato (vem com `campos`) |
| 500 | `erro_interno` | Falha inesperada: sem stack trace na resposta, com `referencia` para achar o erro no log |

`GET /api/demo/documentos` devolve a "gaveta" de documentos fictícios da persona: o front só precisa listar e enviar o JSON. O placar do reconhecimento facial é **simulado**: o front envia `placar_facial_simulado`, por exemplo com um controle deslizante.

## Deploy no Render (passo a passo)

O arquivo `render.yaml`, na raiz do repositório, já descreve o serviço: pasta `backend`, Python **3.13.5** fixado (o Render usa 3.14 por padrão em serviços novos), dependências com versão fixa e healthcheck em `/api/saude`.

1. No Render: **New → Blueprint**, conecte o GitHub e escolha este repositório e a branch que vai para a demo.
2. Confira o resumo (um serviço web, plano free) e clique em **Apply**. O primeiro build leva poucos minutos.
3. Abra `https://<nome>.onrender.com/docs` e crie um sandbox (`POST /api/demo/sandbox`). Se `/api/saude` responder `{"ok": true}`, está no ar.
4. **Cold start:** o plano free "dorme" depois de 15 minutos sem acesso, e o primeiro acesso leva cerca de 1 minuto. Durante a avaliação (05 a 07/12), configure um ping gratuito (UptimeRobot, cron-job.org ou similar) em `GET /api/saude` a cada 10 minutos.
5. **Banco:** o SQLite do plano free é apagado a cada deploy ou reinício. Isso não atrapalha, porque cada visitante cria o próprio sandbox; um link de sandbox antigo só deixa de funcionar.
6. **Front (P2):** se o build gerar `frontend/dist`, o FastAPI o serve na raiz. Nesse caso, o `buildCommand` passa a ser algo como `pip install -r requirements.txt && cd ../frontend && npm ci && npm run build`.
7. **Âncora na Sepolia (opcional):** preencha `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` e `ANCORA_CONTRATO` em **Environment** no painel. Elas nunca vão para o repositório.

As variáveis da demo (`DEMO_MODE`, `SANDBOX_*`) já vêm no `render.yaml`; `SANDBOX_SAL` é gerado pelo Render.

## Próximos passos sugeridos

1. Subir no Render pelo Blueprint (seção acima).
2. Combinar com o P2 o formato das telas usando o `/docs`.
3. Implantar o contrato na Sepolia e configurar as 3 variáveis (`contracts/README.md`).
