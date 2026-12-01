"""Busca ativa: quem foi notificado e não usou o código em `localizacao_dias` vai para a fila do assessor."""
import pytest
from sqlalchemy import select

from app.dominio.erros import PermissaoNegada, RegraViolada, TransicaoInvalida
from app.models import Auditoria, BuscaAtiva, Mensagem, Quinhao
from app.motor import regras as motor_regras
from app.servicos import consultas

from .conftest import c, doc


def _fila(demo):
    with demo.s() as s:
        return consultas.fila_assessor(s, demo.sb, c.pessoa(s, demo.sb, "carlos"))


def _codigo(demo, qid):
    with demo.s() as s:
        return s.get(Quinhao, qid).codigo_acesso


def test_prazo_vem_do_yaml_da_estrutura():
    assert motor_regras.estrutura().localizacao_dias == 7


def test_antes_de_7_dias_nada_depois_vai_para_a_fila(demo):
    cid, q = demo.almeida_partilha()
    demo.avancar(6)
    assert _fila(demo) == []
    demo.avancar(1.5)
    fila = _fila(demo)
    assert {f["beneficiario"] for f in fila} == {"sofia", "pedro"}
    sofia = next(f for f in fila if f["beneficiario"] == "sofia")
    assert sofia["dias_sem_resposta"] == 7 and sofia["falar_com"]["chave"] == "sofia"
    with demo.s() as s:
        ev = s.scalars(select(Auditoria).where(Auditoria.acao == "abrir_busca_ativa")).all()
        assert len(ev) == 2 and all(e.papel == "sistema" for e in ev)
        carlos = c.pessoa(s, demo.sb, "carlos")
        assert s.scalars(select(Mensagem).where(Mensagem.destinatario_id == carlos.id,
                                                Mensagem.assunto == "Busca ativa")).first()
    demo.avancar(3)   # rodar de novo não duplica
    assert len(_fila(demo)) == 2


def test_quem_usou_o_codigo_nao_entra_na_fila(demo):
    cid, q = demo.almeida_partilha()
    cod = _codigo(demo, q["pedro"])
    demo.a("pedro", lambda s, a: c.acessar_por_codigo(s, demo.sb, a, cod))
    demo.avancar(8)
    assert [f["beneficiario"] for f in _fila(demo)] == ["sofia"]


def test_menor_a_busca_e_pelo_representante(demo):
    cid, q = demo.moretti_partilha()
    demo.avancar(8)
    luca = next(f for f in _fila(demo) if f["beneficiario"] == "luca")
    assert luca["falar_com"]["chave"] == "marco" and luca["falar_com"]["e_representante"] is True


def test_assessor_registra_contato_auditado_e_localizado_reenvia_o_codigo(demo):
    cid, q = demo.almeida_partilha()
    demo.avancar(8)
    demo.a("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "telefone", "sem_resposta",
                                                       "Caixa postal; mora em Bruma"))
    assert _fila(demo)[0]["tentativas"][0]["resultado"] == "sem_resposta"
    demo.a("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "whatsapp", "localizado"))
    assert [f["beneficiario"] for f in _fila(demo)] == ["pedro"]
    with demo.s() as s:
        eventos = s.scalars(select(Auditoria).where(Auditoria.objeto == f"quinhao:{q['sofia']}",
                                                    Auditoria.acao == "registrar_contato")).all()
        assert [e.detalhe["resultado"] for e in eventos] == ["sem_resposta", "localizado"]
        assert all(e.papel == "assessor" for e in eventos)
        assert "Caixa postal" not in str([e.detalhe for e in eventos])         # nota fora da trilha
        sofia = c.pessoa(s, demo.sb, "sofia")
        reenvio = s.scalars(select(Mensagem).where(Mensagem.destinatario_id == sofia.id,
                                                   Mensagem.assunto == "Seu código de acesso")).first()
        assert s.get(Quinhao, q["sofia"]).codigo_acesso in reenvio.corpo
        assert s.scalars(select(BuscaAtiva).where(BuscaAtiva.quinhao_id == q["sofia"])).one().motivo_conclusao \
            == "localizado"
    demo.recusa("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "email", "localizado"),
                TransicaoInvalida)


def test_busca_fecha_sozinha_quando_o_beneficiario_responde(demo):
    cid, q = demo.almeida_partilha()
    demo.avancar(8)
    demo.a("pedro", lambda s, a: c.enviar_identidade(s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.9))
    demo.avancar(0.1)
    assert [f["beneficiario"] for f in _fila(demo)] == ["sofia"]
    cod = _codigo(demo, q["sofia"])
    demo.a("sofia", lambda s, a: c.acessar_por_codigo(s, demo.sb, a, cod))
    assert _fila(demo) == []


@pytest.mark.parametrize("persona", ["ana", "sofia", "eduardo"])
def test_so_assessor_registra_contato_e_ve_a_fila(demo, persona):
    cid, q = demo.almeida_partilha()
    demo.avancar(8)
    demo.recusa(persona, lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "email", "localizado"),
                PermissaoNegada)
    with demo.s() as s, pytest.raises(PermissaoNegada):
        consultas.fila_assessor(s, demo.sb, c.pessoa(s, demo.sb, persona))


def test_canal_e_resultado_validados(demo):
    cid, q = demo.almeida_partilha()
    demo.avancar(8)
    demo.recusa("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "pombo", "localizado"),
                RegraViolada)
    demo.recusa("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "email", "talvez"),
                RegraViolada)


def test_api_fila_do_assessor_e_rota_de_sistema(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import criar_app
    from app.servicos import seeds
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'busca.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p=None: {"X-Sandbox": sb, **({"X-Persona": p} if p else {})}  # noqa: E731
    cid = api.post("/api/eventos", headers=h("pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A",
        "documentos": [seeds.documento("pedro", "atestado_obito")]}).json()["caso_id"]
    for g in ("helena", "rui"):
        api.post(f"/api/casos/{cid}/confirmacoes", headers=h(g))
    assert api.post("/api/sistema/busca-ativa", headers=h()).json() == {"buscas_abertas": 0}
    api.post("/api/demo/relogio/avancar", headers=h(), json={"dias": 8})
    fila = api.get("/api/assessor/fila", headers=h("carlos")).json()
    assert len(fila) == 2
    assert api.get("/api/assessor/fila", headers=h("ana")).status_code == 403
    r = api.post(f"/api/quinhoes/{fila[0]['quinhao_id']}/contatos", headers=h("carlos"),
                 json={"canal": "telefone", "resultado": "localizado"})
    assert r.status_code == 200 and r.json()["busca_concluida"] is True
    assert len(api.get("/api/assessor/fila", headers=h("carlos")).json()) == 1
