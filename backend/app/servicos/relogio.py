"""Relógio da demo: cada sandbox tem um deslocamento ("avançar o prazo")."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import Sandbox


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
