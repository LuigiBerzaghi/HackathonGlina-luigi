"""Infra de testes: um banco SQLite em arquivo por teste (permite testar concorrência
de verdade, com várias threads) e um ajudante `Demo` que dirige os fluxos."""
from __future__ import annotations

import os
import threading

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.db import criar_engine, criar_tabelas, fabrica_sessoes, transacao  # noqa: E402
from app.dominio.erros import ErroDominio  # noqa: E402
from app.models import Caso, Pessoa, Quinhao  # noqa: E402
from app.servicos import cartorio as c  # noqa: E402
from app.servicos import invariantes, relogio, seeds  # noqa: E402
from app.servicos.acoes import executar_acao  # noqa: E402
from sqlalchemy import select  # noqa: E402

doc = seeds.documento


class Demo:
    def __init__(self, fabrica):
        self.F = fabrica
        with transacao(fabrica) as s:
            self.sb = seeds.criar_sandbox(s)

    # -- infraestrutura
    def a(self, persona, fn, acao="teste", objeto="teste"):
        return executar_acao(self.F, self.sb, persona, acao, objeto, fn)

    def s(self):
        return transacao(self.F)

    def estado(self, modelo, id_):
        with self.s() as s:
            return s.get(modelo, id_).estado

    def avancar(self, dias):
        with self.s() as s:
            relogio.avancar(s, self.sb, dias)
            c.sincronizar(s, self.sb)

    def quinhoes(self, caso_id) -> dict[str, int]:
        with self.s() as s:
            return {s.get(Pessoa, q.beneficiario_id).chave: q.id
                    for q in s.scalars(select(Quinhao).where(Quinhao.caso_id == caso_id))}

    def violacoes(self):
        with self.s() as s:
            return invariantes.checar(s, self.sb)

    # -- fluxos prontos
    def almeida_comunicado(self) -> int:
        caso = self.a("pedro", lambda s, a: c.comunicar_evento(
            s, self.sb, a, "antonio", "A", [doc("pedro", "atestado_obito")]))
        return caso.id

    def almeida_partilha(self) -> tuple[int, dict[str, int]]:
        cid = self.almeida_comunicado()
        self.a("helena", lambda s, a: c.confirmar_evento(s, self.sb, a, cid))
        self.a("rui", lambda s, a: c.confirmar_evento(s, self.sb, a, cid))
        return cid, self.quinhoes(cid)

    def sofia_aprovada(self, qid):
        sb = self.sb
        self.a("sofia", lambda s, a: c.enviar_identidade(
            s, sb, a, qid, doc("sofia", "identidade"), 0.95,
            [doc("sofia", "vinculo"), doc("sofia", "residencia_fiscal")]))
        self.a("ana", lambda s, a: c.revisar(s, sb, a, qid, "concluir", "Documentos conferidos"))

    def pedro_aprovado(self, qid):
        sb = self.sb
        self.a("pedro", lambda s, a: c.enviar_identidade(
            s, sb, a, qid, doc("pedro", "identidade"), 0.9, [doc("pedro", "vinculo")]))
        self.a("ana", lambda s, a: c.revisar(s, sb, a, qid, "dispensar", "Caso simples, só jurisdição A"))

    def moretti_partilha(self) -> tuple[int, dict[str, int]]:
        sb = self.sb
        caso = self.a("carlos", lambda s, a: c.comunicar_evento(
            s, sb, a, "giulia", "B",
            [doc("paolo", "atestado_obito"), doc("paolo", "certidao_registro_apostilada")]))
        cid = caso.id
        self.a("paolo", lambda s, a: c.confirmar_evento(s, sb, a, cid))
        self.a("elena", lambda s, a: c.confirmar_evento(s, sb, a, cid))
        return cid, self.quinhoes(cid)

    def recusa(self, persona, fn, tipo=ErroDominio) -> ErroDominio:
        with pytest.raises(tipo) as info:
            self.a(persona, fn)
        return info.value


@pytest.fixture
def fabrica(tmp_path):
    engine = criar_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    criar_tabelas(engine)
    yield fabrica_sessoes(engine)
    engine.dispose()


@pytest.fixture
def demo(fabrica):
    d = Demo(fabrica)
    yield d
    assert d.violacoes() == [], "invariantes violadas ao fim do teste"


def em_paralelo(funcoes):
    """Dispara todas as funções ao mesmo tempo (barreira) e devolve (resultados, erros)."""
    barreira = threading.Barrier(len(funcoes))
    resultados, erros = [], []
    trava = threading.Lock()

    def rodar(fn):
        barreira.wait()
        try:
            r = fn()
            with trava:
                resultados.append(r)
        except Exception as e:  # noqa: BLE001
            with trava:
                erros.append(e)

    threads = [threading.Thread(target=rodar, args=(f,)) for f in funcoes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return resultados, erros


__all__ = ["Demo", "em_paralelo", "doc", "c", "Caso", "Quinhao"]
