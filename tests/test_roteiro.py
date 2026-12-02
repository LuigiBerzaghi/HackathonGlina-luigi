"""O roteiro da demo (GET /api/demo/roteiro) é executado passo a passo pela API.
Se alguma rota, corpo ou resultado esperado mudar, este teste quebra: o tour nunca fica velho."""
import re

import pytest

from app.dominio import rotulos
from app.main import criar_app
from tests.cliente import TestClient

_VAR = re.compile(r"\{(\w+)\}")


def _substituir(valor, vars_):
    if isinstance(valor, str):
        inteiro = _VAR.fullmatch(valor)
        if inteiro:
            return vars_[inteiro.group(1)]
        return _VAR.sub(lambda m: str(vars_[m.group(1)]), valor)
    if isinstance(valor, list):
        return [_substituir(v, vars_) for v in valor]
    if isinstance(valor, dict):
        return {k: _substituir(v, vars_) for k, v in valor.items()}
    return valor


def _pegar(dado, caminho):
    for parte in caminho.split("."):
        dado = dado[int(parte)] if isinstance(dado, list) else dado[parte]
    return dado


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    return TestClient(criar_app(f"sqlite:///{tmp_path_factory.mktemp('rot') / 'roteiro.db'}"))


def test_roteiro_tem_as_jornadas_pedidas(api):
    r = api.get("/api/demo/roteiro").json()
    ids = [j["id"] for j in r["jornadas"]]
    assert ids[:2] == ["sofia", "moretti"] and "FICTÍCIO" in r["aviso"]
    for j in r["jornadas"]:
        for p in j["passos"]:
            assert {"n", "persona", "persona_nome", "metodo", "rota", "corpo", "espera", "descricao", "tela"} <= set(p)
            assert p["tela"] in rotulos.TELAS, (j["id"], p["n"], p["tela"])


@pytest.mark.parametrize("jornada", ["sofia", "moretti", "extras"])
def test_cada_passo_do_roteiro_funciona_de_verdade(api, jornada):
    j = next(x for x in api.get("/api/demo/roteiro").json()["jornadas"] if x["id"] == jornada)
    vars_ = {}
    for p in j["passos"]:
        cab = {"X-Sandbox": vars_["sandbox"]} if "sandbox" in vars_ else {}
        if p["persona"]:
            cab["X-Persona"] = p["persona"]
        cab |= _substituir(p["cabecalhos"], vars_)
        kw = {"headers": cab}
        if p["corpo"] is not None:
            kw["json"] = _substituir(p["corpo"], vars_)
        r = api.request(p["metodo"], _substituir(p["rota"], vars_), **kw)
        onde = f"{jornada} passo {p['n']} ({p['descricao']})"
        assert r.status_code == p["espera"]["status"], f"{onde}: {r.status_code} {r.text[:300]}"
        corpo = r.json()
        for caminho, esperado in p["espera"]["campos"].items():
            assert _pegar(corpo, caminho) == _substituir(esperado, vars_), f"{onde}: {caminho}"
        for nome, regra in p["guardar"].items():
            valor = _pegar(corpo, regra["caminho"])
            if "regex" in regra:
                valor = re.search(regra["regex"], valor).group(1)
            vars_[nome] = valor
