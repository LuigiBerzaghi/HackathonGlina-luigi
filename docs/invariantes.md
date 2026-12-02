# Invariantes — o que nunca pode acontecer

Cada invariante é conferida por um verificador independente (`app/servicos/invariantes.py`), que relê o banco e a trilha sem usar a lógica dos serviços. O teste `test_27` roda sequências aleatórias de ações (incluindo recusas de guardiões, arquivamento, busca ativa, o relógio voltando e ações aleatórias no mercado secundário: transferir, ofertar, propor, aceitar, liquidar, cancelar e mexer na lista de aprovados) e confere tudo **depois de cada ação**. A rota `GET /api/auditoria/invariantes` faz o mesmo na demo.

| # | Invariante | Testes dedicados |
|---|---|---|
| 1 | Nenhuma execução sem: evento confirmado por k guardiões distintos, parecer APROVA nas regras vigentes, revisão concluída quando obrigatória, prazo vencido sem contestação aberta e escolha registrada | `test_execucao_antes_do_prazo_e_bloqueada_com_motivo`, `test_16`, `test_23` |
| 2 | No máximo uma execução por quinhão | `test_24`, `test_24b` |
| 3 | Instrução vigente soma 100%, sem beneficiário repetido, uma por titular | `test_01`, `test_02`, `test_04` |
| 4 | O caso usa a instrução vigente no momento do evento | `test_06` |
| 5 | Cada guardião se manifesta uma vez (confirma **ou** discorda); só guardiões da versão congelada; nunca quem comunicou | `test_07`, `test_09`, `test_10`, `test_11`, `test_cada_guardiao_se_manifesta_uma_vez`, `test_concorrente_mesmo_guardiao_confirma_e_recusa_so_uma_vale` |
| 6 | Caso revogado ou arquivado nunca executa; revogação × execução tem um único vencedor | `test_25`, `test_revogacao_pelo_titular_antes_da_execucao`, `test_analista_arquiva_o_impasse_citando_documento_externo` |
| 7 | Menor nunca recebe em carteira própria, resgata nem vende no mercado secundário | `test_21`, `test_menor_nao_vende` |
| 8 | Toda mudança de estado está na trilha e a cadeia de hash fecha | `test_26`, `test_toda_transicao_gera_evento_com_estados_e_versao` |
| 9 | Mercado: nenhuma cota ou dólar de teste se move se a carteira de origem ou a de destino não estava na lista de aprovados naquele momento; a carteira do titular em sucessão só se move pelo cartório | `test_mercado_regras.py`, `test_titular_em_sucessao_nao_vende_nem_transfere_por_fora`, `Invariantes.t.sol` |
| 10 | Mercado: cotas e dólares se conservam (o saldo de cada carteira é a soma dos seus movimentos) e o reservado em ofertas nunca passa do saldo | `test_R6_saldo_insuficiente_e_reserva_de_oferta`, `invariant_conservacao`, `invariant_reserva_coberta_pelo_saldo` |
| 11 | Sucessão no mercado: cada quinhão move cotas uma única vez, sempre junto com a sua execução, para o destino que a saída manda (beneficiário, custodiante, queima no resgate ou comprador na venda) | `test_cada_quinhao_move_cotas_uma_vez_mesmo_chamando_o_mercado_direto`, `test_mesma_venda_nao_liquida_duas_vezes`, `invariant_cada_quinhao_executa_uma_vez` |
| 12 | Os quinhões conservam o saldo de cotas congelado na abertura da partilha | `test_partilha_considera_saldo_atual_e_maiores_restos`, `test_conservacao_da_partilha_detecta_alteracao` |

As invariantes 9 a 11 releem a trilha (aprovações, bloqueios de sucessão e movimentos, em ordem) e o livro de movimentos, sem usar o serviço do mercado. Na rede de teste, `contracts/test/Invariantes.t.sol` confere o equivalente depois de cada ação aleatória de um ator (128 rodadas × 60 ações), além de preço sempre na faixa e concentração respeitada.

**Prova de que o verificador funciona:** se a checagem de prazo for removida de propósito do serviço, o teste aleatório falha logo no início com `I1: execução antes do fim do prazo de contestação`.
