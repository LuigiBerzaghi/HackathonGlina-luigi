"""Testes 1–7: cadastro de beneficiários, histórico, revogação, congelamento, guardiões."""
import pytest
from sqlalchemy import select

from app.dominio.erros import RegraViolada
from app.models import Instrucao, Pessoa

from .conftest import c


def _publicar(demo, titular, indicacoes, guardioes):
    return lambda s, a: c.publicar_instrucao(s, demo.sb, a, indicacoes, guardioes)


@pytest.mark.parametrize("percentuais", [(60, 39), (60, 41), (50, 50.005)])
def test_01_soma_diferente_de_100_e_recusada(demo, percentuais):
    ind = [{"beneficiario": "sofia", "percentual": percentuais[0]},
           {"beneficiario": "pedro", "percentual": percentuais[1]}]
    e = demo.recusa("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]), RegraViolada)
    assert "100%" in e.mensagem or "duas casas" in e.mensagem


def test_02_beneficiario_duplicado_e_recusado(demo):
    ind = [{"beneficiario": "sofia", "percentual": 50}, {"beneficiario": "sofia", "percentual": 50}]
    e = demo.recusa("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]), RegraViolada)
    assert e.contexto["regra"] == "beneficiario_duplicado"


def test_03_guardiao_que_tambem_e_beneficiario_e_recusado(demo):
    ind = [{"beneficiario": "sofia", "percentual": 50}, {"beneficiario": "helena", "percentual": 50}]
    e = demo.recusa("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]), RegraViolada)
    assert e.contexto["regra"] == "guardiao_nao_beneficiario"


def test_04_nova_versao_substitui_e_historico_guarda_todas(demo):
    ind = [{"beneficiario": "sofia", "percentual": 70}, {"beneficiario": "pedro", "percentual": 30}]
    demo.a("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]))
    with demo.s() as s:
        antonio = c.pessoa(s, demo.sb, "antonio")
        versoes = s.scalars(select(Instrucao).where(Instrucao.titular_id == antonio.id)
                            .order_by(Instrucao.versao)).all()
        assert [v.estado for v in versoes] == ["SUBSTITUIDA", "SUBSTITUIDA", "SUBSTITUIDA", "VIGENTE"]
        assert [i.percentual_pb for i in versoes[-1].indicacoes] == [7000, 3000]
        assert versoes[0].indicacoes[0].percentual_pb == 10000  # v1 continua no histórico


def test_05_revogacao_da_indicacao_anterior_marta(demo):
    """v1 indicava Marta; a v2 revogou. Se o evento acontece, Marta não recebe nada."""
    cid, quinhoes = demo.almeida_partilha()
    assert set(quinhoes) == {"sofia", "pedro"}
    with demo.s() as s:
        assert s.get(c.Caso, cid).instrucao_id is not None
        inst = s.get(Instrucao, s.get(c.Caso, cid).instrucao_id)
        assert inst.versao == 3


def test_05b_titular_pode_revogar_instrucao_inteira(demo):
    demo.a("antonio", lambda s, a: c.revogar_instrucao(s, demo.sb, a))
    e = demo.recusa("pedro", lambda s, a: c.comunicar_evento(s, demo.sb, a, "antonio", "A", []), RegraViolada)
    assert "processo jurídico" in e.mensagem


def test_06_alteracao_apos_caso_aberto_e_recusada_e_registrada(demo):
    """Moretti v3: alguém com acesso ao app tenta mudar a instrução depois do evento."""
    demo.moretti_partilha()
    e = demo.recusa("giulia", _publicar(demo, "giulia", [{"beneficiario": "chiara", "percentual": 100}],
                                        ["paolo", "elena", "bianchi"]), RegraViolada)
    assert e.contexto["regra"] == "instrucao_congelada"
    trilha = demo.a("auditoria", lambda s, a: __import__("app.servicos.consultas", fromlist=["x"]).trilha(s, demo.sb, a))
    assert any(ev["acao"] == "recusado:teste" and ev["detalhe"]["regra"] == "instrucao_congelada" for ev in trilha)


def test_07_substituir_guardiao(demo):
    """Na v3 de António, Joana foi substituída por Beatriz: Joana não confirma mais nada."""
    cid = demo.almeida_comunicado()
    demo.recusa("joana", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    demo.a("beatriz", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))


def test_menor_sem_representante_e_recusado(demo):
    ind = [{"beneficiario": "luca", "percentual": 100}]
    e = demo.recusa("giulia", _publicar(demo, "giulia", ind, ["paolo", "elena", "bianchi"]), RegraViolada)
    assert e.contexto["regra"] == "menor_representante"


def test_so_titular_cadastra(demo):
    ind = [{"beneficiario": "pedro", "percentual": 100}]
    demo.recusa("sofia", _publicar(demo, "sofia", ind, ["helena", "rui", "beatriz"]))
    with demo.s() as s:
        assert s.scalars(select(Pessoa).where(Pessoa.chave == "sofia")).first() is not None


# ---------------------------------------------------------------- instrução individual por beneficiário
def test_08_instrucao_por_beneficiario_no_historico_e_so_depois_da_identidade(demo):
    from app.models import Auditoria
    from app.servicos import consultas
    from .conftest import doc

    ind = [{"beneficiario": "sofia", "percentual": 60, "observacao": "  Use para a escola de música.  "},
           {"beneficiario": "pedro", "percentual": 40}]
    demo.a("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]))
    with demo.s() as s:
        hist = consultas.minha_sucessao(s, demo.sb, c.pessoa(s, demo.sb, "antonio"))["historico"]
        atual = {i["beneficiario"]: i["observacao"] for i in hist[0]["indicacoes"]}
        assert atual == {"sofia": "Use para a escola de música.", "pedro": None}
        # a trilha nunca guarda o texto, só que ele existe (e o hash da instrução o cobre)
        trilha = " ".join(str(a.detalhe) for a in s.scalars(select(Auditoria).where(Auditoria.sandbox_id == demo.sb)))
        assert "escola de música" not in trilha

    cid, q = demo.almeida_partilha()
    with demo.s() as s:
        antes = consultas.quinhao(s, demo.sb, c.pessoa(s, demo.sb, "sofia"), q["sofia"])
        assert "instrucao_do_titular" not in antes
    demo.a("sofia", lambda s, a: c.enviar_identidade(s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.95))
    with demo.s() as s:
        depois = consultas.quinhao(s, demo.sb, c.pessoa(s, demo.sb, "sofia"), q["sofia"])
        assert depois["instrucao_do_titular"] == "Use para a escola de música."
        equipe = consultas.quinhao(s, demo.sb, c.pessoa(s, demo.sb, "ana"), q["sofia"])
        assert "instrucao_do_titular" not in equipe


def test_09_instrucao_individual_longa_demais_e_recusada(demo):
    ind = [{"beneficiario": "sofia", "percentual": 100, "observacao": "x" * 501}]
    e = demo.recusa("antonio", _publicar(demo, "antonio", ind, ["helena", "rui", "beatriz"]), RegraViolada)
    assert "500" in e.mensagem


def test_10_api_aceita_observacao_na_indicacao(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import criar_app
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'obs.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = {"X-Sandbox": sb, "X-Persona": "giulia"}
    r = api.post("/api/titular/instrucoes", headers=h, json={
        "indicacoes": [{"beneficiario": "chiara", "percentual": 100, "observacao": "Para a Chiara."}],
        "guardioes": ["paolo", "elena", "bianchi"]})
    assert r.status_code == 200 and r.json()["indicacoes"][0]["observacao"] == "Para a Chiara."
    longa = api.post("/api/titular/instrucoes", headers=h, json={
        "indicacoes": [{"beneficiario": "chiara", "percentual": 100, "observacao": "x" * 501}],
        "guardioes": ["paolo", "elena", "bianchi"]})
    assert longa.status_code == 422 and longa.json()["erro"] == "dados_invalidos"
