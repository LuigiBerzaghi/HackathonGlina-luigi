"""Penalidade de saída antecipada (FICTÍCIA) e simulação das saídas.

    resgate:  penalidade = penalidade_maxima × (meses restantes de carência / carência)
              líquido    = bruto − penalidade − tarifa fixa
    venda no secundário (ponte com o D-9; mesma regra do contrato MercadoSecundario):
              piso       = cotação de tela × (1 − penalidade residual)   (o valor de resgate de hoje)
              teto       = cotação de tela
              referência = (piso + teto) / 2                              (a penalidade evitada é dividida)
              líquido    = referência × cotas − spread da estrutura − tarifa   (quem compra herda a carência)
              O preço final é o da proposta aceita; o simulador usa a referência.
    portabilidade: sem penalidade; paga a tarifa e herda a carência que falta.

`comparar()` põe as saídas lado a lado: quanto vale hoje e a diferença para o resgate.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.motor import mercado as m
from app.motor.parecer import NOMES_SAIDA
from app.motor.regras import Estrutura
from app.servicos.relogio import meses_entre

DOIS = Decimal("0.01")


def _q(v: Decimal) -> float:
    return float(v.quantize(DOIS, rounding=ROUND_HALF_UP))


def usd(v: float) -> str:
    """US$ no formato brasileiro: 28490 -> 'US$ 28.490,00'."""
    return "US$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(v: int) -> str:
    """Inteiro com ponto de milhar: 3000 -> '3.000'."""
    return f"{v:,}".replace(",", ".")


def pct(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def taxa(data_aplicacao: date, hoje: date, est: Estrutura) -> tuple[Decimal, int]:
    decorridos = meses_entre(data_aplicacao, hoje)
    restantes = max(est.carencia_meses - decorridos, 0)
    t = Decimal(str(est.penalidade_maxima)) * Decimal(restantes) / Decimal(est.carencia_meses)
    return t, restantes


def calcular(saida: str, cotas: int, data_aplicacao: date, hoje: date, est: Estrutura) -> dict:
    bruto = Decimal(cotas) * Decimal(str(est.preco_cota_usd))
    tarifa = Decimal(str(est.tarifa_fixa_usd))
    t, restantes = taxa(data_aplicacao, hoje, est)
    base = {
        "saida": saida,
        "nome": NOMES_SAIDA.get(saida, saida),
        "cotas": cotas,
        "bruto_usd": _q(bruto),
        "tarifa_usd": _q(tarifa),
        "carencia_restante_meses": restantes,
    }
    if saida == "resgate":
        pen = bruto * t
        liquido = bruto - pen - tarifa
        return base | {
            "penalidade_percentual": _q(t * 100),
            "penalidade_usd": _q(pen),
            "liquido_usd": _q(liquido),
            "explicacao": (
                f"Faltam {restantes} de {est.carencia_meses} meses de carência, então a penalidade é "
                f"{pct(_q(Decimal(str(est.penalidade_maxima)) * 100))} × {restantes}/{est.carencia_meses} = {pct(_q(t * 100))}. "
                f"{usd(_q(bruto))} − {usd(_q(pen))} de penalidade − tarifa de {usd(_q(tarifa))} = {usd(_q(liquido))}. "
                "Valor calculado na data da execução."
            ),
        }
    if saida == "venda_secundario":
        par = est.mercado
        pen_bps = m.penalidade_residual_bps(restantes, est.carencia_meses, est.penalidade_maxima_bps)
        piso, tela, ref = m.faixa(par.tela_centavos, pen_bps)
        bruto_v, spread, tarifa_v, liquido = m.liquidacao(ref, cotas, par.spread_bps, par.tarifa_centavos)
        c = lambda v: Decimal(v) / 100  # noqa: E731  (centavos -> dólares)
        return base | {
            "penalidade_percentual": 0.0,
            "penalidade_usd": 0.0,
            "tarifa_usd": _q(c(tarifa_v)),
            "penalidade_residual_percentual": _q(Decimal(pen_bps) / 100),
            "cotacao_tela_usd": _q(c(tela)),
            "piso_usd": _q(c(piso)),
            "preco_referencia_usd": _q(c(ref)),
            "preco_por_cota_usd": _q(c(ref)),
            "desagio_percentual": _q(Decimal(tela - ref) * 100 / tela),
            "desagio_usd": _q(c((tela - ref) * cotas)),
            "spread_percentual": _q(Decimal(par.spread_bps) / 100),
            "spread_usd": _q(c(spread)),
            "bruto_venda_usd": _q(c(bruto_v)),
            "liquido_usd": _q(c(liquido)),
            "explicacao": (
                f"No mercado secundário, fechado às carteiras aprovadas, o preço fica entre o piso e a cotação de "
                f"tela. O piso é o valor de resgate de hoje: {usd(_q(c(tela)))} × (1 − {pct(_q(Decimal(pen_bps) / 100))} "
                f"de penalidade que falta) = {usd(_q(c(piso)))}. A referência é o meio da faixa, {usd(_q(c(ref)))}: "
                f"você e quem compra dividem a penalidade evitada. {num(cotas)} cotas × {usd(_q(c(ref)))} = "
                f"{usd(_q(c(bruto_v)))}; menos o spread de {pct(_q(Decimal(par.spread_bps) / 100))} da estrutura "
                f"({usd(_q(c(spread)))}) e a tarifa de {usd(_q(c(tarifa_v)))} = {usd(_q(c(liquido)))}. O preço final "
                f"é o da proposta que você aceitar. Quem compra herda os {restantes} meses de carência. FICTÍCIO; "
                "valor calculado na data da execução."
            ),
        }
    return base | {
        "penalidade_percentual": 0.0,
        "penalidade_usd": 0.0,
        "liquido_usd": None,
        "explicacao": (
            f"Você recebe as {num(cotas)} cotas ({usd(_q(bruto))} hoje) sem penalidade, paga a tarifa de "
            f"{usd(_q(tarifa))} e herda {restantes} meses de carência. Depois disso, o resgate sai sem penalidade."
        ),
    }


def comparar(simulacoes: list[dict]) -> list[dict]:
    """Lado a lado: o que cada saída entrega hoje e a diferença para o resgate. Não é recomendação."""
    resgate = next((s for s in simulacoes if s["saida"] == "resgate"), None)
    saida = []
    for s in simulacoes:
        recebe = "dinheiro" if s["liquido_usd"] is not None else "cotas"
        valor = s["liquido_usd"] if recebe == "dinheiro" else _q(Decimal(str(s["bruto_usd"])) - Decimal(str(s["tarifa_usd"])))
        item = s | {"recebe": recebe, "valor_hoje_usd": valor}
        if resgate is not None and s["saida"] != "resgate":
            dif = _q(Decimal(str(valor)) - Decimal(str(resgate["liquido_usd"])))
            item["diferenca_vs_resgate_usd"] = dif
            if s["saida"] == "venda_secundario":
                melhor = "a mais" if dif >= 0 else "a menos"
                metade = _q(Decimal(str(s["penalidade_residual_percentual"])) / 2)
                item["explicacao"] += (
                    f" Comparando com o resgate ({usd(resgate['liquido_usd'])}): {usd(abs(dif))} {melhor}, porque a "
                    f"metade da penalidade que você evita ({pct(metade)}) é {'maior' if dif >= 0 else 'menor'} que o "
                    f"spread da estrutura ({pct(s['spread_percentual'])}). No resgate o fundo devolve caixa antes do "
                    "prazo e cobra a penalidade; na venda o caixa vem de quem compra e a estrutura cobra só o spread.")
        saida.append(item)
    return saida


def simular(saidas: list[str], cotas: int, data_aplicacao: date, hoje: date, est: Estrutura) -> list[dict]:
    return comparar([calcular(s, cotas, data_aplicacao, hoje, est) for s in saidas])
