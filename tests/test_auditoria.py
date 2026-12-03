"""Teste 26: trilha somente-inserção e cadeia de hash."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app.models import Auditoria
from app.servicos import auditoria

from .conftest import c, doc


def test_26_adulterar_trilha_quebra_a_cadeia(fabrica):
    from .conftest import Demo

    demo = Demo(fabrica)
    demo.almeida_partilha()
    with demo.s() as s:
        assert auditoria.verificar(s, demo.sb)["integra"]
    # o banco recusa UPDATE na trilha
    with pytest.raises(DatabaseError):
        with demo.s() as s:
            s.execute(text("UPDATE auditoria SET papel='x' WHERE seq=1"))
    # um invasor com acesso direto derruba o gatilho e altera: a cadeia acusa
    with demo.s() as s:
        s.execute(text("DROP TRIGGER auditoria_sem_update"))
        s.execute(text("UPDATE auditoria SET papel='adulterado' WHERE seq=3"))
    with demo.s() as s:
        r = auditoria.verificar(s, demo.sb)
        assert {k: r[k] for k in ("integra", "eventos", "quebra_no_seq")} == {
            "integra": False, "eventos": 3, "quebra_no_seq": 3}
        assert r["total_eventos"] > r["eventos"]  # a tela mostra o tamanho da trilha inteira, não só até a quebra


def test_toda_transicao_gera_evento_com_estados_e_versao(demo):
    cid, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    with demo.s() as s:
        eventos = s.query(Auditoria).filter(Auditoria.objeto == f"quinhao:{q['sofia']}").order_by(Auditoria.seq).all()
        caminho = [e.estado_novo for e in eventos if e.estado_novo]
        assert caminho == ["LOCALIZANDO", "NOTIFICADO", "EM_VERIFICACAO", "EM_ANALISE", "EM_REVISAO",
                           "EM_ANALISE", "PRAZO_CONTESTACAO"]
        parecer = [e for e in eventos if e.acao == "emitir_parecer"]
        assert all(e.versoes_regras == {"A": "2026.11.1", "B": "2026.11.1"} for e in parecer)


def test_trilha_sem_dados_pessoais(demo):
    demo.almeida_partilha()
    with demo.s() as s:
        bruto = " ".join(str((e.detalhe, e.objeto)) for e in s.query(Auditoria).all())
    assinatura = doc("pedro", "atestado_obito")["assinatura"]
    for proibido in ("Sofia", "Almeida", "@exemplo", "+00", assinatura[:20]):
        assert proibido not in bruto


def test_recusa_fica_registrada(demo):
    cid = demo.almeida_comunicado()
    demo.recusa("sofia", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    with demo.s() as s:
        ev = s.query(Auditoria).filter(Auditoria.acao.like("recusado:%")).one()
        assert ev.detalhe["erro"] == "permissao_negada" and ev.estado_novo is None
