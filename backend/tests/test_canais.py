"""Caixa de entrada simulada: e-mail, SMS e WhatsApp, sempre pelos canais que o TITULAR cadastrou."""
from sqlalchemy import select

from app.dominio.erros import RegraViolada
from app.models import Auditoria, Mensagem, Pessoa, Quinhao
from app.servicos import consultas

from .conftest import c


def _canais_recebidos(demo, persona, assunto="Um assunto importante sobre sua família"):
    with demo.s() as s:
        p = c.pessoa(s, demo.sb, persona)
        return sorted(m.canal for m in s.scalars(select(Mensagem).where(Mensagem.destinatario_id == p.id,
                                                                         Mensagem.assunto == assunto)))


def test_aviso_sai_pelos_canais_cadastrados_pelo_titular(demo):
    cid, q = demo.almeida_partilha()
    assert _canais_recebidos(demo, "sofia") == ["email", "whatsapp"]   # cadastro do António (seed)
    assert _canais_recebidos(demo, "pedro") == ["email", "sms"]        # padrão
    with demo.s() as s:
        ev = s.scalars(select(Auditoria).where(Auditoria.objeto == f"quinhao:{q['sofia']}",
                                               Auditoria.acao == "notificar")).one()
        assert ev.detalhe["canais"] == ["whatsapp", "email"]


def test_menor_o_representante_recebe_pelos_canais_cadastrados(demo):
    demo.moretti_partilha()
    assert _canais_recebidos(demo, "marco") == ["email", "sms", "whatsapp"]
    assert _canais_recebidos(demo, "luca") == []


def test_titular_escolhe_whatsapp_so(demo):
    ind = [{"beneficiario": "pedro", "percentual": 100, "canais": ["whatsapp"]}]
    demo.a("antonio", lambda s, a: c.publicar_instrucao(s, demo.sb, a, ind, ["helena", "rui", "beatriz"]))
    with demo.s() as s:
        hist = consultas.minha_sucessao(s, demo.sb, c.pessoa(s, demo.sb, "antonio"))["historico"]
        assert hist[0]["indicacoes"][0]["canais"] == ["whatsapp"]
    demo.almeida_partilha()
    assert _canais_recebidos(demo, "pedro") == ["whatsapp"]


def test_reenvio_da_busca_ativa_usa_os_mesmos_canais(demo):
    cid, q = demo.almeida_partilha()
    demo.avancar(8)
    demo.a("carlos", lambda s, a: c.registrar_contato(s, demo.sb, a, q["sofia"], "telefone", "localizado"))
    assert _canais_recebidos(demo, "sofia", "Seu código de acesso") == ["email", "whatsapp"]


def test_canal_desconhecido_e_recusado(demo):
    ind = [{"beneficiario": "pedro", "percentual": 100, "canais": ["pombo"]}]
    demo.recusa("antonio", lambda s, a: c.publicar_instrucao(s, demo.sb, a, ind, ["helena", "rui", "beatriz"]),
                RegraViolada)


def test_api_caixa_mostra_whatsapp(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import criar_app
    from app.servicos import seeds
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'wa.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p: {"X-Sandbox": sb, "X-Persona": p}  # noqa: E731
    cid = api.post("/api/eventos", headers=h("pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A",
        "documentos": [seeds.documento("pedro", "atestado_obito")]}).json()["caso_id"]
    for g in ("helena", "rui"):
        api.post(f"/api/casos/{cid}/confirmacoes", headers=h(g))
    canais = {m["canal"] for m in api.get("/api/caixa-de-entrada", headers=h("sofia")).json()}
    assert canais == {"whatsapp", "email"}
    ruim = api.post("/api/titular/instrucoes", headers=h("giulia"), json={
        "indicacoes": [{"beneficiario": "chiara", "percentual": 100, "canais": ["telegrama"]}],
        "guardioes": ["paolo", "elena", "bianchi"]})
    assert ruim.status_code == 422 and ruim.json()["erro"] == "dados_invalidos"
