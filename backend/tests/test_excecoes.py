"""Testes 21–23: beneficiário menor e contestação."""
from app.dominio.erros import PermissaoNegada, RegraViolada
from app.models import Caso, Contestacao, Quinhao

from .conftest import c, doc


def _luca_documentado(demo, qid):
    demo.a("marco", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, qid, doc("marco", "identidade"), 0.92,
        [doc("marco", "vinculo"), doc("marco", "representante_legal")]))


def test_21_menor_so_custodia_representante_age(demo):
    _, q = demo.moretti_partilha()
    # Luca não age sozinho
    e = demo.recusa("luca", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["luca"], doc("marco", "identidade"), 0.95), PermissaoNegada)
    assert e.contexto["regra"] == "menor"
    _luca_documentado(demo, q["luca"])
    with demo.s() as s:
        p = c.parecer_atual(s, s.get(Quinhao, q["luca"]))
        assert p.resultado == "PENDENTE"                 # revisão obrigatória (B na partilha)
        assert p.saidas_permitidas == ["custodia_menor"]  # resgate vedado
        assert any(i["codigo"] == "menor" for i in p.itens)
    demo.a("ana", lambda s, a: c.revisar(s, demo.sb, a, q["luca"], "concluir", "Representante validado"))
    e = demo.recusa("marco", lambda s, a: c.escolher_saida(s, demo.sb, a, q["luca"], "resgate"), RegraViolada)
    assert e.contexto["regra"] == "saida_permitida"
    demo.a("marco", lambda s, a: c.escolher_saida(s, demo.sb, a, q["luca"], "custodia_menor"))
    demo.avancar(31)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["luca"], "luca-1"))
    assert ex.tipo == "custodia_menor" and ex.detalhes["cotas"] == 1400


def test_21b_menor_sem_documento_do_representante_pede_documentos(demo):
    _, q = demo.moretti_partilha()
    demo.a("marco", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["luca"], doc("marco", "identidade"), 0.92, [doc("marco", "vinculo")]))
    with demo.s() as s:
        p = c.parecer_atual(s, s.get(Quinhao, q["luca"]))
        assert p.resultado == "PEDE_DOCUMENTOS"
        assert "doc:representante_legal" in [i["codigo"] for i in p.itens if i["status"] == "faltando"]


def test_22_contestacao_da_chiara_suspende_o_caso_inteiro(demo):
    cid, q = demo.moretti_partilha()
    c_ = demo.a("chiara", lambda s, a: c.contestar(s, demo.sb, a, cid,
                                                   "A versão 2 foi feita sob pressão; deve valer a v1."))
    assert c_.alcance == "caso"
    assert demo.estado(Caso, cid) == "SUSPENSO"
    assert demo.estado(Quinhao, q["luca"]) == "CONTESTADO"
    assert demo.estado(Quinhao, q["chiara"]) == "CONTESTADO"
    # o sistema não decide: exige documento externo
    e = demo.recusa("ana", lambda s, a: c.decidir_contestacao(
        s, demo.sb, a, c_.id, "improcedente", "Sem provas", ""), RegraViolada)
    assert "não decide" in e.mensagem
    demo.a("ana", lambda s, a: c.decidir_contestacao(
        s, demo.sb, a, c_.id, "improcedente", "Acordo entre as partes", "ACORDO-FICTICIO-042"))
    assert demo.estado(Caso, cid) == "EM_PARTILHA"
    assert demo.estado(Quinhao, q["luca"]) == "NOTIFICADO"     # volta a esperar o representante
    assert demo.estado(Quinhao, q["chiara"]) == "NOTIFICADO"


def test_22b_contestacao_procedente_nega_o_quinhao(demo):
    cid, q = demo.moretti_partilha()
    _luca = q["luca"]
    con = demo.a("chiara", lambda s, a: c.contestar(s, demo.sb, a, cid, "Contesto a parte do Luca", _luca))
    demo.a("bruno", lambda s, a: c.decidir_contestacao(
        s, demo.sb, a, con.id, "procedente", "Decisão judicial anexa", "DECISAO-FICTICIA-7"))
    assert demo.estado(Quinhao, _luca) == "NEGADO"
    assert demo.estado(Quinhao, q["chiara"]) != "CONTESTADO"


def test_22c_em_jurisdicao_so_A_contestacao_suspende_so_o_quinhao(demo):
    """Se ninguém do caso envolve B, vale o alcance 'quinhao' de A."""
    from app.models import Pessoa
    from sqlalchemy import select
    with demo.s() as s:
        s.scalars(select(Pessoa).where(Pessoa.sandbox_id == demo.sb, Pessoa.chave == "sofia")).one().jurisdicao = "A"
    cid, q = demo.almeida_partilha()
    con = demo.a("pedro", lambda s, a: c.contestar(s, demo.sb, a, cid, "Percentual da Sofia", q["sofia"]))
    assert con.alcance == "quinhao"
    assert demo.estado(Caso, cid) == "EM_PARTILHA"
    assert demo.estado(Quinhao, q["sofia"]) == "CONTESTADO"
    assert demo.estado(Quinhao, q["pedro"]) == "NOTIFICADO"


def test_23_contestacao_depois_do_prazo_e_recusada(demo):
    cid, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.pedro_aprovado(q["pedro"])
    demo.avancar(31)
    e = demo.recusa("pedro", lambda s, a: c.contestar(s, demo.sb, a, cid, "Tarde demais"), RegraViolada)
    assert e.contexto["regra"] == "prazo_contestacao"
    with demo.s() as s:
        assert s.query(Contestacao).count() == 0


def test_estranho_nao_contesta(demo):
    cid, _ = demo.almeida_partilha()
    demo.recusa("chiara", lambda s, a: c.contestar(s, demo.sb, a, cid, "Não sou parte"), PermissaoNegada)


def test_analista_ligado_ao_caso_nao_decide(demo):
    """Segregação: quem confirmou ou é parte não revisa (simulado trocando o tipo de um guardião)."""
    from app.models import Pessoa
    from sqlalchemy import select
    cid, q = demo.almeida_partilha()
    with demo.s() as s:
        s.scalars(select(Pessoa).where(Pessoa.sandbox_id == demo.sb, Pessoa.chave == "rui")).one().tipo = "analista"
    demo.a("pedro", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.9, [doc("pedro", "vinculo")]))
    e = demo.recusa("rui", lambda s, a: c.revisar(s, demo.sb, a, q["pedro"], "concluir", "ok"), PermissaoNegada)
    assert e.contexto["regra"] == "segregacao"
