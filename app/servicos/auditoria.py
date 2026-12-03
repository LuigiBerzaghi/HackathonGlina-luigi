"""Trilha de auditoria encadeada por hash (SHA-256), por sandbox.

hash(n) = SHA-256( hash(n-1) + conteúdo canônico do evento n )
Se alguém alterar qualquer linha antiga, a cadeia deixa de fechar.
Dados pessoais NÃO entram aqui: só ids, códigos de ação, estados e versões.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Auditoria
from app.servicos.relogio import agora, utc

GENESE = "0" * 64


def _canonico(ev: dict) -> str:
    return json.dumps(ev, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))


def _conteudo(a: Auditoria) -> dict:
    return {
        "sandbox_id": a.sandbox_id,
        "caso_id": a.caso_id,
        "objeto": a.objeto,
        "ator_id": a.ator_id,
        "papel": a.papel,
        "acao": a.acao,
        "estado_anterior": a.estado_anterior,
        "estado_novo": a.estado_novo,
        "versoes_regras": a.versoes_regras,
        "detalhe": a.detalhe,
        "instante": utc(a.instante).isoformat(),
    }


def calcular_hash(hash_anterior: str, conteudo: dict) -> str:
    return hashlib.sha256((hash_anterior + _canonico(conteudo)).encode()).hexdigest()


def ultimo_hash(sessao: Session, sandbox_id: str) -> str:
    ult = sessao.scalars(
        select(Auditoria.hash).where(Auditoria.sandbox_id == sandbox_id).order_by(Auditoria.seq.desc()).limit(1)
    ).first()
    return ult or GENESE


def registrar(
    sessao: Session,
    sandbox_id: str,
    *,
    objeto: str,
    acao: str,
    papel: str,
    ator_id: int | None = None,
    caso_id: int | None = None,
    estado_anterior: str | None = None,
    estado_novo: str | None = None,
    versoes_regras: dict | None = None,
    detalhe: dict | None = None,
    instante: datetime | None = None,
) -> Auditoria:
    ev = Auditoria(
        sandbox_id=sandbox_id,
        caso_id=caso_id,
        objeto=objeto,
        ator_id=ator_id,
        papel=papel,
        acao=acao,
        estado_anterior=estado_anterior,
        estado_novo=estado_novo,
        versoes_regras=versoes_regras,
        detalhe=detalhe,
        instante=instante or agora(sessao, sandbox_id),
    )
    ev.hash_anterior = ultimo_hash(sessao, sandbox_id)
    ev.hash = calcular_hash(ev.hash_anterior, _conteudo(ev))
    sessao.add(ev)
    sessao.flush()
    return ev


def verificar(sessao: Session, sandbox_id: str) -> dict:
    """Recalcula a cadeia inteira. Devolve onde quebrou, se quebrou."""
    anterior = GENESE
    total = 0
    eventos = sessao.scalars(
        select(Auditoria).where(Auditoria.sandbox_id == sandbox_id).order_by(Auditoria.seq)
    ).all()
    for ev in eventos:
        total += 1
        if ev.hash_anterior != anterior or calcular_hash(anterior, _conteudo(ev)) != ev.hash:
            # `eventos` = verificados até a quebra (inclusive); `total_eventos` = tamanho da trilha inteira
            return {"integra": False, "eventos": total, "total_eventos": len(eventos), "quebra_no_seq": ev.seq,
                    "quebra_na_posicao": total}
        anterior = ev.hash
    return {"integra": True, "eventos": total, "total_eventos": len(eventos), "ultimo_hash": anterior}
