// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Strings} from "@openzeppelin/contracts/utils/Strings.sol";

/// @title Bloqueios
/// @notice Códigos de bloqueio do mercado secundário da Lina Global (FICTÍCIA), no estilo do ERC-1404:
///         cada transferência recusada devolve um número e um motivo em português com o próximo passo.
/// @dev Os mesmos códigos e textos existem no backend (app/motor/mercado.py). O teste
///      tests/test_mercado_paridade.py lê este arquivo e confere que os dois lados batem.
library Bloqueios {
    // Numeração em dois blocos: 1 a 11 = transferência de cotas; 20 a 28 = mercado secundário (preço, ofertas, propostas).
    // Os números de 12 a 19 não são usados. Não renumerar: backend, front e testes de paridade dependem destes valores.
    // ----------------------------------------------------------------- transferência de cotas
    uint8 internal constant OK = 0;
    uint8 internal constant REMETENTE_NAO_APROVADO = 1;
    uint8 internal constant DESTINATARIO_NAO_APROVADO = 2;
    uint8 internal constant PAUSADO = 3;
    uint8 internal constant CARTEIRA_EM_SUCESSAO = 4;
    uint8 internal constant PERMANENCIA_MINIMA = 5;
    uint8 internal constant SALDO_INSUFICIENTE = 6;
    uint8 internal constant LIMITE_CONCENTRACAO = 7;
    uint8 internal constant QUANTIDADE_INVALIDA = 8;
    uint8 internal constant REFERENCIA_JA_USADA = 9;
    uint8 internal constant SEM_CASO_DE_SUCESSAO = 10;
    uint8 internal constant REFERENCIA_INVALIDA = 11;
    // ----------------------------------------------------------------- mercado secundário
    uint8 internal constant PRECO_ABAIXO_DO_PISO = 20;
    uint8 internal constant PRECO_ACIMA_DA_TELA = 21;
    uint8 internal constant COTACAO_DESATUALIZADA = 22;
    uint8 internal constant OFERTA_INDISPONIVEL = 23;
    uint8 internal constant PROPOSTA_INDISPONIVEL = 24;
    uint8 internal constant MESMA_CARTEIRA = 25;
    uint8 internal constant SALDO_MOEDA_INSUFICIENTE = 26;
    uint8 internal constant VALOR_MENOR_QUE_CUSTOS = 27;
    uint8 internal constant SOMENTE_PARTE = 28;

    /// @notice Erro único de bloqueio: o código (para o programa) e o motivo (para a pessoa).
    error Bloqueado(uint8 codigo, string motivo);

    function mensagem(uint8 codigo) internal pure returns (string memory) {
        if (codigo == OK) return unicode"Transferência permitida.";
        if (codigo == REMETENTE_NAO_APROVADO) {
            return unicode"A carteira de origem não está na lista de aprovados. Próximo passo: concluir o cadastro e a verificação de identidade com a estrutura.";
        }
        if (codigo == DESTINATARIO_NAO_APROVADO) {
            return unicode"A carteira de destino não está na lista de aprovados. Próximo passo: o destinatário conclui o cadastro e a verificação de identidade com a estrutura.";
        }
        if (codigo == PAUSADO) {
            return unicode"As transferências estão pausadas pelo gestor da estrutura. Próximo passo: aguardar o aviso de retomada.";
        }
        if (codigo == CARTEIRA_EM_SUCESSAO) {
            return unicode"A carteira está bloqueada por um caso de sucessão aberto no cartório. Próximo passo: só o cartório movimenta estas cotas, depois do parecer e do prazo de contestação.";
        }
        if (codigo == PERMANENCIA_MINIMA) {
            return unicode"O prazo mínimo de permanência depois da última entrada de cotas ainda não terminou. Próximo passo: tentar de novo depois do prazo.";
        }
        if (codigo == SALDO_INSUFICIENTE) {
            return unicode"Saldo livre de cotas insuficiente (as cotas reservadas em ofertas não contam). Próximo passo: reduzir a quantidade ou cancelar uma oferta aberta.";
        }
        if (codigo == LIMITE_CONCENTRACAO) {
            return unicode"Com esta operação, a carteira de destino passaria do limite de concentração por carteira. Próximo passo: reduzir a quantidade.";
        }
        if (codigo == QUANTIDADE_INVALIDA) {
            return unicode"Quantidade inválida: informe pelo menos 1 cota. Próximo passo: corrigir a quantidade.";
        }
        if (codigo == REFERENCIA_JA_USADA) {
            return unicode"Esta referência de sucessão já foi usada: cada quinhão movimenta cotas uma única vez. Próximo passo: nenhum, a execução anterior é a que vale.";
        }
        if (codigo == SEM_CASO_DE_SUCESSAO) {
            return unicode"A carteira do titular não está bloqueada por um caso de sucessão. Próximo passo: o cartório registra o caso antes de movimentar as cotas.";
        }
        if (codigo == REFERENCIA_INVALIDA) {
            return
                unicode"Referência de sucessão vazia. Próximo passo: o cartório informa a referência do quinhão.";
        }
        if (codigo == PRECO_ABAIXO_DO_PISO) {
            return unicode"O preço fica abaixo do piso: o valor de resgate de hoje (cotação de tela menos a penalidade de saída antecipada que falta). Próximo passo: propor um preço entre o piso e a cotação de tela.";
        }
        if (codigo == PRECO_ACIMA_DA_TELA) {
            return
                unicode"O preço fica acima da cotação de tela. Próximo passo: propor no máximo a cotação de tela.";
        }
        if (codigo == COTACAO_DESATUALIZADA) {
            return unicode"A cotação de tela está desatualizada. Próximo passo: aguardar o oráculo publicar a cotação do dia.";
        }
        if (codigo == OFERTA_INDISPONIVEL) {
            return unicode"A oferta não está disponível (já liquidada, cancelada ou com outra proposta aceita). Próximo passo: escolher outra oferta aberta.";
        }
        if (codigo == PROPOSTA_INDISPONIVEL) {
            return unicode"A proposta não está disponível para esta ação. Próximo passo: conferir o estado da proposta no histórico da oferta.";
        }
        if (codigo == MESMA_CARTEIRA) {
            return unicode"Comprador e vendedor (ou recebedor) são a mesma carteira. Próximo passo: usar outra carteira compradora.";
        }
        if (codigo == SALDO_MOEDA_INSUFICIENTE) {
            return unicode"Saldo ou autorização de dólar tokenizado insuficiente para pagar a proposta. Próximo passo: depositar dólares de teste ou autorizar o mercado a debitar o valor.";
        }
        if (codigo == VALOR_MENOR_QUE_CUSTOS) {
            return unicode"O valor da venda não cobre o spread e a tarifa da estrutura. Próximo passo: vender uma quantidade maior.";
        }
        if (codigo == SOMENTE_PARTE) {
            return unicode"Só as partes da operação podem fazer isto. Próximo passo: entrar com a carteira certa.";
        }
        return unicode"Bloqueio desconhecido.";
    }

    /// @notice Motivo com o número de dias que faltam (ex.: "Faltam 12 dias do prazo mínimo de permanência...").
    function mensagemPermanencia(uint256 diasFaltando) internal pure returns (string memory) {
        return string.concat(
            unicode"Faltam ",
            Strings.toString(diasFaltando),
            unicode" dias do prazo mínimo de permanência depois da última entrada de cotas. Próximo passo: tentar de novo depois do prazo."
        );
    }

    function bloquear(uint8 codigo) internal pure {
        revert Bloqueado(codigo, mensagem(codigo));
    }
}
