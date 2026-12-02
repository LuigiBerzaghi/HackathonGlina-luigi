// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title AncoraAuditoria
/// @notice Publica, numa rede de TESTE (Sepolia), o último hash da trilha de auditoria de um sandbox
///         do Cartório Digital (Hacklab Glina 2026, desafio 06). Tudo é FICTÍCIO.
/// @dev O contrato não guarda nada: só emite um evento. Quem quiser conferir a trilha recalcula a
///      cadeia de hash no backend (GET /api/auditoria/verificar) e compara com o hash ancorado.
///      Só o dono (a conta que implantou) pode ancorar, para ninguém poluir o histórico.
///      Nenhum dado pessoal vai para a rede: o hash é SHA-256 da trilha e o sandbox é um UUID aleatório.
contract AncoraAuditoria {
    /// @notice Emitido a cada ancoragem.
    /// @param hash    último hash (SHA-256) da cadeia da trilha de auditoria
    /// @param sandbox identificador aleatório do sandbox da demo
    event Ancorado(bytes32 indexed hash, string sandbox);

    error SomenteDono();
    error HashVazio();

    address public immutable dono;

    constructor() {
        dono = msg.sender;
    }

    function ancorar(bytes32 hash, string calldata sandbox) external {
        if (msg.sender != dono) revert SomenteDono();
        if (hash == bytes32(0)) revert HashVazio();
        emit Ancorado(hash, sandbox);
    }
}
