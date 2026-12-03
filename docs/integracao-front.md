# Integração Luigi + Davi

Base: Luigi front `cc3fd1911586c698b41ccc15516b33c6d579a4f3`. Referência de melhorias: Davi auditoria-final `33d8d781360aad460da0c945d5394098bde41a32`. A branch `front-integrado` preserva as telas e o histórico de Luigi, e não substitui nenhuma branch dos colegas.

- Segurança: cotas inteiras por maiores restos, saldo da carteira bloqueada, cancelamento de reservas, guardiões adultos, versão normativa estável e resgate de valor positivo.
- Tour: operação de resultado incerto mantém reserva persistida. Reiniciar em sandbox nova é a recuperação segura; não reenviar operação com efeito desconhecido.
- Transparência: recibos de Luigi, comprovante imprimível após identidade, ancoragem enviada não equivale a confirmação de rede, contato público estritamente simulado.
- Validação: testes das duas origens adaptados ao contrato resultante, mais navegador real, sem retirar os testes de concorrência.
- Limites: não houve deploy público desta candidata. CI verde de outras branches não comprova a integração. A discordância tardia de guardião ainda exige atendimento humano. Nenhuma decisão jurídica ou transferência real.

Antes do merge: conferir CI, comparar com main oficial e obter revisão da equipe.

## Homologação e acessibilidade

O commit `84a5974a8e7e96496914446de5b030f0c954a90f` passou nos quatro jobs ([CI](https://github.com/westery00/HackathonGlina-davi/actions/runs/46997041182)), incluindo 58 etapas Chromium. A revisão seguinte adiciona auditoria automatizada axe-core (WCAG 2/2.1 A/AA) em telas selecionadas e controle de transbordamento horizontal, com relatório JSON no artefato navegador-diagnostico. Essa auditoria não substitui teste humano por teclado, contraste em situações reais ou revisão de leitores de tela. Verifique o novo CI antes de aprovar.

## Correções de acessibilidade após CI

A execução [46997735115](https://github.com/westery00/HackathonGlina-davi/actions/runs/46997735115) confirmou 58 etapas funcionais e nenhuma rolagem horizontal da página nas 19 telas avaliadas, mas detectou duas violações sérias: região rolável de auditoria sem foco por teclado e contraste do texto em opções desabilitadas de guardião. Correção: regiões de tabela com nome acessível e tabindex, foco visível e estado desabilitado sem opacidade que reduza o contraste do texto. O teste original permanece exigindo zero violações sérias/críticas.
