"""Executor de ações: uma transação por ação + registro das RECUSAS.

Se a ação falha por regra ou permissão, a transação é desfeita (nada muda),
e uma segunda transação grava na trilha QUE houve uma tentativa recusada —
quem, o quê e por quê (OWASP: registrar falhas de autorização).
"""
from __future__ import annotations

from typing import Callable, TypeVar

from sqlalchemy.orm import Session, sessionmaker

from app.db import transacao
from app.dominio.erros import ErroDominio
from app.models import Pessoa
from app.servicos import auditoria
from app.servicos.cartorio import pessoa

T = TypeVar("T")


def executar_acao(
    fabrica: sessionmaker[Session],
    sandbox_id: str,
    persona: str | None,
    acao: str,
    objeto: str,
    fn: Callable[[Session, Pessoa | None], T],
) -> T:
    try:
        with transacao(fabrica) as s:
            ator = pessoa(s, sandbox_id, persona) if persona else None
            return fn(s, ator)
    except ErroDominio as erro:
        try:
            with transacao(fabrica) as s:
                ator_id = None
                if persona:
                    try:
                        ator_id = pessoa(s, sandbox_id, persona).id
                    except ErroDominio:
                        pass
                auditoria.registrar(s, sandbox_id, objeto=objeto, acao=f"recusado:{acao}",
                                    papel="tentativa", ator_id=ator_id,
                                    detalhe={"erro": erro.codigo, "regra": erro.contexto.get("regra")})
        except Exception:  # pragma: no cover - auditoria de recusa nunca derruba a resposta
            pass
        raise
