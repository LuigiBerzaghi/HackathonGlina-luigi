// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Base} from "./Base.t.sol";
import {CotaLina} from "../src/CotaLina.sol";
import {Bloqueios} from "../src/Bloqueios.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

/// @notice Cada regra de transferência da CotaLina: um teste que PERMITE e um que BLOQUEIA.
contract CotaLinaTest is Base {
    function _transfer(address para, uint256 q) internal pure returns (bytes memory) {
        return abi.encodeCall(IERC20.transfer, (para, q));
    }

    // ----------------------------------------------------------------- regra 1: origem aprovada
    function test_R1_permite_origem_aprovada() public {
        vm.prank(ines);
        cota.transfer(pedro, 100);
        assertEq(cota.balanceOf(pedro), 2_100);
    }

    function test_R1_bloqueia_origem_fora_da_lista() public {
        _desaprovar(ines);
        _exigeBloqueio(ines, address(cota), _transfer(pedro, 100), Bloqueios.REMETENTE_NAO_APROVADO);
        assertEq(cota.balanceOf(pedro), 2_000, "nada se moveu");
    }

    // ----------------------------------------------------------------- regra 2: destino aprovado
    function test_R2_bloqueia_destino_fora_da_lista() public {
        string memory motivo =
            _exigeBloqueio(ines, address(cota), _transfer(otto, 100), Bloqueios.DESTINATARIO_NAO_APROVADO);
        assertEq(motivo, Bloqueios.mensagem(Bloqueios.DESTINATARIO_NAO_APROVADO));
        assertEq(cota.balanceOf(otto), 0);
    }

    function test_R2_permite_depois_que_o_destino_e_aprovado() public {
        _aprovar(otto);
        vm.prank(ines);
        cota.transfer(otto, 100);
        assertEq(cota.balanceOf(otto), 100);
    }

    function test_R1R2_transferFrom_tambem_confere_as_duas_pontas() public {
        vm.prank(ines);
        cota.approve(pedro, 500);
        _exigeBloqueio(
            pedro,
            address(cota),
            abi.encodeCall(IERC20.transferFrom, (ines, otto, 100)),
            Bloqueios.DESTINATARIO_NAO_APROVADO
        );
        _desaprovar(ines);
        _exigeBloqueio(
            pedro,
            address(cota),
            abi.encodeCall(IERC20.transferFrom, (ines, pedro, 100)),
            Bloqueios.REMETENTE_NAO_APROVADO
        );
    }

    function test_R2_emissao_so_para_carteira_aprovada() public {
        _exigeBloqueio(
            gestor, address(cota), abi.encodeCall(CotaLina.emitir, (otto, 10, 0)), Bloqueios.DESTINATARIO_NAO_APROVADO
        );
    }

    // ----------------------------------------------------------------- regra 3: pausa
    function test_R3_pausa_bloqueia_e_retomada_permite() public {
        vm.prank(gestor);
        cota.pausar();
        _exigeBloqueio(ines, address(cota), _transfer(pedro, 1), Bloqueios.PAUSADO);
        vm.prank(gestor);
        cota.retomar();
        vm.prank(ines);
        cota.transfer(pedro, 1);
    }

    function test_R3_so_o_gestor_pausa() public {
        bytes32 papel = cota.GESTOR_ROLE();
        vm.prank(cartorio);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, cartorio, papel)
        );
        cota.pausar();
    }

    // ----------------------------------------------------------------- regra 4: carteira em sucessão
    function test_R4_bloqueia_saida_comum_da_carteira_do_titular_em_sucessao() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _exigeBloqueio(antonio, address(cota), _transfer(ines, 100), Bloqueios.CARTEIRA_EM_SUCESSAO);
    }

    function test_R4_bloqueia_entrada_na_carteira_em_sucessao() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _exigeBloqueio(ines, address(cota), _transfer(antonio, 100), Bloqueios.CARTEIRA_EM_SUCESSAO);
    }

    function test_R4_prova_de_vida_encerra_e_a_carteira_volta_a_movimentar() public {
        vm.startPrank(cartorio);
        cota.abrirSucessao(antonio);
        cota.encerrarSucessao(antonio);
        vm.stopPrank();
        vm.prank(antonio);
        cota.transfer(ines, 100);
    }

    // ----------------------------------------------------------------- regra 5: prazo mínimo de permanência
    function test_R5_bloqueia_com_faltam_12_dias() public {
        vm.prank(ines);
        cota.transfer(pedro, 10); // entrada nova na carteira do Pedro
        _avancar(18 days);
        string memory motivo = _exigeBloqueio(pedro, address(cota), _transfer(ines, 10), Bloqueios.PERMANENCIA_MINIMA);
        assertEq(
            motivo,
            unicode"Faltam 12 dias do prazo mínimo de permanência depois da última entrada de cotas. Próximo passo: tentar de novo depois do prazo."
        );
        (uint8 codigo, string memory explicado) = cota.explicarTransferencia(pedro, ines, 10);
        assertEq(codigo, Bloqueios.PERMANENCIA_MINIMA);
        assertEq(explicado, motivo, "a consulta explica igual ao bloqueio");
    }

    function test_R5_permite_depois_do_prazo() public {
        vm.prank(ines);
        cota.transfer(pedro, 10);
        _avancar(30 days);
        vm.prank(pedro);
        cota.transfer(ines, 10);
    }

    function test_R5_gestor_nao_passa_do_limite_seguro() public {
        vm.prank(gestor);
        vm.expectRevert(
            abi.encodeWithSelector(CotaLina.ParametroForaDoLimite.selector, "permanenciaMinima", 181 days, 0, 180 days)
        );
        cota.definirPermanenciaMinima(181 days);
    }

    // ----------------------------------------------------------------- regra 6: saldo livre
    function test_R6_bloqueia_saldo_insuficiente() public {
        _exigeBloqueio(ines, address(cota), _transfer(pedro, 2_001), Bloqueios.SALDO_INSUFICIENTE);
    }

    function test_R6_cotas_reservadas_em_oferta_nao_saem_por_fora() public {
        vm.prank(ines);
        mercado.ofertar(1_500);
        assertEq(cota.saldoLivre(ines), 500);
        _exigeBloqueio(ines, address(cota), _transfer(pedro, 501), Bloqueios.SALDO_INSUFICIENTE);
        vm.prank(ines);
        cota.transfer(pedro, 500);
    }

    // ----------------------------------------------------------------- regra 7: limite de concentração
    function test_R7_bloqueia_acima_de_10_por_cento() public {
        // Inês tem 2.000 de 100.000; receber 8.001 a deixaria com 10.001 (> 10 %)
        _exigeBloqueio(tesouraria, address(cota), _transfer(ines, 8_001), Bloqueios.LIMITE_CONCENTRACAO);
    }

    function test_R7_permite_exatamente_10_por_cento() public {
        vm.prank(tesouraria);
        cota.transfer(ines, 8_000);
        assertEq(cota.balanceOf(ines), 10_000);
    }

    function test_R7_infraestrutura_isenta_pode_concentrar() public {
        vm.prank(tesouraria);
        cota.transfer(custodiante, 50_000);
        assertEq(cota.balanceOf(custodiante), 50_000);
    }

    function test_R7_limite_configuravel_com_trava() public {
        vm.prank(gestor);
        cota.definirLimiteConcentracao(2_000);
        vm.prank(tesouraria);
        cota.transfer(ines, 18_000);
        vm.prank(gestor);
        vm.expectRevert(
            abi.encodeWithSelector(CotaLina.ParametroForaDoLimite.selector, "limiteConcentracaoBps", 50, 100, 10_000)
        );
        cota.definirLimiteConcentracao(50);
    }

    // ----------------------------------------------------------------- regra 8: quantidade
    function test_R8_bloqueia_quantidade_zero() public {
        _exigeBloqueio(ines, address(cota), _transfer(pedro, 0), Bloqueios.QUANTIDADE_INVALIDA);
    }

    // ----------------------------------------------------------------- sucessão pelo cartório
    function _abrir() internal {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _aprovar(sofia); // a Sofia passou na verificação de identidade do cartório
    }

    function test_sucessao_portabilidade_com_as_duas_carteiras_aprovadas() public {
        _abrir();
        vm.prank(cartorio);
        cota.transferirPorSucessao(antonio, sofia, 3_000, _ref("quinhao:sofia"));
        assertEq(cota.balanceOf(sofia), 3_000);
        assertEq(cota.balanceOf(antonio), 2_000);
        assertEq(cota.carenciaAte(sofia), CARENCIA_SOFIA, "a beneficiaria herda a carencia");
    }

    function test_sucessao_bloqueia_beneficiario_fora_da_lista() public {
        vm.prank(cartorio);
        cota.abrirSucessao(antonio);
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 3_000, _ref("q1"))),
            Bloqueios.DESTINATARIO_NAO_APROVADO
        );
    }

    function test_sucessao_bloqueia_titular_fora_da_lista() public {
        _abrir();
        _desaprovar(antonio);
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 3_000, _ref("q1"))),
            Bloqueios.REMETENTE_NAO_APROVADO
        );
    }

    function test_sucessao_exige_caso_aberto() public {
        _aprovar(sofia);
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 3_000, _ref("q1"))),
            Bloqueios.SEM_CASO_DE_SUCESSAO
        );
    }

    function test_sucessao_mesma_referencia_so_uma_vez() public {
        _abrir();
        vm.prank(cartorio);
        cota.transferirPorSucessao(antonio, sofia, 1_000, _ref("q1"));
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 1_000, _ref("q1"))),
            Bloqueios.REFERENCIA_JA_USADA
        );
        assertEq(cota.balanceOf(sofia), 1_000, "no maximo uma execucao por quinhao");
    }

    function test_sucessao_referencia_vazia() public {
        _abrir();
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 1, bytes32(0))),
            Bloqueios.REFERENCIA_INVALIDA
        );
    }

    function test_sucessao_so_o_cartorio() public {
        _abrir();
        bytes32 papel = cota.CARTORIO_ROLE();
        vm.prank(sofia);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, sofia, papel));
        cota.transferirPorSucessao(antonio, sofia, 3_000, _ref("q1"));
    }

    function test_sucessao_tambem_respeita_concentracao_e_pausa() public {
        _abrir();
        vm.prank(gestor);
        cota.definirLimiteConcentracao(500); // 5 %
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, ines, 5_000, _ref("q1"))),
            Bloqueios.LIMITE_CONCENTRACAO
        );
        vm.prank(gestor);
        cota.pausar();
        _exigeBloqueio(
            cartorio,
            address(cota),
            abi.encodeCall(CotaLina.transferirPorSucessao, (antonio, sofia, 3_000, _ref("q1"))),
            Bloqueios.PAUSADO
        );
        assertFalse(cota.referenciaUsada(_ref("q1")), "bloqueio desfaz tudo, inclusive a referencia");
    }

    function test_sucessao_custodia_do_menor_vai_para_o_custodiante() public {
        _abrir();
        vm.prank(cartorio);
        cota.transferirPorSucessao(antonio, custodiante, 3_500, _ref("quinhao:luca"));
        assertEq(cota.balanceOf(custodiante), 3_500);
    }

    function test_sucessao_resgate_queima_as_cotas_do_quinhao() public {
        _abrir();
        uint256 antes = cota.totalSupply();
        vm.prank(cartorio);
        cota.resgatarPorSucessao(antonio, 2_000, _ref("quinhao:pedro"));
        assertEq(cota.totalSupply(), antes - 2_000);
        assertEq(cota.balanceOf(antonio), 3_000);
    }

    // ----------------------------------------------------------------- consulta = execução (propriedade)
    /// @notice Para quaisquer carteiras, quantidade, aprovações e datas: a consulta `verificarTransferencia`
    ///         devolve 0 exatamente quando a transferência passa, e o código do bloqueio é o mesmo do revert.
    function testFuzz_consulta_e_execucao_concordam(
        uint8 deIdx,
        uint8 paraIdx,
        uint256 quantidade,
        bool desaprovaDe,
        bool aprovaOtto,
        bool sucessao,
        uint32 espera
    ) public {
        address[5] memory atores = [ines, pedro, otto, antonio, tesouraria];
        address de = atores[deIdx % 5];
        address para = atores[paraIdx % 5];
        vm.assume(de != para);
        quantidade = bound(quantidade, 0, 12_000);
        if (aprovaOtto) _aprovar(otto);
        if (desaprovaDe) _desaprovar(de);
        if (sucessao) {
            vm.prank(cartorio);
            cota.abrirSucessao(antonio);
        }
        vm.warp(block.timestamp + uint256(espera) % 40 days);

        uint8 previsto = cota.verificarTransferencia(de, para, quantidade);
        uint256 saldoAntes = cota.balanceOf(para);
        vm.prank(de);
        (bool ok, bytes memory ret) = address(cota).call(abi.encodeCall(IERC20.transfer, (para, quantidade)));
        if (previsto == Bloqueios.OK) {
            assertTrue(ok, "consulta disse que passa, mas bloqueou");
            assertEq(cota.balanceOf(para), saldoAntes + quantidade);
        } else {
            assertFalse(ok, "consulta disse que bloqueia, mas passou");
            (uint8 codigo,) = _bloqueio(ret);
            assertEq(codigo, previsto, "codigo do revert difere da consulta");
            assertEq(cota.balanceOf(para), saldoAntes);
        }
    }
}
