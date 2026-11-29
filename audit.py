"""
MÓDULO: audit.py (Trilha de Auditoria Imutável e Logs Seguros)

OBJETIVO:
Registrar todo o histórico de eventos, decisões e transições do cartório digital
com integridade e privacidade.

REFERÊNCIA TÉCNICA:
- OWASP Logging Cheat Sheet.

O QUE IMPLEMENTAR AQUI:
1. Estrutura de cada registro de auditoria:
   - `timestamp`: Data/hora UTC em formato ISO-8601.
   - `caso_id`: Identificador do processo sucessório.
   - `ator_id` e `papel`: Quem executou a ação.
   - `acao`: Nome da operação realizada.
   - `estado_anterior` e `estado_novo`: Rastreabilidade da máquina de estados.
   - `versao_regra`: Versão da regra de jurisdição aplicada.
   - `hash_integridade`: Hash SHA-256 encadeado com o log anterior (estilo blockchain/ledger) para provar que não houve adulteração.
2. REGRA DE SEGURANÇA (OWASP):
   - Implementar sanitização para NUNCA gravar senhas, tokens, CPF/passaporte completo, certidões ou dados biométricos nos logs. Usar apenas IDs anonimizados/referências.
"""
