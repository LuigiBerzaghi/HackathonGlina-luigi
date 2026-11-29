"""
TESTES: test_jurisdictions.py

O QUE TESTAR AQUI:
1. Validação de percentuais: Cadastro com soma 90% ou 110% deve ser rejeitado; soma 100% deve passar.
2. Beneficiário duplicado: Sistema deve bloquear o mesmo beneficiário listado duas vezes.
3. Dupla confirmação pela mesma pessoa: Mesmo guardião enviando 2 confirmações não pode atingir o quórum de 2 de 3.
4. Diferença Jurisdição A vs. B:
   - Caso A com 2 confirmações e sem contestação -> APROVADO automaticamente.
   - Caso B com 2 confirmações, mas sem revisão do analista humano -> Permanece pendente / PEDE_DOCUMENTOS.
5. Beneficiário menor de idade: Deve exigir representação legal conforme regra da jurisdição.
6. Cálculo de penalidade: Validar valores exatos de portabilidade (0% taxa) vs. resgate (15% na A, 25% na B).
"""
