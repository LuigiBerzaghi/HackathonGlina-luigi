"""Relógio da demo: cada sandbox tem um deslocamento ("avançar o prazo").

Regra de ouro do relógio: o tempo da trilha NUNCA anda para trás. Por isso
"voltar" zera o avanço só se nada foi registrado no "futuro"; se já houve
registro com o relógio adiantado, ele volta só até esse último registro.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Auditoria, Sandbox

# Brasília não tem horário de verão desde 2019: UTC−3 fixo (evita depender de tzdata no Windows).
BRASILIA = timezone(timedelta(hours=-3), "BRT")
ACOES_DO_RELOGIO = ("avancar_relogio_demo", "voltar_relogio_demo")


def agora_real() -> datetime:
    return datetime.now(timezone.utc)


def agora(sessao: Session, sandbox_id: str) -> datetime:
    sb = sessao.get(Sandbox, sandbox_id)
    deslocamento = sb.deslocamento_segundos if sb else 0
    return agora_real() + timedelta(seconds=deslocamento)


def hoje(sessao: Session, sandbox_id: str) -> date:
    return agora(sessao, sandbox_id).date()


def avancar(sessao: Session, sandbox_id: str, dias: float) -> datetime:
    sb = sessao.get(Sandbox, sandbox_id)
    sb.deslocamento_segundos += int(dias * 86400)
    return agora(sessao, sandbox_id)


def adiantado_em_dias(sessao: Session, sandbox_id: str) -> float:
    sb = sessao.get(Sandbox, sandbox_id)
    return round((sb.deslocamento_segundos if sb else 0) / 86400, 4)


def estado(sessao: Session, sandbox_id: str) -> dict:
    momento = agora(sessao, sandbox_id)
    return {
        "agora_utc": momento.isoformat(),
        "agora_brasilia": momento.astimezone(BRASILIA).isoformat(),
        "adiantado_em_dias": adiantado_em_dias(sessao, sandbox_id),
        "agora": momento.isoformat(),  # compatibilidade com a versão anterior
    }


def voltar(sessao: Session, sandbox_id: str) -> dict:
    """Zera o avanço; se houver registro feito com o relógio adiantado, volta só até ele."""
    sb = sessao.get(Sandbox, sandbox_id)
    ultimo = sessao.scalar(
        select(func.max(Auditoria.instante)).where(
            Auditoria.sandbox_id == sandbox_id,
            Auditoria.acao.not_in(ACOES_DO_RELOGIO),
            Auditoria.acao.not_like("recusado:%"),
        )
    )
    real = agora_real()
    alvo = max(real, utc(ultimo)) if ultimo else real
    antes = sb.deslocamento_segundos
    sb.deslocamento_segundos = max(0, math.ceil((alvo - real).total_seconds()))
    return {"zerado": sb.deslocamento_segundos == 0, "voltou_dias": round((antes - sb.deslocamento_segundos) / 86400, 4)}


def utc(dt: datetime | None) -> datetime | None:
    """SQLite devolve datetimes sem fuso; normalizamos para UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def idade(nascimento: date | None, em: date) -> int | None:
    if nascimento is None:
        return None
    return em.year - nascimento.year - ((em.month, em.day) < (nascimento.month, nascimento.day))


def meses_entre(inicio: date, fim: date) -> int:
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    if fim.day < inicio.day:
        meses -= 1
    return max(meses, 0)
