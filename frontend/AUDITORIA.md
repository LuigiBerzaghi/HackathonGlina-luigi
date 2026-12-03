# Auditoria do front — estado atual (03/12/2026)

Substitui a versão de 02/12. Reflete o front desta branch e a API da `main` do Edu com as correções da revisão v2
(`claude/09-revisao-front-v2.md` no Project) e da auditoria técnica de 02/12.

## Expiração do sandbox

- A API **envia** `expira_em` (na criação do sandbox e em `GET /demo/relogio`) e **bloqueia por TTL**: toda rota com
  `X-Sandbox` vencido ou desconhecido responde **410 `sandbox_expirado`**, sem executar nada.
- O front mostra a data de expiração em **Demonstração → Avançado**. Ao receber 410, cria outro ambiente e avisa que a
  operação anterior **não** foi repetida.
- Os registros de um sandbox vencido saem do banco pela **limpeza periódica** do servidor (a cada
  `SANDBOX_LIMPEZA_MINUTOS`, padrão 30), além da limpeza no startup e da rota `POST /api/sistema/limpar-sandboxes`.

## Tour executável ("modo apresentação")

- O front **executa** os passos: o botão **"Executar próximo passo"** chama `POST /api/demo/roteiro/{jornada}/passos/{n}`
  e o progresso vem de `GET /api/demo/roteiro/{jornada}/progresso`. Não há mais o roteiro "só de navegação".
- O passo 1 cria um sandbox novo; o front passa a usá-lo, troca a persona para a do passo e abre a tela do passo
  (`passo.tela`; depois de uma ação que deu certo, a tela do resultado: protocolo, quinhão, recibo).
- O painel "Modo apresentação" mostra o resultado de cada passo: ✓ quando dá certo, ✋ quando a regra recusa como o
  roteiro espera (com a mensagem e o cartão "Por que não deu" na tela) e ⚠ quando o resultado diverge.
- **A jornada só avança quando o passo confere** (correção no servidor): uma divergência fica no histórico e o próximo
  clique repete o mesmo passo.
- **Trava de concorrência:** o servidor renova a trava do passo a cada 10 s enquanto ele roda (batimento). Um passo
  lento não é executado duas vezes; só a trava sem batimento há mais de 60 s (servidor caiu) é liberada. No mesmo
  processo, um segundo clique é recusado na hora.

## Acesso de teste (checklist 9.2-A)

- A página inicial tem **"Experimentar agora — sem cadastro"** e o bloco **"Comece aqui"** com as três jornadas.
- A tela de acesso tem **contas de teste prontas** por perfil (cidadão, titular, guardião): um clique, sem e-mail nem
  senha. Criar conta com e-mail continua possível, como opção.
- Autenticação: X-Persona é simulação; as contas do portal ficam só no navegador (PBKDF2 com sal). Em produção:
  código de uso único, identidade verificada e autorização no servidor. A adulteração da trilha só existe no sandbox e
  depende de `DEMO_MODE=1` no servidor. Não use dados reais.

## Conferido

- `node frontend/tests/startup.mjs`: regressão com DOM e API simulados (recibo, auditoria depois da adulteração,
  contestação já registrada, "Estou bem" depois da execução, cartão de recusa, contato público, código de acesso,
  mercado, rótulos, cadastro e login).
- `pytest`: inclui `tests/test_revisao_front.py` (tour que não avança na divergência, passo lento travado, textos sem
  código cru, recibo com o preço aceito, fila do executor com o caso suspenso, histórico v1 × v2 para a analista,
  YAML inválido, contato público, total da trilha, limpeza periódica).
- Navegador (Playwright): as três jornadas inteiras pelo botão do tour, sem erro de JavaScript; varredura de todas as
  telas × todas as pessoas × oito estados das histórias procurando `undefined`, `NaN`, datas ISO, códigos crus e telas
  de erro; telas do celular (390 px) sem rolagem lateral; axe-core nas telas principais.
