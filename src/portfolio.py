"""
MÓDULO: portfolio.py (Portabilidade de Posição ou Resgate com Penalidade)

OBJETIVO:
Executar a escolha final do beneficiário após o Parecer de Compliance ser APROVADO
e o prazo de contestação encerrar sem impugnações.

O QUE IMPLEMENTAR AQUI:
1. Opção 1 — Portabilidade:
   - Transferir a titularidade da posição/ativos diretamente para a conta do beneficiário, mantendo as condições originais sem custo de saída.
2. Opção 2 — Resgate Antecipado:
   - Consultar a fórmula de penalidade no JSON da jurisdição aplicada (`formula_penalidade_resgate`).
   - Calcular o valor bruto, o desconto da penalidade e o valor líquido a receber.
   - Gerar demonstrativo transparente explicando a regra aplicada no cálculo.
3. Garantir que esta função só possa ser chamada se o estado na `state_machine.py` for `PARECER_EMITIDO` com status `APROVADO`.
"""
