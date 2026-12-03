"""Matriz de permissões pela API (OWASP Authorization Cheat Sheet):
para cada rota, uma persona que PODE (não recebe 403) e personas que NÃO podem (recebem 403).
A checagem é sempre no servidor, a partir da persona — o front não decide nada."""
import pytest
from tests.cliente import TestClient

from app.main import criar_app
from app.servicos import seeds


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    caminho = tmp_path_factory.mktemp("api") / "api.db"
    cliente = TestClient(criar_app(f"sqlite:///{caminho}"))
    sb = cliente.post("/api/demo/sandbox").json()["sandbox"]

    def h(persona=None):
        cab = {"X-Sandbox": sb}
        if persona:
            cab["X-Persona"] = persona
        return cab

    atestado = seeds.documento("pedro", "atestado_obito")
    caso = cliente.post("/api/eventos", headers=h("pedro"),
                        json={"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]}).json()
    cid = caso["caso_id"]
    cliente.post(f"/api/casos/{cid}/confirmacoes", headers=h("rui"))
    # segundo sandbox já em partilha, para as rotas de quinhão
    sb2 = cliente.post("/api/demo/sandbox").json()["sandbox"]
    h2 = lambda p=None: {"X-Sandbox": sb2, **({"X-Persona": p} if p else {})}  # noqa: E731
    c2 = cliente.post("/api/eventos", headers=h2("pedro"),
                      json={"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]}).json()["caso_id"]
    for g in ("helena", "rui"):
        cliente.post(f"/api/casos/{c2}/confirmacoes", headers=h2(g))
    quinhoes = {q["beneficiario"]: q["id"] for q in
                cliente.get(f"/api/casos/{c2}", headers=h2("ana")).json()["quinhoes"]}
    return {"c": cliente, "h": h, "h2": h2, "cid": cid, "c2": c2, "q": quinhoes}


IDENT = {"documento": seeds.documento("sofia", "identidade"), "placar_facial_simulado": 0.95}

# (método, rota, usa_sandbox_2, corpo, quem_pode, quem_nao_pode)
MATRIZ = [
    ("post", "/api/titular/instrucoes", False,
     {"indicacoes": [{"beneficiario": "pedro", "percentual": 100}], "guardioes": ["helena", "rui", "beatriz"]},
     "giulia", ["sofia", "ana", "eduardo"]),
    ("post", "/api/titular/prova-de-vida", True, None, "giulia", ["pedro", "ana"]),
    ("post", "/api/titular/instrucoes/revogar", True, None, "giulia", ["sofia", "pedro", "ana", "eduardo"]),
    ("get", "/api/titular/sucessao", False, None, "antonio", ["sofia", "ana"]),
    ("post", "/api/casos/{cid}/confirmacoes", False, None, "helena", ["sofia", "ana", "joana"]),
    ("get", "/api/casos", False, None, "ana", ["sofia", "antonio"]),
    ("get", "/api/quinhoes/{sofia}", True, None, "sofia", ["pedro", "chiara", "helena"]),
    ("post", "/api/quinhoes/{sofia}/identidade", True, IDENT, "sofia", ["pedro", "ana", "eduardo"]),
    ("post", "/api/quinhoes/{pedro}/revisao", True, {"decisao": "concluir", "justificativa": "ok"},
     "ana", ["sofia", "pedro", "eduardo"]),
    ("post", "/api/quinhoes/{pedro}/executar", True, None, "eduardo", ["ana", "pedro", "carlos"]),
    ("get", "/api/analista/fila", True, None, "ana", ["sofia", "eduardo"]),
    ("get", "/api/executor/fila", True, None, "eduardo", ["ana", "sofia"]),
    ("get", "/api/auditoria", True, None, "auditoria", ["sofia", "antonio"]),
    ("post", "/api/regras", True, {"yaml": "jurisdicao: Z\n"}, "ana", ["eduardo", "sofia"]),
]


def _chamar(api, metodo, rota, sb2, corpo, persona):
    rota = rota.format(cid=api["c2"] if sb2 else api["cid"], **api["q"])
    cab = (api["h2"] if sb2 else api["h"])(persona)
    if metodo == "post" and rota.endswith("/executar"):
        cab["Idempotency-Key"] = f"perm-{persona}"
    return getattr(api["c"], metodo)(rota, headers=cab, **({"json": corpo} if corpo is not None else {}))


@pytest.mark.parametrize("metodo,rota,sb2,corpo,pode,nao_pode", MATRIZ, ids=[m[1] for m in MATRIZ])
def test_matriz_de_permissoes(api, metodo, rota, sb2, corpo, pode, nao_pode):
    for persona in nao_pode:
        r = _chamar(api, metodo, rota, sb2, corpo, persona)
        assert r.status_code == 403, f"{persona} deveria ser barrado em {rota}: {r.status_code} {r.text}"
    r = _chamar(api, metodo, rota, sb2, corpo, pode)
    assert r.status_code != 403, f"{pode} deveria poder em {rota}: {r.text}"


def test_sandbox_alheio_nao_vaza(api):
    """Um quinhão de outro sandbox simplesmente não existe para você."""
    r = api["c"].get(f"/api/quinhoes/{api['q']['sofia']}", headers=api["h"]("sofia"))
    assert r.status_code in (403, 404)


def test_antes_da_identidade_nada_de_patrimonio(api):
    r = api["c"].get(f"/api/quinhoes/{api['q']['pedro']}", headers=api["h2"]("pedro")).json()
    assert "valor_usd" not in r and "cotas" not in r and "aviso" in r


def test_pagina_publica_nunca_confirma(api):
    r = api["c"].post("/api/publico/sou-beneficiario", json={"nome": "Sofia Almeida", "data_nascimento": "1992-05-20"})
    r2 = api["c"].post("/api/publico/sou-beneficiario", json={"nome": "Fulano de Tal", "data_nascimento": "2000-01-01"})
    assert r.json() == r2.json()
