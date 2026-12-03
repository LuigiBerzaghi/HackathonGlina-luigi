"""Guardião que DISCORDA do evento: trilha, analista, revisão obrigatória, impasse e concorrência."""
import pytest
from sqlalchemy import func, select

from app.dominio.erros import PermissaoNegada, RegraViolada, TransicaoInvalida
from app.models import Auditoria, Caso, Mensagem, Pessoa, Quinhao, Recusa
from app.servicos import consultas

from .conftest import c, doc, em_paralelo


def _recusar(demo, persona, cid, motivo="Falei com ele ontem; está internado, mas vivo."):
    return demo.a(persona, lambda s, a: c.recusar_evento(s, demo.sb, a, cid, motivo))


def test_recusa_vai_para_a_trilha_sem_o_motivo_e_avisa_os_analistas(demo):
    cid = demo.almeida_comunicado()
    _recusar(demo, "beatriz", cid)
    with demo.s() as s:
        ev = s.scalars(select(Auditoria).where(Auditoria.acao == "recusar_evento")).one()
        assert ev.papel == "guardiao" and ev.detalhe["recusas"] == 1
        assert ev.detalhe["efeito"] == "revisao_humana_obrigatoria"
        assert "internado" not in str(ev.detalhe)                     # motivo não vai para a trilha
        ana = c.pessoa(s, demo.sb, "ana")
        assert s.scalar(select(func.count()).select_from(Mensagem).where(
            Mensagem.destinatario_id == ana.id, Mensagem.assunto == "Guardião discordou do evento")) == 1
        fila = consultas.fila_analista(s, demo.sb, ana)
        assert fila["recusas"][0]["guardiao"] == "beatriz" and "internado" in fila["recusas"][0]["motivo"]
        assert s.get(Caso, cid).estado == "AGUARDANDO_CONFIRMACOES"   # 2 de 3 ainda é possível


def test_recusa_torna_a_revisao_obrigatoria_mesmo_em_A(demo):
    """Em A a revisão pode ser dispensada — mas não se um guardião discordou."""
    cid = demo.almeida_comunicado()
    _recusar(demo, "beatriz", cid)
    demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    demo.a("rui", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    q = demo.quinhoes(cid)
    demo.a("pedro", lambda s, a: c.enviar_identidade(s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.9,
                                                      [doc("pedro", "vinculo")]))
    assert demo.estado(Quinhao, q["pedro"]) == "EM_REVISAO"
    e = demo.recusa("ana", lambda s, a: c.revisar(s, demo.sb, a, q["pedro"], "dispensar", "simples"), RegraViolada)
    assert e.contexto["regra"] == "recusa_guardiao"
    with demo.s() as s:
        fila = consultas.fila_analista(s, demo.sb, c.pessoa(s, demo.sb, "ana"))
        assert fila["revisoes"][0]["pode_dispensar"] is False and "recusa_guardiao" in fila["revisoes"][0]["fontes"]
        p = c.parecer_atual(s, s.get(Quinhao, q["pedro"]))
        item = next(i for i in p.itens if i["codigo"] == "revisao_humana")
        assert "recusa_guardiao" in item["fontes"] and "guardião discordou" in p.explicacao
    demo.a("ana", lambda s, a: c.revisar(s, demo.sb, a, q["pedro"], "concluir", "Conferido com a família"))
    assert demo.estado(Quinhao, q["pedro"]) == "PRAZO_CONTESTACAO"


def test_duas_recusas_tornam_k_impossivel_e_o_caso_vai_para_analise_humana(demo):
    cid = demo.almeida_comunicado()
    _recusar(demo, "beatriz", cid)
    _recusar(demo, "rui", cid)
    assert demo.estado(Caso, cid) == "ANALISE_HUMANA"
    e = demo.recusa("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid), TransicaoInvalida)
    assert "em análise humana" in e.mensagem and "ANALISE_HUMANA" not in e.mensagem  # rótulo, não código cru
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Quinhao).where(Quinhao.caso_id == cid)) == 0
        fila = consultas.fila_analista(s, demo.sb, c.pessoa(s, demo.sb, "ana"))
        assert fila["impasses"] == [{"caso_id": cid, "protocolo": s.get(Caso, cid).protocolo,
                                     "recusas": 2, "confirmacoes_feitas": 0, "necessarias": 2}]


def test_analista_arquiva_o_impasse_citando_documento_externo(demo):
    cid = demo.almeida_comunicado()
    _recusar(demo, "beatriz", cid)
    _recusar(demo, "rui", cid)
    demo.recusa("ana", lambda s, a: c.arquivar_caso(s, demo.sb, a, cid, "ok", ""), RegraViolada)
    demo.recusa("eduardo", lambda s, a: c.arquivar_caso(s, demo.sb, a, cid, "ok", "DOC"), PermissaoNegada)
    demo.a("ana", lambda s, a: c.arquivar_caso(s, demo.sb, a, cid, "Guardiões apontam erro no comunicado",
                                               "OFICIO-FICTICIO-42"))
    assert demo.estado(Caso, cid) == "ARQUIVADO"
    # a instrução descongela e um novo comunicado pode ser feito no futuro
    novo = demo.almeida_comunicado()
    assert novo != cid and demo.estado(Caso, novo) == "AGUARDANDO_CONFIRMACOES"


def test_prova_de_vida_revoga_o_caso_em_analise_humana(demo):
    """O motivo mais provável da recusa: o titular está vivo."""
    cid = demo.almeida_comunicado()
    _recusar(demo, "beatriz", cid)
    _recusar(demo, "rui", cid)
    demo.a("antonio", lambda s, a: c.provar_vida(s, demo.sb, a))
    assert demo.estado(Caso, cid) == "REVOGADO"


@pytest.mark.parametrize("persona,erro", [("joana", PermissaoNegada), ("sofia", PermissaoNegada),
                                          ("ana", PermissaoNegada)])
def test_so_guardiao_da_versao_congelada_recusa(demo, persona, erro):
    cid = demo.almeida_comunicado()
    demo.recusa(persona, lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "não"), erro)


def test_comunicante_guardiao_nao_recusa_e_conta_para_o_impasse(demo):
    """Paolo comunica o caso Moretti: sobram 2 guardiões aptos; uma recusa já impede 2 de 3."""
    sb = demo.sb
    caso = demo.a("paolo", lambda s, a: c.comunicar_evento(
        s, sb, a, "giulia", "B", [doc("paolo", "atestado_obito"), doc("paolo", "certidao_registro_apostilada")]))
    demo.recusa("paolo", lambda s, a: c.recusar_evento(s, sb, a, caso.id, "x"), PermissaoNegada)
    _recusar(demo, "bianchi", caso.id)
    assert demo.estado(Caso, caso.id) == "ANALISE_HUMANA"


def test_cada_guardiao_se_manifesta_uma_vez(demo):
    cid = demo.almeida_comunicado()
    demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    e = demo.recusa("helena", lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "mudei de ideia"), RegraViolada)
    assert e.contexto["regra"] == "guardiao_ja_se_manifestou"
    _recusar(demo, "beatriz", cid)
    e = demo.recusa("beatriz", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid), RegraViolada)
    assert e.contexto["regra"] == "guardiao_ja_se_manifestou"
    demo.recusa("beatriz", lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "de novo"), RegraViolada)


def test_recusa_depois_do_evento_confirmado_e_recusada(demo):
    cid, _ = demo.almeida_partilha()
    demo.recusa("beatriz", lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "tarde"), TransicaoInvalida)


def test_recusa_sem_motivo_e_recusada(demo):
    cid = demo.almeida_comunicado()
    demo.recusa("beatriz", lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "   "), RegraViolada)


# ---------------------------------------------------------------- concorrência
def _estado_e_contagens(demo, cid):
    with demo.s() as s:
        n_rec = s.scalar(select(func.count()).select_from(Recusa).where(Recusa.caso_id == cid))
        n_q = s.scalar(select(func.count()).select_from(Quinhao).where(Quinhao.caso_id == cid))
        impasses = s.scalar(select(func.count()).select_from(Auditoria).where(
            Auditoria.caso_id == cid, Auditoria.acao == "impasse"))
        return s.get(Caso, cid).estado, n_rec, n_q, impasses


def test_concorrente_confirmacao_e_recusa_que_decidem_o_caso(demo):
    """Helena já confirmou. Rui confirma e Beatriz discorda AO MESMO TEMPO: o resultado é coerente
    em qualquer ordem — o evento é confirmado uma vez, a recusa conta ou é barrada, nunca as duas coisas."""
    cid = demo.almeida_comunicado()
    demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    _, erros = em_paralelo([
        lambda: demo.a("rui", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid)),
        lambda: demo.a("beatriz", lambda s, a: c.recusar_evento(s, demo.sb, a, cid, "discordo")),
    ])
    estado, n_rec, n_q, _ = _estado_e_contagens(demo, cid)
    assert estado == "EM_PARTILHA" and n_q == 2
    if n_rec == 1:   # a recusa entrou antes: o caso segue (2 de 3), com revisão obrigatória
        assert erros == []
    else:            # a confirmação fechou o evento antes: a recusa chegou tarde
        assert len(erros) == 1 and isinstance(erros[0], TransicaoInvalida)


def test_concorrente_duas_recusas_geram_um_unico_impasse(demo):
    cid = demo.almeida_comunicado()
    _, erros = em_paralelo([
        lambda: _recusar(demo, "rui", cid),
        lambda: _recusar(demo, "beatriz", cid),
    ])
    assert erros == []
    assert _estado_e_contagens(demo, cid) == ("ANALISE_HUMANA", 2, 0, 1)


def test_concorrente_uma_confirmacao_e_duas_recusas_sempre_param_em_analise_humana(demo):
    cid = demo.almeida_comunicado()
    em_paralelo([
        lambda: demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid)),
        lambda: _recusar(demo, "rui", cid),
        lambda: _recusar(demo, "beatriz", cid),
    ])
    estado, n_rec, n_q, impasses = _estado_e_contagens(demo, cid)
    assert (estado, n_rec, n_q, impasses) == ("ANALISE_HUMANA", 2, 0, 1)


def test_concorrente_mesmo_guardiao_confirma_e_recusa_so_uma_vale(demo):
    cid = demo.almeida_comunicado()
    _, erros = em_paralelo([
        lambda: demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid)),
        lambda: _recusar(demo, "helena", cid),
    ])
    assert len(erros) == 1 and erros[0].contexto.get("regra") == "guardiao_ja_se_manifestou"


def test_api_recusa_e_arquivamento(tmp_path):
    from tests.cliente import TestClient
    from app.main import criar_app
    from app.servicos import seeds
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'rec.db'}"))
    sb = api.post("/api/demo/sandbox").json()["sandbox"]
    h = lambda p: {"X-Sandbox": sb, "X-Persona": p}  # noqa: E731
    cid = api.post("/api/eventos", headers=h("pedro"), json={
        "titular": "antonio", "jurisdicao_obito": "A",
        "documentos": [seeds.documento("pedro", "atestado_obito")]}).json()["caso_id"]
    assert api.post(f"/api/casos/{cid}/recusas", headers=h("sofia"), json={"motivo": "x"}).status_code == 403
    r = api.post(f"/api/casos/{cid}/recusas", headers=h("rui"), json={"motivo": "Ele está vivo"})
    assert r.status_code == 200 and r.json() == {"estado": "AGUARDANDO_CONFIRMACOES", "recusas": 1,
                                                  "confirmacoes_necessarias": 2}
    assert api.get(f"/api/casos/{cid}", headers=h("rui")).json()["minha_manifestacao"] == "discordou"
    assert api.post(f"/api/casos/{cid}/recusas", headers=h("beatriz"),
                    json={"motivo": "Ele está vivo"}).json()["estado"] == "ANALISE_HUMANA"
    r = api.post(f"/api/casos/{cid}/arquivamento", headers=h("bruno"),
                 json={"justificativa": "Comunicado indevido", "documento_externo": "OFICIO-1"})
    assert r.status_code == 200 and r.json()["estado"] == "ARQUIVADO"
