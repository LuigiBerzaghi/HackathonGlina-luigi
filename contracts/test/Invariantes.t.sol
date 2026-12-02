// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {Base} from "./Base.t.sol";
import {RegistroCarteiras} from "../src/RegistroCarteiras.sol";
import {CotaLina} from "../src/CotaLina.sol";
import {DolarTeste} from "../src/DolarTeste.sol";
import {MercadoSecundario} from "../src/MercadoSecundario.sol";

/// @notice Ator do teste de invariantes: faz ações aleatórias (transferir, aprovar, desaprovar, abrir e fechar
///         sucessão, ofertar, propor, aceitar, liquidar, cancelar, pausar, passar o tempo) e, antes de cada
///         movimentação que DEU CERTO, fotografa o estado. Se algo passou fora das regras, marca um contador.
contract Handler is Test {
    RegistroCarteiras registro;
    CotaLina cota;
    DolarTeste dolar;
    MercadoSecundario mercado;
    address gestor;
    address cartorio;
    address oraculo;
    address titular;
    address[] public atores;

    // contadores fantasmas (ghost): têm de ficar em zero
    uint256 public foraDaLista;
    uint256 public sucessaoBurlada;
    uint256 public referenciaRepetida;
    uint256 public precoForaDaFaixa;
    uint256 public concentracaoEstourada;
    // contadores de cobertura: provam que o teste chegou a movimentar de verdade
    uint256 public transferenciasOk;
    uint256 public liquidacoesOk;
    uint256 public sucessoesOk;
    mapping(bytes32 => uint256) public usosDaReferencia;
    uint256 internal _proximaRef;

    constructor(
        RegistroCarteiras r,
        CotaLina c,
        DolarTeste d,
        MercadoSecundario m,
        address gestor_,
        address cartorio_,
        address oraculo_,
        address titular_,
        address[] memory atores_
    ) {
        (registro, cota, dolar, mercado) = (r, c, d, m);
        (gestor, cartorio, oraculo, titular) = (gestor_, cartorio_, oraculo_, titular_);
        atores = atores_;
    }

    /// @dev Escolhe um id entre os 3 mais recentes (as ações tendem a seguir o fluxo da oferta mais nova).
    function _recente(uint256 seed, uint256 total) internal pure returns (uint256) {
        return total - (seed % (total < 3 ? total : 3));
    }

    function _ator(uint256 i) internal view returns (address) {
        return atores[i % atores.length];
    }

    function _dentroDoLimite(address para) internal view returns (bool) {
        if (cota.isentaConcentracao(para)) return true;
        return cota.balanceOf(para) * 10_000 <= cota.totalSupply() * cota.limiteConcentracaoBps();
    }

    // ----------------------------------------------------------------- ações
    function transferir(uint256 a, uint256 b, uint256 q) external {
        // na maioria das vezes, quem envia é uma carteira com cotas (Inês, Pedro, tesouraria, Sofia)
        address de = a % 5 == 0 ? _ator(a / 5) : atores[a % 4];
        address para = _ator(b);
        q = bound(q, 0, 3_000);
        bool ok1 = registro.aprovada(de);
        bool ok2 = registro.aprovada(para);
        bool emSuc = cota.emSucessao(de);
        vm.prank(de);
        try cota.transfer(para, q) {
            transferenciasOk++;
            if (!ok1 || !ok2) foraDaLista++;
            if (emSuc) sucessaoBurlada++;
            if (!_dentroDoLimite(para)) concentracaoEstourada++;
        } catch {}
    }

    function aprovar(uint256 a) external {
        vm.prank(gestor);
        registro.aprovar(_ator(a));
    }

    function desaprovar(uint256 a) external {
        if (a % 3 != 0) return; // desaprovar é raro, para as sequências não travarem cedo
        vm.prank(gestor);
        registro.desaprovar(_ator(a));
    }

    function abrirSucessao() external {
        vm.prank(cartorio);
        cota.abrirSucessao(titular);
    }

    function encerrarSucessao() external {
        vm.prank(cartorio);
        cota.encerrarSucessao(titular);
    }

    function portabilidade(uint256 b, uint256 q, bool repetirRef) external {
        address para = _ator(b);
        q = bound(q, 1, 2_000);
        bytes32 ref = repetirRef && _proximaRef > 0
            ? keccak256(abi.encode(_proximaRef - 1))
            : keccak256(abi.encode(_proximaRef++));
        bool ok1 = registro.aprovada(titular);
        bool ok2 = registro.aprovada(para);
        vm.prank(cartorio);
        try cota.transferirPorSucessao(titular, para, q, ref) {
            sucessoesOk++;
            if (!ok1 || !ok2) foraDaLista++;
            if (++usosDaReferencia[ref] > 1) referenciaRepetida++;
            if (!_dentroDoLimite(para)) concentracaoEstourada++;
        } catch {}
    }

    function ofertar(uint256 a, uint256 q) external {
        vm.prank(_ator(a));
        try mercado.ofertar(bound(q, 0, 2_000)) {} catch {}
    }

    function ofertarSucessao(uint256 b, uint256 q) external {
        vm.prank(cartorio);
        try mercado.ofertarPorSucessao(titular, _ator(b), bound(q, 1, 2_000), keccak256(abi.encode(_proximaRef++))) {}
            catch {}
    }

    function propor(uint256 a, uint256 oferta, uint256 preco) external {
        uint256 total = mercado.totalOfertas();
        if (total == 0) return;
        uint256 id = _recente(oferta, total);
        address comprador = _ator(a);
        // quase sempre dentro da faixa de hoje, às vezes um pouco fora (para exercitar os bloqueios de preço)
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(mercado.oferta(id).vendedor);
        preco = preco % 5 == 0 ? bound(preco, piso > 10 ? piso - 10 : 0, teto + 10) : bound(preco, piso, teto);
        vm.prank(comprador);
        try mercado.propor(id, preco) {
            vm.prank(comprador);
            dolar.approve(address(mercado), type(uint256).max);
        } catch {}
    }

    function aceitar(uint256 proposta, bool peloCartorio) external {
        uint256 total = mercado.totalPropostas();
        if (total == 0) return;
        uint256 id = _recente(proposta, total);
        MercadoSecundario.Oferta memory o = mercado.oferta(mercado.proposta(id).ofertaId);
        vm.prank(peloCartorio ? cartorio : o.recebedor);
        try mercado.aceitar(id) {} catch {}
    }

    function liquidar(uint256 proposta) external {
        uint256 total = mercado.totalPropostas();
        if (total == 0) return;
        uint256 id = _recente(proposta, total);
        MercadoSecundario.Proposta memory p = mercado.proposta(id);
        MercadoSecundario.Oferta memory o = mercado.oferta(p.ofertaId);
        bool ok1 = registro.aprovada(o.vendedor);
        bool ok2 = registro.aprovada(p.comprador);
        bool ok3 = registro.aprovada(o.recebedor);
        bool emSuc = cota.emSucessao(o.vendedor);
        (uint256 piso, uint256 teto,) = mercado.faixaDePreco(o.vendedor);
        vm.prank(o.sucessao ? cartorio : o.vendedor);
        try mercado.liquidar(id) {
            liquidacoesOk++;
            if (!ok1 || !ok2 || !ok3) foraDaLista++;
            if (emSuc && !o.sucessao) sucessaoBurlada++;
            if (p.preco < piso || p.preco > teto) precoForaDaFaixa++;
            if (o.sucessao && ++usosDaReferencia[o.referencia] > 1) referenciaRepetida++;
            if (!_dentroDoLimite(p.comprador)) concentracaoEstourada++;
        } catch {}
    }

    /// @notice Atalho que tenta o fluxo inteiro (oferta -> proposta -> aceite -> liquidação) de uma vez, com
    ///         parâmetros aleatórios. Cada passo continua sujeito às regras; se um falha, o fluxo para ali.
    function fluxoCompleto(uint256 a, uint256 b, uint256 q, uint256 preco, bool sucessao) external {
        uint256 id;
        if (sucessao) {
            vm.prank(cartorio);
            try mercado.ofertarPorSucessao(
                titular, _ator(b), bound(q, 1, 2_000), keccak256(abi.encode(_proximaRef++))
            ) returns (
                uint256 x
            ) {
                id = x;
            } catch {
                return;
            }
        } else {
            vm.prank(atores[a % 4]);
            try mercado.ofertar(bound(q, 1, 2_000)) returns (uint256 x) {
                id = x;
            } catch {
                return;
            }
        }
        this.propor(a + 1, 0, preco); // comprador diferente de quem vende
        this.aceitar(0, sucessao);
        this.liquidar(0);
    }

    function cancelar(uint256 oferta) external {
        uint256 total = mercado.totalOfertas();
        // cancelar é raro (1 em 4 chamadas), para as ofertas viverem o bastante até a liquidação
        if (total == 0 || oferta % 4 != 0) return;
        uint256 id = _recente(oferta, total);
        MercadoSecundario.Oferta memory o = mercado.oferta(id);
        vm.prank(o.sucessao ? cartorio : o.vendedor);
        try mercado.cancelarOferta(id) {} catch {}
    }

    function pausarOuRetomar(uint8 sorteio) external {
        vm.prank(gestor);
        if (sorteio % 8 == 0) {
            try cota.pausar() {} catch {}
        } else {
            try cota.retomar() {} catch {}
        }
    }

    function passarTempo(uint256 dias, bool esquecerCotacao) external {
        dias = bound(dias, 0, 40);
        vm.warp(block.timestamp + dias * 1 days);
        // de vez em quando o oráculo não publica e a cotação vence (exercita o bloqueio de cotação velha)
        if (!(esquecerCotacao && dias % 4 == 0)) {
            vm.prank(oraculo);
            mercado.publicarCotacao(1_000);
        }
    }
}

/// @notice As invariantes de segurança do mercado: conferidas depois de cada ação aleatória do Handler.
contract InvariantesTest is Base {
    Handler handler;
    address[] atores;

    function setUp() public override {
        super.setUp();
        _aprovar(sofia);
        vm.startPrank(gestor);
        dolar.emitir(sofia, 2_000_000);
        dolar.emitir(pedro, 5_000_000);
        dolar.emitir(tesouraria, 5_000_000);
        dolar.emitir(custodiante, 5_000_000);
        vm.stopPrank();
        atores = [ines, pedro, tesouraria, sofia, custodiante, antonio, otto];
        handler = new Handler(registro, cota, dolar, mercado, gestor, cartorio, oraculo, antonio, atores);
        targetContract(address(handler));
    }

    /// 1. Nenhuma cota (nem dólar de teste) se move se origem, destino ou recebedor não estavam aprovados.
    function invariant_ninguem_fora_da_lista_movimenta() public view {
        assertEq(handler.foraDaLista(), 0);
    }

    /// 2. A carteira do titular em sucessão só se move pelo cartório.
    function invariant_titular_em_sucessao_so_pelo_cartorio() public view {
        assertEq(handler.sucessaoBurlada(), 0);
    }

    /// 3. Cada referência de sucessão (quinhão) movimenta cotas no máximo uma vez.
    function invariant_cada_quinhao_executa_uma_vez() public view {
        assertEq(handler.referenciaRepetida(), 0);
    }

    /// 4. Toda liquidação aconteceu dentro da faixa [piso, cotação de tela] daquele momento.
    function invariant_preco_sempre_na_faixa() public view {
        assertEq(handler.precoForaDaFaixa(), 0);
    }

    /// 5. Nenhuma carteira comum recebeu cotas acima do limite de concentração.
    function invariant_concentracao_respeitada() public view {
        assertEq(handler.concentracaoEstourada(), 0);
    }

    /// 6. Cotas e dólares se conservam: ninguém cria nem destrói valor pelo mercado.
    function invariant_conservacao() public view {
        uint256 cotas;
        uint256 dolares;
        for (uint256 i = 0; i < atores.length; i++) {
            cotas += cota.balanceOf(atores[i]);
            dolares += dolar.balanceOf(atores[i]);
        }
        assertEq(cotas, cota.totalSupply(), "cotas");
        assertEq(dolares, dolar.totalSupply(), "dolares");
        assertEq(cota.balanceOf(address(mercado)), 0, "o mercado nunca fica com cotas");
    }

    /// 7. O que está reservado em ofertas nunca passa do saldo.
    function invariant_reserva_coberta_pelo_saldo() public view {
        for (uint256 i = 0; i < atores.length; i++) {
            assertLe(cota.reservado(atores[i]), cota.balanceOf(atores[i]));
        }
    }

    /// Sanidade do próprio teste: o Handler consegue movimentar de verdade (não testa só recusas).
    function test_handler_movimenta_de_verdade() public {
        handler.transferir(4, 1, 100); // Inês -> Pedro
        handler.abrirSucessao();
        handler.portabilidade(3, 500, false); // António -> Sofia, pelo cartório
        handler.portabilidade(3, 500, true); // mesma referência: tem de ser recusada
        handler.ofertarSucessao(3, 1_000); // quinhão à venda, dinheiro para a Sofia
        handler.propor(0, 0, 1_000); // Inês propõe na oferta mais recente
        handler.aceitar(0, true);
        handler.liquidar(0);
        assertEq(handler.transferenciasOk(), 1);
        assertEq(handler.sucessoesOk(), 1);
        assertEq(handler.liquidacoesOk(), 1);
        assertEq(handler.referenciaRepetida(), 0);
    }
}
