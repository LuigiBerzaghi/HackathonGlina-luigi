"""O que a API entrega para o front (P2) não precisar contornar nada.

- /meus-casos também para as partes interessadas (Chiara contesta pelo portal), com pode_contestar e prazo;
- /titular/sucessao com o caso ativo e pode_provar_vida (o "Estou bem" do alarme falso);
- /demo/personas com o papel de cada um na história e a tela inicial;
- /demo/rotulos com nomes em português para tudo o que a API devolve como código;
- condições do executor com nome legível e data em Brasília; impasse com confirmacoes_feitas;
- mercado com ofertas_abertas e "cotas" nas ofertas; código de acesso sem hífen.
"""
import re
from pathlib import Path

import pytest

from app.dominio import estados, rotulos
from app.main import criar_app
from app.servicos import seeds
from tests.cliente import TestClient

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture()
def api(tmp_path):
    return TestClient(criar_app(f"sqlite:///{tmp_path / 'front.db'}"))


def _tour(api, jornada, ate):
    """Leva um sandbox novo até o passo `ate` da jornada (pelo tour do próprio servidor). Devolve (sb, variáveis)."""
    r = api.post(f"/api/demo/roteiro/{jornada}/passos/1").json()
    sb = r["sandbox"]
    for n in range(2, ate + 1):
        r = api.post(f"/api/demo/roteiro/{jornada}/passos/{n}", headers={"X-Sandbox": sb}).json()
        assert r["confere"], (n, r["divergencias"])
    return sb, r["variaveis"]


def _h(sb, persona=None):
    return {"X-Sandbox": sb, **({"X-Persona": persona} if persona else {})}


# ------------------------------------------------------------------ 1. meus casos e contestação
def test_chiara_ve_o_caso_e_pode_contestar_pelo_portal(api):
    sb, v = _tour(api, "moretti", 4)  # Carlos comunicou, Paolo e Elena confirmaram: partilha aberta
    casos = api.get("/api/meus-casos", headers=_h(sb, "chiara")).json()
    assert [c["id"] for c in casos] == [v["caso_id"]]
    c = casos[0]
    assert c["minha_relacao"] == ["parte"] and c["sou_parte"] is True and c["pode_contestar"] is True
    assert c["prazo_contestacao"]["aberto"] is True
    assert c["contestacao_alcance"]["valor"] == "caso"
    # quem é só guardião acompanha, mas não contesta
    elena = api.get(f"/api/casos/{v['caso_id']}", headers=_h(sb, "elena")).json()
    assert elena["minha_relacao"] == ["guardiao"] and elena["pode_contestar"] is False
    # Joana saiu da lista de guardiões na versão 3 e nunca foi beneficiária: não vê o caso Moretti
    assert api.get("/api/meus-casos", headers=_h(sb, "joana")).json() == []
    # o flag concorda com a rota de contestação
    r = api.post(f"/api/casos/{v['caso_id']}/contestacoes", headers=_h(sb, "chiara"), json={"motivo": "Discordo"})
    assert r.status_code == 200
    depois = api.get(f"/api/casos/{v['caso_id']}", headers=_h(sb, "chiara")).json()
    assert depois["estado"] == "SUSPENSO" and depois["pode_contestar"] is False


def test_prazo_de_contestacao_vem_formatado_e_fecha_no_fim(api):
    sb, v = _tour(api, "moretti", 10)  # Ana revisou o quinhão do Luca: prazo de 30 dias aberto
    c = api.get(f"/api/casos/{v['caso_id']}", headers=_h(sb, "chiara")).json()
    prazo = c["prazo_contestacao"]
    assert prazo["ate"] and re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2} \(Brasília\)", prazo["ate_brasilia"])
    assert c["pode_contestar"] is True
    api.post("/api/demo/relogio/avancar", headers=_h(sb), json={"dias": 31})
    # quinhão do Luca passou do prazo; o da Chiara (versão 2: 30%) segue sem identidade, logo sem prazo próprio
    c2 = api.get(f"/api/casos/{v['caso_id']}", headers=_h(sb, "chiara")).json()
    tentativa = api.post(f"/api/casos/{v['caso_id']}/contestacoes", headers=_h(sb, "chiara"), json={"motivo": "x"})
    assert c2["pode_contestar"] is (tentativa.status_code == 200)


def test_sofia_e_pedro_tambem_acompanham_o_caso_do_pai(api):
    sb, v = _tour(api, "sofia", 5)
    for p in ("sofia", "pedro"):
        casos = api.get("/api/meus-casos", headers=_h(sb, p)).json()
        assert [c["id"] for c in casos] == [v["caso_id"]]
    assert "comunicante" in api.get("/api/meus-casos", headers=_h(sb, "pedro")).json()[0]["minha_relacao"]
    assert api.get("/api/meus-casos", headers=_h(sb, "ines")).json() == []


# ------------------------------------------------------------------ 3. titular: "Estou bem"
def test_titular_ve_o_caso_ativo_e_pode_provar_vida_no_alarme_falso(api):
    sb, v = _tour(api, "extras", 6)  # Beatriz e Rui discordaram: caso em análise humana, sem alerta aberto
    t = api.get("/api/titular/sucessao", headers=_h(sb, "antonio")).json()
    assert t["alerta_prova_de_vida"] is False
    assert t["caso_ativo"]["id"] == v["caso_id"] and t["caso_ativo"]["estado"] == "ANALISE_HUMANA"
    assert t["caso_ativo"]["protocolo"].startswith("SUC-")
    assert t["pode_provar_vida"] is True and t["prova_de_vida_motivo"] == "caso_aberto"
    r = api.post("/api/titular/prova-de-vida", headers=_h(sb, "antonio")).json()
    assert r["caso_revogado"] == v["caso_id"]
    t2 = api.get("/api/titular/sucessao", headers=_h(sb, "antonio")).json()
    assert t2["caso_ativo"] is None and t2["pode_provar_vida"] is False and t2["prova_de_vida_motivo"] is None


def test_alerta_de_inatividade_tambem_liga_o_botao(api):
    sb, _ = _tour(api, "extras", 2)  # verificar-inatividade: António 95 dias sem acessar
    t = api.get("/api/titular/sucessao", headers=_h(sb, "antonio")).json()
    assert t["pode_provar_vida"] is True and t["prova_de_vida_motivo"] == "alerta_inatividade"
    g = api.get("/api/titular/sucessao", headers=_h(sb, "giulia")).json()
    assert g["pode_provar_vida"] is False and g["caso_ativo"] is None


def test_depois_da_execucao_o_botao_some_e_a_api_recusa(api):
    sb, _ = _tour(api, "sofia", 23)  # a venda da Sofia foi executada
    t = api.get("/api/titular/sucessao", headers=_h(sb, "antonio")).json()
    assert t["caso_ativo"] is not None and t["pode_provar_vida"] is False
    r = api.post("/api/titular/prova-de-vida", headers=_h(sb, "antonio"))
    assert r.status_code == 422 and r.json()["regra"] == "revogacao_apos_execucao"


# ------------------------------------------------------------------ 4. personas
def test_personas_trazem_papel_e_tela_inicial(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    personas = api.get("/api/demo/personas", headers=_h(sb)).json()
    assert {p["chave"] for p in personas} == {p[0] for p in seeds.PESSOAS} == set(rotulos.PERSONAS)
    for p in personas:
        assert p["papel"] and p["tela_inicial"] in rotulos.TELAS, p
    por = {p["chave"]: p for p in personas}
    assert por["marco"]["papel"] == "Representante legal do Luca" and por["marco"]["tela_inicial"] == "access"
    assert por["ana"]["tela_inicial"] == "analyst" and por["auditoria"]["tela_inicial"] == "audit"


def test_perfis_atuais_isolados_no_sandbox(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    def perfis():
        return {p["chave"]: p for p in api.get("/api/demo/personas?incluir_perfis=true", headers=_h(sb)).json()}
    pessoas = perfis()
    assert pessoas["antonio"]["titular"] and pessoas["helena"]["guardiao"]
    assert not pessoas["pedro"]["titular"] and not pessoas["pedro"]["guardiao"]
    assert not pessoas["joana"]["guardiao"]
    assert "titular" not in api.get("/api/demo/personas", headers=_h(sb)).json()[0]
    assert api.post("/api/titular/instrucoes/revogar", headers=_h(sb, "antonio")).status_code == 200
    assert not perfis()["helena"]["guardiao"]


# ------------------------------------------------------------------ 5. rótulos
def test_rotulos_cobrem_todos_os_estados_e_acoes(api):
    r = api.get("/api/demo/rotulos").json()
    for maquina, tabela in estados.MAQUINAS.items():
        nomes = {e for (e, _a) in tabela} | {d for ds in tabela.values() for d in ds}
        assert nomes <= set(r["estados"][maquina]), (maquina, nomes - set(r["estados"][maquina]))
        acoes = {a for (_e, a) in tabela}
        assert acoes <= set(r["acoes"]), (maquina, acoes - set(r["acoes"]))
    # toda ação gravada direto na trilha (auditoria.registrar) e toda ação pedida à API (recusado:<acao>)
    fonte = "\n".join(p.read_text(encoding="utf-8") for p in (RAIZ / "app").rglob("*.py"))
    registradas = set(re.findall(r'acao="([a-z_]+)"', fonte)) | {"mover_cota", "mover_usd"}
    assert registradas <= set(r["acoes"]), registradas - set(r["acoes"])
    pedidas = set(re.findall(r'_acao\(request, \w+, \w+, "([a-z_]+)"', fonte))
    assert pedidas <= set(r["acoes_da_api"]), pedidas - set(r["acoes_da_api"])


def test_rotulos_de_documentos_saidas_e_condicoes(api):
    r = api.get("/api/demo/rotulos").json()
    tipos = {d["tipo"] for p in seeds.PESSOAS for d in seeds.biblioteca(p[0])}
    assert tipos <= set(r["documentos"])
    assert {"portabilidade_propria", "portabilidade_custodiante", "resgate", "venda_secundario",
            "custodia_menor"} == set(r["saidas"])
    assert rotulos.acao("recusado:confirmar_evento") == "Tentativa recusada: confirmar o evento"
    assert rotulos.acao("usar_codigo") == "Código de acesso usado"


def test_toda_acao_da_trilha_de_uma_jornada_tem_rotulo(api):
    sb, _ = _tour(api, "sofia", 24)  # inclui uma recusa (Helena repetindo) e um 409 (duplo clique)
    trilha = api.get("/api/auditoria", headers=_h(sb, "auditoria")).json()
    sem = {e["acao"] for e in trilha if rotulos.acao(e["acao"]) == e["acao"].replace("_", " ")}
    assert not sem, sem


# ------------------------------------------------------------------ 6 e 7. executor, analista e mercado
def test_condicoes_do_executor_com_nome_e_data_em_brasilia(api):
    sb, _ = _tour(api, "sofia", 20)  # Sofia aceitou a proposta; prazo ainda correndo
    fila = api.get("/api/executor/fila", headers=_h(sb, "eduardo")).json()
    conds = {c["condicao"]: c for c in fila[0]["condicoes"]}
    assert set(conds) == set(rotulos.CONDICOES)
    assert all(c["nome"] == rotulos.CONDICOES[k] for k, c in conds.items())
    prazo = conds["prazo_vencido"]
    assert re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2} \(Brasília\)", prazo["detalhe"]) and "T" not in prazo["detalhe"]
    assert prazo["prazo_fim"] and prazo["ok"] is False


def test_impasse_traz_confirmacoes_feitas(api):
    sb, v = _tour(api, "extras", 6)
    fila = api.get("/api/analista/fila", headers=_h(sb, "ana")).json()
    imp = fila["impasses"][0]
    assert imp["caso_id"] == v["caso_id"] and imp["confirmacoes_feitas"] == 0 and imp["recusas"] == 2
    assert imp["necessarias"] == 2


def test_mercado_conta_ofertas_abertas_e_traz_cotas(api):
    sb, _ = _tour(api, "sofia", 15)  # Sofia escolheu vender: uma oferta aberta
    m = api.get("/api/mercado", headers=_h(sb)).json()
    assert m["ofertas_abertas"] == 1 and m["ofertas"][0]["cotas"] == m["ofertas"][0]["quantidade"] == 3000
    sb, _ = _tour(api, "sofia", 23)  # venda liquidada
    m = api.get("/api/mercado", headers=_h(sb)).json()
    assert m["ofertas_abertas"] == 0 and m["ofertas"][0]["estado"] == "LIQUIDADA"


# ------------------------------------------------------------------ 8. código de acesso
@pytest.mark.parametrize("como", ["minusculas_sem_hifen", "com_espacos", "original"])
def test_codigo_aceita_sem_hifen_e_minusculas(api, como):
    sb, v = _tour(api, "sofia", 6)
    codigo = v["codigo"]  # formato XX-XXXX
    digitado = {"minusculas_sem_hifen": codigo.replace("-", "").lower(),
                "com_espacos": f" {codigo[:2]} {codigo[3:]} ", "original": codigo}[como]
    r = api.post("/api/acesso", headers=_h(sb, "sofia"), json={"codigo": digitado})
    assert r.status_code == 200, r.text


def test_codigo_errado_continua_404(api):
    sb, v = _tour(api, "sofia", 6)
    r = api.post("/api/acesso", headers=_h(sb, "sofia"), json={"codigo": "zz9999"})
    assert r.status_code == 404


def test_alerta_antigo_com_caso_executado_nao_mostra_o_botao(api):
    """Alerta aberto antes do evento + quinhão já executado: a API recusa a prova de vida, então o flag é falso."""
    sb, v = _tour(api, "sofia", 2)  # Pedro comunicou o falecimento
    from app.models import AlertaProvaDeVida, Pessoa
    from app.db import transacao
    from app.servicos.relogio import agora_real
    from sqlalchemy import select
    with transacao(api.app.state.fabrica) as s:  # um alerta de inatividade que ficou aberto de antes
        antonio = s.scalars(select(Pessoa).where(Pessoa.sandbox_id == sb, Pessoa.chave == "antonio")).one()
        s.add(AlertaProvaDeVida(sandbox_id=sb, titular_id=antonio.id, aberto_em=agora_real()))
    for n in range(3, 24):  # segue a jornada até a execução da venda
        r = api.post(f"/api/demo/roteiro/sofia/passos/{n}", headers={"X-Sandbox": sb}).json()
        assert r["confere"], (n, r["divergencias"])
    t = api.get("/api/titular/sucessao", headers=_h(sb, "antonio")).json()
    assert t["alerta_prova_de_vida"] is True and t["pode_provar_vida"] is False and t["prova_de_vida_motivo"] is None
    assert api.post("/api/titular/prova-de-vida", headers=_h(sb, "antonio")).status_code == 422

def test_fila_analista_exibe_historico_sem_recado_privado(api):
    sb, v = _tour(api, "moretti", 4)
    r = api.post(f"/api/casos/{v['caso_id']}/contestacoes", headers=_h(sb, "chiara"),
                 json={"motivo": "Discordo da versão"})
    assert r.status_code == 200
    fila = api.get("/api/analista/fila", headers=_h(sb, "ana")).json()
    item = fila["contestacoes"][0]
    assert item["protocolo"] and item["titular"]
    assert len(item["versoes"]) >= 2
    assert sum(v["congelada"] for v in item["versoes"]) == 1
    assert all("observacao" not in i for v in item["versoes"] for i in v["indicacoes"])
    assert api.get("/api/analista/fila", headers=_h(sb, "chiara")).status_code == 403
