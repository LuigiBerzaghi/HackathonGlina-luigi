"""
MÓDULO: jurisdiction_engine.py (Motor de Regras de Múltiplas Jurisdições)

OBJETIVO:
Cruzar as regras do país da estrutura com as regras do país do beneficiário e emitir
um Parecer de Compliance explicável e rastreável.

O QUE IMPLEMENTAR AQUI:
1. Carregar dinamicamente os arquivos `docs/jurisdicao_a.json` e `docs/jurisdicao_b.json` (permitindo adicionar um país C sem alterar o código).
2. Implementar função `avaliar_caso(dados_caso, regra_estrutura, regra_beneficiario)`:
   - Verificar se todos os documentos exigidos pelas jurisdições foram entregues.
   - Checar se o número mínimo de confirmações independentes (ex: 2 de 3) foi atingido.
   - Checar exceções:
     * Se beneficiário for menor de idade e `permite_recebimento_menor_direto` for False -> Status `PEDE_DOCUMENTOS` (exigir representante legal/tutela).
     * Se `exige_revisao_analista` for True (ex: Jurisdição B) e não houver aprovação do analista -> Manter pendente / `PEDE_DOCUMENTOS`.
   - Retornar objeto `ParecerCompliance` contendo:
     * `status`: APROVADO | NEGADO | PEDE_DOCUMENTOS
     * `regra_aplicada`: Versão/ID da regra utilizada
     * `justificativa`: Texto claro explicando o porquê da decisão.
"""
