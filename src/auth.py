"""
MÓDULO: auth.py (Controle de Autorização e Segregação de Funções)

OBJETIVO:
Garantir que cada ator execute apenas as ações permitidas para o seu papel,
aplicando o princípio do menor privilégio.

REFERÊNCIA TÉCNICA:
- OWASP Authorization Cheat Sheet.

PAPÉIS DO SISTEMA:
- TITULAR: Cadastra/altera beneficiários, define guardiões, revoga processo se estiver vivo.
- BENEFICIARIO: Reporta evento, envia documentos pessoais, escolhe portabilidade ou resgate.
- GUARDIAO: Confirma veracidade do evento sucessório (não pode alterar percentuais nem aprovar parecer).
- ANALISTA_COMPLIANCE: Realiza revisão humana exigida em jurisdições específicas (ex: Jurisdição B).
- SISTEMA: Avança prazos expirados e dispara notificações.

O QUE IMPLEMENTAR AQUI:
1. Criar matriz de permissões (RBAC - Role-Based Access Control).
2. Implementar decorator ou função `verificar_permissao(usuario_id, papel, acao, recurso_id)`.
3. Negar por padrão (Deny by Default) qualquer ação não explicitamente autorizada e registrar tentativas negadas na auditoria.
"""
