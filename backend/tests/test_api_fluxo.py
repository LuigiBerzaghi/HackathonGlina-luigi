"""A história da Sofia pela API, do jeito que o front vai chamar."""
import re

from fastapi.testclient import TestClient

from app.main import criar_app


def test_jornada_da_sofia_pela_api(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'api.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p=None: {"X-Sandbox": sb, **({"X-Persona": p} if p else {})}  # noqa: E731
    gaveta = lambda p: [{k: v for k, v in d.items() if k != "assinatura_confere"}  # noqa: E731
                        for d in api.get("/api/demo/documentos", headers=h(p)).json()]

    atestado = next(d for d in gaveta("pedro") if d["tipo"] == "atestado_obito" and d["dados"] == {"local": "Aurora", "ficticio": "sim"})
    caso = api.post("/api/eventos", headers=h("pedro"),
                    json={"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]}).json()
    assert caso["estado"] == "AGUARDANDO_CONFIRMACOES"
    for g in ("helena", "rui"):
        api.post(f"/api/casos/{caso['caso_id']}/confirmacoes", headers=h(g))

    msg = api.get("/api/caixa-de-entrada", headers=h("sofia")).json()[0]["corpo"]
    assert "US$" not in msg and "cotas" not in msg          # mensagem discreta
    codigo = re.search(r"código (\S+)", msg).group(1)
    qid = api.post("/api/acesso", headers=h("sofia"), json={"codigo": codigo}).json()["quinhao_id"]

    docs = {d["tipo"]: d for d in gaveta("sofia")}
    r = api.post(f"/api/quinhoes/{qid}/identidade", headers=h("sofia"),
                 json={"documento": docs["identidade"], "placar_facial_simulado": 0.96,
                       "outros_documentos": [docs["vinculo"]]})
    assert r.json()["estado"] == "PEDE_DOCUMENTOS"
    q = api.get(f"/api/quinhoes/{qid}", headers=h("sofia")).json()
    assert q["parecer"]["resultado"] == "PEDE_DOCUMENTOS" and "residência fiscal" in q["parecer"]["explicacao"]

    api.post(f"/api/quinhoes/{qid}/documentos", headers=h("sofia"), json={"documento": docs["residencia_fiscal"]})
    fila = api.get("/api/analista/fila", headers=h("ana")).json()
    assert fila["revisoes"][0]["pode_dispensar"] is False
    api.post(f"/api/quinhoes/{qid}/revisao", headers=h("ana"), json={"decisao": "concluir", "justificativa": "ok"})

    sim = {s["saida"]: s for s in api.get(f"/api/quinhoes/{qid}/simulacao", headers=h("sofia")).json()}
    assert sim["resgate"]["liquido_usd"] == 28490.0
    api.post(f"/api/quinhoes/{qid}/escolha", headers=h("sofia"), json={"saida": "portabilidade_custodiante"})

    bloqueio = api.post(f"/api/quinhoes/{qid}/executar", headers=h("eduardo") | {"Idempotency-Key": "a"})
    assert bloqueio.status_code == 422 and "prazo_vencido" in bloqueio.json()["pendentes"]

    api.post("/api/demo/relogio/avancar", headers=h(), json={"dias": 31})
    ok = api.post(f"/api/quinhoes/{qid}/executar", headers=h("eduardo") | {"Idempotency-Key": "b"})
    assert ok.status_code == 200 and ok.json()["tipo"] == "portabilidade_custodiante"
    de_novo = api.post(f"/api/quinhoes/{qid}/executar", headers=h("eduardo") | {"Idempotency-Key": "c"})
    assert de_novo.status_code == 409

    assert api.get("/api/auditoria/verificar", headers=h()).json()["integra"] is True
    inv = api.get("/api/auditoria/invariantes", headers=h()).json()
    assert inv["ok"] is True, inv["violacoes"]
    api.post("/api/demo/simular-adulteracao", headers=h())
    assert api.get("/api/auditoria/verificar", headers=h()).json()["integra"] is False


def test_jurisdicao_C_ao_vivo(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'api.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p=None: {"X-Sandbox": sb, **({"X-Persona": p} if p else {})}  # noqa: E731
    corpo = {"jurisdicao_obito": "A", "residencia": "C", "valor_usd": 30000}
    assert api.post("/api/motor/simular", headers=h(), json=corpo).status_code == 422
    yaml_c = api.get("/api/regras/exemplo-C").json()["yaml"]
    assert api.post("/api/regras", headers=h("ana"), json={"yaml": yaml_c}).status_code == 200
    r = api.post("/api/motor/simular", headers=h(), json=corpo).json()
    assert r["confirmacoes"] == {"necessarias": 3, "fontes": ["C"]}
    assert r["revisao"]["valor"] == "obrigatoria" and r["prazo_contestacao_dias"]["valor"] == 45
    assert "C" in [x["jurisdicao"] for x in api.get("/api/regras", headers=h()).json()]
