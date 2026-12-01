# Última demo na rede de teste (chainId 31337)

| # | Operação | Resultado | Transação |
|---|---|---|---|

Contratos: RegistroCarteiras `0x5FbDB2315678afecb367f032d93F642f64180aa3` · CotaLina `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` · DolarTeste `0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0` · MercadoSecundario `0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9`

| 1 | Gestor aprova as carteiras do António, da Inês e da tesouraria (só sim/não) | ✅ aprovada | (anvil local) 0x4faa2fe098a03cfd9a82bccf874e4d7f6a27437000d655d647ff161971cf99a9 |
| 2 | Emitir 5.000 cotas para o António antes de existirem as demais (seria 100 % do total) | ⛔ bloqueada: código 7 Com esta operação, a carteira de destino passaria do limite de concentração por carteira. Próximo passo: reduzir a quantidade. | (anvil local) 0xdc53bc42cdaff1ca06ee220dd4952feba4167cba4c4207b9f71cce01166e4c18 |
| 3 | Gestor isenta a tesouraria do limite de concentração | ✅ aprovada | (anvil local) 0xcdc8d300340ca8901e65bcfa626b548970666aaa66d5c9cad3175708476e725f |
| 4 | Estrutura emite 95.000 cotas dos demais cotistas (tesouraria) | ✅ aprovada | (anvil local) 0x8101fb44f8657271607e88d98b97da81489cdbcc9c1f7e5e15198ddd82866c75 |
| 5 | Estrutura emite 5.000 cotas para o António (carência até +450 dias) | ✅ aprovada | (anvil local) 0x01a2bd10e0edc48746d54ee1056317bdaccf8001383d214af6e9872f86c9ee56 |
| 6 | Torneira: US$ 100.000,00 de teste para a Inês | ✅ aprovada | (anvil local) 0xfb542807d34e393a0c65eb93689c324db1efed61b32a9fec756f9d829da76fb2 |
| 7 | Oráculo publica a cotação de tela: US$ 10,00 | ✅ aprovada | (anvil local) 0x833760195a4462f24c55ed79a4d8482e2e4809e51847bead24ec0ede40e2cea8 |
| 8 | Inês tenta passar cotas ao Otto, que não tem cadastro | ⛔ bloqueada: código 2 A carteira de destino não está na lista de aprovados. Próximo passo: o destinatário conclui o cadastro e a verificação de identidade com a estrutura. | (anvil local) 0x11aebf7f55673d2322b8eac6e7c239a92d8bf2c76c45e3a232bc5ea8dcdf79dc |
| 9 | Cartório registra o evento: carteira do António bloqueada | ✅ aprovada | (anvil local) 0xcd6700767d55db927a9aa845826e9a25628e5e6329f8dcf44eda39dffcf9cbfe |
| 10 | António (carteira em sucessão) tenta vender por fora | ⛔ bloqueada: código 4 A carteira está bloqueada por um caso de sucessão aberto no cartório. Próximo passo: só o cartório movimenta estas cotas, depois do parecer e do prazo de contestação. | (anvil local) 0xbe8f12ba5bb7b6161a507e23866e15fe57792b2d52b4d2d58ceba062360a1317 |
| 11 | Cartório tenta ofertar o quinhão antes de a Sofia ser verificada | ⛔ bloqueada: código 2 A carteira de destino não está na lista de aprovados. Próximo passo: o destinatário conclui o cadastro e a verificação de identidade com a estrutura. | (anvil local) 0xd318a59bddca91d255f1a700fb5aace408da898e94a2fb07faad4fb327b0f7ab |
| 12 | Sofia passa na verificação (fora da rede); gestor aprova a carteira dela | ✅ aprovada | (anvil local) 0x3e7b56676d9c64f1c06426efbcdfc57fd8ac7c3b2323a8051d6c742bfdbca3ae |
| 13 | Cartório põe à venda o quinhão da Sofia (3.000 cotas, dinheiro para ela) | ✅ aprovada | (anvil local) 0xe7fd814bb55fc117ed7e1799df3899903decf94fabb97b6232b8f7b1ab623174 |
| 14 | Otto (sem cadastro) tenta propor | ⛔ bloqueada: código 2 A carteira de destino não está na lista de aprovados. Próximo passo: o destinatário conclui o cadastro e a verificação de identidade com a estrutura. | (anvil local) 0x35521832b0339093b65e48f1d4d757dadf4709bf68fd2957bdba875d84b47c50 |
| 15 | Inês propõe US$ 9,49 (abaixo do piso: valor de resgate) | ⛔ bloqueada: código 20 O preço fica abaixo do piso: o valor de resgate de hoje (cotação de tela menos a penalidade de saída antecipada que falta). Próximo passo: propor um preço entre o piso e a cotação de tela. | (anvil local) 0xe719c2179014e4f8648e411852bc2587076200d585f862bd80f08426bd4fac79 |
| 16 | Inês propõe US$ 10,01 (acima da cotação de tela) | ⛔ bloqueada: código 21 O preço fica acima da cotação de tela. Próximo passo: propor no máximo a cotação de tela. | (anvil local) 0x62ca2be167625bd5e6c3ae550c8d2b626d96a9315c6ff1f5bf6a49e8c86a7bf2 |
| 17 | Inês propõe US$ 9,75 por cota (meio da faixa) | ✅ aprovada | (anvil local) 0x6008798ff52ec78eed9ce774f566080685de609bf37d2ab03a5173cce8b9595b |
| 18 | Sofia aceita a proposta | ✅ aprovada | (anvil local) 0x918444a50e7b1bb4ff79acd78e09241930be830ba23ee344694476e3d8dbc959 |
| 19 | Inês autoriza o mercado a debitar US$ 29.250,00 | ✅ aprovada | (anvil local) 0x8e90a7c8ee218ce19a6df00639ec429be07ec27a65cb75c3cdb3926fc81582b2 |
| 20 | Inês tenta liquidar sozinha (só o cartório liquida a sucessão) | ⛔ bloqueada: código 28 Só as partes da operação podem fazer isto. Próximo passo: entrar com a carteira certa. | (anvil local) 0x99b8b7dcc4c9fadea87a3f249cb7c2d25f8f81e8bb9c42bc05c65b076caadd6b |
| 21 | Cartório executa o quinhão: liquidação | ✅ aprovada | (anvil local) 0xf8182a2a8e8c0e79b29b761ddadc918ac89ed84255e5fcfa8a24b358c823217c |
| 22 | Cartório tenta liquidar de novo (nenhuma execução duplicada) | ⛔ bloqueada: código 24 A proposta não está disponível para esta ação. Próximo passo: conferir o estado da proposta no histórico da oferta. | (anvil local) 0xa78fd4cf452162f473a70bde6960d0c5e50f00b0aa4a57a0a0b294ad709bbff4 |

Resultado: Sofia recebeu 2894750 centavos de dólar de teste; Inês ficou com 3000 cotas.
