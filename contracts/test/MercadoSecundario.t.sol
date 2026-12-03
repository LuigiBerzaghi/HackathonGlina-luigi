// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Base} from "./Base.t.sol";
import {MercadoSecundario} from "../src/MercadoSecundario.sol";
import {CotaLina} from "../src/CotaLina.sol";
import {Bloqueios} from "../src/Bloqueios.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

/// @notice Mercado secundário: oferta -> proposta -> aceite -> liquidação, a regra de preço e a ponte
///         com o cartório (venda do quinhão da Sofia). Cada regra tem o caso que passa e o que bloqueia.
contract MercadoSecundarioTest is Base {
    bytes32 constant REF_SOFIA = keccak256("sandbox-demo:quinhao:sofia");

    /// O cartório abre o caso do António, a Sofia passa na verificação e escolhe vender no secundário.
    function _ofertaDaSofia() internal returns (uint256 ofertaId) {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia);
        vm.prank(cartorio);
        ofertaId = mercado.ofertarPorSucessao(antonio, sofia, 3_000, REF_SOFIA);
    }

    function _propor(address quem, uint256 ofertaId, uint256 preco) internal returns (uint256 id) {
        vm.prank(quem);
        id = mercado.propor(ofertaId, preco);
    }

    function _autorizar(address quem, uint256 valor) internal {
        vm.prank(quem);
        dolar.approve(address(mercado), valor);
    }

    // ================================================================= regra econômica

    function test_faixa_de_preco_da_sofia() public view {
        // faltam 15 de 24 meses: penalidade = 8 % × 15/24 = 5 %
        assertEq(mercado.penalidadeResidualBps(antonio), 500);
        (uint256 piso, uint256 teto, uint256 referencia) = mercado.faixaDePreco(antonio);
        assertEq(piso, 950, "piso = tela x (1 - 5%) = US$ 9,50");
        assertEq(teto, 1_000, "teto = tela = US$ 10,00");
        assertEq(referencia, 975, "referencia = meio da faixa = US$ 9,75");
    }

    /// @notice O exemplo numérico do README, de ponta a ponta na rede de teste.
    function test_exemplo_numerico_da_sofia_de_ponta_a_ponta() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_925_000);

        uint256 tesourariaAntes = dolar.balanceOf(tesouraria);
        vm.prank(cartorio); // o cartório liquida quando executa o quinhão
        mercado.liquidar(propostaId);

        // 3.000 × US$ 9,75 = US$ 29.250,00; spread 1 % = US$ 292,50; tarifa US$ 10,00
        assertEq(dolar.balanceOf(sofia), 2_894_750, "Sofia recebe US$ 28.947,50");
        assertEq(dolar.balanceOf(tesouraria) - tesourariaAntes, 30_250, "estrutura: spread + tarifa = US$ 302,50");
        assertEq(dolar.balanceOf(ines), 10_000_000 - 2_925_000, "Ines paga US$ 29.250,00");
        assertEq(cota.balanceOf(ines), 5_000);
        assertEq(cota.balanceOf(antonio), 2_000);
        assertEq(cota.carenciaAte(ines), CARENCIA_SOFIA, "quem compra herda a carencia");

        // resgatar hoje daria US$ 28.490,00: vender rendeu US$ 457,50 a mais
        assertEq(mercado.valorDeResgate(antonio, 3_000), 2_849_000);
        assertEq(dolar.balanceOf(sofia) - mercado.valorDeResgate(antonio, 3_000), 45_750);
    }

    function test_perto_do_fim_da_carencia_vender_perde_para_o_resgate() public {
        // faltam 4 de 24 meses: penalidade 1,33 %; metade dela (0,67 %) é menor que o spread (1 %)
        _avancar(330 days);
        assertEq(mercado.penalidadeResidualBps(antonio), 133);
        (,, uint256 referencia) = mercado.faixaDePreco(antonio);
        (,,, uint256 liquido) = mercado.simularLiquidacao(referencia, 600);
        assertLt(liquido, mercado.valorDeResgate(antonio, 600), "aqui o resgate e melhor e o simulador mostra");
    }

    function test_depois_da_carencia_nao_ha_desagio() public {
        _avancar(460 days);
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(antonio);
        assertEq(piso, teto, "sem penalidade, a faixa e so a cotacao de tela");
    }

    // ================================================================= sucessão: quem pode o quê

    function test_oferta_de_sucessao_exige_caso_aberto() public {
        _aprovar(sofia);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertarPorSucessao, (antonio, sofia, 3_000, REF_SOFIA)),
            Bloqueios.SEM_CASO_DE_SUCESSAO
        );
    }

    function test_oferta_de_sucessao_exige_beneficiario_aprovado() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertarPorSucessao, (antonio, sofia, 3_000, REF_SOFIA)),
            Bloqueios.DESTINATARIO_NAO_APROVADO
        );
    }

    function test_oferta_de_sucessao_exige_titular_aprovado() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia);
        _desaprovar(antonio);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertarPorSucessao, (antonio, sofia, 3_000, REF_SOFIA)),
            Bloqueios.REMETENTE_NAO_APROVADO
        );
    }

    function test_oferta_de_sucessao_so_pelo_cartorio() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia);
        bytes32 papel = mercado.CARTORIO_ROLE();
        vm.prank(sofia);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, sofia, papel));
        mercado.ofertarPorSucessao(antonio, sofia, 3_000, REF_SOFIA);
    }

    function test_um_quinhao_uma_oferta_ativa() public {
        _ofertaDaSofia();
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertarPorSucessao, (antonio, sofia, 100, REF_SOFIA)),
            Bloqueios.REFERENCIA_JA_USADA
        );
    }

    function test_titular_em_sucessao_nao_oferta_sozinho() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _exigeBloqueio(
            antonio, address(mercado), abi.encodeCall(MercadoSecundario.ofertar, (100)), Bloqueios.CARTEIRA_EM_SUCESSAO
        );
    }

    function test_so_o_cartorio_liquida_a_venda_do_quinhao() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_925_000);
        // nem a compradora, nem a beneficiária: a liquidação é a execução do quinhão
        _exigeBloqueio(
            ines, address(mercado), abi.encodeCall(MercadoSecundario.liquidar, (propostaId)), Bloqueios.SOMENTE_PARTE
        );
        _exigeBloqueio(
            sofia, address(mercado), abi.encodeCall(MercadoSecundario.liquidar, (propostaId)), Bloqueios.SOMENTE_PARTE
        );
    }

    function test_terceiro_nao_aceita_proposta_pela_beneficiaria() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        _exigeBloqueio(
            pedro, address(mercado), abi.encodeCall(MercadoSecundario.aceitar, (propostaId)), Bloqueios.SOMENTE_PARTE
        );
    }

    function test_prova_de_vida_cancela_a_oferta_e_devolve_as_cotas() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        vm.startPrank(cartorio);
        mercado.cancelarOferta(ofertaId);
        cota.encerrarSucessao(antonio);
        vm.stopPrank();
        assertEq(cota.reservado(antonio), 0);
        assertEq(uint8(mercado.proposta(propostaId).estado), uint8(MercadoSecundario.EstadoProposta.CANCELADA));
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.PROPOSTA_INDISPONIVEL
        );
        assertEq(cota.balanceOf(antonio), 5_000, "nada saiu da carteira do titular");
    }

    function test_mesma_venda_nao_liquida_duas_vezes() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 5_850_000);
        vm.prank(cartorio);
        mercado.liquidar(propostaId);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.PROPOSTA_INDISPONIVEL
        );
        // e a mesma referência também não serve para outra oferta
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertarPorSucessao, (antonio, sofia, 100, REF_SOFIA)),
            Bloqueios.REFERENCIA_JA_USADA
        );
    }

    // ================================================================= proposta: faixa, cotação, partes

    function test_proposta_abaixo_do_piso_bloqueada() public {
        uint256 ofertaId = _ofertaDaSofia();
        _exigeBloqueio(
            ines,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 949)),
            Bloqueios.PRECO_ABAIXO_DO_PISO
        );
        _propor(ines, ofertaId, 950); // no piso, passa
    }

    function test_proposta_acima_da_tela_bloqueada() public {
        uint256 ofertaId = _ofertaDaSofia();
        _exigeBloqueio(
            ines,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 1_001)),
            Bloqueios.PRECO_ACIMA_DA_TELA
        );
        _propor(ines, ofertaId, 1_000); // na tela, passa
    }

    function test_cotacao_vencida_bloqueia_e_nova_cotacao_libera() public {
        uint256 ofertaId = _ofertaDaSofia();
        vm.warp(block.timestamp + 1 days + 1);
        _exigeBloqueio(
            ines,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 975)),
            Bloqueios.COTACAO_DESATUALIZADA
        );
        vm.prank(oraculo);
        mercado.publicarCotacao(TELA);
        _propor(ines, ofertaId, 975);
    }

    function test_comprador_fora_da_lista_nao_propoe() public {
        uint256 ofertaId = _ofertaDaSofia();
        _exigeBloqueio(
            otto,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 975)),
            Bloqueios.DESTINATARIO_NAO_APROVADO
        );
    }

    function test_beneficiaria_nao_compra_a_propria_oferta() public {
        uint256 ofertaId = _ofertaDaSofia();
        _exigeBloqueio(
            sofia, address(mercado), abi.encodeCall(MercadoSecundario.propor, (ofertaId, 975)), Bloqueios.MESMA_CARTEIRA
        );
    }

    function test_proposta_sem_dolares_bloqueada() public {
        uint256 ofertaId = _ofertaDaSofia();
        _aprovar(otto);
        _exigeBloqueio(
            otto,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 975)),
            Bloqueios.SALDO_MOEDA_INSUFICIENTE
        );
    }

    function test_liquidacao_sem_autorizacao_de_debito_bloqueada() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.SALDO_MOEDA_INSUFICIENTE
        );
    }

    function test_comprador_desaprovado_depois_do_aceite_nao_recebe() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_925_000);
        _desaprovar(ines);
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.DESTINATARIO_NAO_APROVADO
        );
        assertEq(cota.balanceOf(ines), 2_000, "nada mudou");
    }

    function test_concentracao_do_comprador_conferida_na_liquidacao() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_925_000);
        vm.prank(gestor);
        cota.definirLimiteConcentracao(400); // 4 %: Inês ficaria com 5 %
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.LIMITE_CONCENTRACAO
        );
    }

    function test_pausa_bloqueia_a_liquidacao() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 975);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_925_000);
        vm.prank(gestor);
        cota.pausar();
        _exigeBloqueio(
            cartorio, address(mercado), abi.encodeCall(MercadoSecundario.liquidar, (propostaId)), Bloqueios.PAUSADO
        );
    }

    function test_piso_e_reconferido_na_liquidacao() public {
        uint256 ofertaId = _ofertaDaSofia();
        uint256 propostaId = _propor(ines, ofertaId, 950); // exatamente no piso de hoje
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, 2_850_000);
        _avancar(60 days); // a penalidade caiu, o piso subiu
        _exigeBloqueio(
            cartorio,
            address(mercado),
            abi.encodeCall(MercadoSecundario.liquidar, (propostaId)),
            Bloqueios.PRECO_ABAIXO_DO_PISO
        );
    }

    function test_venda_pequena_que_nao_cobre_os_custos() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia);
        vm.prank(cartorio);
        uint256 ofertaId = mercado.ofertarPorSucessao(antonio, sofia, 1, REF_SOFIA);
        _exigeBloqueio(
            ines,
            address(mercado),
            abi.encodeCall(MercadoSecundario.propor, (ofertaId, 975)),
            Bloqueios.VALOR_MENOR_QUE_CUSTOS
        );
    }

    // ================================================================= mercado comum entre clientes

    function test_oferta_comum_que_nao_cobre_os_custos_e_recusada_ja_na_oferta() public {
        // 1 cota a US$ 10,00 (ou menos) não cobre 1 % de spread + tarifa de US$ 10,00: nenhuma proposta valida seria possível
        _exigeBloqueio(
            ines,
            address(mercado),
            abi.encodeCall(MercadoSecundario.ofertar, (1)),
            Bloqueios.VALOR_MENOR_QUE_CUSTOS
        );
        vm.prank(ines);
        mercado.ofertar(2);
    }

    function test_mercado_comum_oferta_proposta_aceite_liquidacao_com_historico() public {
        vm.prank(ines);
        uint256 ofertaId = mercado.ofertar(500);
        // as cotas da Inês já passaram da carência: sem penalidade, a faixa é só a tela (US$ 10,00)
        uint256 p1 = _propor(pedro, ofertaId, 1_000);
        uint256 p2 = _propor(pedro, ofertaId, 1_000);
        uint256[] memory historico = mercado.propostasDaOferta(ofertaId);
        assertEq(historico.length, 2);
        assertEq(historico[0], p1);
        assertEq(historico[1], p2);

        vm.prank(ines);
        mercado.aceitar(p2);
        _exigeBloqueio(
            ines, address(mercado), abi.encodeCall(MercadoSecundario.aceitar, (p1)), Bloqueios.OFERTA_INDISPONIVEL
        );
        _autorizar(pedro, 500_000);
        vm.prank(pedro);
        mercado.liquidar(p2);

        assertEq(cota.balanceOf(pedro), 2_500);
        assertEq(cota.balanceOf(ines), 1_500);
        // 500 × US$ 10,00 = US$ 5.000,00; spread US$ 50,00; tarifa US$ 10,00
        assertEq(dolar.balanceOf(ines), 10_000_000 + 494_000);
        assertEq(uint8(mercado.oferta(ofertaId).estado), uint8(MercadoSecundario.EstadoOferta.LIQUIDADA));
    }

    function test_mercado_comum_vendedor_fora_da_lista_nao_oferta() public {
        _desaprovar(ines);
        _exigeBloqueio(
            ines, address(mercado), abi.encodeCall(MercadoSecundario.ofertar, (100)), Bloqueios.REMETENTE_NAO_APROVADO
        );
    }

    function test_mercado_comum_respeita_a_permanencia_minima() public {
        vm.prank(ines);
        cota.transfer(pedro, 10);
        _avancar(18 days);
        string memory motivo = _exigeBloqueio(
            pedro, address(mercado), abi.encodeCall(MercadoSecundario.ofertar, (10)), Bloqueios.PERMANENCIA_MINIMA
        );
        assertEq(
            motivo,
            unicode"Faltam 12 dias do prazo mínimo de permanência depois da última entrada de cotas. Próximo passo: tentar de novo depois do prazo."
        );
    }

    function test_mercado_comum_so_o_vendedor_aceita_e_cancela() public {
        vm.prank(ines);
        uint256 ofertaId = mercado.ofertar(500);
        uint256 p1 = _propor(pedro, ofertaId, 1_000);
        _exigeBloqueio(
            pedro, address(mercado), abi.encodeCall(MercadoSecundario.aceitar, (p1)), Bloqueios.SOMENTE_PARTE
        );
        _exigeBloqueio(
            pedro,
            address(mercado),
            abi.encodeCall(MercadoSecundario.cancelarOferta, (ofertaId)),
            Bloqueios.SOMENTE_PARTE
        );
        vm.prank(ines);
        mercado.cancelarOferta(ofertaId);
        assertEq(cota.saldoLivre(ines), 2_000);
    }

    function test_quem_propos_cancela_a_propria_proposta() public {
        vm.prank(ines);
        uint256 ofertaId = mercado.ofertar(500);
        uint256 p1 = _propor(pedro, ofertaId, 1_000);
        _exigeBloqueio(
            ines, address(mercado), abi.encodeCall(MercadoSecundario.cancelarProposta, (p1)), Bloqueios.SOMENTE_PARTE
        );
        vm.prank(pedro);
        mercado.cancelarProposta(p1);
        _exigeBloqueio(
            ines, address(mercado), abi.encodeCall(MercadoSecundario.aceitar, (p1)), Bloqueios.PROPOSTA_INDISPONIVEL
        );
    }

    // ================================================================= parâmetros com trava

    function test_parametros_so_dentro_dos_limites_e_so_pelo_gestor() public {
        vm.startPrank(gestor);
        vm.expectRevert(
            abi.encodeWithSelector(MercadoSecundario.ParametroForaDoLimite.selector, "spreadBps", 501, 0, 500)
        );
        mercado.definirSpread(501);
        vm.expectRevert(
            abi.encodeWithSelector(MercadoSecundario.ParametroForaDoLimite.selector, "tarifaFixa", 10_001, 0, 10_000)
        );
        mercado.definirTarifa(10_001);
        mercado.definirSpread(50);
        vm.stopPrank();
        assertEq(mercado.spreadBps(), 50);

        bytes32 papelGestor = mercado.GESTOR_ROLE();
        bytes32 papelOraculo = mercado.ORACULO_ROLE();
        vm.prank(oraculo);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, oraculo, papelGestor)
        );
        mercado.definirSpread(0);
        vm.prank(gestor);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, gestor, papelOraculo)
        );
        mercado.publicarCotacao(2_000);
    }

    // ================================================================= propriedades (fuzz)

    /// @notice Para qualquer preço dentro da faixa e qualquer quantidade: o dinheiro se conserva, as cotas se
    ///         conservam e quem vende recebe pelo menos o piso menos os custos da estrutura.
    function testFuzz_liquidacao_conserva_valor(uint256 preco, uint256 quantidade) public {
        quantidade = bound(quantidade, 10, 5_000);
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(antonio);
        preco = bound(preco, piso, teto);
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia);
        vm.prank(cartorio);
        uint256 ofertaId = mercado.ofertarPorSucessao(antonio, sofia, quantidade, REF_SOFIA);
        uint256 propostaId = _propor(ines, ofertaId, preco);
        vm.prank(sofia);
        mercado.aceitar(propostaId);
        _autorizar(ines, preco * quantidade);

        uint256 dolaresAntes = dolar.totalSupply();
        uint256 cotasAntes = cota.totalSupply();
        uint256 tesAntes = dolar.balanceOf(tesouraria);
        vm.prank(cartorio);
        mercado.liquidar(propostaId);

        (uint256 bruto, uint256 spread, uint256 tarifa, uint256 liquido) = mercado.simularLiquidacao(preco, quantidade);
        assertEq(dolar.totalSupply(), dolaresAntes, "dolar nao se cria nem some");
        assertEq(cota.totalSupply(), cotasAntes, "cota nao se cria nem some");
        assertEq(
            dolar.balanceOf(sofia) + dolar.balanceOf(tesouraria) - tesAntes,
            bruto,
            "quem compra paga o que as partes recebem"
        );
        assertEq(dolar.balanceOf(sofia), liquido);
        assertEq(liquido + spread + tarifa, bruto);
        assertGe(bruto, piso * quantidade);
    }

    /// @notice Sem arbitragem: quem compra (no piso ou acima) e resgata na hora nunca recebe mais do que pagou,
    ///         porque herda a carência e a penalidade de quem vendeu.
    function testFuzz_comprar_e_resgatar_na_hora_nao_da_lucro(uint256 preco, uint256 quantidade, uint32 espera) public {
        _avancar(uint256(espera) % 400 days);
        quantidade = bound(quantidade, 1, 5_000);
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(antonio);
        preco = bound(preco, piso, teto);
        uint256 pago = preco * quantidade;
        assertLe(mercado.valorDeResgate(antonio, quantidade), pago);
    }

    /// @notice Qualquer preço fora da faixa é bloqueado, com o código certo.
    function testFuzz_preco_fora_da_faixa_sempre_bloqueia(uint256 preco) public {
        uint256 ofertaId = _ofertaDaSofia();
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(antonio);
        vm.assume(preco < piso || preco > teto);
        preco = bound(preco, 0, 1e12);
        vm.assume(preco < piso || preco > teto);
        uint8 esperado = preco < piso ? Bloqueios.PRECO_ABAIXO_DO_PISO : Bloqueios.PRECO_ACIMA_DA_TELA;
        _exigeBloqueio(ines, address(mercado), abi.encodeCall(MercadoSecundario.propor, (ofertaId, preco)), esperado);
    }
}
