"""Banco de dados: SQLite com transações serializadas (BEGIN IMMEDIATE).

Toda escrita roda dentro de uma transação que já começa com o lock de escrita.
Assim duas requisições concorrentes nunca leem o mesmo estado "antigo" e
ambas executam: a segunda espera a primeira terminar e enxerga o resultado.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


TRIGGERS_AUDITORIA = [
    """CREATE TRIGGER IF NOT EXISTS auditoria_sem_update
       BEFORE UPDATE ON auditoria
       BEGIN SELECT RAISE(ABORT, 'trilha de auditoria aceita somente insercao'); END;""",
    # Apagar só é possível na RETENÇÃO: sandbox inteiro expirado, marcado em limpeza_autorizada.
    """CREATE TRIGGER IF NOT EXISTS auditoria_sem_delete
       BEFORE DELETE ON auditoria
       WHEN OLD.sandbox_id NOT IN (SELECT sandbox_id FROM limpeza_autorizada)
       BEGIN SELECT RAISE(ABORT, 'trilha de auditoria aceita somente insercao'); END;""",
]
_PREPARO_TRIGGERS = [
    "CREATE TABLE IF NOT EXISTS limpeza_autorizada (sandbox_id TEXT PRIMARY KEY)",
    "DROP TRIGGER IF EXISTS auditoria_sem_delete",  # recria com a cláusula de retenção
]


def criar_engine(url: str = "sqlite:///./cartorio.db") -> Engine:
    em_memoria = url in ("sqlite://", "sqlite:///:memory:")
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False, "timeout": 30},
        poolclass=StaticPool if em_memoria else None,
    )

    @event.listens_for(engine, "connect")
    def _ao_conectar(dbapi_conn, _rec):  # pragma: no cover - infraestrutura
        # Desliga o BEGIN automático do driver para controlarmos o BEGIN.
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        if not em_memoria:
            cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    @event.listens_for(engine, "begin")
    def _ao_comecar(conn):  # pragma: no cover - infraestrutura
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def criar_tabelas(engine: Engine) -> None:
    from app import models  # noqa: F401  (registra as tabelas)

    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for sql in _PREPARO_TRIGGERS + TRIGGERS_AUDITORIA:
            conn.execute(text(sql))


def fabrica_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def transacao(fabrica: sessionmaker[Session]) -> Iterator[Session]:
    """Uma unidade de trabalho = uma transação. Commit no fim, rollback em erro."""
    with fabrica.begin() as sessao:
        yield sessao
