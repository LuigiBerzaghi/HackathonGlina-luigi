"""Regressão da tela de protocolo e da autorização de manifestação."""
from app.main import criar_app
from app.servicos import seeds
from tests.cliente import TestClient


def test_protocolo_documentos_e_manifestacoes(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'protocolo.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    def h(p):
        return {"X-Sandbox": sb, "X-Persona": p}

    atestado = seeds.documento("pedro", "atestado_obito")
    criado = api.post("/api/eventos", headers=h("pedro"),
                      json={"titular": "antonio", "jurisdicao_obito": "B",
                            "documentos": [atestado]})
    assert criado.status_code == 200
    cid = criado.json()["caso_id"]
    rota = f"/api/casos/{cid}"

    def caso(p):
        return api.get(rota, headers=h(p)).json()

    assert caso("pedro")["sou_comunicante"] is True
    assert caso("pedro")["pode_manifestar"] is False
    assert caso("pedro")["pode_enviar_documentos_evento"] is True
    assert caso("helena")["sou_guardiao"] is True
    assert caso("helena")["pode_manifestar"] is False
    assert "certidao_registro_apostilada" in caso("pedro")["documentos_evento_faltando"]
    assert api.get("/api/meus-casos", headers=h("pedro")).json()[0]["id"] == cid
    assert api.get("/api/meus-casos", headers=h("helena")).json()[0]["id"] == cid
    assert api.get("/api/meus-casos", headers=h("joana")).json() == []
    assert api.get("/api/meus-casos", headers=h("carlos")).json()[0]["id"] == cid
    apostila = next(d for d in seeds.biblioteca("carlos")
                    if d["sobre"] == "antonio" and d["tipo"] == "certidao_registro_apostilada")
    assert api.post(rota + "/documentos", headers=h("helena"), json={"documento": apostila}).status_code == 403
    assert api.post(rota + "/documentos", headers=h("carlos"), json={"documento": apostila}).json()["estado"] == "AGUARDANDO_CONFIRMACOES"
    assert caso("helena")["pode_manifestar"] is True
    assert caso("pedro")["pode_manifestar"] is False
    assert api.post(rota + "/confirmacoes", headers=h("pedro")).status_code == 403
    assert api.post(rota + "/confirmacoes", headers=h("helena")).status_code == 200
    assert caso("helena")["minha_manifestacao"] == "confirmou"
    assert caso("helena")["pode_manifestar"] is False
    assert api.post(rota + "/recusas", headers=h("beatriz"), json={"motivo": "Discordância fictícia"}).status_code == 200
    assert caso("beatriz")["pode_manifestar"] is False
    assert api.post(rota + "/confirmacoes", headers=h("rui")).status_code == 200
    assert caso("rui")["estado"] == "EM_PARTILHA"


def test_guardiao_comunicante_nao_pode_manifestar(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'segregacao.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p: {"X-Sandbox": sb, "X-Persona": p}
    docs = seeds.biblioteca("paolo")
    resposta = api.post("/api/eventos", headers=h("paolo"),
                        json={"titular": "giulia", "jurisdicao_obito": "B", "documentos": docs})
    cid = resposta.json()["caso_id"]
    rota = f"/api/casos/{cid}"
    c = api.get(rota, headers=h("paolo")).json()
    assert c["sou_comunicante"] is True and c["sou_guardiao"] is True
    assert c["minha_manifestacao"] == "pendente"
    assert c["pode_manifestar"] is False
    assert api.get(rota, headers=h("elena")).json()["pode_manifestar"] is True
    assert api.post(rota + "/confirmacoes", headers=h("paolo")).status_code == 403
