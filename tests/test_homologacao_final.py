"""Regressões das auditorias: entrada pública, guardiões, cotas e versão da regra."""
from datetime import date
import pytest
from sqlalchemy import select
from app.dominio.erros import RegraViolada
from app.models import Quinhao, Posicao
from app.motor import regras
from app.servicos import cartorio as c
from app.main import criar_app
from tests.cliente import TestClient

@pytest.mark.parametrize("nome,nascimento", [("12345","1990-01-01"),("Sofia Almeida","222222-02-12"),("Sofia Almeida","1899-01-01"),("Sofia Almeida","2099-01-01")])
def test_formulario_publico_recusa_dados_invalidos(tmp_path, nome, nascimento):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'publico.db'}"))
    r = api.post("/api/publico/sou-beneficiario", json={"nome":nome,"data_nascimento":nascimento})
    assert r.status_code == 422

def test_formulario_publico_nao_revela_patrimonio(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'publico.db'}"))
    respostas = [api.post("/api/publico/sou-beneficiario",json={"nome":n,"data_nascimento":"1990-01-01"}) for n in ("Sofia Almeida","Pessoa Desconhecida")]
    assert all(r.status_code == 200 for r in respostas)
    assert respostas[0].json() == respostas[1].json()

def test_email_simulado_do_contato_publico(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'publico.db'}"))
    rota = "/api/publico/sou-beneficiario"
    dados = {"nome": "Pessoa Exemplo", "data_nascimento": "1990-01-01"}
    resposta = api.post(rota, json={**dados, "email": "maria@cartorio.test"})
    assert resposta.status_code == 200
    assert resposta.json() == api.post(rota, json=dados).json()
    assert api.post(rota, json={**dados, "email": "invalido"}).status_code == 422


def test_guardiao_menor_recusado(demo):
    e = demo.recusa("antonio",lambda s,a:c.publicar_instrucao(s,demo.sb,a,[{"beneficiario":"sofia","percentual":100}],["helena","rui","luca"]),RegraViolada)
    assert e.contexto["regra"] == "guardiao_maior"

def test_partilha_conserva_cotas_com_fracoes(demo):
    demo.a("antonio",lambda s,a:c.publicar_instrucao(s,demo.sb,a,[
        {"beneficiario":"sofia","percentual":33.33},{"beneficiario":"pedro","percentual":33.33},
        {"beneficiario":"marta","percentual":33.34}],["helena","rui","beatriz"]))
    cid,_ = demo.almeida_partilha()
    with demo.s() as s:
        qs=s.scalars(select(Quinhao).where(Quinhao.caso_id==cid)).all()
        assert sum(q.cotas for q in qs)==5000
        assert sorted(q.cotas for q in qs)==[1666,1667,1667]

def test_nova_regra_nao_autoriza_parecer_antigo(demo):
    _, qs=demo.almeida_partilha()
    demo.sofia_aprovada(qs["sofia"])
    with demo.s() as s:
        original=regras.vigente(s,demo.sb,"B",date.today())
        nova=original.model_copy(update={"versao":"teste-nova","vigente_desde":date(2026,1,1)})
        regras.salvar(s,demo.sb,nova)
        cond=c.condicoes_execucao(s,s.get(Quinhao,qs["sofia"]))
        assert not next(i for i in cond if i["condicao"]=="parecer_aprova")["ok"]

def test_partilha_considera_saldo_atual_e_maiores_restos(demo):
    from app.servicos import mercado
    with demo.s() as s:
        endereco = mercado.carteira(s, demo.sb, "ines").endereco
    demo.a("antonio", lambda s, a: mercado.transferir(s, demo.sb, a, endereco, 1))
    demo.a("antonio", lambda s, a: c.publicar_instrucao(s, demo.sb, a,
        [{"beneficiario": "sofia", "percentual": 33.33},
         {"beneficiario": "pedro", "percentual": 33.33},
         {"beneficiario": "marta", "percentual": 33.34}],
        ["helena", "rui", "beatriz"]))
    cid, _ = demo.almeida_partilha()
    with demo.s() as s:
        valores = [q.cotas for q in s.scalars(select(Quinhao).where(Quinhao.caso_id == cid))]
        assert sum(valores) == 4999
        assert sorted(valores) == [1666, 1666, 1667]


def test_reservas_comuns_sao_canceladas_ao_abrir_sucessao(demo):
    from app.servicos import mercado
    from app.models import OfertaMercado
    oferta = demo.a("antonio", lambda s, a: mercado.ofertar(s, demo.sb, a, 100))
    demo.almeida_comunicado()
    with demo.s() as s:
        assert s.get(OfertaMercado, oferta.id).estado == "CANCELADA"
        assert mercado.carteira(s, demo.sb, "antonio").reservado == 0

def test_comprovante_so_depois_da_identidade(demo):
    from app.servicos import consultas
    _, qs = demo.almeida_partilha()
    qid = qs["sofia"]
    with demo.s() as s:
        dados = consultas.quinhao(s, demo.sb, c.pessoa(s, demo.sb, "sofia"), qid)
        assert "comprovante" not in dados and "cotas" not in dados
    demo.sofia_aprovada(qid)
    with demo.s() as s:
        dados = consultas.quinhao(s, demo.sb, c.pessoa(s, demo.sb, "sofia"), qid)
        assert dados["comprovante"]["instrucao_versao"] == 3
        assert len(dados["comprovante"]["ultimo_evento"]["hash"]) == 64

def test_conservacao_da_partilha_detecta_alteracao(fabrica):
    from .conftest import Demo
    d = Demo(fabrica)
    _, qs = d.almeida_partilha()
    with d.s() as s:
        s.get(Quinhao, qs["sofia"]).cotas += 1
    assert any(v.startswith("I12:") for v in d.violacoes())
