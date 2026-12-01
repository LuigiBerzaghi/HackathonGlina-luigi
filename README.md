# Cartório Digital — sucessão de cotas tokenizadas entre jurisdições

> Hacklab Glina 2026 · Desafio D-6 (Cartório digital) · protótipo educacional · **Licença:** MIT
>
> 🔧 **PREENCHER — Demo:** `<link da demo no Render>` · 🔧 **PREENCHER — Vídeo pitch (até 3 min):** `<link do YouTube não listado>`

Um cartório digital para a estrutura fictícia **Lina Global**:
- o titular cadastra e altera beneficiários, com percentuais, instruções individuais e histórico;
- quando alguém comunica o falecimento, guardiões de confiança confirmam o evento (ou discordam dele);
- o beneficiário, mesmo quem não sabia de nada, é avisado com discrição pelos canais que o titular escolheu (e-mail, SMS, WhatsApp), localizado pelo assessor se não responder, prova quem é e recebe um **parecer explicado**;
- um motor de múltiplas jurisdições aplica a regra certa antes de qualquer portabilidade, resgate ou venda no mercado secundário;
- o **mercado secundário** (ponte com o D-9) é fechado às carteiras aprovadas: uma cota só se move se as duas carteiras estiverem na lista e as regras permitirem, e na rede uma carteira aprovada é só um endereço com um sim ou um não. Contratos em Solidity, testados com Foundry, e o mesmo comportamento espelhado no cartório.

Tudo fica numa trilha de auditoria à prova de adulteração, que pode ser ancorada numa rede de teste.

**Princípio:** nenhuma mudança acontece fora das regras ou sem registro. O sistema **nunca** transfere nada só porque o titular ficou inativo.

> **Aviso — tudo é FICTÍCIO.** Estrutura, famílias, pessoas, documentos, biometria e as Jurisdições A (Aurora), B (Bruma) e C (Cora) são inventados. As regras são hipóteses do laboratório e **não representam a lei de nenhum país real**. Não use para transferências reais nem para decisões sobre herança.

---

## Sumário

1. [Como testar a demo em 5 minutos](#como-testar-a-demo-em-5-minutos)
2. [Cenário fictício](#cenário-fictício)
3. [Motor de jurisdições](#motor-de-jurisdições)
4. [Portabilidade, resgate ou venda no secundário](#portabilidade-resgate-ou-venda-no-secundário)
5. [Estados, papéis e invariantes](#estados-papéis-e-invariantes)
6. [Comunicação e verificação](#comunicação-e-verificação)
7. [Trilha de auditoria e âncora na rede de teste](#trilha-de-auditoria-e-âncora-na-rede-de-teste)
8. [Arquitetura](#arquitetura)
9. [Como rodar localmente](#como-rodar-localmente)
10. [Testes](#testes)
11. [Requisito → rota → teste](#requisito--rota--teste)
12. [O que a tecnologia resolve e o que continua com a lei](#o-que-a-tecnologia-resolve-e-o-que-continua-com-a-lei)
13. [Limitações](#limitações)
14. [Dependências e licenças](#dependências-e-licenças)
15. [Declaração de uso de IA](#declaração-de-uso-de-ia)
16. [Equipe e créditos](#equipe-e-créditos)

---

## Como testar a demo em 5 minutos

Não precisa instalar nada nem criar conta. Ao abrir a demo, você recebe uma **cópia só sua** das duas famílias (sandbox por visitante). No topo, escolha **"Você está vendo como: …"** para trocar de persona.

1. **Família Almeida → persona Pedro:** comunique o falecimento de António (o atestado fictício já vem anexado).
2. **Personas Helena e Rui (guardiões):** confirmem o evento. Teste confirmar duas vezes como Helena: conta uma só.
3. **Persona Sofia:** abra a **Caixa de entrada simulada** (a mensagem chega por WhatsApp e e-mail, sem valores), use o código e envie identidade e selfie. O reconhecimento facial é simulado: force um placar baixo para ver a recusa explicada.
4. Leia o **parecer**: Bruma exige comprovante de residência fiscal e veda recebimento direto em carteira própria. Veja também o recado que o pai deixou para ela.
5. **Persona Ana (analista):** conclua a revisão, obrigatória em B.
6. **Persona Sofia:** compare portabilidade, resgate e venda no mercado secundário no simulador, e escolha **vender**.
7. **Mercado secundário:** como **Otto** (sem cadastro), tente comprar e veja o bloqueio; como **Inês**, proponha US$ 9,49 (abaixo do piso) e depois US$ 9,75; como **Sofia**, aceite.
8. Clique em **"Avançar o prazo"** (30 dias). **Persona Eduardo (executor):** execute (é a liquidação da venda) e tente clicar duas vezes.
9. Abra a **Trilha de auditoria** e clique em **"Verificar integridade"**.

Depois, repita com a **Família Moretti** (menor de idade e contestação) e abra a tela **Regras**, onde a Jurisdição C entra sem mudar código.

**Sem o front, pela API:** abra `/docs` na demo. `GET /api/demo/roteiro` lista os passos de três jornadas (Sofia, Moretti e extras), com persona, rota, corpo pronto e o resultado esperado. Um teste automático executa esse roteiro inteiro a cada mudança.

---

## Cenário fictício

A estrutura **Lina Global** fica na **Jurisdição A (Aurora)** e emite cotas tokenizadas a **US$ 10** cada, com **carência de 24 meses**. São valores didáticos inspirados nos parâmetros ilustrativos do catálogo do Hacklab. Todas as datas dos seeds são relativas ao dia em que a demo é aberta.

### Família Almeida — titular em A, filha em B (não sabia de nada)

António Almeida, 68, mora em Aurora: **5.000 cotas (US$ 50.000)**, aplicadas 9 meses antes.

| Versão | Quando | Beneficiários | Guardiões | Demonstra |
|---|---|---|---|---|
| v1 | há 9 meses | Marta 100% | Helena, Rui, Joana | Primeira indicação |
| v2 | há 6 meses | Sofia 50%, Pedro 50% | Helena, Rui, Joana | **Revogação** da indicação anterior |
| v3 (vigente) | há 3 meses | Sofia 60% (aviso por WhatsApp e e-mail, com recado do pai), Pedro 40% | Helena, Rui, **Beatriz** | **Guardiã substituída** (Joana → Beatriz) |

- **Alarme falso:** 95 dias sem acesso. O sistema só pede prova de vida; António responde do hospital e **nada é transferido**.
- **Guardiões que discordam:** se Beatriz e Rui disserem que ele está vivo, 2 de 3 fica impossível e o caso vai para análise humana. Nada é executado.
- **Evento real:** Pedro comunica o óbito; Helena e Rui confirmam. Pedro (A) pode receber direto. Sofia (B) é avisada pelos canais que o pai cadastrou e descobre que **Bruma veda recebimento direto em carteira própria**. Se ela não usar o código em 7 dias, o assessor Carlos recebe a busca ativa.

### Família Moretti — titular em B, filho menor em A, contestação

Giulia Moretti, 52, mora em Bruma: **2.000 cotas (US$ 20.000)**, aplicadas 20 meses antes. Luca, 16, mora em Aurora com o pai, Marco.

| Versão | Quando | Beneficiários | Guardiões | Demonstra |
|---|---|---|---|---|
| v1 | há 18 meses | Chiara (irmã) 100% | Paolo, Elena, Bianchi | Primeira indicação |
| v2 (vigente) | há 8 meses | Luca 70% (representante: Marco), Chiara 30% | Paolo, Elena, Bianchi | Inclui **menor de idade** |
| v3 (rejeitada) | depois do evento | Chiara 100% | — | Alteração depois do caso aberto é **bloqueada e registrada** |

- **Menor:** quem age é o representante (Marco), que também recebe os avisos. O quinhão vai para **custódia até os 18 anos**; resgate e venda são vedados.
- **Contestação:** Chiara contesta a v2 dentro do prazo. Pela regra de B, o **caso inteiro é suspenso** até um analista registrar a decisão citando um documento externo fictício. **O sistema não decide quem tem razão.**

---

## Motor de jurisdições

Para cada quinhão, o motor reúne as regras de até três jurisdições e, quando elas divergem, aplica a **mais exigente**.

**Regras de conexão (fictícias):**

1. Procedimento e validade da instrução → jurisdição da **estrutura** (A).
2. Prova do evento → jurisdição onde o **óbito foi registrado**, mais a da estrutura.
3. Capacidade e forma de receber (menor, recebimento direto) → jurisdição de **residência do beneficiário**.
4. Identidade e documentos do beneficiário → **estrutura + residência**. A jurisdição do óbito não entra aqui: por isso Luca, que mora em A, não precisa do comprovante fiscal de B.
5. Demais exigências em conflito → a mais exigente entre todas as envolvidas: mais confirmações, prazo maior, revisão humana se qualquer uma exigir.
6. Alcance da contestação → o mais amplo entre as jurisdições envolvidas.

**Tabela de regras:**

| Item | A — Aurora | B — Bruma | C — Cora |
|---|---|---|---|
| Documentos do evento | Atestado de óbito | Atestado + certidão de registro apostilada | Atestado + declaração de 2 testemunhas |
| Documentos do beneficiário | Identidade, vínculo | Identidade, vínculo, residência fiscal | Identidade, vínculo |
| Facial mínimo (simulado) | 0,85 | 0,90 | 0,90 |
| Confirmações de guardiões | 2 de 3, pessoas distintas | 2 de 3 | 3 de 3 |
| Revisão humana | Recomendada (dispensa com justificativa) | **Obrigatória sempre** | Recomendada; obrigatória acima de US$ 25.000 |
| Prazo de contestação | 15 dias | 30 dias | 45 dias |
| Recebimento direto | Permitido | **Vedado em carteira própria** (custodiante habilitado, resgate ou venda) | Permitido |
| Beneficiário menor | Representante; custódia até 18; resgate vedado | Custódia; revisão obrigatória; resgate vedado | Igual a A |
| Contestação suspende | Só o quinhão contestado | O caso inteiro | O caso inteiro |

Na demo, os prazos correm num relógio por sandbox: `POST /api/demo/relogio/avancar` pula dias, e `GET /api/demo/relogio` mostra a hora em UTC e em Brasília.

Cada jurisdição é um arquivo em `backend/regras/*.yaml`, versionado e com data de vigência. **Adicionar um país é adicionar um arquivo:** o motor não tem nenhum `if pais == "B"`. Este é o arquivo de Bruma:

```yaml
jurisdicao: B
nome: Bruma
versao: "2026.11.1"
vigente_desde: 2026-01-01
evento:
  documentos: [atestado_obito, certidao_registro_apostilada]
beneficiario:
  documentos: [identidade, vinculo, residencia_fiscal]
  facial_minimo: 0.90
confirmacoes: {necessarias: 2, de: 3}
revisao_humana: obrigatoria
prazo_contestacao_dias: 30
recebimento_direto: vedado
maioridade: 18
menor: {destino: custodia, resgate: vedado, revisao: obrigatoria, exige: [representante_legal]}
contestacao_suspende: caso
```

**Parecer de compliance.** Tem quatro resultados, na prioridade **NEGA > PEDE DOCUMENTOS > PENDENTE > APROVA**, e sempre cita o item da regra e as versões usadas. Exemplo da Sofia, resumido:

> **PEDE DOCUMENTOS** · regras A 2026.11.1 + B 2026.11.1
> Falta: comprovante de residência fiscal (`B·documentos`).
> Já cumprido: evento confirmado por 2 de 2 guardiões exigidos · identidade conferida (facial ≥ 0,90, `B`).
> Atenção: em Bruma você não pode receber as cotas na carteira pessoal (`B·recebimento_direto`).
> Próximo passo: enviar o comprovante → revisão do analista (`B·revisao_humana`) → prazo de contestação de 30 dias.

Uma regra fora de vigência não é aplicada, e o parecer diz qual versão valeu. Se um guardião discordou do evento, a revisão humana passa a ser obrigatória (fonte `recusa_guardiao`), mesmo em A.

---

## Portabilidade, resgate ou venda no secundário

```
resgate:        penalidade = 8% × (meses restantes de carência / 24)
                líquido    = bruto − penalidade − US$ 10 (tarifa fixa)
venda (D-9):    piso       = cotação de tela × (1 − penalidade que falta)   = valor de resgate de hoje
                teto       = cotação de tela (US$ 10,00)
                referência = (piso + teto) / 2      (quem vende e quem compra dividem a penalidade evitada)
                líquido    = preço × cotas − spread de 1% da estrutura − US$ 10   (quem compra herda a carência)
portabilidade:  sem penalidade; tarifa de US$ 10; o beneficiário herda a carência que falta
```

A penalidade cai em linha reta conforme a carência passa. Na **venda no mercado secundário** (ponte com o desafio D-9), o preço final é o da proposta que o beneficiário aceitar, sempre entre o piso e a cotação de tela; o simulador usa a referência. Vender compensa quando metade da penalidade que falta passa do spread (na prática, com 6 meses ou mais de carência pela frente). O simulador põe as saídas lado a lado e explica quando a venda ganha ou perde do resgate. Isso **não é recomendação financeira**.

| Beneficiário | Cotas | Bruto (US$) | Carência restante | Resgate líquido (US$) | Venda no secundário (US$) | Portabilidade |
|---|---|---|---|---|---|---|
| Sofia (60%) | 3.000 | 30.000 | 15/24 → 5% | 28.490 | **28.947,50** (+457,50) | Para custodiante habilitado, tarifa US$ 10 |
| Pedro (40%) | 2.000 | 20.000 | 15/24 → 5% | 18.990 | **19.295** (+305) | Para a carteira dele, tarifa US$ 10 |
| Chiara (30%) | 600 | 6.000 | 4/24 → 1,33% | **5.910** | 5.888,42 (−21,58) | Para custodiante, tarifa US$ 10 |
| Luca (70%, menor) | 1.400 | 14.000 | 4/24 | **Vedado** | **Vedada** | Obrigatória, para custódia |

Os valores são fictícios e a cota fica em US$ 10 na demo. **O valor é calculado na data da execução**, então pode diferir do simulado no dia da escolha. A escolha, a conta, a versão da fórmula, a autorização e a execução vão para a trilha.

### Mercado secundário fechado às carteiras aprovadas

Detalhes, exemplo numérico, custo de gás e como ver na Sepolia: [`docs/mercado-secundario.md`](docs/mercado-secundario.md). Passo a passo para o time testar: [`docs/como-testar-mercado-secundario.md`](docs/como-testar-mercado-secundario.md).

- **Lista de aprovados:** na rede, cada carteira é um endereço com um sim ou um não (`RegistroCarteiras.sol`). A carteira do beneficiário entra na lista quando o cartório verifica a identidade dele; a do menor nunca entra.
- **Regras de toda transferência**, na rede e no cartório, com o mesmo código e o mesmo motivo em português:
  - as duas carteiras aprovadas;
  - nenhuma bloqueada por caso de sucessão;
  - prazo mínimo de permanência de 30 dias;
  - saldo livre (o reservado em ofertas não conta);
  - limite de 10% por carteira;
  - pausa do gestor.
- **Fluxo:** oferta → proposta → aceite → liquidação, com histórico de propostas. Na sucessão, quem oferta é o cartório (a partir da carteira bloqueada do titular), quem aceita é o beneficiário, e quem liquida é o executor, na execução do quinhão.
- **Cada saída do cartório move cotas pelas mesmas regras:**
  - portabilidade para a carteira aprovada;
  - custódia para o custodiante;
  - resgate queima as cotas;
  - venda liquida a proposta aceita.

  A referência do quinhão (um hash) só pode ser usada uma vez.
- **Rotas:**
  - `GET /api/mercado`, `GET /api/mercado/carteiras` (a lista como a rede veria: endereço e sim/não), `GET /api/mercado/minha-carteira` e `GET /api/mercado/simulacao`;
  - `POST /api/mercado/verificar`, `POST /api/mercado/transferencias`, `POST /api/mercado/ofertas`, `…/propostas`, `…/aceite` e `…/liquidacao`;
  - `POST /api/mercado/carteiras/{endereco}/aprovacao` (gestão).

---

## Estados, papéis e invariantes

São três máquinas de estados separadas, escritas como **dados** (`backend/app/dominio/estados.py`; `GET /api/maquinas` devolve em JSON). Cada ação confere permissão e condições no servidor; depois, só a função `transicionar()` muda o estado, e ela grava a auditoria **na mesma transação**. Se a transição não está na tabela, ela não existe.

- **Instrução:** `RASCUNHO → VIGENTE → SUBSTITUIDA | REVOGADA`. Fica congelada quando um caso abre.
- **Caso:** `COMUNICADO → AGUARDANDO_CONFIRMACOES → EVENTO_CONFIRMADO → EM_PARTILHA → ENCERRADO`, mais `SUSPENSO` (contestação), `ANALISE_HUMANA` e `ARQUIVADO` (guardiões discordaram) e `REVOGADO` (prova de vida).
- **Quinhão:** `LOCALIZANDO → NOTIFICADO → EM_VERIFICACAO → EM_ANALISE → PRAZO_CONTESTACAO → PRONTO → EXECUTADO`, com desvios para `PEDE_DOCUMENTOS`, `EM_REVISAO`, `CONTESTADO`, `NEGADO` e `REVOGADO`.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> COMUNICADO
    COMUNICADO --> AGUARDANDO_CONFIRMACOES: documentos do evento aceitos
    AGUARDANDO_CONFIRMACOES --> EVENTO_CONFIRMADO: k guardiões confirmaram
    AGUARDANDO_CONFIRMACOES --> ANALISE_HUMANA: recusas tornam k impossível
    ANALISE_HUMANA --> ARQUIVADO: analista + documento externo
    EVENTO_CONFIRMADO --> EM_PARTILHA
    EM_PARTILHA --> SUSPENSO: contestação (alcance caso)
    SUSPENSO --> EM_PARTILHA: decisão registrada
    EM_PARTILHA --> ENCERRADO: todos os quinhões finalizados
    note right of COMUNICADO: prova de vida do titular leva a REVOGADO em qualquer estado ativo
```

```mermaid
stateDiagram-v2
    [*] --> LOCALIZANDO
    LOCALIZANDO --> NOTIFICADO: aviso pelos canais do titular
    NOTIFICADO --> EM_VERIFICACAO: identidade + facial simulado
    EM_VERIFICACAO --> EM_ANALISE
    EM_ANALISE --> PEDE_DOCUMENTOS
    PEDE_DOCUMENTOS --> EM_ANALISE: documento enviado
    EM_ANALISE --> EM_REVISAO: PENDENTE
    EM_REVISAO --> EM_ANALISE: concluir / dispensar
    EM_REVISAO --> NEGADO
    EM_ANALISE --> NEGADO: NEGA
    EM_ANALISE --> PRAZO_CONTESTACAO: APROVA
    PRAZO_CONTESTACAO --> PRONTO: prazo vencido + escolha feita
    PRONTO --> EXECUTADO
    PRAZO_CONTESTACAO --> CONTESTADO
    CONTESTADO --> EM_ANALISE: improcedente
    CONTESTADO --> NOTIFICADO: improcedente, identidade ainda não verificada
    CONTESTADO --> NEGADO: procedente
    EXECUTADO --> [*]
    note right of LOCALIZANDO: prova de vida leva a REVOGADO em qualquer estado não final
```

**Papéis:** titular, comunicante, guardião, beneficiário, representante legal (age pelo menor), analista, executor, assessor, auditor (só leitura) e sistema (relógio). Quem comunica não confirma; guardião não é beneficiário; analista ou executor ligado ao caso não atua nele; só o executor executa; menor nunca age sozinho.

**Invariantes — o que nunca pode acontecer** (verificador independente em `app/servicos/invariantes.py`; detalhes em [`docs/invariantes.md`](docs/invariantes.md)):

1. Nenhuma execução sem: evento confirmado por k guardiões distintos, parecer APROVA nas regras vigentes, revisão concluída quando obrigatória, prazo vencido sem contestação aberta e escolha registrada.
2. No máximo uma execução por quinhão.
3. Toda instrução vigente soma 100%, não repete beneficiário e é a única do titular.
4. O caso usa a instrução vigente no momento do evento; mudanças posteriores nunca entram.
5. Cada guardião se manifesta uma vez (confirma **ou** discorda), só guardiões da versão congelada e nunca quem comunicou.
6. Caso revogado ou arquivado nunca executa; revogação e execução simultâneas têm exatamente um vencedor.
7. Menor nunca recebe em carteira própria, resgata nem vende.
8. Toda mudança de estado está na trilha, e a cadeia de hash fecha.

---

## Comunicação e verificação

**Como a estrutura fica sabendo:** pelo formulário "Comunicar falecimento" (família, amigo, advogado) ou pelo assessor; os dois geram um protocolo. **Inatividade** só dispara prova de vida ao titular e aviso aos guardiões; nunca abre caso.

**Guardiões confirmam ou discordam.** Cada guardião se manifesta uma vez. Uma discordância vai para a trilha (sem o texto do motivo, que só o analista vê), avisa os analistas e torna a revisão humana obrigatória. Se as discordâncias impedirem matematicamente chegar a k confirmações, o caso para em `ANALISE_HUMANA`: o analista arquiva citando um documento externo, ou o titular prova que está vivo.

**Como o beneficiário é localizado:** pelos canais que o titular cadastrou para cada beneficiário (e-mail, SMS e/ou WhatsApp) ou, se for menor, para o representante. Na demo, as mensagens chegam numa caixa de entrada simulada. **Busca ativa:** se o código não for usado em 7 dias (`localizacao_dias` no YAML), o quinhão entra na fila do assessor, que registra cada tentativa de contato (na trilha vão só o canal e o resultado). Quando o assessor localiza a pessoa, o código é reenviado.

**A mensagem é discreta, sem valores:** *"Olá, Sofia. Aqui é a Lina, da estrutura Lina Global. Temos um assunto importante envolvendo uma pessoa da sua família. Por segurança, não damos detalhes por aqui. Acesse o portal com o código 3F-A21C ou fale com o assessor Carlos. Mensagem FICTÍCIA."*

**Portas de entrada:**
- código da mensagem;
- página "Acho que sou beneficiário", que **nunca confirma** se existe algo em nome de alguém, para impedir a descoberta do patrimônio alheio;
- assessor.

**Verificação:**
1. código de acesso;
2. documento fictício + reconhecimento facial **simulado** (mínimo por jurisdição);
3. prova de vínculo e os documentos que o parecer pedir.

Só depois disso o portal mostra o investimento e a instrução que o titular deixou para aquela pessoa.

**Três verificações que não se confundem:**

| Verificação | Pergunta | No sistema |
|---|---|---|
| Autenticidade do documento | É íntegro e veio do emissor? | Assinatura Ed25519 do emissor fictício + hash |
| Validade da regra | A regra é desta jurisdição, está vigente e cobre o caso? | Motor de jurisdições, com versão |
| Autorização da operação | As pessoas certas aprovaram e as condições foram cumpridas? | Máquina de estados + matriz de permissões |

Uma assinatura válida **não prova direito à herança**: um atestado autêntico não basta em Bruma, onde o caso não avança sem a certidão apostilada; e um documento autêntico, mas insuficiente, recebe PEDE DOCUMENTOS.

---

## Trilha de auditoria e âncora na rede de teste

Cada evento registra: caso, ator, papel, ação, instante, estado anterior e novo, versões das regras aplicadas e detalhe, mais `hash_anterior` e `hash` (SHA-256 encadeado). A tabela aceita **só inserção**: um gatilho recusa UPDATE e DELETE (a única exceção é a limpeza de um sandbox inteiro expirado). O botão **"Verificar integridade"** (`GET /api/auditoria/verificar`) recalcula a cadeia. As tentativas recusadas também entram (`recusado:<acao>`), como pede o OWASP.

**Dados pessoais ficam fora da trilha:** só IDs, códigos de ação, estados, versões e hashes. Nunca documentos, textos livres (motivos, notas, instruções individuais), IPs ou tokens (OWASP Logging Cheat Sheet).

**Âncora na Sepolia (opcional):** o contrato `AncoraAuditoria` ([`contracts/`](contracts/README.md)) emite `Ancorado(bytes32 hash, string sandbox)`. `POST /api/auditoria/ancorar` publica o último hash da trilha do sandbox. A âncora só liga com três variáveis de ambiente, só assina em rede de teste (chainId 11155111) e recusa trilha adulterada. Sem configuração, responde "âncora desativada". Nenhum dado pessoal vai para a rede.

---

## Arquitetura

- **Backend:** Python 3.13 + FastAPI + SQLAlchemy 2 + SQLite.
- **Regras:** YAML (PyYAML), validadas por esquema Pydantic.
- **Documentos fictícios:** assinatura Ed25519 com a biblioteca `cryptography`.
- **Âncora (opcional):** contrato Solidity testado com Foundry; assinatura com `eth-account` e RPC só com a biblioteca padrão.
- **Mercado secundário (rede de teste):** `RegistroCarteiras`, `CotaLina` (ERC-20 permissionado, inspirado no ERC-3643), `DolarTeste` e `MercadoSecundario`, com o AccessControl da OpenZeppelin 5.1 e testes Foundry (unitários, fuzz e invariantes). O backend espelha as mesmas regras (`app/motor/mercado.py`).
- **Frontend (P2):** React + Vite + TypeScript + Tailwind, servido pelo próprio FastAPI a partir de `frontend/dist`.
- **Deploy:** um único serviço web no Render (`render.yaml`, Python fixado, healthcheck `/api/saude`).

**Sandbox por visitante:** todas as tabelas têm `sandbox_id`, de modo que avaliadores simultâneos não interferem um no outro. Há limite de criação por IP por hora e limpeza dos sandboxes com mais de 24 horas.

**Concorrência:**
- toda escrita começa com `BEGIN IMMEDIATE`, o que serializa as transações;
- índice único em `execucao.quinhao_id`, em `confirmacao(caso, guardião)` e em `recusa(caso, guardião)`;
- trava otimista (`lock_versao`) nas linhas com estado;
- cabeçalho `Idempotency-Key` em `POST /api/quinhoes/{id}/executar`.

**Erros:** todo erro tem o corpo `{"erro", "mensagem", ...}` em português. 403, 404, 409 e 422 estão documentados em todas as rotas do `/docs`, e o 500 nunca mostra stack trace.

```
backend/app/dominio/     estados (como dados) e erros
backend/app/motor/       regras, parecer (função pura), penalidade e venda, mercado (espelho dos contratos)
backend/app/servicos/    cartorio (ações), mercado, transicoes, auditoria, invariantes, ancora, roteiro, sandboxes, seeds
backend/app/api/         rotas REST e modelo de erro
backend/regras/          A.yaml, B.yaml, estrutura.yaml, exemplos/C.yaml
backend/tests/           testes + cliente ASGI próprio
contracts/src/           AncoraAuditoria, RegistroCarteiras, CotaLina, DolarTeste, MercadoSecundario, Bloqueios
contracts/test/          testes Foundry (por regra, fuzz e invariantes)
contracts/demo/          roteiro na rede de teste com operações aprovadas e bloqueadas
docs/                    invariantes, o que resolve, mercado secundário, licenças
render.yaml              deploy
```

---

## Como rodar localmente

```bash
git clone <repositório> && cd <repositório>/backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # API em http://localhost:8000/docs
```

Se existir `frontend/dist`, o mesmo serviço também entrega o front. O guia do backend, com o contrato para o front e o deploy passo a passo, está em [`backend/LEIA-ME.md`](backend/LEIA-ME.md).

## Testes

```bash
cd backend && pytest                 # 219 testes, cerca de 2 minutos
cd contracts && forge test -vv       # 86 testes Foundry: âncora e mercado secundário (unitários, fuzz e invariantes)
cd backend && python api_tester.py --base-url http://localhost:8000 --include-destructive
                                     # testador de ponta a ponta contra a API no ar (561 checagens, só biblioteca padrão)
```

Os testes cobrem:

- **Cadastro:** soma ≠ 100%, beneficiário duplicado, guardião que é beneficiário, histórico de versões, revogação, alteração depois do caso aberto, guardião substituído, menor sem representante, instrução individual por beneficiário.
- **Evento:** inatividade só gera prova de vida; a mesma pessoa confirmando duas vezes conta uma; quem comunicou não confirma; 3 confirmações simultâneas abrem a partilha uma vez; apostila exigida em B.
- **Guardião discorda:** a recusa vai para a trilha e para o analista; a revisão fica obrigatória; impasse leva a análise humana; arquivamento; prova de vida; e **4 testes de concorrência** (confirmação × recusa, duas recusas, uma confirmação e duas recusas, o mesmo guardião confirmando e recusando).
- **Comunicação:** canais cadastrados pelo titular (WhatsApp incluído); busca ativa depois de 7 dias com o relógio da demo; contato do assessor auditado.
- **Motor:** facial mínimo por jurisdição; documento autêntico mas insuficiente; documento adulterado → NEGA; recebimento direto vedado em B; B pendente sem analista mesmo com 2 confirmações; revisão recomendada × obrigatória; regra fora de vigência; Jurisdição C por YAML.
- **Exceções:** menor só em custódia e pelo representante; contestação suspende o caso; contestação procedente nega o quinhão; alcance "quinhão" quando só há A; contestação fora do prazo.
- **Execução e saídas:** fluxo completo; 20 execuções simultâneas → 1; mesma chave de idempotência → mesma execução; revogação × execução → um vencedor; contas de resgate e de venda no secundário.
- **Mercado secundário:**
  - cada regra com um caso que permite e um que bloqueia, no backend e na rede (Foundry);
  - a venda do quinhão da Sofia de ponta a ponta, com a mesma conta nos dois lados;
  - portabilidade, custódia e resgate movendo cotas;
  - prova de vida cancelando a oferta;
  - beneficiária desaprovada bloqueando o pagamento;
  - consulta e execução concordando em sequências aleatórias;
  - e um teste de paridade que lê os `.sol` e confere códigos, motivos, ordem das regras e parâmetros.
- **Auditoria:** gatilho recusa UPDATE e DELETE; adulteração quebra a cadeia; trilha sem dados pessoais; recusas registradas; âncora com nó RPC simulado.
- **API e demo:** matriz de permissões (OWASP), modelo único de erro e OpenAPI, erro 500 sem stack trace, relógio, limite e limpeza de sandboxes, `DEMO_MODE`, `render.yaml` coerente, nenhuma dependência copyleft, e o **roteiro da demo executado passo a passo**.
- **Invariantes:** 30 sequências × 60 ações aleatórias (guiadas e caóticas, incluindo recusas, arquivamento, busca ativa, relógio voltando e o mercado secundário), com as 11 invariantes conferidas **depois de cada ação** por um verificador independente. As 3 últimas são do mercado: ninguém fora da lista movimenta, tudo se conserva, e cada quinhão move cotas uma vez, junto com a execução. Na rede, o teste de invariantes do Foundry faz o mesmo com 128 rodadas × 60 ações. Para rodar mais: `INVARIANTES_SEQUENCIAS=300 pytest tests/test_invariantes.py`.

O verificador de invariantes também está na API: `GET /api/auditoria/invariantes`.

**Testador externo (`backend/api_tester.py`):**
- Conta as histórias de verdade contra a API no ar (local ou no Render) e gera `report.md` e `report.json`.
- Lê o `/openapi.json` e acusa qualquer rota que nenhum teste chamou.
- Blocos: jornada, concorrência, contestação, titular, regras, segurança, validação de corpo em todas as rotas, auditoria, assessor, recusas, demo, roteiro e mercado secundário.
- Suba a API com `SANDBOX_LIMITE_POR_HORA=1000` para ele poder criar vários sandboxes.

---

## Requisito → rota → teste

Rotas com o prefixo `/api`. Os testes ficam em `backend/tests/`.

### O que o enunciado exige

| Requisito | Rotas | Testes |
|---|---|---|
| Beneficiários com percentuais, instruções e histórico; o titular altera e revoga | `POST /titular/instrucoes`, `POST /titular/instrucoes/revogar`, `GET /titular/sucessao` | `test_01`, `test_02`, `test_04`, `test_05`, `test_05b`, `test_08_instrucao_por_beneficiario…`, `test_10_api_aceita_observacao…` |
| Comunicação do evento (como a estrutura fica sabendo) | `POST /eventos`, `POST /casos/{id}/documentos`, `POST /sistema/verificar-inatividade` | `test_08_inatividade_gera_so_prova_de_vida…`, `test_um_caso_aberto_por_titular`, `test_evento_em_B_exige_apostila…` |
| Localizar o beneficiário, inclusive quem não sabia | `GET /caixa-de-entrada`, `POST /acesso`, `GET /assessor/fila`, `POST /quinhoes/{id}/contatos`, `POST /publico/sou-beneficiario` | `test_aviso_sai_pelos_canais…`, `test_antes_de_7_dias…`, `test_assessor_registra_contato…`, `test_pagina_publica_nunca_confirma`, `test_jornada_da_sofia_pela_api` |
| Verificação: documentos, atestado, identidade com facial simulado | `POST /quinhoes/{id}/identidade`, `POST /quinhoes/{id}/documentos` | `test_12`, `test_13`, `test_13b`, `test_13c` |
| Mais de uma pessoa de confiança (2 de 3) | `POST /casos/{id}/confirmacoes`, `POST /casos/{id}/recusas`, `POST /casos/{id}/arquivamento` | `test_09`, `test_10`, `test_11`, `test_cada_guardiao_se_manifesta_uma_vez`, `test_duas_recusas_tornam_k_impossivel…` |
| Prazo de contestação | `POST /casos/{id}/contestacoes`, `POST /contestacoes/{id}/decisao` | `test_22`, `test_22b`, `test_22c`, `test_23`, `test_execucao_antes_do_prazo_e_bloqueada…` |
| Motor de jurisdições com parecer justificado | `GET /quinhoes/{id}` (parecer), `POST /motor/simular`, `GET /regras` | `test_14` a `test_19`, `test_parecer_guarda_versoes_das_regras` |
| Portabilidade ou resgate com penalidade calculada e explicada | `GET /quinhoes/{id}/simulacao`, `POST /quinhoes/{id}/escolha`, `POST /quinhoes/{id}/executar` | `test_penalidade_e_explicada`, `test_fluxo_completo_almeida`, `test_conta_da_venda_da_sofia…` |
| Trilha: quem registrou, confirmou, quando, regra e execução | `GET /auditoria`, `GET /auditoria/verificar` | `test_26`, `test_toda_transicao_gera_evento…`, `test_trilha_sem_dados_pessoais`, `test_recusa_fica_registrada` |
| Duas famílias em países diferentes, com menor, conflito e regra local que impede recebimento direto | `POST /demo/sandbox`, `GET /demo/personas`, `GET /demo/roteiro` | `test_21`, `test_22`, `test_14`, `test_cada_passo_do_roteiro_funciona_de_verdade` |
| Estados e transições explícitos, com testes | `GET /maquinas` | `test_toda_transicao_gera_evento…`, `test_27_nenhuma_transferencia_fora_das_regras` |
| Confirmações concorrentes e revogação | (serviço) | `test_11`, `test_24`, `test_25`, `test_concorrente_*` (4 testes) |
| Documento sobre o que o sistema resolve e o que depende da lei | — | [`docs/o-que-resolve.md`](docs/o-que-resolve.md) |

### O que o guia pede testar

| Caso | Teste |
|---|---|
| Soma de percentuais diferente de 100% | `test_01_soma_diferente_de_100_e_recusada` |
| Beneficiário duplicado | `test_02_beneficiario_duplicado_e_recusado` |
| Mudança depois do início da análise | `test_06_alteracao_apos_caso_aberto_e_recusada_e_registrada` |
| Duas confirmações da mesma pessoa | `test_09_mesma_pessoa_confirma_duas_vezes_conta_uma` |
| Confirmação, contestação e revogação concorrentes, no máximo uma execução | `test_24_…`, `test_25_…`, `test_concorrente_*`, `test_27` |
| Portabilidade e resgate com a conta | `test_penalidade_e_explicada`, `test_api_simulacao_compara_as_tres_saidas` |

### Nível Difícil (pontos extras)

| Extra | Rotas | Testes |
|---|---|---|
| Prazo de contestação antes de executar | `POST /quinhoes/{id}/executar` | `test_execucao_antes_do_prazo_e_bloqueada_com_motivo` |
| Revogação pelo titular | `POST /titular/prova-de-vida`, `POST /titular/instrucoes/revogar` | `test_revogacao_pelo_titular_antes_da_execucao`, `test_05b` |
| Guardiões substituíveis | `POST /titular/instrucoes` | `test_07_substituir_guardiao` |
| Beneficiário menor | `POST /acesso` (representante) | `test_21`, `test_21b`, `test_menor_nao_vende` |
| País novo sem reprogramar | `GET /regras/exemplo-C`, `POST /regras` | `test_20`, `test_jurisdicao_C_ao_vivo` |
| Portabilidade e resgate ligados ao mercado secundário do D-9 | `GET /quinhoes/{id}/simulacao`, `POST /quinhoes/{id}/escolha` (`venda_secundario`), `/api/mercado/*`, `POST /quinhoes/{id}/executar` | `tests/test_mercado_secundario.py`, `test_mercado_regras.py`, `test_mercado_api.py`, `test_mercado_paridade.py`, `contracts/test/MercadoSecundario.t.sol`, `CotaLina.t.sol`, `RegistroCarteiras.t.sol`, `Invariantes.t.sol` |
| Testes que provam que nenhuma transferência acontece fora das regras | `GET /auditoria/invariantes` | `test_27`, `test_27b`, `test_27c`, `contracts/test/Invariantes.t.sol` |
| Rede de teste (tag do desafio) | `GET /auditoria/ancora`, `POST /auditoria/ancorar`, `contracts/demo/demo-rede-de-teste.sh` | `tests/test_ancora.py`, `contracts/test/*.t.sol` |

---

## O que a tecnologia resolve e o que continua com a lei

| A tecnologia resolve | Continua dependendo de pessoa ou da lei |
|---|---|
| Guardar indicações versionadas, com soma e regras checadas | Dizer se uma indicação vale diante de uma lei real de sucessão |
| Avisar o beneficiário sem expor patrimônio, pelos canais escolhidos | Achar quem mudou de contato e não responde a nenhum canal (por isso existe a busca ativa do assessor) |
| Checar integridade e emissor de um documento | Atestar que o fato descrito no documento é verdadeiro |
| Aplicar regras configuradas e explicar o bloqueio | Escrever e manter as regras de países reais (trabalho jurídico) |
| Impedir execução fora das condições ou duplicada | Resolver disputa entre herdeiros, impasse entre guardiões e conflito real de leis |
| Registrar quem fez o quê, quando e com qual regra | Decidir sobre documento controverso, fraude ou incapacidade |

Detalhes em [`docs/o-que-resolve.md`](docs/o-que-resolve.md).

## Limitações

- **Persona por cabeçalho, sem autenticação real.** O acesso de teste troca de persona pelo cabeçalho `X-Persona`, como pede o edital (demo sem conta). As permissões são checadas no servidor a cada ação, mas qualquer visitante pode escolher qualquer persona do seu sandbox. Em produção, isso seria login com identidade verificada.
- **Biometria simulada.** O reconhecimento facial é um placar enviado pelo front (`placar_facial_simulado`). Não há câmera nem modelo de visão.
- **Regras fictícias.** As Jurisdições A, B e C e a estrutura Lina Global são hipóteses didáticas e não representam a lei de nenhum país.
- **Valor calculado na data da execução.** Penalidade e líquido são recalculados no dia da execução e podem diferir do simulado no dia da escolha. A cota fica em US$ 10, sem marcação a mercado nem câmbio.
- **Mercado secundário em duas camadas.** Os contratos rodam na rede de teste (o roteiro `contracts/demo/demo-rede-de-teste.sh` implanta e mostra operações aprovadas e bloqueadas no explorador). A demo pública usa o espelho no cartório, com as mesmas regras e códigos, sem chamar a rede a cada operação. A cotação de tela é fixa na demo, e a prova de reservas do D-9 não foi feita.
- **Documentos, emissores, custodiantes e canais de mensagem são simulados.** Não há integração com cartórios, registros civis, bancos, e-mail, SMS ou WhatsApp reais: tudo cai na caixa de entrada simulada.
- **Demo temporária.** O banco SQLite do plano gratuito do Render é apagado a cada reinício, e os sandboxes expiram em 24 horas. O relógio da demo nunca volta para antes de um registro já feito.
- **Âncora opcional.** Só funciona com o contrato implantado na Sepolia e as variáveis configuradas. A ancoragem é sob demanda, não automática.
- 🔧 **PREENCHER:** o que mais não ficar pronto até a entrega (por exemplo, telas do front).

## Dependências e licenças

Só licenças permissivas, nada copyleft (sem GPL, LGPL, AGPL ou MPL). A lista completa, gerada com `pip-licenses` e conferida com `--fail-on`, fica em [`docs/licencas.md`](docs/licencas.md).

| Componente | Licença |
|---|---|
| FastAPI, Pydantic, SQLAlchemy, PyYAML, pytest | MIT |
| Starlette, Uvicorn | BSD-3-Clause |
| cryptography | Apache-2.0 ou BSD-3-Clause |
| eth-account (opcional, âncora) | MIT |
| SQLite | Domínio público |
| Foundry (ferramenta do contrato) | MIT / Apache-2.0 |
| OpenZeppelin Contracts 5.1 (copiados em `contracts/lib`) | MIT |
| forge-std 1.9.4 (copiado em `contracts/lib`, usado sob MIT) | MIT ou Apache-2.0 |
| React, Vite, TypeScript*, Tailwind CSS (front) | MIT (*TypeScript: Apache-2.0) |
| Mascote Lina | Uso conforme orientações do Hacklab Glina |

Os testes da API **não** usam `httpx`, porque ele depende do `certifi` (MPL-2.0). No lugar dele, usam um cliente ASGI próprio, só com a biblioteca padrão (`backend/tests/cliente.py`).

## Declaração de uso de IA

> 🔧 **PREENCHER / CONFIRMAR antes da entrega.** O texto abaixo é um rascunho fiel ao que foi feito no backend; ajustem com o uso real de cada integrante (front, vídeo, slides).

Usamos o **Claude (Anthropic)**, inclusive o **Claude Code**, para:
- ler e organizar o enunciado, o guia do desafio e o edital;
- planejar a arquitetura, as máquinas de estados, as regras fictícias das jurisdições e o plano de testes;
- **gerar e revisar código do backend** (API, motor de regras, serviços, testes, contratos Solidity do mercado secundário e da âncora, e configuração de deploy), sempre com testes automatizados rodando a cada mudança e revisão da equipe;
- revisar textos, o README e a documentação.

🔧 *(Acrescentar outras ferramentas e finalidades, se houver: por exemplo, IA no front, em imagens ou no vídeo.)*

Os termos de uso das ferramentas permitem o licenciamento dos resultados à Glina, conforme o edital. Nenhum dado pessoal real foi fornecido às ferramentas: todas as pessoas, documentos e regras do projeto são fictícios.

## Equipe e créditos

🔧 **PREENCHER:**
- `<Nome 1>` — `<papel>` (por exemplo, backend)
- `<Nome 2>` — `<papel>`
- `<Nome 3>` — `<papel>`

**Referências:**
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model](https://www.w3.org/TR/vc-data-model/)
- Catálogo de desafios e edital do Hacklab Glina 2026
