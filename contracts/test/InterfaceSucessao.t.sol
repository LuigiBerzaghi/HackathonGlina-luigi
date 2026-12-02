// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Base} from "./Base.t.sol";
import {ISucessao} from "../src/ISucessao.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

/// @notice A Interface de Sucessão: o cartório liga qualquer cota que a implemente e executa a sucessão
///         chamando SÓ a interface, sem conhecer o resto do contrato. A CotaLina é a implementação de referência.
contract InterfaceSucessaoTest is Base {
    function test_cota_anuncia_a_interface_por_erc165() public view {
        assertTrue(cota.supportsInterface(type(ISucessao).interfaceId), "ISucessao");
        assertTrue(cota.supportsInterface(type(IAccessControl).interfaceId), "AccessControl continua");
        assertFalse(cota.supportsInterface(0xffffffff), "id invalido do ERC-165");
        assertFalse(cota.supportsInterface(bytes4(keccak256("outra()"))), "interface desconhecida");
    }

    function test_sucessao_completa_so_pela_interface() public {
        ISucessao s = ISucessao(address(cota));
        _aprovar(sofia); // 1. identidade verificada: a carteira da herdeira entra na lista

        vm.expectEmit(true, false, false, false, address(cota));
        emit ISucessao.SucessaoAberta(antonio);
        vm.prank(cartorio);
        s.abrirSucessao(antonio); // 2. evento comunicado: a carteira do titular para
        assertTrue(s.emSucessao(antonio));

        vm.expectEmit(true, true, true, true, address(cota));
        emit ISucessao.TransferenciaPorSucessao(antonio, sofia, 3_000, _ref("quinhao:sofia"));
        vm.prank(cartorio);
        s.transferirPorSucessao(antonio, sofia, 3_000, _ref("quinhao:sofia")); // 3. execução do quinhão
        assertEq(cota.balanceOf(sofia), 3_000);

        vm.prank(cartorio);
        s.resgatarPorSucessao(antonio, 2_000, _ref("quinhao:pedro")); // 3. outra saída: resgate
        assertEq(cota.balanceOf(antonio), 0);
    }

    function test_prova_de_vida_pela_interface_desbloqueia() public {
        ISucessao s = ISucessao(address(cota));
        vm.prank(cartorio);
        s.abrirSucessao(antonio);
        vm.expectEmit(true, false, false, false, address(cota));
        emit ISucessao.SucessaoEncerrada(antonio);
        vm.prank(cartorio);
        s.encerrarSucessao(antonio); // 4. alarme falso: tudo volta ao normal
        assertFalse(s.emSucessao(antonio));
        vm.prank(antonio);
        cota.transfer(ines, 10); // a carteira volta a se mover sozinha
        assertEq(cota.balanceOf(ines), 2_010);
    }

    function test_a_interface_nao_abre_atalho_de_permissao() public {
        ISucessao s = ISucessao(address(cota));
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, otto, cota.CARTORIO_ROLE())
        );
        vm.prank(otto);
        s.abrirSucessao(antonio);

        vm.prank(cartorio);
        s.abrirSucessao(antonio);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, gestor, cota.CARTORIO_ROLE())
        );
        vm.prank(gestor); // nem a gestora da lista executa sucessão (segregação de funções)
        s.transferirPorSucessao(antonio, ines, 1, _ref("quinhao:x"));
    }
}
