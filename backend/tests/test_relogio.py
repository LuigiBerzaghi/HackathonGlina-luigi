"""Relógio da demo: UTC e Brasília, quanto está adiantado, e voltar sem quebrar a linha do tempo."""
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import criar_app
from app.models import Auditoria, Quinhao
from app.servicos import relogio

from .conftest import c


def _api(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'rel.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    return api, sb, {"X-Sandbox": sb}


def test_get_relogio_traz_utc_brasilia_e_dias_adiantados(tmp_path):
    api, sb, h = _api(tmp_path)
    r = api.get("/api/demo/relogio", headers=h).json()
    utc, brt = datetime.fromisoformat(r["agora_utc"]), datetime.fromisoformat(r["agora_brasilia"])
    assert r["adiantado_em_dias"] == 0
    assert utc.utcoffset() == timedelta(0) and brt.utcoffset() == timedelta(hours=-3)
    assert utc == brt                                                  # mesmo instante, fusos diferentes
    r = api.post("/api/demo/relogio/avancar", headers=h, json={"dias": 10}).json()
    assert r["adiantado_em_dias"] == 10
    assert api.get("/api/demo/relogio", headers=h).json()["adiantado_em_dias"] == 10


def test_voltar_zera_o_avanco_e_fica_auditado(tmp_path):
    api, sb, h = _api(tmp_path)
    api.post("/api/demo/relogio/avancar", headers=h, json={"dias": 20})
    r = api.post("/api/demo/relogio/voltar", headers=h).json()
    assert r["zerado"] is True and r["adiantado_em_dias"] == 0 and r["voltou_dias"] == 20
    trilha = api.get("/api/auditoria", headers=h | {"X-Persona": "auditoria"}).json()
    assert trilha[0]["acao"] == "voltar_relogio_demo" and trilha[0]["detalhe"]["zerado"] is True
    assert api.get("/api/auditoria/verificar", headers=h).json()["integra"] is True


def test_voltar_nunca_poe_o_tempo_antes_de_um_registro(demo):
    """Se algo foi registrado com o relógio adiantado, voltar para só nesse registro."""
    cid = demo.almeida_comunicado()
    demo.avancar(12)
    demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))   # registrado em +12 dias
    with demo.s() as s:
        res = relogio.voltar(s, demo.sb)
        assert res["zerado"] is False and 11.99 < relogio.adiantado_em_dias(s, demo.sb) <= 12.01
    demo.a("rui", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    with demo.s() as s:
        inicio = s.scalars(select(Auditoria.seq).where(Auditoria.acao == "comunicar_evento")).one()
        instantes = [relogio.utc(a.instante) for a in s.scalars(
            select(Auditoria).where(Auditoria.sandbox_id == demo.sb, Auditoria.seq >= inicio,
                                    Auditoria.acao.not_in(relogio.ACOES_DO_RELOGIO)).order_by(Auditoria.seq))]
        assert instantes == sorted(instantes)                          # a trilha não andou para trás


def test_voltar_depois_do_fluxo_completo_mantem_as_invariantes(demo):
    cid, q = demo.almeida_partilha()
    demo.pedro_aprovado(q["pedro"])
    demo.a("pedro", lambda s, a: c.escolher_saida(s, demo.sb, a, q["pedro"], "resgate"))
    demo.avancar(16)
    assert demo.estado(Quinhao, q["pedro"]) == "PRONTO"
    with demo.s() as s:
        assert relogio.voltar(s, demo.sb)["zerado"] is False          # o PRONTO foi registrado em +16
    demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["pedro"], "k-voltar"))
    assert demo.violacoes() == []
