// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {RegistroCarteiras} from "./RegistroCarteiras.sol";
import {CotaLina} from "./CotaLina.sol";
import {Bloqueios} from "./Bloqueios.sol";

/// @title MercadoSecundario
/// @notice Mercado secundário FICTÍCIO de cotas da Lina Global, fechado às carteiras aprovadas.
///         Fluxo: OFERTA (quem vende reserva as cotas) -> PROPOSTA (quem compra propõe um preço)
///         -> ACEITE (quem vende escolhe a proposta) -> LIQUIDAÇÃO (cotas e dólares de teste trocam de mãos
///         numa única transação, com todas as regras da CotaLina conferidas de novo).
///
///         Regra econômica (tudo em centavos de dólar por cota):
///           cotação de tela (T)        publicada pelo oráculo; vale por `validadeCotacao`
///           penalidade residual (p)    penalidadeMaxima × carência que falta / carência total
///           piso  = T × (1 − p)        o valor de resgate de hoje: ninguém precisa vender abaixo dele
///           teto  = T                  ninguém paga acima da tela: comprar no secundário nunca sai mais
///                                      caro do que subscrever cotas novas
///           referência = (piso + teto) / 2   a penalidade evitada é dividida meio a meio
///           quem compra paga  P × quantidade
///           a estrutura fica com  spread (P × quantidade × spreadBps) + tarifa fixa
///           quem vende recebe P × quantidade − spread − tarifa
///         Por que vender aqui e não resgatar: no resgate o fundo devolve caixa antes do prazo e cobra a
///         penalidade p; aqui o caixa vem do comprador, o fundo não perde liquidez e a estrutura cobra só o
///         spread. Compensa vender quando o deságio + spread fica abaixo de p (com a referência: p/2 > spread).
///
///         Ofertas de sucessão: o cartório põe à venda as cotas da carteira bloqueada do titular; o dinheiro
///         vai para a carteira aprovada do beneficiário (`recebedor`); só o cartório liquida, quando executa
///         o quinhão (depois do parecer e do prazo de contestação).
contract MercadoSecundario is AccessControl, ReentrancyGuard {
    bytes32 public constant GESTOR_ROLE = keccak256("GESTOR_ROLE");
    bytes32 public constant ORACULO_ROLE = keccak256("ORACULO_ROLE");
    bytes32 public constant CARTORIO_ROLE = keccak256("CARTORIO_ROLE");

    /// @notice Limites que nem o gestor pode ultrapassar (mudança de parâmetro segura).
    uint16 public constant SPREAD_MAXIMO_BPS = 500; // 5 %
    uint256 public constant TARIFA_MAXIMA = 10_000; // US$ 100,00
    uint16 public constant PENALIDADE_MAXIMA_BPS = 2_000; // 20 %

    RegistroCarteiras public immutable registro;
    CotaLina public immutable cota;
    IERC20 public immutable moeda;
    address public tesouraria;

    uint256 public cotacaoTela; // centavos por cota
    uint64 public cotacaoPublicadaEm;
    uint64 public validadeCotacao = 1 days;
    uint16 public spreadBps = 100; // 1 %
    uint256 public tarifaFixa = 1_000; // US$ 10,00
    uint16 public penalidadeMaximaBps = 800; // 8 % no início da carência
    uint64 public carenciaTotal = 720 days; // 24 meses de 30 dias

    enum EstadoOferta {
        ABERTA,
        COMPROMETIDA,
        LIQUIDADA,
        CANCELADA
    }

    enum EstadoProposta {
        PENDENTE,
        ACEITA,
        LIQUIDADA,
        CANCELADA
    }

    struct Oferta {
        address vendedor;
        address recebedor;
        uint256 quantidade;
        EstadoOferta estado;
        bool sucessao;
        bytes32 referencia;
        uint64 criadaEm;
        uint256 propostaAceita;
    }

    struct Proposta {
        uint256 ofertaId;
        address comprador;
        uint256 preco;
        EstadoProposta estado;
        uint64 criadaEm;
    }

    uint256 public totalOfertas;
    uint256 public totalPropostas;
    mapping(uint256 => Oferta) internal _ofertas;
    mapping(uint256 => Proposta) internal _propostas;
    mapping(uint256 => uint256[]) internal _propostasDaOferta;
    /// @notice Oferta de sucessão ativa de cada quinhão (referência). 0 = nenhuma.
    mapping(bytes32 => uint256) public ofertaDaReferencia;

    event CotacaoPublicada(uint256 centavosPorCota, uint64 instante);
    event OfertaCriada(
        uint256 indexed id,
        address indexed vendedor,
        address recebedor,
        uint256 quantidade,
        bool sucessao,
        bytes32 indexed referencia
    );
    event PropostaFeita(uint256 indexed id, uint256 indexed ofertaId, address indexed comprador, uint256 preco);
    event PropostaAceita(uint256 indexed id, uint256 indexed ofertaId);
    event PropostaCancelada(uint256 indexed id, uint256 indexed ofertaId);
    event OfertaCancelada(uint256 indexed id);
    event Liquidada(
        uint256 indexed ofertaId,
        uint256 indexed propostaId,
        uint256 preco,
        uint256 quantidade,
        uint256 bruto,
        uint256 spread,
        uint256 tarifa,
        uint256 liquidoVendedor
    );
    event ParametroAlterado(string parametro, uint256 anterior, uint256 novo);

    error ParametroForaDoLimite(string parametro, uint256 valor, uint256 minimo, uint256 maximo);
    error EnderecoInvalido();

    constructor(RegistroCarteiras registro_, CotaLina cota_, IERC20 moeda_, address tesouraria_, address admin) {
        if (tesouraria_ == address(0) || admin == address(0)) revert EnderecoInvalido();
        registro = registro_;
        cota = cota_;
        moeda = moeda_;
        tesouraria = tesouraria_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(GESTOR_ROLE, admin);
    }

    // ================================================================= regra econômica (consultas)

    function cotacaoValida() public view returns (bool) {
        return cotacaoTela > 0 && block.timestamp <= uint256(cotacaoPublicadaEm) + validadeCotacao;
    }

    /// @notice Penalidade de saída antecipada que ainda falta para as cotas desta carteira (pontos-base).
    function penalidadeResidualBps(address vendedor) public view returns (uint256) {
        uint256 ate = cota.carenciaAte(vendedor);
        if (ate <= block.timestamp) return 0;
        uint256 resta = ate - block.timestamp;
        if (resta > carenciaTotal) resta = carenciaTotal;
        return uint256(penalidadeMaximaBps) * resta / carenciaTotal;
    }

    /// @notice Faixa de preço por cota aceita hoje para as cotas deste vendedor.
    function faixaDePreco(address vendedor) public view returns (uint256 piso, uint256 teto, uint256 referencia) {
        teto = cotacaoTela;
        piso = Math.ceilDiv(cotacaoTela * (10_000 - penalidadeResidualBps(vendedor)), 10_000);
        referencia = (piso + teto) / 2;
    }

    /// @notice A conta da liquidação para um preço por cota e uma quantidade.
    function simularLiquidacao(uint256 preco, uint256 quantidade)
        public
        view
        returns (uint256 bruto, uint256 spread, uint256 tarifa, uint256 liquidoVendedor)
    {
        bruto = preco * quantidade;
        spread = bruto * spreadBps / 10_000;
        tarifa = tarifaFixa;
        liquidoVendedor = bruto > spread + tarifa ? bruto - spread - tarifa : 0;
    }

    /// @notice Quanto o vendedor receberia se resgatasse hoje, para comparar com a venda.
    function valorDeResgate(address vendedor, uint256 quantidade) public view returns (uint256) {
        uint256 bruto = cotacaoTela * quantidade;
        uint256 penalidade = bruto * penalidadeResidualBps(vendedor) / 10_000;
        return bruto > penalidade + tarifaFixa ? bruto - penalidade - tarifaFixa : 0;
    }

    function oferta(uint256 id) external view returns (Oferta memory) {
        return _ofertas[id];
    }

    function proposta(uint256 id) external view returns (Proposta memory) {
        return _propostas[id];
    }

    /// @notice Histórico de propostas de uma oferta, na ordem em que chegaram.
    function propostasDaOferta(uint256 ofertaId) external view returns (uint256[] memory) {
        return _propostasDaOferta[ofertaId];
    }

    // ================================================================= fluxo

    /// @notice Qualquer carteira aprovada põe cotas à venda. As cotas ficam reservadas até cancelar ou liquidar.
    function ofertar(uint256 quantidade) external returns (uint256 id) {
        cota.reservar(msg.sender, quantidade, false);
        _exigirVendaCobreCustos(msg.sender, quantidade);
        id = _novaOferta(msg.sender, msg.sender, quantidade, false, bytes32(0));
    }

    /// @dev Oferta comum: se nem no piso da faixa o valor cobre spread e tarifa, nenhuma proposta válida seria
    ///      possível (código 27 na proposta). Recusa já na oferta. Não vale para a oferta de sucessão.
    function _exigirVendaCobreCustos(address vendedor, uint256 quantidade) internal view {
        (uint256 piso,,) = faixaDePreco(vendedor);
        (,,, uint256 liquido) = simularLiquidacao(piso, quantidade);
        if (liquido == 0) Bloqueios.bloquear(Bloqueios.VALOR_MENOR_QUE_CUSTOS);
    }

    /// @notice O cartório põe à venda o quinhão de um beneficiário que escolheu vender no secundário.
    function ofertarPorSucessao(address titular, address recebedor, uint256 quantidade, bytes32 referencia)
        external
        onlyRole(CARTORIO_ROLE)
        returns (uint256 id)
    {
        if (referencia == bytes32(0)) Bloqueios.bloquear(Bloqueios.REFERENCIA_INVALIDA);
        if (cota.referenciaUsada(referencia) || ofertaDaReferencia[referencia] != 0) {
            Bloqueios.bloquear(Bloqueios.REFERENCIA_JA_USADA);
        }
        if (!registro.aprovada(recebedor)) Bloqueios.bloquear(Bloqueios.DESTINATARIO_NAO_APROVADO);
        if (recebedor == titular) Bloqueios.bloquear(Bloqueios.MESMA_CARTEIRA);
        cota.reservar(titular, quantidade, true);
        id = _novaOferta(titular, recebedor, quantidade, true, referencia);
        ofertaDaReferencia[referencia] = id;
    }

    /// @notice Uma carteira aprovada propõe um preço por cota (em centavos), dentro da faixa de hoje.
    function propor(uint256 ofertaId, uint256 preco) external returns (uint256 id) {
        Oferta storage o = _ofertas[ofertaId];
        if (o.vendedor == address(0) || o.estado != EstadoOferta.ABERTA) {
            Bloqueios.bloquear(Bloqueios.OFERTA_INDISPONIVEL);
        }
        if (!registro.aprovada(msg.sender)) Bloqueios.bloquear(Bloqueios.DESTINATARIO_NAO_APROVADO);
        if (msg.sender == o.vendedor || msg.sender == o.recebedor) Bloqueios.bloquear(Bloqueios.MESMA_CARTEIRA);
        _exigirPrecoNaFaixa(o.vendedor, preco);
        (uint256 bruto,,, uint256 liquido) = simularLiquidacao(preco, o.quantidade);
        if (liquido == 0) Bloqueios.bloquear(Bloqueios.VALOR_MENOR_QUE_CUSTOS);
        if (moeda.balanceOf(msg.sender) < bruto) Bloqueios.bloquear(Bloqueios.SALDO_MOEDA_INSUFICIENTE);
        id = ++totalPropostas;
        _propostas[id] = Proposta(ofertaId, msg.sender, preco, EstadoProposta.PENDENTE, uint64(block.timestamp));
        _propostasDaOferta[ofertaId].push(id);
        emit PropostaFeita(id, ofertaId, msg.sender, preco);
    }

    /// @notice Quem vende aceita uma proposta. Na oferta de sucessão, aceita o beneficiário (recebedor) ou o
    ///         cartório em nome dele. A oferta fica comprometida com essa proposta até a liquidação.
    function aceitar(uint256 propostaId) external {
        Proposta storage p = _propostas[propostaId];
        if (p.comprador == address(0) || p.estado != EstadoProposta.PENDENTE) {
            Bloqueios.bloquear(Bloqueios.PROPOSTA_INDISPONIVEL);
        }
        Oferta storage o = _ofertas[p.ofertaId];
        if (o.estado != EstadoOferta.ABERTA) Bloqueios.bloquear(Bloqueios.OFERTA_INDISPONIVEL);
        bool parte =
            o.sucessao ? (msg.sender == o.recebedor || hasRole(CARTORIO_ROLE, msg.sender)) : msg.sender == o.vendedor;
        if (!parte) Bloqueios.bloquear(Bloqueios.SOMENTE_PARTE);
        _exigirPrecoNaFaixa(o.vendedor, p.preco);
        p.estado = EstadoProposta.ACEITA;
        o.estado = EstadoOferta.COMPROMETIDA;
        o.propostaAceita = propostaId;
        emit PropostaAceita(propostaId, p.ofertaId);
    }

    /// @notice Liquida a proposta aceita: cotas para quem compra; dólares para quem vende e para a estrutura.
    ///         Oferta comum: vendedor ou comprador liquidam. Oferta de sucessão: só o cartório, na execução.
    function liquidar(uint256 propostaId) external nonReentrant {
        Proposta storage p = _propostas[propostaId];
        if (p.comprador == address(0) || p.estado != EstadoProposta.ACEITA) {
            Bloqueios.bloquear(Bloqueios.PROPOSTA_INDISPONIVEL);
        }
        Oferta storage o = _ofertas[p.ofertaId];
        bool pode =
            o.sucessao ? hasRole(CARTORIO_ROLE, msg.sender) : (msg.sender == o.vendedor || msg.sender == p.comprador);
        if (!pode) Bloqueios.bloquear(Bloqueios.SOMENTE_PARTE);
        _exigirPrecoNaFaixa(o.vendedor, p.preco);
        (uint256 bruto, uint256 spread, uint256 tarifa, uint256 liquido) = simularLiquidacao(p.preco, o.quantidade);
        if (liquido == 0) Bloqueios.bloquear(Bloqueios.VALOR_MENOR_QUE_CUSTOS);
        if (moeda.balanceOf(p.comprador) < bruto || moeda.allowance(p.comprador, address(this)) < bruto) {
            Bloqueios.bloquear(Bloqueios.SALDO_MOEDA_INSUFICIENTE);
        }

        p.estado = EstadoProposta.LIQUIDADA;
        o.estado = EstadoOferta.LIQUIDADA;

        // Cotas primeiro: a CotaLina confere de novo carteiras aprovadas, pausa, sucessão e concentração.
        if (o.sucessao) {
            cota.liquidarReservaPorSucessao(o.vendedor, p.comprador, o.quantidade, o.referencia);
        } else {
            cota.liquidarReserva(o.vendedor, p.comprador, o.quantidade);
        }
        // Dólares: o DolarTeste também só circula entre carteiras aprovadas.
        _cobrar(p.comprador, o.recebedor, liquido);
        _cobrar(p.comprador, tesouraria, spread + tarifa);
        emit Liquidada(p.ofertaId, propostaId, p.preco, o.quantidade, bruto, spread, tarifa, liquido);
    }

    /// @notice Cancela uma oferta e devolve as cotas reservadas. Oferta comum: o vendedor. De sucessão: o
    ///         cartório (por exemplo, quando o titular prova que está vivo ou o beneficiário muda de saída).
    function cancelarOferta(uint256 ofertaId) external {
        Oferta storage o = _ofertas[ofertaId];
        if (o.vendedor == address(0) || (o.estado != EstadoOferta.ABERTA && o.estado != EstadoOferta.COMPROMETIDA)) {
            Bloqueios.bloquear(Bloqueios.OFERTA_INDISPONIVEL);
        }
        bool pode = o.sucessao ? hasRole(CARTORIO_ROLE, msg.sender) : msg.sender == o.vendedor;
        if (!pode) Bloqueios.bloquear(Bloqueios.SOMENTE_PARTE);
        if (o.propostaAceita != 0) {
            _propostas[o.propostaAceita].estado = EstadoProposta.CANCELADA;
            emit PropostaCancelada(o.propostaAceita, ofertaId);
        }
        o.estado = EstadoOferta.CANCELADA;
        if (o.sucessao) ofertaDaReferencia[o.referencia] = 0;
        cota.liberar(o.vendedor, o.quantidade);
        emit OfertaCancelada(ofertaId);
    }

    /// @notice Quem propôs desiste de uma proposta ainda pendente.
    function cancelarProposta(uint256 propostaId) external {
        Proposta storage p = _propostas[propostaId];
        if (p.comprador == address(0) || p.estado != EstadoProposta.PENDENTE) {
            Bloqueios.bloquear(Bloqueios.PROPOSTA_INDISPONIVEL);
        }
        if (msg.sender != p.comprador) Bloqueios.bloquear(Bloqueios.SOMENTE_PARTE);
        p.estado = EstadoProposta.CANCELADA;
        emit PropostaCancelada(propostaId, p.ofertaId);
    }

    // ================================================================= oráculo e gestor

    function publicarCotacao(uint256 centavosPorCota) external onlyRole(ORACULO_ROLE) {
        if (centavosPorCota == 0) revert ParametroForaDoLimite("cotacaoTela", 0, 1, type(uint256).max);
        cotacaoTela = centavosPorCota;
        cotacaoPublicadaEm = uint64(block.timestamp);
        emit CotacaoPublicada(centavosPorCota, cotacaoPublicadaEm);
    }

    function definirSpread(uint16 bps) external onlyRole(GESTOR_ROLE) {
        if (bps > SPREAD_MAXIMO_BPS) revert ParametroForaDoLimite("spreadBps", bps, 0, SPREAD_MAXIMO_BPS);
        emit ParametroAlterado("spreadBps", spreadBps, bps);
        spreadBps = bps;
    }

    function definirTarifa(uint256 centavos) external onlyRole(GESTOR_ROLE) {
        if (centavos > TARIFA_MAXIMA) revert ParametroForaDoLimite("tarifaFixa", centavos, 0, TARIFA_MAXIMA);
        emit ParametroAlterado("tarifaFixa", tarifaFixa, centavos);
        tarifaFixa = centavos;
    }

    function definirPenalidade(uint16 maximaBps, uint64 carenciaSegundos) external onlyRole(GESTOR_ROLE) {
        if (maximaBps > PENALIDADE_MAXIMA_BPS) {
            revert ParametroForaDoLimite("penalidadeMaximaBps", maximaBps, 0, PENALIDADE_MAXIMA_BPS);
        }
        if (carenciaSegundos < 30 days || carenciaSegundos > 1_460 days) {
            revert ParametroForaDoLimite("carenciaTotal", carenciaSegundos, 30 days, 1_460 days);
        }
        emit ParametroAlterado("penalidadeMaximaBps", penalidadeMaximaBps, maximaBps);
        emit ParametroAlterado("carenciaTotal", carenciaTotal, carenciaSegundos);
        penalidadeMaximaBps = maximaBps;
        carenciaTotal = carenciaSegundos;
    }

    function definirValidadeCotacao(uint64 segundos) external onlyRole(GESTOR_ROLE) {
        if (segundos < 1 hours || segundos > 7 days) {
            revert ParametroForaDoLimite("validadeCotacao", segundos, 1 hours, 7 days);
        }
        emit ParametroAlterado("validadeCotacao", validadeCotacao, segundos);
        validadeCotacao = segundos;
    }

    function definirTesouraria(address nova) external onlyRole(GESTOR_ROLE) {
        if (nova == address(0)) revert EnderecoInvalido();
        if (!registro.aprovada(nova)) Bloqueios.bloquear(Bloqueios.DESTINATARIO_NAO_APROVADO);
        tesouraria = nova;
    }

    // ================================================================= internos

    function _novaOferta(address vendedor, address recebedor, uint256 quantidade, bool sucessao, bytes32 referencia)
        internal
        returns (uint256 id)
    {
        id = ++totalOfertas;
        _ofertas[id] = Oferta(
            vendedor, recebedor, quantidade, EstadoOferta.ABERTA, sucessao, referencia, uint64(block.timestamp), 0
        );
        emit OfertaCriada(id, vendedor, recebedor, quantidade, sucessao, referencia);
    }

    function _exigirPrecoNaFaixa(address vendedor, uint256 preco) internal view {
        if (!cotacaoValida()) Bloqueios.bloquear(Bloqueios.COTACAO_DESATUALIZADA);
        (uint256 piso, uint256 teto,) = faixaDePreco(vendedor);
        if (preco < piso) Bloqueios.bloquear(Bloqueios.PRECO_ABAIXO_DO_PISO);
        if (preco > teto) Bloqueios.bloquear(Bloqueios.PRECO_ACIMA_DA_TELA);
    }

    function _cobrar(address de, address para, uint256 valor) internal {
        if (valor == 0) return;
        if (!moeda.transferFrom(de, para, valor)) Bloqueios.bloquear(Bloqueios.SALDO_MOEDA_INSUFICIENTE);
    }
}
