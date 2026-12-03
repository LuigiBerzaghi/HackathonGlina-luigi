"""Correções pedidas na revisão do front (claude/09-revisao-front-v2.md) e na auditoria técnica de 02/12.

- o tour só avança quando o passo confere com o roteiro; a trava de um passo lento não vence enquanto ele roda;
- textos da API sem código cru (REVOGADO, EM_PARTILHA, APROVA, venda_secundario) e números no formato BR;
- o recibo da execução usa o preço ACEITO; o parecer da Sofia lista a venda entre as opções;
- a fila do executor mostra o quinhão do caso suspenso; a analista vê o parecer e o histórico v1 × v2;
- POST /regras com YAML que não é mapa dá 422 amigável; contato público valida nome e data;
- a auditoria informa o total da trilha depois da quebra; a limpeza de sandboxes vencidos roda sozinha.
Tudo é FICTÍCIO.
"""
import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db import transacao
from app.main import _limpeza_periodica, criar_app
from app.models import Sandbox, TourProgresso
from app.servicos import tour
from app.servicos.relogio import agora_real
from tests.cliente import TestClient


@pytest.fixture()
def app(tmp_path):
    return criar_app(f"sqlite:///{tmp_path / 'revisao.db'}")


@pytest.fixture()
def api(app):
    return TestClient(app)


def _h(sb, persona=None):
    return {"X-Sandbox": sb, **({"X-Persona": persona} if persona else {})}


def _tour(api, jornada, ate):
    r = api.post(f"/api/demo/roteiro/{jornada}/passos/1").json()
    sb = r["sandbox"]
    for n in range(2, ate + 1):
        r = api.post(f"/api/demo/roteiro/{jornada}/passos/{n}", headers={"X-Sandbox": sb}).json()
        assert r["confere"], (n, r["divergencias"])
    return sb, r["variaveis"]


# ------------------------------------------------------------------ tour: só avança quando confere
def test_passo_que_nao_confere_nao_avanca_a_jornada(api):
    sb, v = _tour(api, "sofia", 2)  # caso comunicado; o passo 3 é a Helena confirmando (espera 200)
    # alguém (fora do tour) já fez a Helena confirmar: o passo 3 vai receber 422 em vez de 200
    assert api.post(f"/api/casos/{v['caso_id']}/confirmacoes", headers=_h(sb, "helena")).status_code == 200
    r = api.post("/api/demo/roteiro/sofia/passos/3", headers={"X-Sandbox": sb}).json()
    assert r["confere"] is False and r["avancou"] is False and r["divergencias"]
    assert r["proximo"] == 3 and r["concluida"] is False
    prog = api.get("/api/demo/roteiro/sofia/progresso", headers={"X-Sandbox": sb}).json()
    assert prog["proximo"] == 3                      # a jornada ficou parada no passo que divergiu
    assert prog["parada_em"]["n"] == 3 and prog["parada_em"]["confere"] is False
    assert api.post("/api/demo/roteiro/sofia/passos/3", headers={"X-Sandbox": sb}).status_code == 409
    # o passo 4 não pode ser executado "por cima" de um passo que não deu certo
    assert api.post("/api/demo/roteiro/sofia/passos/4", headers={"X-Sandbox": sb}).status_code == 409


def test_passo_lento_continua_travado_enquanto_roda(app, api, monkeypatch):
    """Uma reserva persistida impede novo clique mesmo durante chamada lenta."""
    sb = api.post("/api/demo/roteiro/sofia/passos/1").json()["sandbox"]
    original = tour._chamar
    chamadas = []

    async def lento(*args, **kw):
        chamadas.append(args[2])
        await asyncio.sleep(0.9)                     # três vezes a trava
        return await original(*args, **kw)

    monkeypatch.setattr(tour, "_chamar", lento)

    async def cenario():
        h = [(b"x-sandbox", sb.encode())]
        primeiro = asyncio.ensure_future(_post(app, "/api/demo/roteiro/sofia/passos/2", h))
        await asyncio.sleep(0.5)                     # a trava já teria "vencido" sem o batimento
        with transacao(app.state.fabrica) as s:
            t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb)).one()
            idade = (agora_real() - t.em_execucao_desde.replace(tzinfo=agora_real().tzinfo)).total_seconds()
        segundo = await _post(app, "/api/demo/roteiro/sofia/passos/2", h)
        return await primeiro, segundo, idade

    (st1, js1), (st2, js2), idade = asyncio.run(cenario())
    assert idade >= 0  # a reserva persistida não expira por tempo
    assert st1 == 200 and js1["confere"] is True
    assert st2 == 409 and js2["em_execucao"] == 2   # recusado: nada de execução duplicada
    assert len(chamadas) == 1
    casos = api.get("/api/casos", headers=_h(sb, "ana")).json()
    assert len(casos) == 1                           # um comunicado só


async def _post(app, path, headers):
    import json
    estado = {"status": None, "corpo": bytearray()}
    fim = asyncio.Event()
    entregue = False

    async def receive():
        nonlocal entregue
        if not entregue:
            entregue = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await fim.wait()
        return {"type": "http.disconnect"}

    async def send(msg):
        if msg["type"] == "http.response.start":
            estado["status"] = msg["status"]
        elif msg["type"] == "http.response.body":
            estado["corpo"] += msg.get("body", b"")
            if not msg.get("more_body", False):
                fim.set()

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
             "scheme": "http", "path": path, "raw_path": path.encode(), "root_path": "", "query_string": b"",
             "headers": [(b"host", b"teste"), *headers], "client": ("teste", 1), "server": ("teste", 80)}
    await app(scope, receive, send)
    return estado["status"], json.loads(bytes(estado["corpo"]))


# ------------------------------------------------------------------ textos sem código cru
def test_contestar_caso_revogado_explica_sem_codigo_cru(api):
    sb, v = _tour(api, "extras", 7)  # o António provou que está vivo: caso revogado
    r = api.post(f"/api/casos/{v['caso_id']}/contestacoes", headers=_h(sb, "pedro"), json={"motivo": "x"})
    assert r.status_code == 409
    assert "REVOGADO" not in r.json()["mensagem"] and "revogado" in r.json()["mensagem"]


def test_condicoes_do_executor_sem_codigo_cru_e_caso_suspenso_visivel(api):
    sb, v = _tour(api, "moretti", 12)  # Chiara contestou: caso inteiro suspenso
    fila = api.get("/api/executor/fila", headers=_h(sb, "eduardo")).json()
    luca = next(x for x in fila if x["quinhao_id"] == v["quinhao_luca"])
    pend = {c["condicao"]: c for c in luca["condicoes"]}
    assert pend["sem_contestacao_aberta"]["ok"] is False and pend["caso_em_partilha"]["ok"] is False
    textos = " ".join(c["detalhe"] for c in luca["condicoes"])
    for cru in ("SUSPENSO", "EM_PARTILHA", "APROVA", "custodia_menor", "venda_secundario"):
        assert cru not in textos


def test_parecer_da_sofia_lista_a_venda_e_usa_numeros_brasileiros(api):
    sb, v = _tour(api, "sofia", 10)
    q = api.get(f"/api/quinhoes/{v['quinhao']}", headers=_h(sb, "sofia")).json()
    msgs = {i["codigo"]: i["mensagem"] for i in q["parecer"]["itens"]}
    assert "venda no mercado secundário" in msgs["recebimento_direto"]
    assert "0,90" in msgs["identidade"] and "0.90" not in msgs["identidade"] and "≥" not in msgs["identidade"]
    assert msgs["doc:vinculo"] == "Recebido, com assinatura válida: prova de vínculo com o titular."
    sim = api.get(f"/api/quinhoes/{v['quinhao']}/simulacao", headers=_h(sb, "sofia")).json()
    venda = next(s for s in sim if s["saida"] == "venda_secundario")
    assert "3.000 cotas" in venda["explicacao"]


def test_recibo_da_venda_usa_o_preco_aceito(api):
    sb, v = _tour(api, "sofia", 24)  # executado
    q = api.get(f"/api/quinhoes/{v['quinhao']}", headers=_h(sb, "sofia")).json()
    d = q["execucao"]["detalhes"]
    assert d["liquido_usd"] == 28947.5 and d["preco_por_cota_usd"] == 9.75
    assert "US$ 9,75 por cota" in d["explicacao"] and "US$ 28.947,50" in d["explicacao"]
    assert "9,77" not in d["explicacao"] and "29.006,90" not in d["explicacao"]


# ------------------------------------------------------------------ analista
def test_analista_ve_parecer_documentos_e_historico_de_versoes(api):
    sb, v = _tour(api, "sofia", 11)  # Sofia em revisão
    fila = api.get("/api/analista/fila", headers=_h(sb, "ana")).json()
    rev = fila["revisoes"][0]
    assert rev["protocolo"] and rev["titular"] == "António Almeida"
    assert rev["parecer"]["itens"] and {d["tipo"] for d in rev["documentos"]} >= {"identidade", "vinculo"}
    assert rev["tem_recado_do_titular"] is True and "instrucao_do_titular" not in rev  # recado continua privado

    sb, v = _tour(api, "moretti", 12)  # Chiara contestou
    c = api.get("/api/analista/fila", headers=_h(sb, "ana")).json()["contestacoes"][0]
    assert c["titular"] == "Giulia Moretti" and c["autor"] == "chiara" and c["versao_congelada"] == 2
    assert [x["versao"] for x in c["versoes"]] == [1, 2] and c["autor_nas_versoes"] == [1, 2]
    v1, v2 = ({i["beneficiario"]: i["percentual"] for i in x["indicacoes"]} for x in c["versoes"])
    assert v1 == {"chiara": 100} and v2["chiara"] == 30 and "luca" in v2  # o que mudou de v1 para v2
    # a Chiara vê a própria contestação em /meus-casos
    caso = api.get("/api/meus-casos", headers=_h(sb, "chiara")).json()[0]
    assert caso["pode_contestar"] is False and caso["contestacoes"][0]["minha"] is True


# ------------------------------------------------------------------ entradas inválidas
@pytest.mark.parametrize("yaml_", ["só um texto", "- uma\n- lista", "jurisdicao: [", "jurisdicao: Z"])
def test_regra_fora_do_formato_da_422_amigavel(api, yaml_):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    r = api.post("/api/regras", headers=_h(sb, "ana"), json={"yaml": yaml_})
    assert r.status_code == 422, r.text
    msg = r.json()["mensagem"]
    assert "argument after **" not in msg and "pydantic" not in msg.lower() and "Traceback" not in msg


@pytest.mark.parametrize("nome,data", [("1213213", "1990-01-01"), ("Maria", "1990-01-01"),
                                       ("Maria 2 Silva", "1990-01-01"), ("Maria Silva", "222222-02-12"),
                                       ("Maria Silva", "767676-07-06"), ("Maria Silva", "1850-01-01"),
                                       ("Maria Silva", "2999-01-01"), ("Maria Silva", "31/12/1990")])
def test_contato_publico_recusa_nome_com_numero_e_data_absurda(api, nome, data):
    r = api.post("/api/publico/sou-beneficiario", json={"nome": nome, "data_nascimento": data})
    assert r.status_code == 422 and r.json()["erro"] in {"regra_violada", "dados_invalidos"}


def test_contato_publico_aceita_nome_com_acento_e_apostrofo(api):
    for nome in ("Inês Duarte", "Joana d'Arc Prates", "José-Maria Silva"):
        assert api.post("/api/publico/sou-beneficiario",
                        json={"nome": nome, "data_nascimento": "1992-05-20"}).status_code == 200


# ------------------------------------------------------------------ auditoria e limpeza
def test_verificar_informa_o_total_da_trilha_depois_da_quebra(api):
    sb, _ = _tour(api, "sofia", 4)
    assert api.post("/api/demo/simular-adulteracao", headers=_h(sb)).status_code == 200
    r = api.get("/api/auditoria/verificar", headers=_h(sb)).json()
    assert r["integra"] is False and r["total_eventos"] > r["eventos"] and r["quebra_no_seq"]


def test_limpeza_periodica_apaga_sandboxes_vencidos(app, api):
    velho = api.post("/api/demo/sandbox").json()["sandbox"]
    novo = api.post("/api/demo/sandbox").json()["sandbox"]
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, velho).criado_em = agora_real() - timedelta(hours=25)

    async def rodar():
        tarefa = asyncio.ensure_future(_limpeza_periodica(app, 0.05))
        await asyncio.sleep(0.3)
        tarefa.cancel()

    asyncio.run(rodar())
    with transacao(app.state.fabrica) as s:
        assert s.get(Sandbox, velho) is None and s.get(Sandbox, novo) is not None


def test_personas_trazem_a_familia_para_o_front_nao_misturar(api):
    ps = {p["chave"]: p for p in api.post("/api/demo/sandbox").json()["personas"]}
    assert ps["sofia"]["familia"] == "almeida" and ps["luca"]["familia"] == "moretti"
    assert ps["ines"]["familia"] == "mercado" and ps["ana"]["familia"] == "equipe"
    rot = api.get("/api/demo/rotulos").json()
    assert rot["campos_execucao"]["liquido_usd"] and rot["familias"]["almeida"] == "Família Almeida"


def test_convite_individual_substituicao_e_consumo_concorrente(api):
    from concurrent.futures import ThreadPoolExecutor

    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    emitir = "/api/demo/convites"
    aceitar = "/api/portal/convites/aceitar"
    assert api.post(emitir, headers=_h(sb, "ana")).status_code == 403
    antigo = api.post(emitir, headers=_h(sb, "antonio")).json()
    atual = api.post(emitir, headers=_h(sb, "antonio")).json()
    assert api.post(aceitar, json=antigo).status_code == 422
    assert api.post(aceitar, json={**atual, "email": "sofia@exemplo.ficticio"}).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        respostas = list(pool.map(lambda _: api.post(aceitar, json=atual), range(2)))
    assert sorted(r.status_code for r in respostas) == [200, 422]
    assert next(r.json() for r in respostas if r.status_code == 200) == {"key": "antonio", "role": "owner"}


def test_convite_expira_com_o_sandbox(app, api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    convite = api.post("/api/demo/convites", headers=_h(sb, "sofia")).json()
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(days=365)
    resposta = api.post("/api/portal/convites/aceitar", json=convite)
    assert resposta.status_code == 422
    assert "expirou" in resposta.json()["mensagem"]


def test_indicacao_por_documento_e_contato(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    headers = _h(sb, "antonio")
    dados = dict(nome="Maria Exemplo", tipo_documento="RG", documento="RG-123456",
                 data_nascimento="1990-04-01", jurisdicao="A")
    guardiao = dict(dados, nome="Lucas Exemplo", documento="RG-123457", email="lucas@exemplo.test")
    corpo = dict(indicacoes=[dict(beneficiario=dados, percentual=100)], guardioes=["rui", "helena", guardiao])
    url = "/api/titular/instrucoes"
    assert api.post(url, headers=headers, json=corpo).status_code == 422
    dados["telefone"] = "+55 11 90000-0000"
    resultado = api.post(url, headers=headers, json=corpo)
    assert resultado.status_code == 200, resultado.text
    assert resultado.json()["indicacoes"][0]["canais"] == ["sms"]
    assert resultado.json()["guardioes"][-1].startswith("ind-")
    assert api.post(url, headers=headers, json=corpo).json()["indicacoes"] == resultado.json()["indicacoes"]
    corpo["indicacoes"][0]["canais"] = ["whatsapp"]
    whatsapp = api.post(url, headers=headers, json=corpo)
    assert whatsapp.status_code == 200, whatsapp.text
    assert whatsapp.json()["indicacoes"][0]["canais"] == ["whatsapp"]
    corpo["indicacoes"][0]["canais"] = ["email"]
    assert api.post(url, headers=headers, json=corpo).status_code == 422
    corpo["indicacoes"][0]["canais"] = ["sms"]
    corpo["guardioes"][-1] = dados
    assert api.post(url, headers=headers, json=corpo).status_code == 422


def test_novo_titular_cadastra_representante_na_mesma_instrucao(api):
    dados = api.post("/api/portal/titulares", json={
        "nome": "Davi Exemplo", "jurisdicao": "A", "cpf": "12345678909", "carteira": "0x" + "1" * 40, "chave_pedido": "e" * 32,
    }).json()
    headers = _h(dados["sandbox"], "titular-portal")

    def pessoa(nome, rg, **campos):
        return dict(nome=nome, tipo_documento="RG", documento=rg,
                    jurisdicao="A", data_nascimento="1980-01-01", **campos)

    menor = pessoa("Maria Exemplo", "10001", telefone="11912345678")
    menor["data_nascimento"] = (agora_real().date() - timedelta(days=365 * 10)).isoformat()
    adulto = pessoa("Paulo Exemplo", "10002", email="paulo@exemplo.test")
    corpo = {
        "indicacoes": [{"beneficiario": menor, "percentual": 100}],
        "guardioes": [pessoa(nome, rg, email=email) for nome, rg, email in [
            ("Ana Exemplo", "10003", "ana@exemplo.test"),
            ("Joana Exemplo", "10004", "joana@exemplo.test"),
            ("Marcos Exemplo", "10005", "marcos@exemplo.test"),
        ]],
    }
    url = "/api/titular/instrucoes"
    assert api.post(url, headers=headers, json=corpo).status_code == 422
    corpo["indicacoes"][0]["representante"] = adulto
    for valor in (1e308, -1e308):
        corpo["indicacoes"][0]["percentual"] = valor
        percentual = api.post(url, headers=headers, json=corpo)
        assert percentual.status_code == 422
        assert percentual.json()["regra"] == "percentual_invalido"
    corpo["indicacoes"][0]["percentual"] = 100
    resposta = api.post(url, headers=headers, json=corpo)
    assert resposta.status_code == 200, resposta.text
    indicacao = resposta.json()["indicacoes"][0]
    assert indicacao["representante"].startswith("ind-")
    assert indicacao["canais"] == ["email"]


def test_guardiao_indicado_so_com_telefone_recebe_sms(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    guardiao = dict(nome="Lucas Exemplo", tipo_documento="RG", documento="RG-987654",
                    data_nascimento="1990-01-01", jurisdicao="A", telefone="+55 11 90000-0000")
    resposta = api.post("/api/titular/instrucoes", headers=_h(sb, "antonio"), json={
        "indicacoes": [{"beneficiario": "pedro", "percentual": 100}],
        "guardioes": ["rui", "helena", guardiao],
    })
    assert resposta.status_code == 200, resposta.text
    chave = resposta.json()["guardioes"][-1]
    docs = api.get("/api/demo/documentos", headers=_h(sb, "pedro")).json()
    atestado = next({k: v for k, v in d.items() if k != "assinatura_confere"}
                    for d in docs if d["tipo"] == "atestado_obito" and d["sobre"] == "antonio")
    evento = api.post("/api/eventos", headers=_h(sb, "pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado],
    })
    assert evento.status_code == 200, evento.text
    caixa = api.get("/api/caixa-de-entrada", headers=_h(sb, chave))
    assert caixa.status_code == 200, caixa.text
    pedidos = [m for m in caixa.json() if m["assunto"] == "Pedido de confirmação"]
    assert [m["canal"] for m in pedidos] == ["sms"]


def test_convite_de_indicado_vincula_ambiente_do_titular_e_exige_autorizacao(api):
    dados = api.post("/api/portal/titulares", json={
        "nome": "Titular Exemplo", "jurisdicao": "A", "cpf": "12345678909", "carteira": "0x" + "1" * 40, "chave_pedido": "f" * 32,
    }).json()
    sb = dados["sandbox"]
    h = _h(sb, "titular-portal")

    def pessoa(nome, rg, email):
        return dict(nome=nome, tipo_documento="RG", documento=rg, jurisdicao="A",
                    data_nascimento="1980-01-01", email=email)

    corpo = {"indicacoes": [{"beneficiario": pessoa("Maria Exemplo", "10011", "maria@cartorio.test"), "percentual": 100}],
             "guardioes": [pessoa(nome, rg, email) for nome, rg, email in [
                 ("Ana Exemplo", "10012", "ana@cartorio.test"),
                 ("Joana Exemplo", "10013", "joana@cartorio.test"),
                 ("Marcos Exemplo", "10014", "marcos@cartorio.test"),
             ]]}
    inst = api.post("/api/titular/instrucoes", headers=h, json=corpo)
    assert inst.status_code == 200, inst.text
    b = inst.json()["indicacoes"][0]["beneficiario"]
    g = inst.json()["guardioes"][0]
    emitir = "/api/titular/convites"
    aceitar = "/api/portal/convites/aceitar"
    assert api.post(emitir, headers=_h(sb, b), json={"destinatario": g}).status_code == 403
    for chave, papel in ((b, "citizen"), (g, "guardian")):
        convite = api.post(emitir, headers=h, json={"destinatario": chave})
        assert convite.status_code == 200, convite.text
        assert api.post(aceitar, json={**convite.json(), "email": "errado@cartorio.test"}).status_code == 422
        resposta = api.post(aceitar, json=convite.json())
        assert resposta.status_code == 200, resposta.text
        assert resposta.json() == {"key": chave, "role": papel, "workspace": sb}
        assert api.post(aceitar, json=convite.json()).status_code == 422
    convite = api.post(emitir, headers=h, json={"destinatario": b}).json()
    assert api.post("/api/titular/instrucoes/revogar", headers=h).status_code == 200
    assert api.post(aceitar, json=convite).status_code == 422


def test_cadastro_titular_exige_nome_sem_numeros_e_cpf_valido(app, api):
    from app.models import CpfTitular, Pessoa, Posicao
    corpo = {"nome": "Maria Exemplo", "jurisdicao": "A", "chave_pedido": "1" * 32,
             "cpf": "123.456.789-09", "carteira": "0x" + "1" * 40}
    url = "/api/portal/titulares"
    for nome in ("Maria Exemplo11", "123 456", "Maria"):
        assert api.post(url, json={**corpo, "nome": nome}).status_code == 422
    for cpf in ("11111111111", "12345678900", "1234567890a"):
        assert api.post(url, json={**corpo, "cpf": cpf}).status_code == 422
    assert api.post(url, json={k: v for k, v in corpo.items() if k != "cpf"}).status_code == 422
    resp = api.post(url, json=corpo)
    assert resp.status_code == 200, resp.text
    sb = resp.json()["sandbox"]
    assert api.post(url, json=corpo).json()["sandbox"] == sb
    assert api.post(url, json={**corpo, "cpf": "11144477735"}).status_code == 422
    with transacao(app.state.fabrica) as s:
        p = s.scalar(select(Pessoa).where(Pessoa.sandbox_id == sb))
        registro = s.get(CpfTitular, p.id)
        assert registro and len(registro.resumo) == 64 and "12345678909" not in registro.resumo
        assert len(s.scalars(select(Posicao).where(Posicao.sandbox_id == sb)).all()) == 1
    assert api.get("/api/mercado/minha-carteira", headers=_h(sb, "titular-portal")).status_code == 200


def test_cidadao_pode_virar_titular_no_mesmo_ambiente(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = _h(sb, "pedro")
    corpo = {"carteira": "0x" + "aB" * 20}
    url = "/api/portal/titulares/ativar"
    assert api.get("/api/titular/sucessao", headers=h).status_code == 403
    for invalida in ("", "0x" + "0" * 40, "0x" + "g" * 40, "0x123"):
        assert api.post(url, headers=h, json={"carteira": invalida}).status_code == 422
    assert api.post(url, headers=h, json={}).status_code == 422
    assert api.get("/api/titular/sucessao", headers=h).status_code == 403
    res = api.post(url, headers=h, json=corpo)
    assert res.status_code == 200, res.text
    assert res.json()["sandbox"] == sb
    assert api.post(url, headers=h, json=corpo).status_code == 200
    assert api.post(url, headers=h, json={"carteira": "0x" + "2" * 40}).status_code == 422
    carteira = api.get("/api/mercado/minha-carteira", headers=h).json()
    assert carteira["endereco"] == corpo["carteira"].lower()
    assert not carteira["aprovada"]
    assert api.get("/api/titular/sucessao", headers=h).status_code == 200
    assert api.get("/api/caixa-de-entrada", headers=h).status_code == 200
    assert api.get("/api/meus-quinhoes", headers=h).status_code == 200
    assert api.post(url, headers=_h(sb, "luca"), json=corpo).status_code == 403
    assert api.post(url, headers=_h(sb, "sofia"), json=corpo).status_code == 422
    ines = _h(sb, "ines")
    atual = api.get("/api/mercado/minha-carteira", headers=ines).json()["endereco"]
    assert api.post(url, headers=ines, json={"carteira": "0x" + "3" * 40}).status_code == 422
    assert api.get("/api/mercado/minha-carteira", headers=ines).json()["endereco"] == atual


def test_cadastro_cidadao_com_documento_obrigatorio(api):
    url = "/api/portal/cidadaos"
    corpo = {"nome": "Maria Exemplo", "email": "maria@cartorio.test", "tipo_documento": "RG",
             "documento": "RG12345", "data_nascimento": "1990-01-01", "jurisdicao": "A",
             "chave_pedido": "c" * 32}
    for campo in ("documento", "tipo_documento", "nome", "data_nascimento"):
        assert api.post(url, json={k: v for k, v in corpo.items() if k != campo}).status_code == 422
    assert api.post(url, json={**corpo, "nome": "Maria11 Exemplo"}).status_code == 422
    assert api.post(url, json={**corpo, "documento": "abcde"}).status_code == 422
    assert api.post(url, json={**corpo, "tipo_documento": "CPF", "documento": "11111111111"}).status_code == 422
    resp = api.post(url, json=corpo)
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["role"] == "citizen" and dados["key"] == "cidadao-portal"
    assert api.post(url, json=corpo).json() == dados
    h = _h(dados["workspace"], dados["key"])
    assert api.get("/api/meus-quinhoes", headers=h).status_code == 200
    assert api.get("/api/caixa-de-entrada", headers=h).status_code == 200
    assert api.get("/api/titular/sucessao", headers=h).status_code == 403
    assert api.post("/api/portal/titulares/ativar", headers=h,
                    json={"carteira": "0x" + "1" * 40}).status_code == 200
    assert api.get("/api/titular/sucessao", headers=h).status_code == 200
    assert api.post(url, json={**corpo, "documento": "RG54321"}).status_code == 422


def test_cadastro_cidadao_com_cpf_preserva_identidade(api):
    corpo = {"nome": "Joana Exemplo", "email": "joana@cartorio.test", "tipo_documento": "CPF",
             "documento": "123.456.789-09", "data_nascimento": "1990-01-01", "jurisdicao": "B",
             "chave_pedido": "d" * 32}
    resposta = api.post("/api/portal/cidadaos", json=corpo)
    assert resposta.status_code == 200, resposta.text
    h = _h(resposta.json()["workspace"], resposta.json()["key"])
    dados = {"carteira": "0x" + "2" * 40}
    assert api.post("/api/portal/titulares/ativar", headers=h, json=dados).status_code == 200
    assert api.post("/api/portal/cidadaos", json=corpo).json() == resposta.json()
    assert api.post("/api/portal/cidadaos", json={**corpo, "documento": "11144477735"}).status_code == 422
