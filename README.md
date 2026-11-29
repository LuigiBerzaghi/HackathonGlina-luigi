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

## Como Executar
1. Instale o Python 3.10+.
2. Execute o orquestrador principal: `python src/main.py`
3. Rode a suíte de testes: `pytest tests/`
