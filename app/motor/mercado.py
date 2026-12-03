"""Regras do mercado secundário (FICTÍCIO), ponte com o desafio D-9. Funções puras.

Este módulo é o ESPELHO dos contratos em `contracts/src/` (Bloqueios.sol, CotaLina.sol e
MercadoSecundario.sol): mesmos códigos, mesma ordem de checagem e mesmos motivos em português.
O teste `tests/test_mercado_paridade.py` lê os arquivos .sol e confere que os dois lados batem.

Na rede (Sepolia) ficaria só o que está nos contratos: endereço -> sim/não, saldos, datas e uma
referência (hash) por quinhão. Nome, país, documentos e biometria ficam no cartório, fora da rede.

Regra econômica (tudo em centavos de dólar por cota):
    piso       = cotação de tela × (1 − penalidade residual)   -> o valor de resgate de hoje
    teto       = cotação de tela                                -> nunca mais caro que cota nova
    referência = (piso + teto) / 2                              -> a penalidade evitada é dividida
    quem compra paga P × q; a estrutura fica com spread (P × q × spread) + tarifa;
    quem vende recebe P × q − spread − tarifa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

# ------------------------------------------------------------------ códigos (iguais a Bloqueios.sol)
# Dois blocos: 1 a 11 = transferência de cotas; 20 a 28 = mercado secundário. De 12 a 19 não há códigos.
OK = 0
REMETENTE_NAO_APROVADO = 1
DESTINATARIO_NAO_APROVADO = 2
PAUSADO = 3
CARTEIRA_EM_SUCESSAO = 4
PERMANENCIA_MINIMA = 5
SALDO_INSUFICIENTE = 6
LIMITE_CONCENTRACAO = 7
QUANTIDADE_INVALIDA = 8
REFERENCIA_JA_USADA = 9
SEM_CASO_DE_SUCESSAO = 10
REFERENCIA_INVALIDA = 11
PRECO_ABAIXO_DO_PISO = 20
PRECO_ACIMA_DA_TELA = 21
COTACAO_DESATUALIZADA = 22
OFERTA_INDISPONIVEL = 23
PROPOSTA_INDISPONIVEL = 24
MESMA_CARTEIRA = 25
SALDO_MOEDA_INSUFICIENTE = 26
VALOR_MENOR_QUE_CUSTOS = 27
SOMENTE_PARTE = 28

NOMES = {
    OK: "ok",
    REMETENTE_NAO_APROVADO: "remetente_nao_aprovado",
    DESTINATARIO_NAO_APROVADO: "destinatario_nao_aprovado",
    PAUSADO: "pausado",
    CARTEIRA_EM_SUCESSAO: "carteira_em_sucessao",
    PERMANENCIA_MINIMA: "permanencia_minima",
    SALDO_INSUFICIENTE: "saldo_insuficiente",
    LIMITE_CONCENTRACAO: "limite_concentracao",
    QUANTIDADE_INVALIDA: "quantidade_invalida",
    REFERENCIA_JA_USADA: "referencia_ja_usada",
    SEM_CASO_DE_SUCESSAO: "sem_caso_de_sucessao",
    REFERENCIA_INVALIDA: "referencia_invalida",
    PRECO_ABAIXO_DO_PISO: "preco_abaixo_do_piso",
    PRECO_ACIMA_DA_TELA: "preco_acima_da_tela",
    COTACAO_DESATUALIZADA: "cotacao_desatualizada",
    OFERTA_INDISPONIVEL: "oferta_indisponivel",
    PROPOSTA_INDISPONIVEL: "proposta_indisponivel",
    MESMA_CARTEIRA: "mesma_carteira",
    SALDO_MOEDA_INSUFICIENTE: "saldo_moeda_insuficiente",
    VALOR_MENOR_QUE_CUSTOS: "valor_menor_que_custos",
    SOMENTE_PARTE: "somente_parte",
}

MENSAGENS = {
    OK: "Transferência permitida.",
    REMETENTE_NAO_APROVADO: "A carteira de origem não está na lista de aprovados. Próximo passo: concluir o cadastro "
                            "e a verificação de identidade com a estrutura.",
    DESTINATARIO_NAO_APROVADO: "A carteira de destino não está na lista de aprovados. Próximo passo: o destinatário "
                               "conclui o cadastro e a verificação de identidade com a estrutura.",
    PAUSADO: "As transferências estão pausadas pelo gestor da estrutura. Próximo passo: aguardar o aviso de retomada.",
    CARTEIRA_EM_SUCESSAO: "A carteira está bloqueada por um caso de sucessão aberto no cartório. Próximo passo: só o "
                          "cartório movimenta estas cotas, depois do parecer e do prazo de contestação.",
    PERMANENCIA_MINIMA: "O prazo mínimo de permanência depois da última entrada de cotas ainda não terminou. Próximo "
                        "passo: tentar de novo depois do prazo.",
    SALDO_INSUFICIENTE: "Saldo livre de cotas insuficiente (as cotas reservadas em ofertas não contam). Próximo passo: "
                        "reduzir a quantidade ou cancelar uma oferta aberta.",
    LIMITE_CONCENTRACAO: "Com esta operação, a carteira de destino passaria do limite de concentração por carteira. "
                         "Próximo passo: reduzir a quantidade.",
    QUANTIDADE_INVALIDA: "Quantidade inválida: informe pelo menos 1 cota. Próximo passo: corrigir a quantidade.",
    REFERENCIA_JA_USADA: "Esta referência de sucessão já foi usada: cada quinhão movimenta cotas uma única vez. Próximo "
                         "passo: nenhum, a execução anterior é a que vale.",
    SEM_CASO_DE_SUCESSAO: "A carteira do titular não está bloqueada por um caso de sucessão. Próximo passo: o cartório "
                          "registra o caso antes de movimentar as cotas.",
    REFERENCIA_INVALIDA: "Referência de sucessão vazia. Próximo passo: o cartório informa a referência do quinhão.",
    PRECO_ABAIXO_DO_PISO: "O preço fica abaixo do piso: o valor de resgate de hoje (cotação de tela menos a penalidade "
                          "de saída antecipada que falta). Próximo passo: propor um preço entre o piso e a cotação de "
                          "tela.",
    PRECO_ACIMA_DA_TELA: "O preço fica acima da cotação de tela. Próximo passo: propor no máximo a cotação de tela.",
    COTACAO_DESATUALIZADA: "A cotação de tela está desatualizada. Próximo passo: aguardar o oráculo publicar a cotação "
                           "do dia.",
    OFERTA_INDISPONIVEL: "A oferta não está disponível (já liquidada, cancelada ou com outra proposta aceita). Próximo "
                         "passo: escolher outra oferta aberta.",
    PROPOSTA_INDISPONIVEL: "A proposta não está disponível para esta ação. Próximo passo: conferir o estado da proposta "
                           "no histórico da oferta.",
    MESMA_CARTEIRA: "Comprador e vendedor (ou recebedor) são a mesma carteira. Próximo passo: usar outra carteira "
                    "compradora.",
    SALDO_MOEDA_INSUFICIENTE: "Saldo ou autorização de dólar tokenizado insuficiente para pagar a proposta. Próximo "
                              "passo: depositar dólares de teste ou autorizar o mercado a debitar o valor.",
    VALOR_MENOR_QUE_CUSTOS: "O valor da venda não cobre o spread e a tarifa da estrutura. Próximo passo: vender uma "
                            "quantidade maior.",
    SOMENTE_PARTE: "Só as partes da operação podem fazer isto. Próximo passo: entrar com a carteira certa.",
}


def mensagem_permanencia(dias_faltando: int) -> str:
    return (f"Faltam {dias_faltando} dias do prazo mínimo de permanência depois da última entrada de cotas. "
            "Próximo passo: tentar de novo depois do prazo.")


@dataclass(frozen=True)
class Bloqueio:
    codigo: int
    motivo: str

    @property
    def nome(self) -> str:
        return NOMES[self.codigo]

    def como_dict(self) -> dict:
        return {"codigo": self.codigo, "nome": self.nome, "motivo": self.motivo}


def bloqueio(codigo: int, dias_permanencia: int = 0) -> Bloqueio:
    if codigo == PERMANENCIA_MINIMA:
        return Bloqueio(codigo, mensagem_permanencia(dias_permanencia))
    return Bloqueio(codigo, MENSAGENS[codigo])


# ------------------------------------------------------------------ regras de transferência (CotaLina._checar)
MODO_NORMAL = 0
MODO_CARTORIO = 1   # pula o bloqueio de sucessão da origem e a permanência (execução do quinhão)
MODO_RESERVA = 2    # consome cotas reservadas numa oferta (liquidação)


@dataclass
class EstadoCarteira:
    aprovada: bool
    em_sucessao: bool = False
    isenta: bool = False
    cotas: int = 0
    reservado: int = 0
    ultima_entrada: datetime | None = None

    @property
    def livre(self) -> int:
        return max(self.cotas - self.reservado, 0)


def dias_de_permanencia_faltando(c: EstadoCarteira, agora: datetime, permanencia_dias: int) -> int:
    if c.ultima_entrada is None:
        return 0
    fim = c.ultima_entrada.timestamp() + permanencia_dias * 86400
    resta = fim - agora.timestamp()
    return 0 if resta <= 0 else math.ceil(resta / 86400)


def checar(de: EstadoCarteira | None, para: EstadoCarteira | None, quantidade: int, *, total_cotas: int,
           agora: datetime, permanencia_dias: int, limite_concentracao_bps: int, modo: int = MODO_NORMAL,
           pausado: bool = False) -> Bloqueio | None:
    """Mesma ordem do contrato: o primeiro bloqueio encontrado é o informado. None = permitido.
    `de=None` é emissão; `para=None` é queima (resgate) ou só a checagem de quem envia."""
    if quantidade <= 0:
        return bloqueio(QUANTIDADE_INVALIDA)
    if pausado:
        return bloqueio(PAUSADO)
    if de is not None and not de.aprovada:
        return bloqueio(REMETENTE_NAO_APROVADO)
    if para is not None and not para.aprovada:
        return bloqueio(DESTINATARIO_NAO_APROVADO)
    cartorio = bool(modo & MODO_CARTORIO)
    if (not cartorio and de is not None and de.em_sucessao) or (para is not None and para.em_sucessao):
        return bloqueio(CARTEIRA_EM_SUCESSAO)
    if modo == MODO_NORMAL and de is not None:
        dias = dias_de_permanencia_faltando(de, agora, permanencia_dias)
        if dias > 0:
            return bloqueio(PERMANENCIA_MINIMA, dias)
    if de is not None:
        if modo & MODO_RESERVA:
            if de.reservado < quantidade or de.cotas < quantidade:
                return bloqueio(SALDO_INSUFICIENTE)
        elif de.livre < quantidade:
            return bloqueio(SALDO_INSUFICIENTE)
    if para is not None and not para.isenta:
        total_depois = total_cotas + (quantidade if de is None else 0)
        if (para.cotas + quantidade) * 10_000 > total_depois * limite_concentracao_bps:
            return bloqueio(LIMITE_CONCENTRACAO)
    return None


# ------------------------------------------------------------------ regra econômica (MercadoSecundario)
def penalidade_residual_bps(meses_restantes: int, carencia_meses: int, penalidade_maxima_bps: int) -> int:
    """Penalidade de saída antecipada que ainda falta, em pontos-base (arredonda para baixo, como o contrato)."""
    restantes = min(max(meses_restantes, 0), carencia_meses)
    return penalidade_maxima_bps * restantes // carencia_meses


def faixa(tela_centavos: int, penalidade_bps: int) -> tuple[int, int, int]:
    """(piso, teto, referência) por cota, em centavos. O piso arredonda para cima, como o contrato."""
    teto = tela_centavos
    piso = -(-tela_centavos * (10_000 - penalidade_bps) // 10_000)
    return piso, teto, (piso + teto) // 2


def liquidacao(preco_centavos: int, quantidade: int, spread_bps: int, tarifa_centavos: int) -> tuple[int, int, int, int]:
    """(bruto, spread, tarifa, líquido de quem vende), em centavos."""
    bruto = preco_centavos * quantidade
    spread = bruto * spread_bps // 10_000
    liquido = bruto - spread - tarifa_centavos if bruto > spread + tarifa_centavos else 0
    return bruto, spread, tarifa_centavos, liquido


def cotas_minimas(preco_centavos: int, spread_bps: int, tarifa_centavos: int, limite: int | None = None) -> int:
    """Menor quantidade com líquido positivo; 0 se inviável ou acima de um limite explícito."""
    # bruto - floor(bruto * spread / 10000) = ceil(bruto * (10000 - spread) / 10000).
    # O líquido é positivo exatamente quando bruto * (10000 - spread) > tarifa * 10000.
    if preco_centavos <= 0 or not 0 <= spread_bps < 10_000 or tarifa_centavos < 0:
        return 0
    minimo = tarifa_centavos * 10_000 // (preco_centavos * (10_000 - spread_bps)) + 1
    return minimo if limite is None or minimo <= limite else 0


def checar_preco(preco_centavos: int, piso: int, teto: int) -> Bloqueio | None:
    if preco_centavos < piso:
        return bloqueio(PRECO_ABAIXO_DO_PISO)
    if preco_centavos > teto:
        return bloqueio(PRECO_ACIMA_DA_TELA)
    return None
