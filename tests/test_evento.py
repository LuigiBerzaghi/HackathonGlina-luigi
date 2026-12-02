"""Testes 8–11: evento sucessório, inatividade, confirmações e concorrência."""
from sqlalchemy import func, select

from app.dominio.erros import PermissaoNegada, RegraViolada
from app.models import AlertaProvaDeVida, Auditoria, Caso, Confirmacao, Quinhao

from .conftest import c, doc, em_paralelo


def test_08_inatividade_gera_so_prova_de_vida_nunca_caso(demo):
    """Alarme falso: António ficou 95 dias sem acessar (estava internado)."""
    abertos = demo.a(None, lambda s, a: c.verificar_inatividade(s, demo.sb))
    assert len(abertos) == 1
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Caso)) == 0
        assert s.scalar(select(func.count()).select_from(Quinhao)) == 0
    r = demo.a("antonio", lambda s, a: c.provar_vida(s, demo.sb, a))
    assert r == {"alertas_fechados": 1, "caso_revogado": None}
    with demo.s() as s:
        assert s.scalars(select(AlertaProvaDeVida)).first().estado == "RESPONDIDO"
    # rodar de novo não reabre: o acesso foi atualizado
    assert demo.a(None, lambda s, a: c.verificar_inatividade(s, demo.sb)) == []


def test_09_mesma_pessoa_confirma_duas_vezes_conta_uma(demo):
    cid = demo.almeida_comunicado()
    demo.a("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
    e = demo.recusa("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid), RegraViolada)
    assert e.contexto["regra"] == "confirmacao_unica"
    assert demo.estado(Caso, cid) == "AGUARDANDO_CONFIRMACOES"
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Confirmacao)) == 1


def test_10_quem_comunicou_nao_confirma(demo):
    """Helena comunica e tenta confirmar: segregação de funções."""
    caso = demo.a("helena", lambda s, a: c.comunicar_evento(
        s, demo.sb, a, "antonio", "A", [doc("pedro", "atestado_obito")]))
    e = demo.recusa("helena", lambda s, a: c.confirmar_evento(s, demo.sb, a, caso.id), PermissaoNegada)
    assert e.contexto["regra"] == "segregacao"


def test_10b_estranho_nao_confirma(demo):
    cid = demo.almeida_comunicado()
    demo.recusa("sofia", lambda s, a: c.confirmar_evento(s, demo.sb, a, cid), PermissaoNegada)


def test_11_confirmacoes_simultaneas_abrem_a_partilha_uma_vez(demo):
    cid = demo.almeida_comunicado()
    funcoes = [lambda p=p: demo.a(p, lambda s, a: c.confirmar_evento(s, demo.sb, a, cid))
               for p in ("helena", "rui", "beatriz")]
    resultados, erros = em_paralelo(funcoes)
    assert len(resultados) == 2 and len(erros) == 1          # a 3ª chega com o caso já confirmado
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Confirmacao)) == 2
        assert s.scalar(select(func.count()).select_from(Quinhao)) == 2   # partilha aberta UMA vez
        aberturas = s.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.acao == "abrir_partilha"))
        assert aberturas == 1
    assert demo.estado(Caso, cid) == "EM_PARTILHA"


def test_evento_em_B_exige_apostila_antes_das_confirmacoes(demo):
    caso = demo.a("paolo", lambda s, a: c.comunicar_evento(
        s, demo.sb, a, "giulia", "B", [doc("paolo", "atestado_obito")]))
    assert caso.estado == "COMUNICADO"
    demo.recusa("elena", lambda s, a: c.confirmar_evento(s, demo.sb, a, caso.id))
    demo.a("paolo", lambda s, a: c.enviar_documento_evento(
        s, demo.sb, a, caso.id, doc("paolo", "certidao_registro_apostilada")))
    assert demo.estado(Caso, caso.id) == "AGUARDANDO_CONFIRMACOES"


def test_um_caso_aberto_por_titular(demo):
    demo.almeida_comunicado()
    e = demo.recusa("carlos", lambda s, a: c.comunicar_evento(
        s, demo.sb, a, "antonio", "A", [doc("pedro", "atestado_obito")]), RegraViolada)
    assert e.contexto["regra"] == "caso_unico"
