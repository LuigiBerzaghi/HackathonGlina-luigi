"""Penalidade de saída antecipada (FICTÍCIA) e simulação das saídas.

    penalidade = penalidade_maxima × (meses restantes de carência / carência)
    líquido    = bruto − penalidade − tarifa fixa

Portabilidade não paga penalidade, mas herda a carência que falta.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.motor.parecer import NOMES_SAIDA
from app.motor.regras import Estrutura
from app.servicos.relogio import meses_entre

DOIS = Decimal("0.01")


def _q(v: Decimal) -> float:
    return float(v.quantize(DOIS, rounding=ROUND_HALF_UP))


def usd(v: float) -> str:
    """US$ no formato brasileiro: 28490 -> 'US$ 28.490,00'."""
    return "US$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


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
    return base | {
        "penalidade_percentual": 0.0,
        "penalidade_usd": 0.0,
        "liquido_usd": None,
        "explicacao": (
            f"Você recebe as {cotas} cotas ({usd(_q(bruto))} hoje) sem penalidade, paga a tarifa de "
            f"{usd(_q(tarifa))} e herda {restantes} meses de carência. Depois disso, o resgate sai sem penalidade."
        ),
    }


def simular(saidas: list[str], cotas: int, data_aplicacao: date, hoje: date, est: Estrutura) -> list[dict]:
    return [calcular(s, cotas, data_aplicacao, hoje, est) for s in saidas]
