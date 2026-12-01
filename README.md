# Cartório Digital — sucessão de cotas tokenizadas entre jurisdições

> Hacklab Glina 2026 · Desafio D-6 (Cartório digital) · protótipo educacional
> **Demo:** `<link da demo>` · **Vídeo pitch (até 3 min):** `<link do YouTube não listado>` · **Licença:** MIT

Um cartório digital para a estrutura fictícia **Lina Global**: o titular cadastra e altera beneficiários com percentuais e histórico; quando alguém comunica o falecimento, guardiões de confiança confirmam o evento; o beneficiário — mesmo quem não sabia de nada — é localizado, prova quem é e recebe um **parecer explicado**; e um motor de múltiplas jurisdições aplica a regra certa antes de qualquer portabilidade ou resgate. Tudo fica numa trilha de auditoria à prova de adulteração.

**Princípio:** nenhuma mudança acontece fora das regras ou sem registro. O sistema **nunca** transfere nada só porque o titular ficou inativo.

> **Aviso — tudo é FICTÍCIO.** Estrutura, famílias, pessoas, documentos, biometria e as Jurisdições A (Aurora), B (Bruma) e C (Cora) são inventados. As regras são hipóteses do laboratório e **não representam a lei de nenhum país real**. Não use para transferências reais nem para decisões sobre herança.

---

## Sumário

1. [Como testar a demo em 5 minutos](#como-testar-a-demo-em-5-minutos)
2. [Cenário fictício](#cenário-fictício)
3. [Motor de jurisdições](#motor-de-jurisdições)
4. [Portabilidade ou resgate](#portabilidade-ou-resgate)
5. [Estados, papéis e invariantes](#estados-papéis-e-invariantes)
6. [Comunicação e verificação](#comunicação-e-verificação)
7. [Trilha de auditoria](#trilha-de-auditoria)
8. [Arquitetura](#arquitetura)
9. [Como rodar localmente](#como-rodar-localmente)
10. [Testes](#testes)
11. [Requisito → tela → teste](#requisito--tela--teste)
12. [O que a tecnologia resolve e o que continua com a lei](#o-que-a-tecnologia-resolve-e-o-que-continua-com-a-lei)
13. [Limitações](#limitações)
14. [Dependências e licenças](#dependências-e-licenças)
15. [Declaração de uso de IA](#declaração-de-uso-de-ia)
16. [Equipe e créditos](#equipe-e-créditos)

---

## Como testar a demo em 5 minutos

Não precisa instalar nada nem criar conta. Ao abrir a demo, você recebe uma **cópia só sua** das duas famílias (sandbox por visitante). No topo, escolha **"Você está vendo como: …"** para trocar de persona.

1. **Família Almeida → persona Pedro:** comunique o falecimento de António (o atestado fictício já vem anexado).
2. **Personas Helena e Rui (guardiões):** confirmem o evento. Teste: confirme duas vezes como Helena — conta uma só.
3. **Persona Sofia:** abra a **Caixa de entrada simulada**, use o código da mensagem, envie identidade e selfie (o reconhecimento facial é simulado; você pode forçar um placar baixo para ver a recusa).
4. Leia o **parecer**: Bruma exige comprovante de residência fiscal e veda recebimento direto em carteira própria.
5. **Persona Analista:** conclua a revisão obrigatória de B. Clique em **"Avançar o prazo"** para pular os 30 dias de contestação.
6. **Persona Sofia:** compare portabilidade e resgate no simulador e escolha. **Persona Executor:** execute — tente clicar duas vezes.
7. Abra a **Trilha de auditoria** e clique em **"Verificar integridade"**.

Depois, repita com a **Família Moretti** (menor de idade e contestação) e veja a tela **Regras**, onde a Jurisdição C é adicionada sem mudar código. O botão **"Reiniciar demo"** volta tudo ao início.

---

## Cenário fictício

A estrutura **Lina Global** fica na **Jurisdição A (Aurora)** e emite cotas tokenizadas a **US$ 10** cada, com **carência de 24 meses**. São valores didáticos inspirados nos parâmetros ilustrativos do catálogo do Hacklab.

### Família Almeida — titular em A, filha em B (não sabia de nada)

António Almeida, 68, mora em Aurora: **5.000 cotas (US$ 50.000)**, aplicadas 9 meses antes do evento.

| Versão | Data | Beneficiários | Guardiões | Demonstra |
|---|---|---|---|---|
| v1 | fev/2026 | Marta 100% | Helena, Rui, Joana | Primeira indicação |
| v2 | mai/2026 | Sofia 50%, Pedro 50% | Helena, Rui, Joana | **Revogação** da indicação anterior |
| v3 (vigente) | ago/2026 | Sofia 60%, Pedro 40% | Helena, Rui, **Beatriz** | **Guardiã substituída** (Joana → Beatriz) |

- **Alarme falso:** 90 dias sem acesso. O sistema só pede prova de vida; António responde do hospital e **nada é transferido**.
- **Evento real:** Pedro avisa o assessor Carlos, que comunica o óbito; Helena e Rui confirmam. Pedro (A) pode receber direto. Sofia (B) é localizada pelos contatos da instrução e descobre que **Bruma veda recebimento direto em carteira própria** (regra local que impede o recebimento direto).

### Família Moretti — titular em B, filho menor em A, contestação

Giulia Moretti, 52, mora em Bruma: **2.000 cotas (US$ 20.000)**, aplicadas 20 meses antes do evento. Luca, 16, mora em Aurora com o pai, Marco.

| Versão | Data | Beneficiários | Guardiões | Demonstra |
|---|---|---|---|---|
| v1 | 2025 | Chiara (irmã) 100% | Paolo, Elena, Bianchi | Primeira indicação |
| v2 (vigente) | mar/2026 | Luca 70%, Chiara 30% | Paolo, Elena, Bianchi | Inclui **menor de idade** |
| v3 (rejeitada) | após o evento | Chiara 100% | — | Alteração após abertura do caso é **bloqueada e registrada** |

- **Menor:** Luca precisa de representante validado (Marco); o quinhão dele vai para **custódia até os 18 anos**; resgate vedado.
- **Contestação:** Chiara contesta a v2 dentro do prazo. Por regra de B, o **caso inteiro é suspenso** até um analista registrar a decisão com base em documento externo fictício. **O sistema não decide quem tem razão.**

---

## Motor de jurisdições

Para cada quinhão, o motor reúne as regras de até três jurisdições e, quando elas divergem, aplica a **mais exigente**.

**Regras de conexão (fictícias):**

1. Procedimento e validade da instrução → jurisdição da **estrutura** (A).
2. Prova do evento → jurisdição onde o **óbito foi registrado**.
3. Capacidade e forma de receber (menor, recebimento direto) → jurisdição de **residência do beneficiário**. Identidade e documentos do beneficiário → **estrutura + residência** (a mais exigente).
4. Demais exigências em conflito → a mais exigente entre todas as envolvidas: maior número de confirmações, maior prazo, revisão humana se qualquer uma exigir.
5. Alcance da contestação → o mais amplo entre as jurisdições envolvidas.

**Tabela de regras** (na demo, os prazos são convertidos em minutos):

| Item | A — Aurora | B — Bruma | C — Cora |
|---|---|---|---|
| Documento do evento | Atestado de óbito | Atestado + certidão de registro civil apostilada | Atestado + declaração de 2 testemunhas |
| Identidade | Documento + facial simulado ≥ 0,85 | Documento + facial ≥ 0,90 + comprovante de residência fiscal | Documento + facial ≥ 0,90 |
| Prova de vínculo | Certidão de nascimento ou casamento | Idem | Idem |
| Confirmações de guardiões | 2 de 3, pessoas distintas | 2 de 3 | 3 de 3 |
| Revisão humana | Opcional (dispensa com justificativa) | **Obrigatória sempre** | Obrigatória acima de US$ 25.000 |
| Prazo de contestação | 15 dias | 30 dias | 45 dias |
| Recebimento direto | Permitido | **Vedado em carteira própria** (portabilidade a custodiante habilitado ou resgate) | Permitido |
| Beneficiário menor | Representante validado; custódia até 18; resgate vedado | Custódia autorizada; revisão obrigatória; resgate vedado | Igual a A |
| Contestação suspende | Só o quinhão contestado | O caso inteiro | O caso inteiro |

Cada jurisdição é um arquivo em `backend/regras/*.yaml`, versionado e com data de vigência. **Adicionar um país é adicionar um arquivo** — o motor não tem nenhum `if pais == "B"`.

```yaml
jurisdicao: B
nome: Bruma
versao: 2026.11.1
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
destinos_permitidos: [portabilidade_custodiante_habilitado, resgate]
menor: {destino: custodia_autorizada, resgate: vedado, revisao: obrigatoria}
contestacao_suspende: caso
```

**Parecer de compliance.** Tem quatro resultados — **APROVA**, **NEGA**, **PEDE DOCUMENTOS** e **PENDENTE** — e sempre cita o item da regra e as versões usadas. Exemplo (Sofia):

> **PEDE DOCUMENTOS** · regras A 2026.11.1 + B 2026.11.1
> Falta: comprovante de residência fiscal (B, `beneficiario.documentos`).
> Já cumprido: atestado de óbito (A, `evento`) · 2 de 3 guardiões confirmaram.
> Atenção: em Bruma você não pode receber as cotas na carteira pessoal (B, `recebimento_direto`).
> Próximo passo: enviar o comprovante → revisão do analista (B, `revisao_humana`) → prazo de contestação de 30 dias.

Uma regra fora de vigência não é aplicada, e o parecer diz qual versão valeu.

---

## Portabilidade ou resgate

```
penalidade = 8% × (meses restantes de carência / 24)
líquido    = bruto − penalidade − US$ 10 (tarifa fixa)
```

A penalidade cai em linha reta conforme a carência passa. Na **portabilidade** não há penalidade, mas o beneficiário herda a carência que falta.

| Beneficiário | Cotas | Bruto (US$) | Carência restante | Penalidade | Resgate líquido (US$) | Portabilidade |
|---|---|---|---|---|---|---|
| Sofia (60%) | 3.000 | 30.000 | 15/24 | 5,0% = 1.500 | 28.490 | Para custodiante habilitado, tarifa US$ 10 |
| Pedro (40%) | 2.000 | 20.000 | 15/24 | 5,0% = 1.000 | 18.990 | Para a carteira dele, tarifa US$ 10 |
| Chiara (30%) | 600 | 6.000 | 4/24 | 1,33% = 80 | 5.910 | Tarifa US$ 10 |
| Luca (70%, menor) | 1.400 | 14.000 | 4/24 | — | **Vedado** | Obrigatória, para custódia |

Os valores são fictícios e a cota é mantida em US$ 10 na demo. A escolha, o cálculo, a versão da fórmula, a autorização e a execução vão para a trilha.

---

## Estados, papéis e invariantes

São três máquinas de estados separadas. Só a função `transicionar(objeto, acao, ator)` muda estado: ela checa permissão, condição e versão, e grava a auditoria **na mesma transação**.

- **Instrução:** `RASCUNHO → VIGENTE → SUBSTITUIDA | REVOGADA`. Fica congelada quando um caso abre.
- **Caso:** `COMUNICADO → AGUARDANDO_CONFIRMACOES → EVENTO_CONFIRMADO → EM_PARTILHA → ENCERRADO`, mais `SUSPENSO` e `REVOGADO`.
- **Quinhão:** `LOCALIZANDO → NOTIFICADO → EM_VERIFICACAO → EM_ANALISE → EM_REVISAO → PRAZO_CONTESTACAO → PRONTO → EXECUTADO`, com desvios para `PEDE_DOCUMENTOS`, `CONTESTADO`, `NEGADO` e `REVOGADO`.

```mermaid
stateDiagram-v2
    [*] --> LOCALIZANDO
    LOCALIZANDO --> NOTIFICADO
    NOTIFICADO --> EM_VERIFICACAO
    EM_VERIFICACAO --> EM_ANALISE
    EM_ANALISE --> PEDE_DOCUMENTOS
    PEDE_DOCUMENTOS --> EM_ANALISE
    EM_ANALISE --> NEGADO
    EM_ANALISE --> EM_REVISAO
    EM_REVISAO --> NEGADO
    EM_REVISAO --> PRAZO_CONTESTACAO
    PRAZO_CONTESTACAO --> CONTESTADO
    CONTESTADO --> PRAZO_CONTESTACAO
    CONTESTADO --> NEGADO
    PRAZO_CONTESTACAO --> PRONTO: prazo vencido + escolha feita
    PRONTO --> EXECUTADO
    EXECUTADO --> [*]
    note right of LOCALIZANDO: prova de vida do titular leva a REVOGADO em qualquer estado antes de EXECUTADO
```

**Papéis:** titular, comunicante, guardião, beneficiário, representante legal, analista, executor, auditor (só leitura) e sistema (relógio). Quem pede não confirma e quem confirma não executa. As permissões são checadas **no servidor** a cada ação.

**Invariantes — o que nunca pode acontecer (cada uma tem teste):**

1. Nenhuma execução sem: evento confirmado por k guardiões distintos, parecer favorável nas regras vigentes, revisão concluída quando obrigatória, prazo vencido sem contestação aberta e escolha registrada.
2. No máximo uma execução por quinhão.
3. Toda instrução vigente soma 100% e não repete beneficiário.
4. O caso usa a instrução vigente no momento do evento.
5. Duas confirmações da mesma pessoa contam como uma.
6. Caso revogado nunca executa; revogação e execução simultâneas têm exatamente um vencedor.
7. Menor nunca recebe em carteira própria nem resgata.
8. Toda transição gera exatamente um evento na trilha, e a cadeia de hash fecha.

---

## Comunicação e verificação

**Como a estrutura fica sabendo:** pelo formulário público "Comunicar falecimento" (família, amigo, advogado) ou pelo assessor. Os dois geram um protocolo. **Inatividade** só dispara prova de vida ao titular e aviso aos guardiões — nunca abre caso.

**Como o beneficiário é localizado:** pelos contatos que o titular deixou na instrução (e-mail, telefone, assessor). Sem resposta em 7 dias, começa a busca ativa pelo assessor. Na demo, as mensagens chegam numa caixa de entrada simulada (e-mail, SMS e WhatsApp).

**A mensagem é discreta, sem valores:** *"Olá, Sofia. Aqui é a Lina, da estrutura Lina Global. Temos um assunto importante envolvendo uma pessoa da sua família. Por segurança, não damos detalhes por aqui. Acesse o portal com o código AL-7Q2K ou fale com o assessor Carlos."*

**Portas de entrada:**
- link com código da mensagem;
- página "Acho que sou beneficiário" — **nunca confirma** se existe algo em nome de alguém, para impedir a descoberta do patrimônio alheio;
- assessor.

**Verificação:**
1. código de uso único;
2. documento fictício + reconhecimento facial **simulado**;
3. prova de vínculo e documentos que o parecer pedir.

Só depois disso o portal mostra o investimento.

**Três verificações que não se confundem:**

| Verificação | Pergunta | No sistema |
|---|---|---|
| Autenticidade do documento | É íntegro e veio do emissor? | Assinatura Ed25519 do emissor fictício + hash |
| Validade da regra | A regra é desta jurisdição, está vigente e cobre o caso? | Motor de jurisdições, com versão |
| Autorização da operação | As pessoas certas aprovaram e as condições foram cumpridas? | Máquina de estados + matriz de permissões |

Uma assinatura válida **não prova direito à herança**: a demo tem um atestado autêntico que recebe PEDE DOCUMENTOS porque falta a apostila exigida por Bruma.

---

## Trilha de auditoria

Cada evento registra: caso, ator, papel, ação, instante, estado anterior e novo, regra e versão aplicadas, decisão e justificativa, mais `hash_anterior` e `hash`. A tabela aceita **só inserção** (um gatilho recusa UPDATE e DELETE), e o botão **"Verificar integridade"** recalcula a cadeia.

**Dados pessoais ficam fora da trilha:** ela guarda só IDs, tipos e hashes, nunca documentos, senhas ou tokens (OWASP Logging Cheat Sheet). *(Opcional, se implementado: o hash da trilha é ancorado na rede de teste Sepolia pelo contrato `AncoraAuditoria`; nenhum dado pessoal vai para a rede.)*

---

## Arquitetura

- **Backend:** Python 3.12 + FastAPI + SQLAlchemy 2 + SQLite.
- **Regras:** YAML (PyYAML).
- **Assinatura de documentos fictícios:** Ed25519 com a biblioteca `cryptography`.
- **Frontend:** React + Vite + TypeScript + Tailwind, servido pelo próprio FastAPI.
- **Deploy:** um único serviço web.

**Sandbox por visitante:** todas as tabelas têm `sandbox_id`, de modo que avaliadores simultâneos não interferem um no outro.

**Concorrência:**
- trava otimista (`versao`) em toda linha com estado;
- índice único em `execucao.quinhao_id` e em `confirmacao(caso_id, guardiao_id)`;
- `BEGIN IMMEDIATE` nas escritas críticas;
- cabeçalho `Idempotency-Key` em `POST /quinhoes/{id}/executar`.

```
backend/app/{dominio,motor,servicos,api}/   backend/regras/*.yaml
backend/seeds/{almeida.py,moretti.py}       backend/tests/
frontend/src/{telas,componentes,lina}/      docs/
contracts/ (opcional)
```

---

## Como rodar localmente

```bash
git clone <repo> && cd cartorio-digital/backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # API em http://localhost:8000/docs
```

Se existir `frontend/dist`, o mesmo serviço também entrega o front.

## Testes

```bash
cd backend && pytest          # ~100 testes, cerca de 1 minuto
```

Os testes cobrem:

- **Cadastro:** soma ≠ 100%, beneficiário duplicado, guardião que é beneficiário, histórico de versões, revogação de indicação, alteração após o caso aberto, substituição de guardião, menor sem representante.
- **Evento:** inatividade só gera prova de vida, mesma pessoa confirmando duas vezes conta uma, quem comunicou não confirma, 3 confirmações simultâneas abrindo a partilha uma única vez, apostila exigida em B.
- **Motor:** facial mínimo por jurisdição; documento autêntico porém insuficiente; documento adulterado → NEGA; recebimento direto vedado em B; B pendente sem analista mesmo com 2 confirmações; revisão recomendada dispensada × obrigatória não dispensável; regra fora de vigência; Jurisdição C carregada por YAML.
- **Exceções:** menor só em custódia e por representante; contestação suspendendo o caso; contestação procedente negando o quinhão; alcance "quinhão" quando só há A; contestação fora do prazo.
- **Execução:** fluxo completo; 20 execuções simultâneas → 1; mesma chave de idempotência → mesma execução; revogação × execução simultâneas → exatamente um vencedor.
- **Auditoria:** gatilho recusa UPDATE; adulteração quebra a cadeia; trilha sem dados pessoais; recusas registradas.
- **Permissões (OWASP):** matriz de acesso permitido e negado por rota.
- **Invariantes:** 30 sequências × 60 ações aleatórias (guiadas e caóticas), com as 8 invariantes conferidas por um verificador independente **depois de cada ação**. Para rodar mais: `INVARIANTES_SEQUENCIAS=300 pytest tests/test_invariantes.py`.

O verificador de invariantes também está na API: `GET /api/auditoria/invariantes`.

---

## Requisito → tela → teste

| Requisito do desafio | Tela | Testes |
|---|---|---|
| Beneficiários com percentuais, instruções e histórico | Minha sucessão | soma, duplicado, versões, revogação |
| Comunicação do evento e localização do beneficiário | Comunicar falecimento, Caixa de entrada | inatividade, quem comunicou não confirma |
| Verificação com docs, atestado, facial simulado, 2 de 3 e prazo de contestação | Portal do beneficiário, Confirmação, Fila do analista | facial, confirmações, prazo |
| Motor de jurisdições com parecer justificado | Portal (parecer), Regras | regras A/B/C, vigência |
| Portabilidade ou resgate com penalidade explicada | Simulador de saída, Execução | menor, cálculo, idempotência |
| Trilha de auditoria | Trilha de auditoria | cadeia de hash, 1 evento por transição |
| Estados explícitos e testes de transição, concorrência e revogação | (todo o sistema) | concorrência, revogação, invariantes |

---

## O que a tecnologia resolve e o que continua com a lei

| A tecnologia resolve | Continua dependendo de pessoa ou da lei |
|---|---|
| Guardar indicações versionadas, com soma e regras checadas | Dizer se uma indicação vale diante de uma lei real de sucessão |
| Avisar o beneficiário sem expor patrimônio | Achar quem mudou de contato e não responde a nenhum canal |
| Checar integridade e emissor de um documento | Atestar que o fato descrito no documento é verdadeiro |
| Aplicar regras configuradas e explicar o bloqueio | Escrever e manter as regras de países reais (trabalho jurídico) |
| Impedir execução fora das condições ou duplicada | Resolver disputa entre herdeiros e conflito real de leis |
| Registrar quem fez o quê, quando e com qual regra | Decidir sobre documento controverso, fraude ou incapacidade |

Detalhes em [`docs/o-que-resolve.md`](docs/o-que-resolve.md).

## Limitações

- Biometria, documentos, emissores e custodiantes são **simulados**.
- Não há integração com cartórios, registros civis ou bancos reais.
- A cota é mantida a US$ 10 (sem marcação a mercado) e não há câmbio.
- O sandbox da demo é temporário e pode ser reiniciado pelo servidor.
- As regras A/B/C são hipóteses didáticas.
- *(Preencher com o que não foi implementado até a entrega.)*

## Dependências e licenças

Usamos apenas licenças permissivas; nada copyleft (sem GPL, LGPL ou MPL). A lista completa é gerada por `pip-licenses` e `npx license-checker`, e fica em [`docs/licencas.md`](docs/licencas.md).

| Componente | Licença |
|---|---|
| FastAPI, Pydantic, SQLAlchemy, PyYAML, pytest | MIT |
| Uvicorn, httpx | BSD-3-Clause |
| cryptography | Apache-2.0 ou BSD-3-Clause |
| SQLite | Domínio público |
| React, Vite, TypeScript*, Tailwind CSS | MIT (*TypeScript: Apache-2.0) |
| Mascote Lina | Uso conforme orientações do Hacklab Glina |

## Declaração de uso de IA

*(Atualizar antes da entrega, com ferramentas e finalidades reais.)* Usamos o Claude (Anthropic) para:
- ler e organizar o enunciado e o edital;
- planejar a arquitetura, as regras fictícias e o plano de testes;
- revisar textos e o README.

*(Se aplicável: geração de trechos de código, revisados e testados pela equipe.)* Os termos de uso das ferramentas permitem o licenciamento dos resultados à Glina, conforme o edital. Nenhum dado pessoal real foi fornecido às ferramentas.

## Equipe e créditos

- `<Nome 1>` — `<papel>`
- `<Nome 2>` — `<papel>`
- `<Nome 3>` — `<papel>`

**Referências:**
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model](https://www.w3.org/TR/vc-data-model/)
- Catálogo de desafios e edital do Hacklab Glina 2026
