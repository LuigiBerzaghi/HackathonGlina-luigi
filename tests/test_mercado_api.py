"""O mercado secundário pela API, do jeito que o front vai chamar: a venda do quinhão da Sofia."""
from tests.cliente import TestClient

from app.main import criar_app
from app.servicos import seeds


def _api(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'mercado.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p=None: {"X-Sandbox": sb, **({"X-Persona": p} if p else {})}  # noqa: E731
    return api, h


def _sofia_aprovada(api, h):
    caso = api.post("/api/eventos", headers=h("pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A",
        "documentos": [seeds.documento("pedro", "atestado_obito")]}).json()
    for g in ("helena", "rui"):
        api.post(f"/api/casos/{caso['caso_id']}/confirmacoes", headers=h(g))
    qid = next(q["id"] for q in api.get(f"/api/casos/{caso['caso_id']}", headers=h("ana")).json()["quinhoes"]
               if q["beneficiario"] == "sofia")
    api.post(f"/api/quinhoes/{qid}/identidade", headers=h("sofia"), json={
        "documento": seeds.documento("sofia", "identidade"), "placar_facial_simulado": 0.95,
        "outros_documentos": [seeds.documento("sofia", "vinculo"), seeds.documento("sofia", "residencia_fiscal")]})
    api.post(f"/api/quinhoes/{qid}/revisao", headers=h("ana"), json={"decisao": "concluir", "justificativa": "ok"})
    return qid


def test_venda_do_quinhao_pela_api(tmp_path):
    api, h = _api(tmp_path)
    pessoas = {p["chave"]: p for p in api.get("/api/demo/personas", headers=h()).json()}
    assert pessoas["sofia"]["carteira"]["aprovada"] is False and pessoas["otto"]["carteira"]["aprovada"] is False
    assert pessoas["ines"]["carteira"]["aprovada"] is True and pessoas["eduardo"]["carteira"] is None
    lista = api.get("/api/mercado/carteiras", headers=h()).json()
    assert all(set(x) == {"endereco", "aprovada"} for x in lista)  # só o que iria para a rede

    qid = _sofia_aprovada(api, h)
    sofia = {p["chave"]: p for p in api.get("/api/demo/personas", headers=h()).json()}["sofia"]["carteira"]
    assert sofia["aprovada"] is True, "a verificação de identidade põe a carteira na lista"

    sim = {s["saida"]: s for s in api.get(f"/api/quinhoes/{qid}/simulacao", headers=h("sofia")).json()}
    assert sim["venda_secundario"]["liquido_usd"] == 28947.5 and sim["venda_secundario"]["piso_usd"] == 9.5
    assert api.post(f"/api/quinhoes/{qid}/escolha", headers=h("sofia"),
                    json={"saida": "venda_secundario"}).status_code == 200
    oferta = api.get(f"/api/quinhoes/{qid}", headers=h("sofia")).json()["oferta_no_mercado"]
    assert oferta["sucessao"] and oferta["quantidade"] == 3000 and oferta["faixa"]["referencia_usd"] == 9.75

    r = api.post(f"/api/mercado/ofertas/{oferta['id']}/propostas", headers=h("otto"),
                 json={"preco_por_cota_usd": 9.75})
    assert r.status_code == 422
    erro = r.json()
    assert erro["erro"] == "regra_violada" and erro["codigo_bloqueio"] == 2
    assert erro["regra"] == "mercado:destinatario_nao_aprovado" and "Próximo passo" in erro["mensagem"]
    r = api.post(f"/api/mercado/ofertas/{oferta['id']}/propostas", headers=h("ines"),
                 json={"preco_por_cota_usd": 9.49})
    assert r.status_code == 422 and r.json()["codigo_bloqueio"] == 20 and r.json()["faixa"]["piso_usd"] == 9.5
    r = api.post(f"/api/mercado/ofertas/{oferta['id']}/propostas", headers=h("ines"),
                 json={"preco_por_cota_usd": 9.75})
    assert r.status_code == 200
    pid = r.json()["proposta_id"]
    assert api.post(f"/api/mercado/propostas/{pid}/aceite", headers=h("sofia")).status_code == 200
    assert api.post(f"/api/mercado/propostas/{pid}/liquidacao", headers=h("ines")).json()["codigo_bloqueio"] == 28

    api.post("/api/demo/relogio/avancar", headers=h(), json={"dias": 31})
    ex = api.post(f"/api/quinhoes/{qid}/executar", headers=h("eduardo") | {"Idempotency-Key": "v1"})
    assert ex.status_code == 200, ex.json()
    assert ex.json()["detalhes"]["liquido_usd"] == 28947.5

    minha = api.get("/api/mercado/minha-carteira", headers=h("sofia")).json()
    assert minha["dolares_usd"] == 28947.5 and minha["cotas"] == 0
    ines = api.get("/api/mercado/minha-carteira", headers=h("ines")).json()
    assert ines["cotas"] == 5000 and ines["carencia"]["meses_de_carencia_restantes"] == 14

    hist = api.get(f"/api/mercado/ofertas/{oferta['id']}", headers=h()).json()["historico"]
    assert [x["estado"] for x in hist] == ["LIQUIDADA"]
    trilha = api.get("/api/auditoria", headers=h("auditoria")).json()
    acoes = [e["acao"] for e in trilha]
    assert {"aprovar_carteira", "bloquear_carteira", "ofertar", "propor", "aceitar_proposta", "mover_cota",
            "mover_usd", "recusado:propor"} <= set(acoes)
    inv = api.get("/api/auditoria/invariantes", headers=h()).json()
    assert inv["ok"] is True, inv["violacoes"]
    assert len(inv["invariantes"]) == 12


def test_consultas_do_mercado(tmp_path):
    api, h = _api(tmp_path)
    pessoas = {p["chave"]: p["carteira"] for p in api.get("/api/demo/personas", headers=h()).json()}
    v = api.post("/api/mercado/verificar", headers=h(), json={
        "de": pessoas["ines"]["endereco"], "para": pessoas["otto"]["endereco"], "cotas": 10}).json()
    assert v == {"permitida": False, "codigo": 2, "nome": "destinatario_nao_aprovado",
                 "motivo": v["motivo"]} and "lista de aprovados" in v["motivo"]
    sim = api.get("/api/mercado/simulacao", headers=h(), params={
        "vendedor": pessoas["antonio"]["endereco"], "cotas": 3000}).json()
    assert sim["preco_por_cota_usd"] == 9.75 and sim["liquido_venda_usd"] == 28947.5
    assert sim["resgate_hoje_usd"] == 28490.0 and sim["venda_menos_resgate_usd"] == 457.5
    assert sim["estrutura_recebe_usd"] == 302.5
    codigos = api.get("/api/mercado/codigos").json()
    assert len(codigos) == 20 and codigos[0]["codigo"] == 1
    painel = api.get("/api/mercado", headers=h()).json()
    assert painel["parametros"]["spread_percentual"] == 1.0 and painel["total_cotas"] == 100_000


def test_transferencia_direta_e_gestao_da_lista_pela_api(tmp_path):
    api, h = _api(tmp_path)
    pessoas = {p["chave"]: p["carteira"] for p in api.get("/api/demo/personas", headers=h()).json()}
    otto = pessoas["otto"]["endereco"]
    r = api.post("/api/mercado/transferencias", headers=h("ines"), json={"para": otto, "cotas": 10})
    assert r.status_code == 422 and r.json()["codigo_bloqueio"] == 2
    assert api.post(f"/api/mercado/carteiras/{otto}/aprovacao", headers=h("eduardo"),
                    json={"aprovada": True, "motivo": "cadastro_concluido"}).status_code == 403
    assert api.post(f"/api/mercado/carteiras/{otto}/aprovacao", headers=h("ana"),
                    json={"aprovada": True, "motivo": "cadastro_concluido"}).json()["aprovada"] is True
    r = api.post("/api/mercado/transferencias", headers=h("ines"), json={"para": otto, "cotas": 10})
    assert r.status_code == 200 and r.json()["cotas"] == 10
    r = api.post("/api/mercado/transferencias", headers=h("otto"), json={"para": pessoas["ines"]["endereco"],
                                                                         "cotas": 10})
    assert r.status_code == 422 and r.json()["codigo_bloqueio"] == 5
    assert r.json()["mensagem"].startswith("Faltam 30 dias")
