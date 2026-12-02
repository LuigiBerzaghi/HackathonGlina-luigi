// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {RegistroCarteiras} from "../src/RegistroCarteiras.sol";
import {CotaLina} from "../src/CotaLina.sol";
import {DolarTeste} from "../src/DolarTeste.sol";
import {MercadoSecundario} from "../src/MercadoSecundario.sol";
import {Bloqueios} from "../src/Bloqueios.sol";

/// @notice Cenário comum (FICTÍCIO) dos testes: a estrutura, o cartório, o oráculo e as carteiras da demo.
///         Ninguém aqui tem nome na rede: as pessoas são só rótulos de teste para endereços.
abstract contract Base is Test {
    RegistroCarteiras registro;
    CotaLina cota;
    DolarTeste dolar;
    MercadoSecundario mercado;

    address gestor = makeAddr("gestor");
    address cartorio = makeAddr("cartorio");
    address oraculo = makeAddr("oraculo");
    address tesouraria = makeAddr("tesouraria");
    address custodiante = makeAddr("custodiante");
    address antonio = makeAddr("antonio"); // titular (família Almeida)
    address sofia = makeAddr("sofia"); // beneficiária, mora em B
    address pedro = makeAddr("pedro"); // beneficiário, mora em A
    address ines = makeAddr("ines"); // investidora compradora
    address otto = makeAddr("otto"); // sem cadastro: nunca aprovado

    uint256 constant T0 = 1_780_000_000; // um instante qualquer de 2026
    uint256 constant TELA = 1_000; // US$ 10,00 por cota
    uint64 constant CARENCIA_SOFIA = uint64(T0 + 31 days + 450 days); // ao fim do setUp faltam 15 de 24 meses

    function setUp() public virtual {
        vm.warp(T0);
        vm.startPrank(gestor);
        registro = new RegistroCarteiras(gestor);
        cota = new CotaLina(registro, gestor);
        dolar = new DolarTeste(registro, gestor);
        mercado = new MercadoSecundario(registro, cota, dolar, tesouraria, gestor);

        cota.grantRole(cota.EMISSOR_ROLE(), gestor);
        cota.grantRole(cota.CARTORIO_ROLE(), cartorio);
        cota.grantRole(cota.MERCADO_ROLE(), address(mercado));
        mercado.grantRole(mercado.CARTORIO_ROLE(), cartorio);
        mercado.grantRole(mercado.ORACULO_ROLE(), oraculo);

        address[] memory iniciais = new address[](5);
        (iniciais[0], iniciais[1], iniciais[2], iniciais[3], iniciais[4]) =
        (tesouraria, custodiante, antonio, ines, pedro);
        registro.aprovarVarias(iniciais);
        cota.definirIsencao(tesouraria, true);
        cota.definirIsencao(custodiante, true);

        // 100.000 cotas: 91.000 dos demais cotistas (na tesouraria), 5.000 do António, 2.000 da Inês, 2.000 do Pedro
        cota.emitir(tesouraria, 91_000, 0);
        cota.emitir(antonio, 5_000, CARENCIA_SOFIA);
        cota.emitir(ines, 2_000, 0);
        cota.emitir(pedro, 2_000, 0);
        dolar.emitir(ines, 10_000_000); // US$ 100.000,00
        dolar.emitir(pedro, 5_000_000); // US$ 50.000,00
        vm.stopPrank();

        vm.prank(oraculo);
        mercado.publicarCotacao(TELA);
        // passa o prazo mínimo de permanência das emissões iniciais (e republica a cotação do dia)
        _avancar(31 days);
    }

    function _avancar(uint256 segundos) internal {
        vm.warp(block.timestamp + segundos);
        vm.prank(oraculo);
        mercado.publicarCotacao(TELA);
    }

    function _aprovar(address c) internal {
        vm.prank(gestor);
        registro.aprovar(c);
    }

    function _desaprovar(address c) internal {
        vm.prank(gestor);
        registro.desaprovar(c);
    }

    /// @dev Decodifica `Bloqueado(codigo, motivo)` a partir dos bytes do revert.
    function _bloqueio(bytes memory ret) internal pure returns (uint8 codigo, string memory motivo) {
        require(ret.length >= 4, "revert sem dados");
        bytes4 sel;
        assembly {
            sel := mload(add(ret, 32))
        }
        require(sel == Bloqueios.Bloqueado.selector, "revert nao e Bloqueado");
        bytes memory corpo = new bytes(ret.length - 4);
        for (uint256 i = 0; i < corpo.length; i++) {
            corpo[i] = ret[i + 4];
        }
        (codigo, motivo) = abi.decode(corpo, (uint8, string));
    }

    /// @dev Chama `alvo` como `quem` e exige que a chamada seja bloqueada com `codigo`. Devolve o motivo.
    function _exigeBloqueio(address quem, address alvo, bytes memory chamada, uint8 codigo)
        internal
        returns (string memory motivo)
    {
        vm.prank(quem);
        (bool ok, bytes memory ret) = alvo.call(chamada);
        assertFalse(ok, "deveria ter sido bloqueada");
        uint8 obtido;
        (obtido, motivo) = _bloqueio(ret);
        assertEq(obtido, codigo, "codigo de bloqueio errado");
        assertGt(bytes(motivo).length, 20, "motivo em portugues vazio");
    }

    function _ref(string memory quinhao) internal pure returns (bytes32) {
        return keccak256(bytes(quinhao));
    }
}
