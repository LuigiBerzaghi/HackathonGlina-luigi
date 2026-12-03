# Auditoria automática de compatibilidade

A branch de trabalho é `auditoria-final`; o fluxo agendado vive também na branch padrão `main` da fork, pois o GitHub exige isso para cron. O monitor compara a candidata com `dugrossi/HackathonGlina:main` (inclui inventário de branches e PRs abertos). Um PR recebido pela fork é testado no seu merge ref; o monitor não executa código de PRs do upstream ainda não integrados.

- Push e PR para main/auditoria-final: disparo de validação; push na main da fork monitora a candidata auditoria-final.
- Cron: minutos 3, 10, 17, 23, 30, 37, 43, 50, 57, intervalos de 6–7 min. GitHub pode atrasar ou omitir execuções. Em fork, confirme em Actions que o workflow está habilitado.
- Sem merge publicado, sem push automático, sem segredos de produção; integração ocorre apenas no runner.
- Se o par de SHAs já passou na mesma versão do workflow, o cron usa cache de sucesso; falhas não são cacheadas. Mudança de SHA exige nova validação.
- Resumo e logs: Actions → Auditoria de compatibilidade → execução → Summary. O status vermelho aponta falhas ou conflitos. Ative notificações de falha de Actions nas configurações pessoais do GitHub.
- Os testes executam backend, frontend, contratos e as três jornadas Chromium. Um resultado verde não comprova ausência de vulnerabilidades ou adequação jurídica. A revisão de qualidade e das propostas do upstream continua humana.
- Para desativar temporariamente: Actions → Auditoria de compatibilidade → menu → Disable workflow. A alta frequência gera muitas execuções; use apenas enquanto for útil para o hackathon.

## Fork Luigi

Cada execução, inclusive quando o cache da candidata é usado, consulta as branches e os PRs abertos de `LuigiBerzaghi/HackathonGlina-luigi`. Registra SHA, commits exclusivos do oficial e resultado de `git merge-tree` contra a candidata. A verificação é textual e não executa código da fork do colega, nem publica merges. Compatibilidade funcional exige integração revisada e testes posteriores. Conflitos na fork do colega são informativos e não tornam inválida uma candidata que passou nos testes com o oficial.

## Candidata integrada

Nos pushes e pull requests, o checkout usa o SHA do evento. Na execução agendada do repositório oficial, usa o SHA da branch padrão. O monitor agendado na `main` da fork verifica `front-integrado` (base Luigi + melhorias Davi) com o `main` oficial e inventaria as branches do Luigi. `auditoria-final` continua preservada como candidata anterior e tem seu próprio CI por push. A troca do alvo de monitoramento não equivale a aprovação, merge ou publicação da candidata.
