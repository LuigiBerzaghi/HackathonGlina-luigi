// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {RegistroCarteiras} from "./RegistroCarteiras.sol";
import {Bloqueios} from "./Bloqueios.sol";

/// @title DolarTeste
/// @notice Dólar tokenizado FICTÍCIO (só rede de teste), com 2 casas decimais: 1 unidade = 1 centavo.
///         É a moeda de pagamento do mercado secundário. Como as cotas, só circula entre carteiras aprovadas.
contract DolarTeste is ERC20, AccessControl {
    bytes32 public constant EMISSOR_ROLE = keccak256("EMISSOR_ROLE");

    RegistroCarteiras public immutable registro;

    constructor(RegistroCarteiras registro_, address admin) ERC20("Dolar de Teste (FICTICIO)", "tUSD") {
        registro = registro_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(EMISSOR_ROLE, admin);
    }

    function decimals() public pure override returns (uint8) {
        return 2;
    }

    /// @notice Torneira da demo: credita dólares de teste numa carteira aprovada.
    function emitir(address para, uint256 centavos) external onlyRole(EMISSOR_ROLE) {
        _mint(para, centavos);
    }

    function _update(address de, address para, uint256 valor) internal override {
        if (de != address(0) && !registro.aprovada(de)) Bloqueios.bloquear(Bloqueios.REMETENTE_NAO_APROVADO);
        if (para != address(0) && !registro.aprovada(para)) Bloqueios.bloquear(Bloqueios.DESTINATARIO_NAO_APROVADO);
        super._update(de, para, valor);
    }
}
