// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// @title RegistroCarteiras
/// @notice A lista de carteiras aprovadas da estrutura Lina Global (FICTÍCIA). Cada carteira é um endereço
///         com um SIM ou um NÃO, e mais nada: nome, documento, país e biometria ficam fora da rede, no
///         cadastro do cartório (backend), que é quem verifica a pessoa e então aprova o endereço.
/// @dev Inspirado no Identity Registry do ERC-3643, sem ONCHAINID nem código de país: aqui a decisão de
///      jurisdição é tomada fora da rede, no parecer do cartório. O papel GESTOR_ROLE aprova e desaprova;
///      o DEFAULT_ADMIN_ROLE administra quem é gestor (AccessControl da OpenZeppelin).
contract RegistroCarteiras is AccessControl {
    bytes32 public constant GESTOR_ROLE = keccak256("GESTOR_ROLE");

    /// @dev O único dado guardado por carteira: um bit.
    mapping(address carteira => bool aprovada) private _aprovada;

    event CarteiraAprovada(address indexed carteira);
    event CarteiraDesaprovada(address indexed carteira);

    error EnderecoInvalido();

    constructor(address admin) {
        if (admin == address(0)) revert EnderecoInvalido();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(GESTOR_ROLE, admin);
    }

    /// @notice A carteira está na lista de aprovados?
    function aprovada(address carteira) external view returns (bool) {
        return _aprovada[carteira];
    }

    /// @notice Aprova a carteira (o cartório já verificou a pessoa fora da rede).
    function aprovar(address carteira) external onlyRole(GESTOR_ROLE) {
        if (carteira == address(0)) revert EnderecoInvalido();
        if (!_aprovada[carteira]) {
            _aprovada[carteira] = true;
            emit CarteiraAprovada(carteira);
        }
    }

    /// @notice Tira a carteira da lista. A partir daí ela não envia nem recebe cotas ou dólares de teste.
    function desaprovar(address carteira) external onlyRole(GESTOR_ROLE) {
        if (_aprovada[carteira]) {
            _aprovada[carteira] = false;
            emit CarteiraDesaprovada(carteira);
        }
    }

    /// @notice Aprova várias carteiras de uma vez (cadastro inicial).
    function aprovarVarias(address[] calldata carteiras) external onlyRole(GESTOR_ROLE) {
        for (uint256 i = 0; i < carteiras.length; i++) {
            address c = carteiras[i];
            if (c == address(0)) revert EnderecoInvalido();
            if (!_aprovada[c]) {
                _aprovada[c] = true;
                emit CarteiraAprovada(c);
            }
        }
    }
}
