"""Contrato de erros: um único formato {erro, mensagem, ...}, documentado em todas as rotas."""
import pytest
from fastapi.testclient import TestClient

from app.main import criar_app


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    return TestClient(criar_app(f"sqlite:///{tmp_path_factory.mktemp('err') / 'api.db'}"))


def test_openapi_documenta_403_404_409_422_em_todas_as_rotas(api):
    spec = api.get("/openapi.json").json()
    assert "ErroOut" in spec["components"]["schemas"]
    for caminho, metodos in spec["paths"].items():
        if not caminho.startswith("/api/") or caminho == "/api/saude":
            continue
        for metodo, op in metodos.items():
            for status in ("403", "404", "409", "422"):
                assert status in op["responses"], f"{metodo.upper()} {caminho} sem {status}"
                ref = op["responses"][status]["content"]["application/json"]["schema"]["$ref"]
                assert ref.endswith("/ErroOut"), f"{metodo.upper()} {caminho} {status} fora do modelo único"


def test_dados_invalidos_seguem_o_modelo_unico(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    r = api.post("/api/demo/relogio/avancar", headers={"X-Sandbox": sb}, json={"dias": -5})
    assert r.status_code == 422
    corpo = r.json()
    assert corpo["erro"] == "dados_invalidos" and "dias" in corpo["mensagem"]
    assert corpo["campos"][0]["campo"] == "body.dias"


def test_cabecalho_obrigatorio_ausente_segue_o_modelo_unico(api):
    r = api.get("/api/demo/personas")
    assert r.status_code == 422 and r.json()["erro"] == "dados_invalidos"
    assert "X-Sandbox" in r.json()["mensagem"] or "x-sandbox" in r.json()["mensagem"]


def test_rota_inexistente_segue_o_modelo_unico(api):
    r = api.get("/api/nao-existe")
    assert r.status_code == 404 and r.json() == {"erro": "nao_encontrado",
                                                  "mensagem": "Rota não encontrada. Veja a documentação em /docs."}
    r = api.delete("/api/saude")
    assert r.status_code == 405 and r.json()["erro"] == "metodo_nao_permitido"


def test_erro_de_dominio_traz_codigo_e_mensagem_em_portugues(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    r = api.get("/api/casos", headers={"X-Sandbox": sb, "X-Persona": "sofia"})
    assert r.status_code == 403
    assert r.json() == {"erro": "permissao_negada", "mensagem": "Lista de casos é da equipe da estrutura."}


def test_erro_500_amigavel_sem_stack_trace_e_com_log(tmp_path, caplog):
    app = criar_app(f"sqlite:///{tmp_path / 'boom.db'}")

    @app.get("/api/teste-explode")
    def explode():
        raise RuntimeError("segredo interno: tabela xyz")

    cliente = TestClient(app, raise_server_exceptions=False)
    with caplog.at_level("ERROR", logger="cartorio"):
        r = cliente.get("/api/teste-explode")
    assert r.status_code == 500
    corpo = r.json()
    assert corpo["erro"] == "erro_interno" and corpo["referencia"] in corpo["mensagem"]
    assert "segredo" not in r.text and "Traceback" not in r.text and "RuntimeError" not in r.text
    registro = next(x for x in caplog.records if corpo["referencia"] in x.getMessage())
    assert registro.exc_info and "segredo interno" in str(registro.exc_info[1])
