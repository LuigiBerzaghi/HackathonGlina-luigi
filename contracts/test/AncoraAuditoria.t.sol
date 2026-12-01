// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {AncoraAuditoria} from "../src/AncoraAuditoria.sol";

/// Só os "cheatcodes" do Foundry que usamos, sem depender de bibliotecas externas.
interface Vm {
    function prank(address) external;
    function expectRevert(bytes4) external;
    function expectEmit(bool, bool, bool, bool, address) external;
}

contract AncoraAuditoriaTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    AncoraAuditoria ancora;

    event Ancorado(bytes32 indexed hash, string sandbox);

    bytes32 constant HASH = 0x9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08;
    string constant SANDBOX = "3f2a9c1e-0000-4000-8000-000000000000";

    function setUp() public {
        ancora = new AncoraAuditoria();
    }

    function test_dono_e_quem_implantou() public view {
        require(ancora.dono() == address(this), "dono errado");
    }

    function test_dono_ancora_e_emite_o_evento() public {
        vm.expectEmit(true, false, false, true, address(ancora));
        emit Ancorado(HASH, SANDBOX);
        ancora.ancorar(HASH, SANDBOX);
    }

    function test_outra_conta_nao_ancora() public {
        vm.prank(address(0xBEEF));
        vm.expectRevert(AncoraAuditoria.SomenteDono.selector);
        ancora.ancorar(HASH, SANDBOX);
    }

    function test_hash_vazio_e_recusado() public {
        vm.expectRevert(AncoraAuditoria.HashVazio.selector);
        ancora.ancorar(bytes32(0), SANDBOX);
    }

    function testFuzz_qualquer_hash_nao_vazio_e_aceito(bytes32 h, string calldata sb) public {
        if (h == bytes32(0)) return;
        vm.expectEmit(true, false, false, true, address(ancora));
        emit Ancorado(h, sb);
        ancora.ancorar(h, sb);
    }
}
