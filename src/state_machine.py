"""
MÓDULO: state_machine.py (Máquina de Estados e Controle de Transições)

OBJETIVO:
Garantir que o processo sucessório siga rigorosamente a ordem legal/operacional definida,
impedindo que qualquer execução financeira ocorra fora das regras ou antes dos prazos.

ESTADOS SUGERIDOS:
- REGISTRADO: Titular ativo; pode alterar beneficiários, percentuais e revogar instruções.
- EVENTO_COMUNICADO: Óbito/evento reportado; bloqueia alterações do titular (exceto revogação formal se ainda vivo).
- EM_VERIFICACAO: Aguardando documentos do beneficiário e confirmações (2 de 3) dos guardiões.
- EM_CONTESTACAO: Verificação concluída; aguardando janela de contestação para impugnações.
- CONTESTADO: Alguma parte abriu disputa; fluxo congelado para análise humana/jurídica.
- PARECER_EMITIDO: Motor de jurisdição avaliou as regras e emitiu parecer (APROVADO, NEGADO, PEDE_DOCUMENTOS).
- EXECUTADO_PORTABILIDADE: Posição transferida para o beneficiário.
- EXECUTADO_RESGATE: Ativo liquidado com aplicação da penalidade.
- REVOGADO: Titular comprovou estar vivo e cancelou o processo sucessório.

O QUE IMPLEMENTAR AQUI:
1. Definir matriz de transições válidas (ex: REGISTRADO -> EVENTO_COMUNICADO).
2. Implementar método `transicionar(caso_id, novo_estado, ator_id, papel)`:
   - Validar permissão via `auth.py`.
   - Garantir idempotência e controle de concorrência (lock lógico para evitar execuções duplicadas).
   - Registrar cada mudança de estado no `audit.py` (estado anterior -> estado novo).
3. Bloquear qualquer tentativa de pular etapas (ex: ir direto de EM_VERIFICACAO para EXECUTADO).
"""
