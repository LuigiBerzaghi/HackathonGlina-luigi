"""Expiração do sandbox: a API diz até quando ele vale (expira_em) e, depois disso, responde 410.

- POST /demo/sandbox e GET /demo/relogio trazem expira_em = criação + SANDBOX_TTL_HORAS (relógio real);
- adiantar o relógio da demo para pular prazos não encurta a vida do sandbox;
- sandbox vencido OU desconhecido (limpo, ou a demo reiniciou) -> 410 sandbox_expirado em TODA rota com
  X-Sandbox, e nada é executado nem gravado na trilha;
- antes, um X-Sandbox desconhecido devolvia 200 com dados vazios, 500 (relógio) ou até gravava na trilha.
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from app.db import transacao
from app.main import criar_app
from app.models import Auditoria, Caso, Sandbox
from app.servicos import sandboxes, seeds
from app.servicos.relogio import agora_real
from tests.cliente import TestClient


@pytest.fixture()
def app(tmp_path):
    return criar_app(f"sqlite:///{tmp_path / 'exp.db'}")


@pytest.fixture()
def api(app):
    return TestClient(app)


def _envelhecer(app, sb, horas):
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(hours=horas)


def _h(sb, persona=None):
    return {"X-Sandbox": sb, **({"X-Persona": persona} if persona else {})}


# Uma amostra de rotas de cada grupo (leitura, ação, sistema, demo, mercado, auditoria e tour).
ROTAS = [
    ("GET", "/api/demo/personas", None, None),
    ("GET", "/api/demo/relogio", None, None),
    ("POST", "/api/demo/relogio/avancar", None, {"dias": 1}),
    ("POST", "/api/demo/relogio/voltar", None, None),
    ("POST", "/api/demo/simular-adulteracao", None, None),
    ("POST", "/api/sistema/verificar-inatividade", None, None),
    ("GET", "/api/titular/sucessao", "antonio", None),
    ("POST", "/api/eventos", "pedro", {"titular": "antonio", "jurisdicao_obito": "A",
                                       "documentos": [seeds.documento("pedro", "atestado_obito")]}),
    ("GET", "/api/meus-casos", "pedro", None),
    ("GET", "/api/casos", "ana", None),
    ("GET", "/api/mercado", None, None),
    ("GET", "/api/mercado/carteiras", None, None),
    ("GET", "/api/auditoria/verificar", None, None),
    ("GET", "/api/auditoria/invariantes", None, None),
    ("GET", "/api/regras", None, None),
    ("GET", "/api/demo/roteiro/sofia/progresso", None, None),
    ("POST", "/api/demo/roteiro/sofia/passos/2", None, None),
]


def test_criacao_e_relogio_dizem_ate_quando_o_sandbox_vale(api):
    antes = agora_real()
    r = api.post("/api/demo/sandbox").json()
    expira = datetime.fromisoformat(r["expira_em"])
    assert r["ttl_horas"] == 24.0
    assert timedelta(hours=24) - timedelta(seconds=5) < expira - antes < timedelta(hours=24) + timedelta(seconds=5)
    relogio = api.get("/api/demo/relogio", headers=_h(r["sandbox"])).json()
    assert relogio["expira_em"] == r["expira_em"] and relogio["ttl_horas"] == 24.0


def test_adiantar_o_relogio_da_demo_nao_encurta_a_vida_do_sandbox(api):
    r = api.post("/api/demo/sandbox").json()
    avancado = api.post("/api/demo/relogio/avancar", headers=_h(r["sandbox"]), json={"dias": 60}).json()
    assert avancado["adiantado_em_dias"] == 60 and avancado["expira_em"] == r["expira_em"]
    assert api.get("/api/demo/personas", headers=_h(r["sandbox"])).status_code == 200
    voltou = api.post("/api/demo/relogio/voltar", headers=_h(r["sandbox"])).json()
    assert voltou["expira_em"] == r["expira_em"]


def test_ttl_configuravel_muda_o_expira_em(api, monkeypatch):
    monkeypatch.setenv("SANDBOX_TTL_HORAS", "2")
    r = api.post("/api/demo/sandbox").json()
    assert r["ttl_horas"] == 2.0
    assert datetime.fromisoformat(r["expira_em"]) - agora_real() < timedelta(hours=2, seconds=5)


@pytest.mark.parametrize("metodo,rota,persona,corpo", ROTAS)
def test_sandbox_vencido_responde_410_em_toda_rota(api, app, metodo, rota, persona, corpo):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    _envelhecer(app, sb, 25)
    with transacao(app.state.fabrica) as s:
        trilha_antes = s.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.sandbox_id == sb))
    r = api.request(metodo, rota, headers=_h(sb, persona), json=corpo)
    assert r.status_code == 410, (rota, r.text)
    js = r.json()
    assert js["erro"] == "sandbox_expirado" and js["motivo"] == "expirado" and js["expirou_em"]
    assert "POST /api/demo/sandbox" in js["mensagem"]
    with transacao(app.state.fabrica) as s:  # nada executado, nada gravado (nem a tentativa recusada)
        assert s.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.sandbox_id == sb)) == trilha_antes
        assert s.scalar(select(func.count()).select_from(Caso).where(Caso.sandbox_id == sb)) == 0


@pytest.mark.parametrize("metodo,rota,persona,corpo", ROTAS)
def test_sandbox_desconhecido_responde_410_e_nao_grava_nada(api, app, metodo, rota, persona, corpo):
    r = api.request(metodo, rota, headers=_h("sandbox-desconhecido", persona), json=corpo)
    assert r.status_code == 410, (rota, r.text)
    assert r.json()["erro"] == "sandbox_expirado" and r.json()["motivo"] == "nao_encontrado"
    with transacao(app.state.fabrica) as s:
        assert s.scalar(select(func.count()).select_from(Auditoria)
                        .where(Auditoria.sandbox_id == "sandbox-desconhecido")) == 0


def test_sem_x_sandbox_continua_422(api):
    r = api.get("/api/demo/personas")
    assert r.status_code == 422 and r.json()["erro"] == "dados_invalidos"


def test_rotas_sem_sandbox_continuam_abertas(api):
    assert api.get("/api/demo/roteiro").status_code == 200
    assert api.get("/api/demo/rotulos").status_code == 200
    assert api.get("/api/maquinas").status_code == 200
    assert api.get("/api/demo/documentos", headers={"X-Persona": "pedro"}).status_code == 200
    assert api.post("/api/publico/sou-beneficiario", json={"nome": "Pessoa Exemplo", "data_nascimento": "1990-01-01"}).status_code == 200


def test_um_sandbox_vencido_nao_afeta_os_outros(api, app):
    velho = api.post("/api/demo/sandbox").json()["sandbox"]
    novo = api.post("/api/demo/sandbox").json()["sandbox"]
    _envelhecer(app, velho, 25)
    assert api.get("/api/demo/personas", headers=_h(velho)).status_code == 410
    assert api.get("/api/demo/personas", headers=_h(novo)).status_code == 200


def test_limpeza_tira_o_vencido_e_ele_continua_410(api, app):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    _envelhecer(app, sb, 25)
    assert api.post("/api/sistema/limpar-sandboxes").json()["removidos"] == 1
    r = api.get("/api/demo/personas", headers=_h(sb))
    assert r.status_code == 410 and r.json()["motivo"] == "nao_encontrado"
    with transacao(app.state.fabrica) as s:
        assert s.execute(text("SELECT COUNT(*) FROM auditoria WHERE sandbox_id = :sb"), {"sb": sb}).scalar() == 0


def test_tour_em_sandbox_vencido(api, app):
    sb = api.post("/api/demo/roteiro/extras/passos/1").json()["sandbox"]
    _envelhecer(app, sb, 25)
    r = api.post("/api/demo/roteiro/extras/passos/2", headers=_h(sb))
    assert r.status_code == 410 and r.json()["motivo"] == "expirado"
    # o passo 1 sempre cria um sandbox novo: é o caminho para recomeçar
    assert api.post("/api/demo/roteiro/extras/passos/1", headers=_h(sb)).status_code == 200


def test_conferir_ativo_no_limite_exato(app):
    """Vale até criado_em + TTL (exclusivo): no instante exato já está vencido, como na limpeza."""
    with transacao(app.state.fabrica) as s:
        sb = seeds.criar_sandbox(s)
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(hours=24) + timedelta(minutes=1)
    with transacao(app.state.fabrica) as s:
        assert sandboxes.conferir_ativo(s, sb).id == sb
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(hours=24, seconds=1)
    with transacao(app.state.fabrica) as s, pytest.raises(Exception) as e:
        sandboxes.conferir_ativo(s, sb)
    assert e.value.status == 410


def test_openapi_documenta_410_so_onde_ha_sandbox(api):
    spec = api.get("/openapi.json").json()
    assert "410" in spec["paths"]["/api/demo/personas"]["get"]["responses"]
    assert "410" in spec["paths"]["/api/eventos"]["post"]["responses"]
    assert "410" in spec["paths"]["/api/demo/roteiro/{jornada}/passos/{n}"]["post"]["responses"]
    assert "410" not in spec["paths"]["/api/demo/sandbox"]["post"]["responses"]
    assert "410" not in spec["paths"]["/api/demo/rotulos"]["get"]["responses"]
