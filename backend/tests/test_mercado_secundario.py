"""Ponte com o D-9: vender no mercado secundário simulado, comparado ao resgate e à portabilidade."""
from datetime import date

import pytest

from app.motor import penalidade
from app.motor import regras as motor_regras
from app.models import Execucao, Quinhao

from .conftest import c, doc

EST = motor_regras.estrutura()


def test_desagio_vem_do_yaml_da_estrutura():
    assert EST.desagio_secundario == 0.03


def test_conta_da_venda_da_sofia_e_comparacao_com_resgate():
    """Sofia: 3.000 cotas, 15/24 meses de carência. Resgate: 5% de penalidade. Venda: 3% de deságio."""
    sim = {s["saida"]: s for s in penalidade.simular(["portabilidade_custodiante", "resgate", "venda_secundario"],
                                                     3000, date(2026, 3, 1), date(2026, 12, 1), EST)}
    v, r, p = sim["venda_secundario"], sim["resgate"], sim["portabilidade_custodiante"]
    assert r["liquido_usd"] == 28490.0
    assert v["preco_por_cota_usd"] == 9.7 and v["desagio_usd"] == 900.0 and v["liquido_usd"] == 29090.0
    assert v["penalidade_usd"] == 0.0 and v["recebe"] == "dinheiro"
    assert v["diferenca_vs_resgate_usd"] == 600.0
    assert "US$ 9,70" in v["explicacao"] and "US$ 600,00 a mais" in v["explicacao"]
    assert p["recebe"] == "cotas" and p["valor_hoje_usd"] == 29990.0 and p["diferenca_vs_resgate_usd"] == 1500.0


def test_quando_falta_pouca_carencia_a_venda_perde_para_o_resgate():
    """Chiara: 600 cotas, 4/24 de carência: penalidade 1,33% < deságio 3%. A comparação mostra isso."""
    sim = {s["saida"]: s for s in penalidade.simular(["resgate", "venda_secundario"], 600,
                                                     date(2025, 4, 1), date(2026, 12, 1), EST)}
    assert sim["resgate"]["liquido_usd"] == 5910.0
    assert sim["venda_secundario"]["liquido_usd"] == 5810.0
    assert sim["venda_secundario"]["diferenca_vs_resgate_usd"] == -100.0
    assert "a menos" in sim["venda_secundario"]["explicacao"] and "maior" in sim["venda_secundario"]["explicacao"]


def test_desagio_configuravel():
    outra = EST.model_copy(update={"desagio_secundario": 0.10})
    v = penalidade.calcular("venda_secundario", 1000, date(2026, 1, 1), date(2026, 12, 1), outra)
    assert v["preco_por_cota_usd"] == 9.0 and v["liquido_usd"] == 10000 - 1000 - 10


def test_venda_permitida_no_parecer_de_adulto_inclusive_em_B(demo):
    cid, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    with demo.s() as s:
        p = c.parecer_atual(s, s.get(Quinhao, q["sofia"]))
        assert "venda_secundario" in p.saidas_permitidas and "portabilidade_propria" not in p.saidas_permitidas
        assert "mercado secundário" in p.explicacao


def test_menor_nao_vende(demo):
    cid, q = demo.moretti_partilha()
    demo.a("marco", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["luca"], doc("marco", "identidade"), 0.95,
        [doc("marco", "vinculo"), doc("marco", "representante_legal")]))
    demo.a("ana", lambda s, a: c.revisar(s, demo.sb, a, q["luca"], "concluir", "ok"))
    with demo.s() as s:
        assert c.parecer_atual(s, s.get(Quinhao, q["luca"])).saidas_permitidas == ["custodia_menor"]
    demo.recusa("marco", lambda s, a: c.escolher_saida(s, demo.sb, a, q["luca"], "venda_secundario"))


def test_executa_a_venda_com_a_conta_na_data_da_execucao(demo):
    cid, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "venda_secundario"))
    demo.avancar(31)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "venda-1"))
    assert ex.tipo == "venda_secundario"
    assert ex.detalhes["desagio_usd"] == 900.0 and ex.detalhes["liquido_usd"] == 29090.0
    assert demo.estado(Quinhao, q["sofia"]) == "EXECUTADO"


def test_api_simulacao_compara_as_tres_saidas(tmp_path):
    from tests.cliente import TestClient
    from app.main import criar_app
    from app.servicos import seeds
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'd9.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p: {"X-Sandbox": sb, "X-Persona": p}  # noqa: E731
    cid = api.post("/api/eventos", headers=h("pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A",
        "documentos": [seeds.documento("pedro", "atestado_obito")]}).json()["caso_id"]
    for g in ("helena", "rui"):
        api.post(f"/api/casos/{cid}/confirmacoes", headers=h(g))
    qid = next(q["id"] for q in api.get(f"/api/casos/{cid}", headers=h("ana")).json()["quinhoes"]
               if q["beneficiario"] == "pedro")
    api.post(f"/api/quinhoes/{qid}/identidade", headers=h("pedro"), json={
        "documento": seeds.documento("pedro", "identidade"), "placar_facial_simulado": 0.9,
        "outros_documentos": [seeds.documento("pedro", "vinculo")]})
    sim = {s["saida"]: s for s in api.get(f"/api/quinhoes/{qid}/simulacao", headers=h("pedro")).json()}
    assert {"portabilidade_propria", "portabilidade_custodiante", "resgate", "venda_secundario"} <= set(sim)
    assert sim["venda_secundario"]["liquido_usd"] == 2000 * 10 * 0.97 - 10
    assert all("valor_hoje_usd" in s and "recebe" in s for s in sim.values())
