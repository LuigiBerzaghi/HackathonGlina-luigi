"""Penalidade de saída antecipada (FICTÍCIA) e simulação das saídas.

    resgate:  penalidade = penalidade_maxima × (meses restantes de carência / carência)
              líquido    = bruto − penalidade − tarifa fixa
    venda no secundário (ponte com o D-9):
              preço/cota = preco_cota × (1 − desagio_secundario)
              líquido    = bruto − deságio − tarifa fixa   (quem compra herda a carência)
    portabilidade: sem penalidade; paga a tarifa e herda a carência que falta.

`comparar()` põe as saídas lado a lado: quanto vale hoje e a diferença para o resgate.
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
    if saida == "venda_secundario":
        d = Decimal(str(est.desagio_secundario))
        preco = Decimal(str(est.preco_cota_usd)) * (1 - d)
        desagio = bruto * d
        liquido = bruto - desagio - tarifa
        return base | {
            "penalidade_percentual": 0.0,
            "penalidade_usd": 0.0,
            "desagio_percentual": _q(d * 100),
            "desagio_usd": _q(desagio),
            "preco_por_cota_usd": _q(preco),
            "liquido_usd": _q(liquido),
            "explicacao": (
                f"No mercado secundário (simulado) cada cota sai por {usd(_q(Decimal(str(est.preco_cota_usd))))} × "
                f"(1 − {pct(_q(d * 100))}) = {usd(_q(preco))}. {cotas} cotas = {usd(_q(bruto - desagio))}; "
                f"menos a tarifa de {usd(_q(tarifa))} = {usd(_q(liquido))}. Não há penalidade de carência: quem "
                "compra herda os meses que faltam. Deságio FICTÍCIO; valor calculado na data da execução."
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
                item["explicacao"] += (
                    f" Comparando com o resgate ({usd(resgate['liquido_usd'])}): {usd(abs(dif))} {melhor}, porque o "
                    f"deságio de {pct(s['desagio_percentual'])} é {'menor' if dif >= 0 else 'maior'} que a penalidade "
                    f"de {pct(resgate['penalidade_percentual'])} de hoje.")
        saida.append(item)
    return saida


def simular(saidas: list[str], cotas: int, data_aplicacao: date, hoje: date, est: Estrutura) -> list[dict]:
    return comparar([calcular(s, cotas, data_aplicacao, hoje, est) for s in saidas])
