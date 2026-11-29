# Cartório Digital — Projeto Hackathon

## Visão Geral
Sistema de registro e execução de sucessão patrimonial internacional para ativos digitais. O objetivo é permitir o cadastro de beneficiários, verificação de identidade/óbito e aplicação automatizada de regras de múltiplas jurisdições com trilha de auditoria imutável.

## Escopo: Tecnologia vs. Lei
- **O que a tecnologia resolve:** Registro versionado de beneficiários e percentuais (soma 100%), orquestração de estados, validação cruzada de confirmações (2 de 3 pessoas de confiança), aplicação determinística de regras fictícias por país, cálculo de penalidades de resgate e geração de trilha de auditoria sem exposição de dados sensíveis.
- **O que depende de processo jurídico/humano:** Autenticidade legal da certidão de óbito fora do sistema, resolução de disputas judiciais/inventários litigiosos, validação de tutela de beneficiários menores de idade e homologação legal efetiva em cada país real.

## Estrutura do Projeto
- `docs/`: Configurações das regras fictícias de cada jurisdição (A e B).
- `src/`: Código-fonte modular dividido por responsabilidade (máquina de estados, motor de regras, segurança OWASP, auditoria, etc.).
- `tests/`: Suíte de testes focada em transições de estado, concorrência, regras de negócio e controle de acesso.

## 🔄 Fluxograma da Arquitetura e Máquina de Estados

```mermaid
flowchart TD
    %% Estilo dos nós
    classDef estado fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#fff;
    classDef decisao fill:#312e81,stroke:#818cf8,stroke-width:2px,color:#fff;
    classDef bloqueio fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fff;
    classDef fim fill:#064e3b,stroke:#34d399,stroke-width:2px,color:#fff;

    A([Início: Titular cadastra plano]):::estado --> B{Percentuais somam 100%<br/>e sem duplicados?}:::decisao
    B -- Não --> B_ERR[Rejeita cadastro<br/><i>verification.py</i>]:::bloqueio
    B -- Sim --> C[REGISTRADO<br/><i>state_machine.py</i>]:::estado

    C -- Titular altera dados --> C
    C -- Evento sucessório reportado --> D[EVENTO_COMUNICADO<br/><i>notification.py localiza beneficiário</i>]:::estado

    D -- Titular prova estar vivo --> REV[REVOGADO<br/>Processo cancelado]:::bloqueio

    D --> E[EM_VERIFICACAO<br/>Docs + Óbito + 2 de 3 Guardiões]:::estado
    E --> F{Quórum 2/3 distinto<br/>e docs válidos?}:::decisao
    F -- Não / Mesma pessoa --> E
    F -- Sim --> G[EM_CONTESTACAO<br/>Janela de carência ativa]:::estado

    G --> H{Houve impugnação<br/>no prazo?}:::decisao
    H -- Sim --> CONT[CONTESTADO<br/>Fluxo congelado para revisão jurídica]:::bloqueio
    H -- Não --> I[Motor de Jurisdições<br/><i>jurisdiction_engine.py</i>]:::estado

    I --> J{Avaliação Regras A / B<br/>Menor de idade? Analista?}:::decisao
    J -- Falta analista / Tutela --> PED[PEDE_DOCUMENTOS<br/>Aguarda pendência]:::bloqueio
    PED --> I
    J -- Regras não atendidas --> NEG[NEGADO<br/>Parecer justificativo]:::bloqueio
    J -- Tudo conforme --> K[PARECER_EMITIDO: APROVADO]:::estado

    K --> L{Escolha do Beneficiário<br/><i>portfolio.py</i>}:::decisao
    L -- Assumir posição --> M([EXECUTADO_PORTABILIDADE<br/>Taxa 0%]):::fim
    L -- Resgate antecipado --> N([EXECUTADO_RESGATE<br/>Penalidade: 15% Juri A / 25% Juri B]):::fim

    %% Trilha transversal de Segurança e Auditoria
    subgraph Segurança & Auditoria Transversal
        AUTH[auth.py: Valida RBAC em toda transição]
        AUDIT[audit.py: Grava log imutável SHA-256 sem PII]
    end
```

## Como Executar
1. Instale o Python 3.10+.
2. Execute o orquestrador principal: `python src/main.py`
3. Rode a suíte de testes: `pytest tests/`
