# Meu Cartório — portal de sucessão digital

> Hacklab Glina 2026 · Desafio D-6 (Cartório digital) · protótipo educacional · **Licença:** MIT
>
> **Demo:** <https://cartorio-digital-p2f1.onrender.com> (sem cadastro: botão **"Experimentar agora"** ou contas de teste prontas) · **API:** <https://cartorio-digital-p2f1.onrender.com/docs> · **Vídeo pitch (até 3 min):** publicação pendente; link público a inserir após a gravação
>
> [![testes](https://github.com/dugrossi/HackathonGlina/actions/workflows/testes.yml/badge.svg)](https://github.com/dugrossi/HackathonGlina/actions/workflows/testes.yml)

O **Meu Cartório** é um portal de sucessão digital para a estrutura fictícia **Lina Global**:
- o titular cadastra e altera beneficiários, com percentuais, instruções individuais e histórico;
- quando alguém comunica o falecimento, guardiões de confiança confirmam o evento (ou discordam dele);
- o beneficiário, mesmo quem não sabia de nada, é avisado com discrição pelos canais que o titular escolheu (e-mail, SMS, WhatsApp), localizado pelo assessor se não responder, prova quem é e recebe um **parecer explicado**;
- um motor de múltiplas jurisdições aplica a regra certa antes de qualquer portabilidade, resgate ou venda no mercado secundário;
- a ligação com o mercado de cotas tokenizadas (D-9) é uma **Interface de Sucessão** de quatro chamadas: aprovar a carteira do herdeiro, bloquear a do titular, mover as cotas na execução e desbloquear na prova de vida. Qualquer cota permissionada que implemente `ISucessao` se liga ao cartório; a nossa `CotaLina` é a implementação de referência, e a venda no mercado secundário, fechado às carteiras aprovadas, é um uso a mais. Na rede, uma carteira aprovada é só um endereço com um sim ou um não. Contratos em Solidity, testados com Foundry, e o mesmo comportamento espelhado no cartório.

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
11. [Contrato da API para o front](#contrato-da-api-para-o-front)
12. [Deploy no Render](#deploy-no-render-passo-a-passo)
13. [Requisito → rota → teste](#requisito--rota--teste)
14. [O que a tecnologia resolve e o que continua com a lei](#o-que-a-tecnologia-resolve-e-o-que-continua-com-a-lei)
15. [Limitações](#limitações)
16. [Dependências e licenças](#dependências-e-licenças)
17. [Declaração de uso de IA](#declaração-de-uso-de-ia)
18. [Equipe e créditos](#equipe-e-créditos)

---

## Como testar a demo em 5 minutos

Não precisa instalar nada nem criar conta. Ao abrir a demo, você recebe uma **cópia só sua** das duas famílias (sandbox por visitante).

**O jeito mais rápido:** na página inicial, clique em **"Experimentar agora no sandbox"** e, em **"Jornadas guiadas"**, escolha uma das três jornadas. A cada clique em **"Executar próximo passo"**, o servidor executa um passo de verdade (mesmas regras e permissões de uma chamada normal), a tela troca sozinha para a pessoa e a página daquele passo, e o painel **"Modo apresentação"** mostra o que aconteceu, inclusive as recusas esperadas, com a regra que recusou.

**Para explorar à mão:** no topo, escolha **"Você está vendo como: …"** (as pessoas aparecem separadas por família, com o papel de cada uma na história) e siga:

1. **Família Almeida → persona Pedro:** comunique o falecimento de António (o atestado fictício já vem anexado).
2. **Personas Helena e Rui (guardiões):** confirmem o evento. Teste confirmar duas vezes como Helena: conta uma só.
3. **Persona Sofia:** abra a **Caixa de entrada simulada** (a mensagem chega por WhatsApp e e-mail, sem valores), use o código e envie identidade e selfie. O reconhecimento facial é simulado: force um placar baixo para ver a recusa explicada.
4. Leia o **parecer**: Bruma exige comprovante de residência fiscal e veda recebimento direto em carteira própria. Veja também o recado que o pai deixou para ela.
5. **Persona Ana (analista):** conclua a revisão, obrigatória em B.
6. **Persona Sofia:** compare portabilidade, resgate e venda no mercado secundário no simulador, e escolha **vender**.
7. **Mercado secundário:** como **Otto** (sem cadastro), tente comprar e veja o bloqueio; como **Inês**, proponha US$ 9,49 (abaixo do piso) e depois US$ 9,75; como **Sofia**, aceite.
8. Na página **Demonstração**, no **Relógio da demonstração**, clique em **"+30 dias"**. **Persona Eduardo (executor):** execute (é a liquidação da venda) e tente clicar duas vezes.
9. Abra a **Trilha de auditoria** e clique em **"Verificar integridade"**.

Depois, repita com a **Família Moretti** (menor de idade e contestação) e abra a tela **Regras**, onde a Jurisdição C entra sem mudar código.

Antes da apresentação, abra a demo e aguarde a preparação do primeiro sandbox. Uma inicialização a frio pode levar até 90 segundos na consulta de saúde.

**Pelo portal:** crie uma conta com um e-mail fictício (por exemplo, usuario@cartorio.test) e uma senha, sem precisar de convite. A conta sem vínculo acessa os serviços públicos e pode solicitar contato. Para vincular um perfil fictício existente, abra o sandbox, selecione um cliente e gere um convite em “Convite para testar o cadastro”. Use o mesmo e-mail e o código em “Criar conta” ou, depois de entrar, em “Vincular perfil (opcional)”. O código é individual e de uso único; o vínculo não substitui a verificação jurídica ou de identidade. As contas prontas e o relógio de teste ficam no sandbox.

**Pela API:** abra `/docs`. `GET /api/demo/roteiro` lista os passos das jornadas (Sofia, Moretti e extras), com persona, rota, corpo pronto, resultado esperado e a tela do front. Para o servidor executar um passo por vez, chame `POST /api/demo/roteiro/{jornada}/passos/{n}`: o passo 1 cria um sandbox novo, e cada passo seguinte chama a rota de verdade e confere o resultado. Os testes executam as três jornadas inteiras dos dois jeitos.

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

Cada jurisdição é um arquivo em `regras/*.yaml`, versionado e com data de vigência. **Adicionar um país é adicionar um arquivo:** o motor não tem nenhum `if pais == "B"`. Este é o arquivo de Bruma:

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

### Interface de Sucessão (a ligação com o D-9)

O D-6 pede portabilidade e resgate **ligados** ao mercado de cotas do D-9. A ligação cabe em quatro chamadas do cartório para a cota (detalhes em [`docs/interface-sucessao.md`](docs/interface-sucessao.md)):

| Momento no cartório | Na cota (`contracts/src/ISucessao.sol`) | Equivalente no ERC-3643 |
|---|---|---|
| Identidade do herdeiro verificada | a carteira entra na lista de aprovados (`RegistroCarteiras.aprovar`) | registro de identidades |
| Falecimento comunicado | `abrirSucessao`: a carteira do titular só se move pelo cartório | congelar o endereço |
| Execução do quinhão, depois do parecer e do prazo | `transferirPorSucessao` ou `resgatarPorSucessao`, com a referência do quinhão usada uma vez | transferência forçada ou queima |
| Prova de vida ou arquivamento | `encerrarSucessao` | descongelar |

Qualquer cota permissionada que implemente `ISucessao` (e a anuncie pelo ERC-165) pode ser ligada ao cartório. A `CotaLina` é a implementação de referência. A venda no mercado secundário, abaixo, é um uso a mais. No `/docs`, essas rotas também aparecem no grupo **"interface de sucessão"**.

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

São três máquinas de estados separadas, escritas como **dados** (`app/dominio/estados.py`; `GET /api/maquinas` devolve em JSON). Cada ação confere permissão e condições no servidor; depois, só a função `transicionar()` muda o estado, e ela grava a auditoria **na mesma transação**. Se a transição não está na tabela, ela não existe.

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

**Como conferir a Sepolia.** Abra o [estado público da âncora no Render](https://cartorio-digital-p2f1.onrender.com/api/publico/ancora) para ver a configuração e o endereço declarado pelo servidor, sem criar sandbox. Para verificar a implantação na rede, abra uma execução bem-sucedida de **Implantar contratos Sepolia** no [repositório da equipe](https://github.com/dugrossi/HackathonGlina/actions/workflows/sepolia.yml) ou na [fork do Davi](https://github.com/westery00/HackathonGlina-davi/actions/workflows/sepolia.yml). O resumo da execução traz os cinco endereços e os links do Etherscan, inclusive o da ancoragem sintética. O [guia de implantação](docs/implantacao-sepolia.md) registra a última verificação da demo e explica como comparar o endereço configurado com o contrato publicado.

**Âncora na Sepolia (opcional):** o contrato `AncoraAuditoria` ([`contracts/`](contracts/README.md)) emite `Ancorado(bytes32 hash, string sandbox)`. A âncora só liga com três variáveis de ambiente, só assina em rede de teste (chainId 11155111) e recusa trilha adulterada. Sem configuração, responde "âncora desativada" e nada muda. Nenhum dado pessoal vai para a rede, e nem o id do sandbox: ele dá acesso ao sandbox (`X-Sandbox`), então a rede recebe só um rótulo derivado e irreversível (`sb-` + hash), que também fica na trilha para conferência.

- **Automática:** com a âncora configurada, **cada execução de quinhão publica o hash da trilha em segundo plano**. A resposta da execução não espera a rede e não muda de formato. Quando a transação é confirmada, a trilha ganha o evento "Hash da trilha ancorado na rede de teste" (papel Sistema, objeto `sepolia_tx:<tx>`), com o link do Etherscan, o bloco e quantos eventos o hash cobre. Se a rede falhar, a execução continua valendo e só a âncora não acontece (a última falha aparece em `GET /api/auditoria/ancora`). Tetos protegem o ETH de teste: 3 ancoragens automáticas por sandbox e 20 por hora no servidor (`ANCORA_AUTO_MAX_POR_SANDBOX`, `ANCORA_AUTO_MAX_POR_HORA`; `ANCORA_AUTOMATICA=0` desliga).
- **Sob demanda:** `POST /api/auditoria/ancorar` (botão "Ancorar hash agora" da tela de Auditoria) publica o último hash na hora. A chamada à rede acontece fora da transação do banco, que nunca fica travado esperando a Sepolia.
- **Uma transação por vez:** o envio é serializado por conta, com controle de nonce (mesmo com o nó atrasado) e uma nova tentativa se o nonce estiver ocupado.

---

## Arquitetura

- **Backend:** Python 3.13 + FastAPI + SQLAlchemy 2 + SQLite.
- **Regras:** YAML (PyYAML), validadas por esquema Pydantic.
- **Documentos fictícios:** assinatura Ed25519 com a biblioteca `cryptography`.
- **Âncora (opcional):** contrato Solidity testado com Foundry; assinatura com `eth-account` e RPC só com a biblioteca padrão.
- **Mercado secundário (rede de teste):** `RegistroCarteiras`, `CotaLina` (ERC-20 permissionado, inspirado no ERC-3643), `DolarTeste` e `MercadoSecundario`, com o AccessControl da OpenZeppelin 5.1 e testes Foundry (unitários, fuzz e invariantes). O backend espelha as mesmas regras (`app/motor/mercado.py`).
- **Frontend:** SPA responsiva em HTML, CSS e JavaScript sem dependências de build, servida pelo próprio FastAPI a partir de `frontend/dist`. O código-fonte editável fica em `frontend/src`.
- **Deploy:** um único serviço web no Render (`render.yaml`, Python fixado, healthcheck `/api/saude`).

**Sandbox por visitante:** todas as tabelas têm `sandbox_id`, de modo que avaliadores simultâneos não interferem um no outro. Há limite de criação por IP por hora e limpeza dos sandboxes com mais de 24 horas.

**Concorrência:**
- toda escrita começa com `BEGIN IMMEDIATE`, o que serializa as transações;
- índice único em `execucao.quinhao_id`, em `confirmacao(caso, guardião)` e em `recusa(caso, guardião)`;
- trava otimista (`lock_versao`) nas linhas com estado;
- cabeçalho `Idempotency-Key` em `POST /api/quinhoes/{id}/executar` (a chave vale por sandbox).

**Defesa em profundidade:** antes de executar, `condicoes_execucao()` refaz as 9 checagens (a última é a das regras de transferência do mercado), mesmo que o quinhão já esteja PRONTO. As recusas também vão para a trilha (`recusado:<acao>`), sem dado pessoal: dizem quem tentou, o quê e qual regra barrou.

**Erros:** todo erro tem o corpo `{"erro", "mensagem", ...}` em português. 403, 404, 409 e 422 estão documentados em todas as rotas do `/docs`, e o 500 nunca mostra stack trace.

```
app/dominio/             estados (como dados), erros e rótulos em português
app/motor/               regras, parecer (função pura), penalidade e venda, mercado (espelho dos contratos)
app/servicos/            cartorio (ações), mercado, transicoes, auditoria, invariantes, ancora, roteiro, tour, sandboxes, seeds
app/api/                 rotas REST e modelo de erro
regras/                  A.yaml, B.yaml, estrutura.yaml, exemplos/C.yaml
tests/                   testes + cliente ASGI próprio
api_tester.py            testador de ponta a ponta contra a API no ar
contracts/src/           ISucessao, AncoraAuditoria, RegistroCarteiras, CotaLina, DolarTeste, MercadoSecundario, Bloqueios
contracts/test/          testes Foundry (por regra, fuzz e invariantes)
contracts/demo/          roteiro na rede de teste com operações aprovadas e bloqueadas
docs/                    invariantes, o que resolve, Interface de Sucessão, mercado secundário, guia de teste do D-9, licenças
render.yaml              deploy
```

### Mapa do código (ler nesta ordem)

| Arquivo | O que tem | Por que importa |
|---|---|---|
| `app/dominio/estados.py` | As 3 máquinas de estados **como dados** | Se a transição não está na tabela, ela não existe |
| `app/servicos/transicoes.py` | `transicionar()`: a ÚNICA porta de mudança de estado | Muda o estado e grava a auditoria na mesma transação |
| `app/servicos/auditoria.py` | Trilha encadeada por SHA-256 | Adulterou → `verificar()` acusa |
| `regras/A.yaml`, `regras/B.yaml`, `regras/exemplos/C.yaml` | As regras fictícias | País novo = arquivo novo |
| `app/motor/regras.py` | Esquema, vigência e combinação "a mais exigente" | Regras de conexão no topo do arquivo |
| `app/motor/parecer.py` | Função **pura**: regra + fatos → APROVA, NEGA, PEDE_DOCUMENTOS ou PENDENTE, com a fala da Lina | Explicável e fácil de testar |
| `app/motor/penalidade.py` | Penalidade e simulação das saídas | `8% × meses restantes / 24` |
| `app/servicos/cartorio.py` | Todas as ações: permissão → condição → transição | O coração do sistema |
| `app/servicos/invariantes.py` | Verificador **independente** das 12 invariantes (inclui conservação da partilha) | Prova que nada sai fora das regras |
| `app/motor/mercado.py` | Regras de transferência e de preço do mercado secundário, **espelho dos contratos** | Mesmo código e mesmo motivo na rede e no cartório |
| `app/servicos/mercado.py` | Carteiras aprovadas, ofertas, propostas, liquidação e a ponte com a sucessão | Na rede, uma carteira aprovada é um endereço com um sim ou um não |
| `app/servicos/documentos.py` | Documentos fictícios assinados (Ed25519) | Autenticidade ≠ validade ≠ autorização |
| `app/servicos/seeds.py` | As duas famílias e a "gaveta" de documentos de cada persona | Os dados da demo |
| `app/api/rotas.py` | Rotas REST | O contrato com o front |
| `app/api/erros_http.py` | Modelo único de erro e tratadores (422, 404, 500…) | Todo erro fala português e nunca mostra stack trace |
| `app/servicos/roteiro.py` | As jornadas da demo como dados (`GET /api/demo/roteiro`), com a tela de cada passo | O tour guiado e o vídeo saem daqui |
| `app/servicos/tour.py` | O servidor executa um passo do roteiro por vez, em ordem, com trava contra dois cliques | O front só mostra o passo e um botão |
| `app/dominio/rotulos.py` | Nomes em português de estados, ações, documentos e condições (`GET /api/demo/rotulos`) | Um teste quebra se surgir ação sem rótulo |
| `contracts/src/ISucessao.sol` | A Interface de Sucessão: as 4 chamadas do cartório para a cota | Qualquer cota permissionada se liga ao cartório |
| `app/servicos/sandboxes.py` | Limite por IP e limpeza dos sandboxes | Demo pública que aguenta a banca |
| `app/servicos/ancora.py` + `contracts/` | Âncora opcional na Sepolia | A trilha pode ser provada fora do nosso servidor |
| `tests/cliente.py` | Cliente de testes ASGI sem dependências | Evita o `httpx` (certifi é MPL-2.0) |
| `app/db.py` | SQLite com `BEGIN IMMEDIATE` e gatilhos na trilha | Como a concorrência é resolvida |

---

## Como rodar localmente

```bash
git clone <repositório> && cd <repositório>
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # API em http://localhost:8000/docs
```

O mesmo serviço entrega o portal em `http://localhost:8000` e a API em `http://localhost:8000/docs`. O código editável do front fica em `frontend/src`; instruções complementares estão em [`frontend/README.md`](frontend/README.md). As rotas por tela estão em [Contrato da API para o front](#contrato-da-api-para-o-front), e o deploy em [Deploy no Render](#deploy-no-render-passo-a-passo).

## Testes

**Validação registrada em 03/12/2026:** no repositório oficial, o commit [`cb0f33e`](https://github.com/dugrossi/HackathonGlina/commit/cb0f33ed4cbe55899215ca474a29861010c7e5b3) passou nos jobs de API (338 testes Python, contados no log), contratos (84 testes Foundry), front-end (32 verificações de regressão e igualdade de `src`/`dist`) e navegador (58 etapas em três jornadas, 27 telas auditadas, zero violações sérias/críticas e zero telas com transbordamento horizontal). [Evidências no GitHub Actions](https://github.com/dugrossi/HackathonGlina/actions/runs/47178538843). A alteração de cadastro sem convite também passou nos quatro jobs da [CI da fork](https://github.com/westery00/HackathonGlina-davi/actions/runs/47180440126). Os resultados referem-se aos commits indicados; não substituem a homologação do deploy público.

A candidata `front-integrado` preserva a interface de Luigi e incorpora verificações de saldo, versões normativas, comprovante e bloqueio de repetição incerta. O CI desta branch inclui três jornadas no Chromium com API real; confira os resultados do SHA efetivamente entregue antes de anunciar a validação.

```bash
python -m pytest -q                  # suíte Python (contagem varia por commit)
node frontend/tests/startup.mjs      # regressão do front (DOM e API simulados)
(cd contracts && forge test -vv)      # suíte Foundry
python api_tester.py --base-url http://localhost:8000 --include-destructive
                                     # testador de ponta a ponta contra a API no ar (649 checagens, só biblioteca padrão)
```

O GitHub Actions (`.github/workflows/testes.yml`) roda os três (API, front e contratos) em todo push e pull request.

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
- **Auditoria:** gatilho recusa UPDATE e DELETE; adulteração quebra a cadeia; trilha sem dados pessoais; recusas registradas; âncora com nó RPC simulado; ancoragem automática (`tests/test_ancora_automatica.py`): resposta da execução inalterada, hash publicado igual ao da trilha, id do sandbox fora da rede, falha de rede sem efeito na execução, trilha adulterada nunca ancorada, tetos por sandbox e por hora, nonces distintos com envios concorrentes e banco livre enquanto a rede responde.
- **API e demo:** matriz de permissões (OWASP), modelo único de erro e OpenAPI, erro 500 sem stack trace, relógio, limite e limpeza de sandboxes, **expiração do sandbox (`expira_em` e 410 em toda rota com `X-Sandbox`, vencido ou desconhecido, sem executar nem gravar nada)**, `DEMO_MODE`, `render.yaml` coerente, nenhuma dependência copyleft, e o **roteiro da demo executado passo a passo**.
- **Tour e front:** as três jornadas inteiras pelo tour do servidor; passos em ordem, sem repetir e sem dois cliques simultâneos; limite por IP também no tour; o progresso sai junto com o sandbox; toda tabela com `sandbox_id` entra na limpeza; rótulos para todo estado e toda ação da trilha; a Chiara vê o caso e contesta; o "Estou bem" com caso aberto; condições com data em Brasília; código de acesso sem hífen.
- **Invariantes:** 30 sequências × 60 ações aleatórias (guiadas e caóticas, incluindo recusas, arquivamento, busca ativa, relógio voltando e o mercado secundário), com as 12 invariantes conferidas **depois de cada ação** por um verificador independente. As invariantes 9 a 11 são do mercado; a 12 verifica a conservação da partilha: ninguém fora da lista movimenta, tudo se conserva, e cada quinhão move cotas uma vez, junto com a execução. Na rede, o teste de invariantes do Foundry faz o mesmo com 128 rodadas × 60 ações. Para rodar mais: `INVARIANTES_SEQUENCIAS=300 pytest tests/test_invariantes.py`.

O verificador de invariantes também está na API: `GET /api/auditoria/invariantes`.

**Testador externo (`api_tester.py`):**
- Conta as histórias de verdade contra a API no ar (local ou no Render) e gera `report.md` e `report.json`.
- Lê o `/openapi.json` e acusa qualquer rota que nenhum teste chamou.
- Blocos: jornada, concorrência, contestação, titular, regras, segurança, validação de corpo em todas as rotas, auditoria, assessor, recusas, demo, roteiro, mercado secundário e front (tour, rótulos e campos para as telas).
- Suba a API com `SANDBOX_LIMITE_POR_HORA=1000` para ele poder criar vários sandboxes.

---

## Contrato da API para o front

Cabeçalhos em toda chamada: `X-Sandbox` (vem de `POST /api/demo/sandbox`) e `X-Persona` (chave da pessoa: `sofia`, `ana`, `eduardo`…). A documentação interativa fica em `/docs`.

| Tela | Rotas |
|---|---|
| Início da demo | `GET /api/demo/roteiro`, `POST /api/demo/sandbox`, `GET /api/demo/personas` (com `papel` e `tela_inicial`), `GET /api/demo/relogio`, `POST /api/demo/relogio/avancar`, `POST /api/demo/relogio/voltar`, `GET /api/demo/rotulos` |
| Tour guiado | `POST /api/demo/roteiro/{jornada}/passos/{n}`, `GET /api/demo/roteiro/{jornada}/progresso` |
| Minha sucessão (titular) | `GET /api/titular/sucessao`, `POST /api/titular/instrucoes`, `POST /api/titular/prova-de-vida` |
| Comunicar falecimento e acompanhar protocolo | `POST /api/eventos`, `POST /api/casos/{id}/documentos`, `GET /api/meus-casos`, `GET /api/casos/{id}` |
| Caixa de entrada | `GET /api/caixa-de-entrada` |
| Assessor (busca ativa) | `GET /api/assessor/fila`, `POST /api/quinhoes/{id}/contatos`, `POST /api/sistema/busca-ativa` |
| Portal do beneficiário | `POST /api/acesso`, `GET /api/quinhoes/{id}`, `POST .../identidade`, `POST .../documentos`, `GET .../simulacao`, `POST .../escolha` |
| Acho que sou beneficiário | `POST /api/publico/sou-beneficiario` (responde sempre a mesma coisa) |
| Guardião | `GET /api/meus-casos`, `GET /api/casos/{id}`, `POST /api/casos/{id}/confirmacoes`, `POST /api/casos/{id}/recusas` |
| Contestar | `GET /api/meus-casos` (`pode_contestar`, `prazo_contestacao`), `POST /api/casos/{id}/contestacoes` |
| Analista | `GET /api/analista/fila`, `POST /api/quinhoes/{id}/revisao`, `POST /api/contestacoes/{id}/decisao`, `POST /api/casos/{id}/arquivamento` |
| Executor | `GET /api/executor/fila` (com a lista de condições), `POST /api/quinhoes/{id}/executar` + `Idempotency-Key` |
| Mercado secundário | `GET /api/mercado`, `GET /api/mercado/carteiras`, `GET /api/mercado/minha-carteira`, `GET /api/mercado/ofertas/{id}`, `GET /api/mercado/simulacao`, `POST /api/mercado/verificar`, `POST /api/mercado/transferencias`, `POST /api/mercado/ofertas`, `POST /api/mercado/ofertas/{id}/propostas`, `POST /api/mercado/propostas/{id}/aceite`, `POST /api/mercado/propostas/{id}/liquidacao`, `POST .../cancelamento`, `POST /api/mercado/carteiras/{endereco}/aprovacao` (analista), `GET /api/mercado/codigos` |
| Trilha | `GET /api/auditoria`, `GET /api/auditoria/verificar`, `GET /api/auditoria/invariantes`, `POST /api/demo/simular-adulteracao`, `GET /api/auditoria/ancora`, `POST /api/auditoria/ancorar` |
| Regras | `GET /api/regras`, `GET /api/regras/exemplo-C`, `POST /api/regras` (analista), `POST /api/motor/simular` |
| Diagrama | `GET /api/maquinas` (as máquinas em JSON) |

`GET /api/demo/documentos` devolve a "gaveta" de documentos fictícios da persona: o front só precisa listar e enviar o JSON. O placar do reconhecimento facial é **simulado**: o front envia `placar_facial_simulado`, por exemplo com um controle deslizante.

### Detalhes do contrato

- **Tour guiado pelo servidor:** `POST /api/demo/roteiro/{jornada}/passos/{n}` executa o passo `n` chamando a própria rota do passo, com as mesmas permissões e regras de uma chamada normal, e confere o resultado com o `espera` do roteiro.
  - **O passo 1 cria um sandbox novo** e devolve o id em `sandbox`; os passos seguintes usam esse id no `X-Sandbox`.
  - A resposta traz:
    - `passo` (com `tela`, a página do front, e `fala`);
    - `resposta` (status e corpo);
    - `confere` e `divergencias`;
    - `variaveis` guardadas (`caso_id`, `codigo`, `quinhao`…);
    - `proximo_passo`.
  - O servidor reserva o passo antes de executá-lo. Um passo fora de sequência ou já reservado retorna **409**. Se o resultado divergir ou a execução ficar incerta, consulte o progresso e recomece em um sandbox novo.
  - **A jornada só avança quando o passo confere** com o roteiro. Um resultado inesperado (um 500, um 403 onde se esperava 200, um campo diferente) fica no histórico com as `divergencias`, `avancou` vem `false` e o próximo clique é no mesmo passo (ou recomece pelo passo 1).
  - `GET /api/demo/roteiro/{jornada}/progresso` diz onde o visitante parou, para retomar depois de recarregar a página.
  - O limite de sandboxes por IP vale também aqui.
- **Rótulos:** `GET /api/demo/rotulos` dá nomes em português para estados (por máquina), ações da trilha (inclusive `recusado:<acao>`), documentos, saídas, condições de execução, itens e resultados do parecer, papéis, canais e jurisdições. Assim o front não precisa inventar nomes nem perder acentos.
- **Meus casos:** `GET /api/meus-casos` lista os protocolos que a persona pode acompanhar:
  - os que ela comunicou;
  - os em que é guardiã da instrução congelada;
  - **os em que é parte interessada**: beneficiária ou representante de qualquer versão, como a Chiara;
  - todos, para o assessor.

  Cada caso (`GET /api/casos/{id}`) traz:
  - `minha_relacao`;
  - `pode_contestar` (as mesmas condições da rota de contestação);
  - `prazo_contestacao` (`aberto`, `ate` e `ate_brasilia`);
  - `contestacao_alcance`.
- **"Estou bem" do titular:** `GET /api/titular/sucessao` traz `caso_ativo` (`id`, `protocolo`, `estado`, `comunicado_em`) e `pode_provar_vida`. Ele é verdadeiro com alerta de inatividade **ou** com caso aberto (alarme falso), e falso depois de qualquer execução, quando a API recusa. O campo `prova_de_vida_motivo` diz qual dos dois.
- **Personas:** cada uma vem com `papel`, o papel na história (ex.: "Representante legal do Luca"), e `tela_inicial`, a página do front por onde começa.
- **Executor:** cada item de `condicoes` tem `condicao`, `nome` legível, `ok` e `detalhe`. O prazo vem em horário de Brasília (`01/01/2027 14:26 (Brasília)`) e também em ISO, em `prazo_fim`.
- **Código de acesso:** o formato é `XX-XXXX` (ex.: `6C-E8BE`). A API aceita também minúsculas, espaços e sem o hífen.
- **Expiração do sandbox:** `POST /api/demo/sandbox`, `GET /api/demo/relogio` e as rotas de avançar e voltar o relógio trazem `expira_em` (criação + `SANDBOX_TTL_HORAS`, no relógio real) e `ttl_horas`.
  - Adiantar o relógio da demo para pular prazos não encurta a vida do sandbox.
  - Toda rota com `X-Sandbox` confere o sandbox **antes** de fazer qualquer coisa. Vencido ou desconhecido, ela responde 410 `sandbox_expirado`, com `motivo` e `expirou_em`. Nada é executado, e nem a tentativa vai para a trilha.
  - Antes disso, um `X-Sandbox` desconhecido podia devolver 200 com dados vazios, ou 500 no relógio.
  - O portal trata o 410 criando outro sandbox.
- **Instrução por beneficiário:** cada item de `indicacoes` em `POST /api/titular/instrucoes` aceita `observacao` (até 500 caracteres). Ela aparece no histórico do titular (`GET /api/titular/sucessao`) e, para o beneficiário ou o representante, em `GET /api/quinhoes/{id}` → `instrucao_do_titular`, **só depois da identidade verificada**. O texto nunca entra na trilha; só o hash da instrução o cobre.
- **Canais de aviso (e-mail, SMS, WhatsApp):** cada indicação aceita `canais` (padrão `["email", "sms"]`). O aviso discreto, e o reenvio do código na busca ativa, saem pelos canais que o **titular** cadastrou, para o beneficiário ou para o representante do menor. Nos seeds, a Sofia recebe por WhatsApp e e-mail. A caixa simulada (`GET /api/caixa-de-entrada`) mostra o `canal` de cada mensagem.
- **Guardião discorda do evento:** `POST /api/casos/{id}/recusas {motivo}`. O motivo só aparece para o analista, na fila. Para sair de `ANALISE_HUMANA`, o analista arquiva com `POST /api/casos/{id}/arquivamento {justificativa, documento_externo}` (caso `ARQUIVADO`) ou o titular prova que está vivo (caso `REVOGADO`). `GET /api/analista/fila` traz `recusas` e `impasses` (com `recusas`, `confirmacoes_feitas` e `necessarias`); `GET /api/casos/{id}` traz `recusas` e `minha_manifestacao`.
- **Busca ativa:** roda dentro de `sincronizar()` (chamado ao avançar o relógio, escolher e executar) e na rota `POST /api/sistema/busca-ativa`. O assessor registra cada tentativa em `POST /api/quinhoes/{id}/contatos {canal, resultado, nota?}`; a trilha guarda canal e resultado, nunca a nota. `localizado` reenvia o código e conclui a busca; usar o código ou sair de `NOTIFICADO` também a conclui. O contato vem do representante, se o beneficiário for menor.
- **Mercado secundário (ponte com o D-9):**
  - **Carteiras.** `GET /api/demo/personas` traz `carteira: {endereco, aprovada}` para cada persona cliente. Titulares e a investidora Inês começam aprovados. O Otto nunca fez cadastro. Os beneficiários entram na lista quando o cartório verifica a identidade deles; o menor nunca entra.
  - **Painel.** `GET /api/mercado` traz `ofertas_abertas`; cada oferta traz `quantidade` e o mesmo valor em `cotas`.
  - **Venda do quinhão.** Ao escolher `venda_secundario` (`POST /api/quinhoes/{id}/escolha`), o cartório cria a oferta: `GET /api/quinhoes/{id}` → `oferta_no_mercado`, com `faixa` (piso, tela, referência) e `historico` de propostas. Quem compra propõe (`POST /api/mercado/ofertas/{id}/propostas {preco_por_cota_usd}`) e o beneficiário aceita (`POST /api/mercado/propostas/{id}/aceite`). A liquidação acontece na execução do quinhão, e os `detalhes` trazem o preço, o spread, a tarifa, o líquido e o comprador. Sem proposta aceita, a execução fica bloqueada com o motivo; o beneficiário pode mudar a escolha enquanto nada foi executado.
  - **Outras saídas.** Em portabilidade, custódia e resgate, `detalhes.movimento` traz os endereços e a referência do quinhão.
  - **Bloqueios.** São 422 `regra_violada` com `codigo_bloqueio` (o mesmo número do contrato), `regra: "mercado:<nome>"` e a mensagem em português com o próximo passo. A lista completa está em `GET /api/mercado/codigos`.
- **Âncora na Sepolia (opcional):** só liga com `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` e `ANCORA_CONTRATO`; sem elas, `GET /api/auditoria/ancora` responde "âncora desativada". Ligada, cada execução de quinhão ancora a trilha em segundo plano (sem mudar a resposta de `POST /api/quinhoes/{id}/executar`), e `GET /api/auditoria/ancora` traz também `automatica` (ligada, tetos e `ultima_falha`) e as `ancoragens` do sandbox com `tx`, `explorador`, `rotulo_publico` e `confirmacao_rede`. `POST /api/auditoria/ancorar` é para a persona `auditoria` ou o analista e nunca expõe a chave. A assinatura usa `eth-account` (MIT), em `requirements-ancora.txt`.
- **Roteiro da demo:** `GET /api/demo/roteiro` devolve três jornadas como dados: `sofia` (caminho feliz com a venda no mercado secundário, bloqueios de carteira e de preço, adulteração), `moretti` (menor, v3 bloqueada, contestação) e `extras` (alarme falso, guardiões que discordam, Jurisdição C ao vivo). Cada passo traz `persona`, `persona_nome`, `metodo`, `rota`, `corpo` (com os documentos fictícios reais), `cabecalhos`, `espera` (status e campos), `guardar` (o que capturar para os passos seguintes, como o código da mensagem) e, nos momentos-chave, uma `fala` para o vídeo. O front monta o tour guiado a partir disso. `tests/test_roteiro.py` executa todos os passos pela API, então o roteiro nunca fica desatualizado.
- **Relógio da demo:** `GET /api/demo/relogio` devolve `agora_utc`, `agora_brasilia` (UTC−3, o que a tela deve mostrar) e `adiantado_em_dias`. `POST /api/demo/relogio/avancar {dias}` pula prazos; `POST /api/demo/relogio/voltar` zera o avanço e fica na trilha. A trilha nunca anda para trás: se algo já foi registrado com o relógio adiantado (por exemplo, um quinhão que virou `PRONTO`), o relógio volta só até esse registro e a resposta explica. Para recomeçar do zero, crie um sandbox novo.

### Erros: um formato só

Toda resposta de erro tem o corpo `{"erro": codigo, "mensagem": texto em português, ...contexto}` (modelo `ErroOut`, em `app/api/erros_http.py`).

| Status | `erro` | Quando |
|---|---|---|
| 403 | `permissao_negada` | A persona não pode fazer a ação |
| 404 | `nao_encontrado` | Pessoa, caso, quinhão, código ou rota inexistente |
| 405 | `metodo_nao_permitido` | Método HTTP errado na rota |
| 409 | `transicao_invalida`, `ja_executado` | A ação não existe no estado atual |
| 422 | `regra_violada` | Regra de negócio (vem com `regra`, às vezes `pendentes` ou `codigo_bloqueio`) |
| 422 | `dados_invalidos` | Corpo ou cabeçalho fora do formato (vem com `campos`) |
| 410 | `sandbox_expirado` | O `X-Sandbox` não vale mais: passou de `SANDBOX_TTL_HORAS` (`motivo: "expirado"`, com `expirou_em`) ou o servidor não o conhece, porque foi limpo ou a demo reiniciou (`motivo: "nao_encontrado"`). Nada é executado: crie outro sandbox |
| 429 | `limite_excedido` | Muitas demos criadas pelo mesmo IP na última hora |
| 500 | `erro_interno` | Falha inesperada: sem stack trace na resposta, com `referencia` para achar o erro no log |

### Demo pública: limite e limpeza

| Variável | Padrão | Efeito |
|---|---|---|
| `SANDBOX_LIMITE_POR_HORA` | `20` | Máximo de `POST /api/demo/sandbox` por IP por hora (429 `limite_excedido` acima disso) |
| `SANDBOX_TTL_HORAS` | `24` | Validade de cada sandbox. `POST /api/demo/sandbox` e `GET /api/demo/relogio` devolvem `expira_em`. Depois disso, toda rota com `X-Sandbox` responde 410 `sandbox_expirado`, e o sandbox é apagado no startup e em `POST /api/sistema/limpar-sandboxes` |
| `SANDBOX_SAL` | aleatório por processo | Sal do hash do IP. O IP em si nunca é guardado |
| `DEMO_MODE` | `1` | Com `1`, `POST /api/demo/simular-adulteracao` funciona (e fica marcado na trilha como simulação). Com qualquer outro valor, responde 403 |

O IP vem do último item de `X-Forwarded-For` (o que o proxy do Render viu). A trilha continua só-inserção: o gatilho só deixa apagar linhas de um sandbox inteiro marcado para retenção (`limpeza_autorizada`), e a marca é removida logo depois.

## Deploy no Render (passo a passo)

O arquivo `render.yaml`, na raiz do repositório, já descreve o serviço: Python **3.13.5** fixado (o Render usa 3.14 por padrão em serviços novos), dependências com versão fixa e healthcheck em `/api/saude`.

1. No Render: **New → Blueprint**, conecte o GitHub e escolha este repositório e a branch que vai para a demo.
2. Confira o resumo (um serviço web, plano free) e clique em **Apply**. O primeiro build leva poucos minutos.
3. Abra `https://<nome>.onrender.com/docs` e crie um sandbox (`POST /api/demo/sandbox`). Se `/api/saude` responder `{"ok": true}`, está no ar.
4. **Cold start:** o plano free "dorme" depois de 15 minutos sem acesso, e o primeiro acesso leva cerca de 1 minuto. Durante a avaliação (05 a 07/12), configure um ping gratuito (UptimeRobot, cron-job.org ou similar) em `GET /api/saude` a cada 10 minutos.
5. **Banco:** o SQLite do plano free é apagado a cada deploy ou reinício. Isso não atrapalha, porque cada visitante cria o próprio sandbox. Um sandbox antigo passa a responder 410 `sandbox_expirado`, e o portal cria outro sozinho, sem repetir a operação.
6. **Front (P2):** o portal é estático (HTML, CSS e JS sem build) e vai no repositório em `frontend/dist`; o FastAPI o serve na raiz. Não precisa mudar o `buildCommand`.
7. **Âncora na Sepolia (opcional):** preencha `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` e `ANCORA_CONTRATO` em **Environment** no painel. Elas nunca vão para o repositório. Com as três, a tela de Auditoria mostra a âncora "Ativa" e cada execução de quinhão já ancora a trilha sozinha (os tetos `ANCORA_AUTO_*` vêm no `render.yaml`). Passo a passo em [`docs/implantacao-sepolia.md`](docs/implantacao-sepolia.md).

As variáveis da demo (`DEMO_MODE`, `SANDBOX_*`) já vêm no `render.yaml`; `SANDBOX_SAL` é gerado pelo Render.

---

## Requisito → rota → teste

Rotas com o prefixo `/api`. Os testes ficam em `tests/`.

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
| Duas famílias em países diferentes, com menor, conflito e regra local que impede recebimento direto | `POST /demo/sandbox`, `GET /demo/personas`, `GET /demo/roteiro`, `POST /demo/roteiro/{jornada}/passos/{n}` | `test_21`, `test_22`, `test_14`, `test_cada_passo_do_roteiro_funciona_de_verdade`, `test_jornada_inteira_pelo_tour_confere_em_todos_os_passos` |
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
| Portabilidade e resgate ligados ao mercado secundário do D-9 (Interface de Sucessão) | grupo "interface de sucessão" no `/docs`: `POST /eventos`, `POST /quinhoes/{id}/identidade`, `POST /quinhoes/{id}/executar`, `POST /titular/prova-de-vida`, `POST /casos/{id}/arquivamento`; e `GET /quinhoes/{id}/simulacao`, `POST /quinhoes/{id}/escolha` (`venda_secundario`), `/api/mercado/*` | `contracts/test/InterfaceSucessao.t.sol`, `tests/test_mercado_secundario.py`, `test_mercado_regras.py`, `test_mercado_api.py`, `test_mercado_paridade.py`, `contracts/test/MercadoSecundario.t.sol`, `CotaLina.t.sol`, `RegistroCarteiras.t.sol`, `Invariantes.t.sol` |
| Testes que provam que nenhuma transferência acontece fora das regras | `GET /auditoria/invariantes` | `test_27`, `test_27b`, `test_27c`, `contracts/test/Invariantes.t.sol` |
| Rede de teste (tag do desafio) | `GET /auditoria/ancora`, `POST /auditoria/ancorar`, ancoragem automática na execução, `contracts/demo/demo-rede-de-teste.sh` | `tests/test_ancora.py`, `tests/test_ancora_automatica.py`, `contracts/test/*.t.sol` |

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
- **Mercado secundário em duas camadas.** Os contratos foram testados localmente com Foundry. O roteiro `contracts/demo/demo-rede-de-teste.sh` permite implantá-los em rede de teste e demonstrar operações aprovadas e bloqueadas. A implantação em Sepolia e os links do explorador ainda precisam ser comprovados. A demo pública usa o espelho no cartório, com as mesmas regras e códigos, sem chamar a rede a cada operação. A cotação de tela é fixa na demo, e a prova de reservas do D-9 não foi feita.
- **Documentos, emissores, custodiantes e canais de mensagem são simulados.** Não há integração com cartórios, registros civis, bancos, e-mail, SMS ou WhatsApp reais: tudo cai na caixa de entrada simulada.
- **Demo temporária.** O banco SQLite do plano gratuito do Render é apagado a cada reinício, e os sandboxes expiram em 24 horas. O relógio da demo nunca volta para antes de um registro já feito.
- **Âncora opcional.** Só funciona com o contrato implantado na Sepolia e as variáveis configuradas. Ligada, é automática após cada execução de quinhão (com tetos por sandbox e por hora) e também sob demanda. A confirmação depende da rede de teste: se ela demorar mais de 60 s, o evento fica registrado como "pendente", e o Etherscan mostra o estado final.
- **Contas do portal só no navegador.** As contas de teste e as criadas com e-mail ficam no navegador de quem usa a demo (senha com PBKDF2 e sal). Não é autenticação de servidor: o que vale é a permissão conferida pela API a cada ação.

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
| Front (HTML, CSS e JavaScript próprios, sem dependências nem build) | MIT (este repositório) |
| Fontes DM Sans e Manrope (carregadas do Google Fonts, não copiadas) | SIL Open Font License 1.1 |
| Mascote Lina | Uso conforme orientações do Hacklab Glina |

Os testes da API **não** usam `httpx`, porque ele depende do `certifi` (MPL-2.0). No lugar dele, usam um cliente ASGI próprio, só com a biblioteca padrão (`tests/cliente.py`).

## Declaração de uso de IA

A equipe utilizou ferramentas de inteligência artificial como apoio ao desenvolvimento e à documentação do Meu Cartório:

- **Claude e Claude Code (Anthropic):** interpretação do enunciado, planejamento da arquitetura, máquinas de estados, regras fictícias, geração e revisão do backend, API, testes, contratos Solidity, configuração de deploy e documentação, conforme o registro anterior do projeto.
- **ChatGPT (OpenAI):** desenvolvimento e revisão do frontend, experiência do usuário, responsividade, acessibilidade, alto contraste, criação da identidade visual e do logotipo, integração com a API, diagnóstico de falhas, testes de regressão e documentação.

As ferramentas foram utilizadas como apoio à implementação, não como autoridade jurídica. As regras, dados e personagens da demonstração são fictícios. A equipe é responsável por revisar o resultado, validar o funcionamento por meio dos testes e verificar as licenças e os termos de uso aplicáveis ao material entregue.

Antes da submissão, a equipe deverá confirmar se houve uso de outras ferramentas de IA nos testes, no vídeo ou nos slides, complementando esta declaração se necessário.

## Equipe e créditos

| Integrante | Responsabilidade |
|---|---|
| **Luigi Berzaghi Hernandes Sespedes** | Backend — desenvolvimento da API, lógica do sistema e integração das regras de sucessão. |
| **Davi Henrique Vianna Braum** | Frontend — desenvolvimento da interface, experiência do usuário, responsividade, acessibilidade e identidade visual. |
| **Eduardo Grossi Prequero** | Testes e colaboração transversal — validação dos fluxos, identificação de falhas e apoio às demais etapas do desenvolvimento. |

**Hacklab Glina 2026 — Desafio 06: Cartório Digital.** A equipe confirma que está definitivamente formada na plataforma e que obteve o bônus de 10 pontos relativo ao check-in da live de 27/11/2026.

**Referências:**
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [W3C Verifiable Credentials Data Model](https://www.w3.org/TR/vc-data-model/)
- Catálogo de desafios e edital do Hacklab Glina 2026
