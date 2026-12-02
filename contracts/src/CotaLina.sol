// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {Pausable} from "@openzeppelin/contracts/utils/Pausable.sol";
import {RegistroCarteiras} from "./RegistroCarteiras.sol";
import {Bloqueios} from "./Bloqueios.sol";
import {ISucessao} from "./ISucessao.sol";

/// @title CotaLina
/// @notice Cota tokenizada da estrutura Lina Global (FICTÍCIA, só rede de teste). É um ERC-20 que só se move
///         se as regras permitirem: toda transferência passa pelas checagens abaixo, inclusive as feitas pelo
///         mercado secundário e pelo cartório. Uma cota vale uma unidade (decimals = 0).
///
///         Regras de toda transferência (na ordem em que são checadas; o primeiro bloqueio é o informado):
///           1. quantidade maior que zero;
///           2. contrato não pausado pelo gestor;
///           3. carteira de ORIGEM na lista de aprovados;
///           4. carteira de DESTINO na lista de aprovados;
///           5. nenhuma das duas bloqueada por caso de sucessão (só o cartório movimenta a do titular);
///           6. prazo mínimo de permanência desde a última entrada de cotas na origem;
///           7. saldo livre suficiente (cotas reservadas em ofertas do mercado não contam);
///           8. limite de concentração por carteira no destino (infraestrutura isenta: tesouraria, custodiante).
///
///         A carência de 24 meses NÃO bloqueia a venda: ela viaja com as cotas (quem recebe herda a data
///         mais tardia) e entra no preço do mercado secundário como penalidade de saída antecipada.
///         As funções do cartório formam a Interface de Sucessão (`ISucessao`): é por elas que qualquer cota
///         permissionada se liga ao cartório. Esta cota é a implementação de referência.
/// @dev Inspirado no ERC-3643 (transferência condicionada a carteira verificada + regras de compliance),
///      simplificado para o laboratório. Nenhum dado pessoal: só endereços, quantidades e datas.
contract CotaLina is ERC20, AccessControl, Pausable, ISucessao {
    bytes32 public constant GESTOR_ROLE = keccak256("GESTOR_ROLE");
    bytes32 public constant EMISSOR_ROLE = keccak256("EMISSOR_ROLE");
    bytes32 public constant CARTORIO_ROLE = keccak256("CARTORIO_ROLE");
    bytes32 public constant MERCADO_ROLE = keccak256("MERCADO_ROLE");

    /// @notice Limites que nem o gestor pode ultrapassar (mudança de parâmetro segura).
    uint64 public constant PERMANENCIA_MAXIMA = 180 days;
    uint16 public constant LIMITE_CONCENTRACAO_MINIMO_BPS = 100; // 1 %

    // modos da operação em curso, ligados só pelas funções do cartório e do mercado
    uint8 private constant MODO_NORMAL = 0;
    uint8 private constant MODO_CARTORIO = 1; // pula o bloqueio de sucessão da origem e a permanência
    uint8 private constant MODO_RESERVA = 2; // consome cotas reservadas numa oferta do mercado

    RegistroCarteiras public immutable registro;

    uint64 public permanenciaMinima = 30 days;
    uint16 public limiteConcentracaoBps = 1000; // 10 % do total emitido

    mapping(address => bool) public isentaConcentracao;
    mapping(address => bool) public emSucessao;
    mapping(address => uint64) public carenciaAte;
    mapping(address => uint64) public ultimaEntrada;
    mapping(address => uint256) public reservado;
    mapping(bytes32 => bool) public referenciaUsada;

    uint8 private _modo;

    // Os eventos da sucessão (SucessaoAberta, SucessaoEncerrada, TransferenciaPorSucessao, ResgatePorSucessao)
    // vêm da ISucessao.
    event Emitidas(address indexed para, uint256 quantidade, uint64 carenciaAte);
    event Reservadas(address indexed carteira, uint256 quantidade);
    event Liberadas(address indexed carteira, uint256 quantidade);
    event IsencaoAlterada(address indexed carteira, bool isenta);
    event ParametroAlterado(string parametro, uint256 anterior, uint256 novo);

    error ParametroForaDoLimite(string parametro, uint256 valor, uint256 minimo, uint256 maximo);

    constructor(RegistroCarteiras registro_, address admin) ERC20("Cota Lina Global (FICTICIA)", "cLINA") {
        registro = registro_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(GESTOR_ROLE, admin);
    }

    /// @notice Anuncia a Interface de Sucessão (ERC-165): o cartório confere antes de ligar uma cota.
    function supportsInterface(bytes4 interfaceId) public view override returns (bool) {
        return interfaceId == type(ISucessao).interfaceId || super.supportsInterface(interfaceId);
    }

    function decimals() public pure override returns (uint8) {
        return 0;
    }

    // ================================================================= consultas (estilo ERC-1404)

    /// @notice Código do bloqueio que uma transferência comum sofreria agora (0 = permitida).
    function verificarTransferencia(address de, address para, uint256 quantidade) public view returns (uint8) {
        return _checar(de, para, quantidade, MODO_NORMAL);
    }

    /// @notice O mesmo, com o motivo em português e o próximo passo.
    function explicarTransferencia(address de, address para, uint256 quantidade)
        external
        view
        returns (uint8 codigo, string memory motivo)
    {
        codigo = verificarTransferencia(de, para, quantidade);
        motivo = _motivo(codigo, de);
    }

    /// @notice Checagem só do lado de quem envia (o mercado usa ao criar uma oferta).
    function verificarRemetente(address de, uint256 quantidade) public view returns (uint8) {
        return _checar(de, address(0), quantidade, MODO_NORMAL);
    }

    function mensagemDoBloqueio(uint8 codigo) external pure returns (string memory) {
        return Bloqueios.mensagem(codigo);
    }

    /// @notice Cotas que a carteira pode movimentar (saldo menos o reservado em ofertas).
    function saldoLivre(address carteira) public view returns (uint256) {
        uint256 b = balanceOf(carteira);
        uint256 r = reservado[carteira];
        return b > r ? b - r : 0;
    }

    function diasDePermanenciaFaltando(address carteira) public view returns (uint256) {
        uint256 fim = uint256(ultimaEntrada[carteira]) + permanenciaMinima;
        if (ultimaEntrada[carteira] == 0 || block.timestamp >= fim) return 0;
        return (fim - block.timestamp + 1 days - 1) / 1 days;
    }

    // ================================================================= emissão (estrutura)

    /// @notice Emite cotas para uma carteira aprovada, com a data em que a carência acaba.
    function emitir(address para, uint256 quantidade, uint64 carenciaAte_) external onlyRole(EMISSOR_ROLE) {
        _mint(para, quantidade);
        if (carenciaAte_ > carenciaAte[para]) carenciaAte[para] = carenciaAte_;
        emit Emitidas(para, quantidade, carenciaAte_);
    }

    // ================================================================= cartório (sucessão) — ISucessao

    /// @notice O cartório registrou um evento sucessório: a carteira do titular para de se mover sozinha.
    function abrirSucessao(address titular) external onlyRole(CARTORIO_ROLE) {
        emSucessao[titular] = true;
        emit SucessaoAberta(titular);
    }

    /// @notice Prova de vida ou arquivamento: a carteira volta ao normal.
    function encerrarSucessao(address titular) external onlyRole(CARTORIO_ROLE) {
        emSucessao[titular] = false;
        emit SucessaoEncerrada(titular);
    }

    /// @notice Portabilidade: cotas do titular para a carteira aprovada do beneficiário (ou do custodiante),
    ///         depois do parecer e do prazo de contestação. A referência identifica o quinhão (um hash,
    ///         sem dado pessoal) e só pode ser usada uma vez.
    function transferirPorSucessao(address titular, address destino, uint256 quantidade, bytes32 referencia)
        external
        onlyRole(CARTORIO_ROLE)
    {
        _usarReferencia(titular, referencia);
        _comModo(MODO_CARTORIO);
        _transfer(titular, destino, quantidade);
        _comModo(MODO_NORMAL);
        emit TransferenciaPorSucessao(titular, destino, quantidade, referencia);
    }

    /// @notice Resgate: as cotas do quinhão são queimadas; o pagamento sai do fundo, fora deste contrato.
    function resgatarPorSucessao(address titular, uint256 quantidade, bytes32 referencia)
        external
        onlyRole(CARTORIO_ROLE)
    {
        _usarReferencia(titular, referencia);
        _comModo(MODO_CARTORIO);
        _burn(titular, quantidade);
        _comModo(MODO_NORMAL);
        emit ResgatePorSucessao(titular, quantidade, referencia);
    }

    // ================================================================= mercado secundário

    /// @notice Reserva cotas para uma oferta (elas deixam de contar no saldo livre).
    function reservar(address de, uint256 quantidade, bool porSucessao) external onlyRole(MERCADO_ROLE) {
        uint8 c;
        if (porSucessao) {
            c = emSucessao[de] ? _checar(de, address(0), quantidade, MODO_CARTORIO) : Bloqueios.SEM_CASO_DE_SUCESSAO;
        } else {
            c = _checar(de, address(0), quantidade, MODO_NORMAL);
        }
        if (c != Bloqueios.OK) _bloquear(c, de);
        reservado[de] += quantidade;
        emit Reservadas(de, quantidade);
    }

    /// @notice Devolve cotas reservadas ao saldo livre (oferta cancelada).
    function liberar(address de, uint256 quantidade) external onlyRole(MERCADO_ROLE) {
        uint256 r = reservado[de];
        uint256 q = quantidade > r ? r : quantidade;
        reservado[de] = r - q;
        emit Liberadas(de, q);
    }

    /// @notice Liquidação de uma oferta comum: as cotas reservadas vão para o comprador, com todas as regras.
    function liquidarReserva(address de, address para, uint256 quantidade) external onlyRole(MERCADO_ROLE) {
        _comModo(MODO_RESERVA);
        _transfer(de, para, quantidade);
        _comModo(MODO_NORMAL);
    }

    /// @notice Liquidação de uma oferta de sucessão (só quando o cartório executa o quinhão).
    function liquidarReservaPorSucessao(address titular, address para, uint256 quantidade, bytes32 referencia)
        external
        onlyRole(MERCADO_ROLE)
    {
        _usarReferencia(titular, referencia);
        _comModo(MODO_RESERVA | MODO_CARTORIO);
        _transfer(titular, para, quantidade);
        _comModo(MODO_NORMAL);
        emit TransferenciaPorSucessao(titular, para, quantidade, referencia);
    }

    // ================================================================= gestor

    function pausar() external onlyRole(GESTOR_ROLE) {
        _pause();
    }

    function retomar() external onlyRole(GESTOR_ROLE) {
        _unpause();
    }

    function definirPermanenciaMinima(uint64 segundos) external onlyRole(GESTOR_ROLE) {
        if (segundos > PERMANENCIA_MAXIMA) {
            revert ParametroForaDoLimite("permanenciaMinima", segundos, 0, PERMANENCIA_MAXIMA);
        }
        emit ParametroAlterado("permanenciaMinima", permanenciaMinima, segundos);
        permanenciaMinima = segundos;
    }

    function definirLimiteConcentracao(uint16 bps) external onlyRole(GESTOR_ROLE) {
        if (bps < LIMITE_CONCENTRACAO_MINIMO_BPS || bps > 10_000) {
            revert ParametroForaDoLimite("limiteConcentracaoBps", bps, LIMITE_CONCENTRACAO_MINIMO_BPS, 10_000);
        }
        emit ParametroAlterado("limiteConcentracaoBps", limiteConcentracaoBps, bps);
        limiteConcentracaoBps = bps;
    }

    /// @notice Isenta do limite de concentração uma carteira de infraestrutura (tesouraria, custodiante).
    function definirIsencao(address carteira, bool isenta) external onlyRole(GESTOR_ROLE) {
        isentaConcentracao[carteira] = isenta;
        emit IsencaoAlterada(carteira, isenta);
    }

    // ================================================================= núcleo

    /// @dev Toda movimentação (transfer, transferFrom, emissão, queima, cartório, mercado) passa por aqui.
    function _update(address de, address para, uint256 quantidade) internal override {
        uint8 modo = _modo;
        uint8 c = _checar(de, para, quantidade, modo);
        if (c != Bloqueios.OK) _bloquear(c, de);
        if (modo & MODO_RESERVA != 0) reservado[de] -= quantidade;
        super._update(de, para, quantidade);
        if (para != address(0)) {
            ultimaEntrada[para] = uint64(block.timestamp);
            // quem recebe herda a carência mais tardia (a penalidade de saída antecipada viaja com as cotas)
            if (de != address(0) && carenciaAte[de] > carenciaAte[para]) carenciaAte[para] = carenciaAte[de];
        }
    }

    function _checar(address de, address para, uint256 quantidade, uint8 modo) internal view returns (uint8) {
        if (quantidade == 0) return Bloqueios.QUANTIDADE_INVALIDA;
        if (paused()) return Bloqueios.PAUSADO;
        if (de != address(0) && !registro.aprovada(de)) return Bloqueios.REMETENTE_NAO_APROVADO;
        if (para != address(0) && !registro.aprovada(para)) return Bloqueios.DESTINATARIO_NAO_APROVADO;
        bool cartorio = modo & MODO_CARTORIO != 0;
        if ((!cartorio && de != address(0) && emSucessao[de]) || (para != address(0) && emSucessao[para])) {
            return Bloqueios.CARTEIRA_EM_SUCESSAO;
        }
        if (modo == MODO_NORMAL && de != address(0) && diasDePermanenciaFaltando(de) > 0) {
            return Bloqueios.PERMANENCIA_MINIMA;
        }
        if (de != address(0)) {
            if (modo & MODO_RESERVA != 0) {
                if (reservado[de] < quantidade || balanceOf(de) < quantidade) return Bloqueios.SALDO_INSUFICIENTE;
            } else if (saldoLivre(de) < quantidade) {
                return Bloqueios.SALDO_INSUFICIENTE;
            }
        }
        if (para != address(0) && !isentaConcentracao[para]) {
            uint256 totalDepois = totalSupply() + (de == address(0) ? quantidade : 0);
            if ((balanceOf(para) + quantidade) * 10_000 > totalDepois * limiteConcentracaoBps) {
                return Bloqueios.LIMITE_CONCENTRACAO;
            }
        }
        return Bloqueios.OK;
    }

    function _usarReferencia(address titular, bytes32 referencia) internal {
        if (!emSucessao[titular]) Bloqueios.bloquear(Bloqueios.SEM_CASO_DE_SUCESSAO);
        if (referencia == bytes32(0)) Bloqueios.bloquear(Bloqueios.REFERENCIA_INVALIDA);
        if (referenciaUsada[referencia]) Bloqueios.bloquear(Bloqueios.REFERENCIA_JA_USADA);
        referenciaUsada[referencia] = true;
    }

    function _comModo(uint8 modo) private {
        _modo = modo;
    }

    function _motivo(uint8 codigo, address de) internal view returns (string memory) {
        if (codigo == Bloqueios.PERMANENCIA_MINIMA) {
            return Bloqueios.mensagemPermanencia(diasDePermanenciaFaltando(de));
        }
        return Bloqueios.mensagem(codigo);
    }

    function _bloquear(uint8 codigo, address de) internal view {
        revert Bloqueios.Bloqueado(codigo, _motivo(codigo, de));
    }
}
