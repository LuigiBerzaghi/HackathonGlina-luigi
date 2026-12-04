"""Varredura de entradas inválidas (04/12): nada de 500, nada de texto cortado em silêncio,
e toda recusa de formato explicada em português, sem caminho técnico nem inglês."""
import pytest
from tests.cliente import TestClient

from app.main import criar_app

INGLES = ("Input should", "Field required", "String should", "JSON decode", "body.", "valid number")


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    return TestClient(criar_app(f"sqlite:///{tmp_path_factory.mktemp('varredura') / 'api.db'}"))


def _sb(api):
    return api.post("/api/demo/sandbox").json()["sandbox"]


def _h(sb, persona=None):
    return {"X-Sandbox": sb, **({"X-Persona": persona} if persona else {})}


def _em_portugues(r):
    corpo = r.json()
    assert r.status_code == 422, (r.status_code, corpo)
    assert corpo["mensagem"].startswith("Confira os dados:"), corpo["mensagem"]
    assert not any(t in corpo["mensagem"] for t in INGLES), corpo["mensagem"]
    return corpo["mensagem"]


def test_letras_em_numero_e_data_viram_mensagem_legivel(api):
    sb = _sb(api)
    msg = _em_portugues(api.post("/api/demo/relogio/avancar", headers=_h(sb), json={"dias": "abc"}))
    assert "dias precisa ser um número" in msg
    pessoa = {"nome": "Laura Souza", "tipo_documento": "CPF", "documento": "52998224725",
              "email": "laura@cartorio.test", "data_nascimento": "abcd", "jurisdicao": "A"}
    r = api.post("/api/titular/instrucoes", headers=_h(sb, "antonio"), json={
        "indicacoes": [{"beneficiario": pessoa, "percentual": "cinquenta"}], "guardioes": ["rui", "helena", "beatriz"]})
    msg = _em_portugues(r)
    assert "data de nascimento (beneficiário 1) precisa ser uma data válida" in msg
    assert "percentual (beneficiário 1) precisa ser um número" in msg
    assert "precisa ser um texto" not in msg  # o ramo `str` da união não aparece para quem preencheu o objeto


def test_json_quebrado_e_id_com_letras(api):
    sb = _sb(api)
    r = api.post("/api/demo/relogio/avancar", headers={**_h(sb), "Content-Type": "application/json"}, data="{dias:")
    assert "não é um JSON válido" in _em_portugues(r)
    assert "número do quinhão precisa ser um número inteiro" in _em_portugues(
        api.get("/api/quinhoes/abc", headers=_h(sb, "sofia")))


@pytest.mark.parametrize("bruto", ['{"dias": NaN}', '{"dias": Infinity}'])
def test_nan_e_infinito_recusados(api, bruto):
    sb = _sb(api)
    r = api.post("/api/demo/relogio/avancar", headers={**_h(sb), "Content-Type": "application/json"}, data=bruto)
    _em_portugues(r)


def test_simulador_recusa_valor_infinito_ou_absurdo(api):
    sb = _sb(api)
    r = api.post("/api/motor/simular", headers={**_h(sb), "Content-Type": "application/json"},
                 data='{"jurisdicao_obito":"A","residencia":"B","valor_usd":Infinity}')
    _em_portugues(r)
    _em_portugues(api.post("/api/motor/simular", headers=_h(sb),
                           json={"jurisdicao_obito": "A", "residencia": "B", "valor_usd": 1e300}))


@pytest.mark.parametrize("rota,corpo,persona", [
    ("/api/titular/instrucoes", {"indicacoes": [{"beneficiario": "sofia", "percentual": 50},
                                                {"beneficiario": "pedro", "percentual": 50}],
                                 "guardioes": ["helena", "rui", "beatriz"], "observacao": "x" * 501}, "antonio"),
    ("/api/regras", {"yaml": "a: " + "x" * 25_000}, "ana"),
])
def test_textos_longos_recusados_em_vez_de_cortados(api, rota, corpo, persona):
    sb = _sb(api)
    assert "no máximo" in _em_portugues(api.post(rota, headers=_h(sb, persona), json=corpo))


def test_regra_com_data_impossivel_ou_numero_infinito_nao_quebra(api):
    sb = _sb(api)
    yaml_c = api.get("/api/regras/exemplo-C", headers=_h(sb, "ana")).json()["yaml"]
    ruim = yaml_c.replace("vigente_desde: 2026-01-01", "vigente_desde: 2026-13-45")
    assert ruim != yaml_c
    r = api.post("/api/regras", headers=_h(sb, "ana"), json={"yaml": ruim})
    assert r.status_code == 422 and "data impossível" in r.json()["mensagem"]
    for chave, valor in [("revisao_obrigatoria_acima_usd", "1e400"), ("revisao_obrigatoria_acima_usd", "-1"),
                         ("maioridade", "0"), ("facial_minimo", "0.1")]:
        linhas = [(ln.split(":")[0] + ": " + valor) if ln.strip().startswith(chave + ":") else ln
                  for ln in yaml_c.splitlines()]
        r = api.post("/api/regras", headers=_h(_sb(api), "ana"), json={"yaml": "\n".join(linhas)})
        assert r.status_code == 422, (chave, valor, r.json())


def test_preco_com_fracao_de_centavo_e_nan_recusados(api):
    sb = _sb(api)
    r = api.get("/api/mercado/simulacao?vendedor=sofia&cotas=5&preco_por_cota_usd=nan", headers=_h(sb, "ines"))
    assert r.status_code == 422
    r = api.get("/api/mercado/simulacao?vendedor=sofia&cotas=5&preco_por_cota_usd=9.755", headers=_h(sb, "ines"))
    assert r.status_code == 422 and "2 casas decimais" in r.json()["mensagem"]
