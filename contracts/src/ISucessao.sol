// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title ISucessao — a Interface de Sucessão
/// @notice O mínimo que um cartório precisa de uma cota tokenizada para executar uma sucessão. Dados FICTÍCIOS.
///
///         A ligação do cartório (D-6) com o mercado (D-9) cabe em quatro chamadas:
///           1. aprovar a carteira do herdeiro depois de verificar a identidade dele: isso é da LISTA de
///              aprovados (aqui, `RegistroCarteiras.aprovar`; no ERC-3643, o registro de identidades);
///           2. `abrirSucessao`: o evento foi comunicado e a carteira do titular para de se mover sozinha
///              (no ERC-3643, congelar o endereço);
///           3. `transferirPorSucessao` ou `resgatarPorSucessao`: depois do parecer e do prazo de contestação,
///              o cartório move as cotas do quinhão (no ERC-3643, transferência forçada ou queima);
///           4. `encerrarSucessao`: prova de vida ou arquivamento, a carteira volta ao normal.
///
///         Qualquer cota permissionada que implemente esta interface pode ser ligada ao cartório. A `CotaLina`
///         é a implementação de referência; a venda no mercado secundário é um uso a mais, não um requisito.
///         Nenhum dado pessoal passa por aqui: só endereços, quantidades e uma referência (hash do quinhão).
interface ISucessao {
    event SucessaoAberta(address indexed titular);
    event SucessaoEncerrada(address indexed titular);
    event TransferenciaPorSucessao(
        address indexed titular, address indexed destino, uint256 quantidade, bytes32 indexed referencia
    );
    event ResgatePorSucessao(address indexed titular, uint256 quantidade, bytes32 indexed referencia);

    /// @notice Evento sucessório comunicado: a carteira do titular só se move pelo cartório.
    function abrirSucessao(address titular) external;

    /// @notice Prova de vida ou arquivamento: a carteira do titular volta a se mover normalmente.
    function encerrarSucessao(address titular) external;

    /// @notice Portabilidade (ou custódia do menor): cotas do quinhão para o destino aprovado.
    ///         A referência identifica o quinhão e só pode ser usada uma vez (nenhuma execução em dobro).
    function transferirPorSucessao(address titular, address destino, uint256 quantidade, bytes32 referencia)
        external;

    /// @notice Resgate: as cotas do quinhão são queimadas; o pagamento sai do fundo, fora da cota.
    function resgatarPorSucessao(address titular, uint256 quantidade, bytes32 referencia) external;

    /// @notice A carteira está bloqueada por um caso de sucessão aberto?
    function emSucessao(address titular) external view returns (bool);
}
