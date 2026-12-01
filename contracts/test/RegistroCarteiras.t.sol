// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Base} from "./Base.t.sol";
import {RegistroCarteiras} from "../src/RegistroCarteiras.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";

/// @notice A lista de aprovados: um endereço com um sim ou um não, e só o gestor mexe nela.
contract RegistroCarteirasTest is Base {
    event CarteiraAprovada(address indexed carteira);
    event CarteiraDesaprovada(address indexed carteira);

    function test_gestor_aprova_e_desaprova_com_evento() public {
        assertFalse(registro.aprovada(sofia));
        vm.expectEmit(true, false, false, false, address(registro));
        emit CarteiraAprovada(sofia);
        _aprovar(sofia);
        assertTrue(registro.aprovada(sofia));

        vm.expectEmit(true, false, false, false, address(registro));
        emit CarteiraDesaprovada(sofia);
        _desaprovar(sofia);
        assertFalse(registro.aprovada(sofia));
    }

    function test_quem_nao_e_gestor_nao_aprova() public {
        bytes32 papel = registro.GESTOR_ROLE(); // lido antes do prank (o prank vale só para a próxima chamada)
        vm.prank(otto);
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, otto, papel));
        registro.aprovar(otto);
        assertFalse(registro.aprovada(otto));
    }

    function test_o_cartorio_nao_e_gestor_da_lista() public {
        // segregação de funções: quem executa a sucessão não decide quem entra na lista
        bytes32 papel = registro.GESTOR_ROLE();
        vm.prank(cartorio);
        vm.expectRevert(
            abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, cartorio, papel)
        );
        registro.aprovar(sofia);
    }

    function test_endereco_zero_e_recusado() public {
        vm.prank(gestor);
        vm.expectRevert(RegistroCarteiras.EnderecoInvalido.selector);
        registro.aprovar(address(0));
    }

    /// @notice Prova de que a rede guarda só um bit por carteira: lemos o slot do mapping direto do storage.
    function test_na_rede_cada_carteira_e_so_um_sim_ou_um_nao() public {
        // `_aprovada` é a única variável de estado do RegistroCarteiras além das do AccessControl (slot 0).
        bytes32 slot = keccak256(abi.encode(sofia, uint256(1)));
        assertEq(uint256(vm.load(address(registro), slot)), 0, "antes: nao");
        _aprovar(sofia);
        assertEq(uint256(vm.load(address(registro), slot)), 1, "depois: sim");
    }

    function testFuzz_aprovacao_e_um_bit_independente(address a, address b) public {
        vm.assume(a != address(0) && b != address(0) && a != b);
        vm.assume(!registro.aprovada(a) && !registro.aprovada(b));
        _aprovar(a);
        assertTrue(registro.aprovada(a));
        assertFalse(registro.aprovada(b), "aprovar uma carteira nao aprova outra");
        _desaprovar(a);
        assertFalse(registro.aprovada(a));
    }
}
