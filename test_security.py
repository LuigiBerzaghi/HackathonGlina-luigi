"""
TESTES: test_security.py

O QUE TESTAR AQUI:
1. Testes de Autorização (OWASP):
   - Beneficiário tentando alterar o próprio percentual -> Acesso Negado.
   - Guardião tentando emitir parecer de compliance -> Acesso Negado.
   - Analista tentando alterar beneficiários do titular -> Acesso Negado.
2. Testes de Sanitização de Logs (OWASP):
   - Verificar se a trilha de auditoria registra a ação sem vazar documentos pessoais, tokens ou senhas no texto do log.
"""
