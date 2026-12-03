"""Tour guiado executado pelo servidor: POST /api/demo/roteiro/{jornada}/passos/{n}.

O front só mostra o passo e um botão; o servidor executa a rota do passo com as mesmas regras de uma chamada
normal. Aqui: as três jornadas inteiras conferem passo a passo, a ordem é garantida, dois cliques não executam
o mesmo passo, o limite de sandboxes por IP vale também para o tour e o progresso sai junto com o sandbox.
"""
from datetime import timedelta

import pytest
from sqlalchemy import select, text

from app.db import Base, transacao
from app.dominio import rotulos
from app.main import criar_app
from app.models import Sandbox, TourProgresso
from app.servicos import roteiro, sandboxes
from app.servicos.relogio import agora_real
from tests.cliente import TestClient


@pytest.fixture()
def app(tmp_path):
    return criar_app(f"sqlite:///{tmp_path / 'tour.db'}")


@pytest.fixture()
def api(app):
    return TestClient(app)


def _passo(api, jornada, n, sb=None, **cab):
    h = {"X-Sandbox": sb} if sb else {}
    return api.post(f"/api/demo/roteiro/{jornada}/passos/{n}", headers={**h, **cab})


def _comecar(api, jornada):
    r = _passo(api, jornada, 1)
    assert r.status_code == 200, r.text
    return r.json()["sandbox"]


@pytest.mark.parametrize("jornada", ["sofia", "moretti", "extras"])
def test_jornada_inteira_pelo_tour_confere_em_todos_os_passos(api, jornada):
    primeiro = _passo(api, jornada, 1).json()
    sb, total = primeiro["sandbox"], primeiro["total"]
    assert primeiro["confere"] and primeiro["proximo"] == 2 and primeiro["proximo_passo"]["n"] == 2
    assert total == len(roteiro.jornada(jornada)["passos"])
    for n in range(2, total + 1):
        r = _passo(api, jornada, n, sb)
        assert r.status_code == 200, r.text
        js = r.json()
        assert js["confere"], f"{jornada} passo {n}: {js['divergencias']}"
        assert js["n"] == n and js["sandbox"] == sb and js["passo"]["tela"] in rotulos.TELAS
        assert "yaml_c" not in js["variaveis"]  # grande demais para devolver; continua guardado
    assert js["concluida"] is True and js["proximo"] is None and js["proximo_passo"] is None
    prog = api.get(f"/api/demo/roteiro/{jornada}/progresso", headers={"X-Sandbox": sb}).json()
    assert prog["concluida"] and prog["proximo"] is None and len(prog["historico"]) == total
    assert all(h["confere"] for h in prog["historico"])


def test_passo_1_cria_um_sandbox_novo_e_ignora_o_atual(api):
    atual = api.post("/api/demo/sandbox").json()["sandbox"]
    r = _passo(api, "sofia", 1, atual).json()
    assert r["sandbox"] != atual
    assert api.get("/api/demo/personas", headers={"X-Sandbox": r["sandbox"]}).status_code == 200
    assert api.get("/api/demo/roteiro/sofia/progresso", headers={"X-Sandbox": atual}).json()["iniciada"] is False


def test_variaveis_guardadas_servem_ao_front(api):
    sb = _comecar(api, "sofia")
    for n in range(2, 8):  # até a Sofia entrar com o código
        js = _passo(api, "sofia", n, sb).json()
    assert {"caso_id", "codigo", "quinhao"} <= set(js["variaveis"])
    assert js["guardado"] == ["quinhao"] and js["rota_chamada"] == "/api/acesso"
    assert js["proximo_passo"]["tela"] == "quinhao" and js["proximo_passo"]["persona"] == "sofia"


def test_passos_andam_em_ordem(api):
    sb = _comecar(api, "sofia")
    pulo = _passo(api, "sofia", 3, sb)
    assert pulo.status_code == 409 and pulo.json()["proximo"] == 2 and pulo.json()["erro"] == "transicao_invalida"
    assert _passo(api, "sofia", 2, sb).status_code == 200
    repetir = _passo(api, "sofia", 2, sb)
    assert repetir.status_code == 409 and repetir.json()["proximo"] == 3
    # nada foi executado em dobro: um caso só
    casos = api.get("/api/casos", headers={"X-Sandbox": sb, "X-Persona": "ana"}).json()
    assert len(casos) == 1


def test_jornada_nao_comecada_neste_sandbox(api):
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    r = _passo(api, "moretti", 2, sb)
    assert r.status_code == 409 and r.json()["proximo"] == 1
    prog = api.get("/api/demo/roteiro/moretti/progresso", headers={"X-Sandbox": sb}).json()
    assert prog["iniciada"] is False and prog["proximo"] == 1 and prog["proximo_passo"]["n"] == 1


def test_erros_de_entrada(api):
    assert _passo(api, "nao-existe", 1).status_code == 404
    sb = _comecar(api, "extras")
    assert _passo(api, "extras", 0, sb).status_code == 404
    assert _passo(api, "extras", 99, sb).status_code == 404
    sem = _passo(api, "extras", 2)
    assert sem.status_code == 422 and sem.json()["regra"] == "x_sandbox_obrigatorio"
    desconhecido = _passo(api, "extras", 2, "sandbox-que-nao-existe")
    assert desconhecido.status_code == 410 and desconhecido.json()["erro"] == "sandbox_expirado"
    assert api.get("/api/demo/roteiro/nao-existe/progresso", headers={"X-Sandbox": sb}).status_code == 404
    assert api.get("/api/demo/roteiro/extras/progresso", headers={"X-Sandbox": "nao-existe"}).status_code == 410
    assert api.get("/api/demo/roteiro/extras/progresso").status_code == 422  # X-Sandbox obrigatório


def test_dois_cliques_ao_mesmo_tempo_nao_executam_o_passo_duas_vezes(api, app):
    sb = _comecar(api, "sofia")
    with transacao(app.state.fabrica) as s:  # simula outro clique no meio da execução do passo 2
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb)).one()
        t.em_execucao, t.em_execucao_desde = 2, agora_real()
    r = _passo(api, "sofia", 2, sb)
    assert r.status_code == 409 and r.json()["em_execucao"] == 2
    assert api.get("/api/casos", headers={"X-Sandbox": sb, "X-Persona": "ana"}).json() == []
    with transacao(app.state.fabrica) as s:  # tempo decorrido não prova que a operação falhou
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb)).one()
        t.em_execucao_desde = agora_real() - timedelta(minutes=2)
    assert _passo(api, "sofia", 2, sb).status_code == 409
    assert _comecar(api, "sofia") != sb


def test_limite_de_sandboxes_por_ip_vale_para_o_tour(api, monkeypatch):
    monkeypatch.setenv("SANDBOX_LIMITE_POR_HORA", "1")
    assert api.post("/api/demo/sandbox").status_code == 200
    r = _passo(api, "sofia", 1)
    assert r.status_code == 429 and r.json()["erro"] == "limite_excedido"
    # o IP de quem chama o tour é repassado para a rota interna (X-Forwarded-For do proxy do Render)
    assert _passo(api, "sofia", 1, **{"X-Forwarded-For": "203.0.113.7"}).status_code == 200
    assert _passo(api, "sofia", 1, **{"X-Forwarded-For": "203.0.113.7"}).status_code == 429


def test_tour_nao_tem_atalho_de_permissao(api):
    """O passo chama a rota de verdade: o que é recusado numa chamada normal também é recusado no tour."""
    sb = _comecar(api, "moretti")
    for n in range(2, 8):
        js = _passo(api, "moretti", n, sb).json()
    assert js["passo"]["persona"] == "luca" and js["resposta"]["status"] == 403 and js["confere"]
    assert js["nao_guardado"] == []


def test_progresso_sai_junto_com_o_sandbox(app, api):
    sb = _comecar(api, "extras")
    with transacao(app.state.fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(hours=25)
    with transacao(app.state.fabrica) as s:
        assert sandboxes.limpar_antigos(s) >= 1
        assert s.execute(text("SELECT COUNT(*) FROM tour_progresso WHERE sandbox_id = :sb"), {"sb": sb}).scalar() == 0


def test_toda_tabela_com_sandbox_esta_na_limpeza():
    """Tabela nova com sandbox_id precisa entrar em sandboxes._LIMPEZA (senão o sandbox nunca sai do banco)."""
    limpeza = " ".join(sandboxes._LIMPEZA)
    for tabela in Base.metadata.tables.values():
        if "sandbox_id" in tabela.c:
            assert f"FROM {tabela.name} " in limpeza, f"{tabela.name} fora da limpeza de sandboxes"


def test_divergencia_nao_avanca_nem_repete(api, monkeypatch):
    from app.servicos import tour
    sb = _comecar(api, "sofia")
    async def falha(*args, **kwargs):
        return 500, {"mensagem": "falha simulada"}
    monkeypatch.setattr(tour, "_chamar", falha)
    resposta = _passo(api, "sofia", 2, sb).json()
    assert not resposta["confere"] and resposta["proximo"] == 2
    progresso = api.get("/api/demo/roteiro/sofia/progresso", headers={"X-Sandbox": sb}).json()
    assert progresso["proximo"] == 2 and not progresso["concluida"]
    assert _passo(api, "sofia", 2, sb).status_code == 409
