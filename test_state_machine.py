"""
TESTES: test_state_machine.py

O QUE TESTAR AQUI:
1. Fluxo feliz completo: REGISTRADO -> EVENTO_COMUNICADO -> EM_VERIFICACAO -> EM_CONTESTACAO -> PARECER_EMITIDO -> EXECUTADO.
2. Bloqueio de execução prematura: Tentar executar resgate antes do fim do prazo de contestação deve falhar.
3. Concorrência: Simular duas requisições simultâneas de confirmação ou execução e garantir que apenas uma seja processada (idempotência).
4. Revogação pelo titular: Simular titular revogando o processo após comunicação falsa de óbito e garantir o bloqueio imediato do resgate.
"""
