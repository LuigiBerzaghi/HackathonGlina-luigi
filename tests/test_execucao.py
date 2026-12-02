"""Testes 24–25 e o fluxo completo: execução, idempotência, revogação concorrente."""
from sqlalchemy import func, select

from app.dominio.erros import JaExecutado, PermissaoNegada, RegraViolada
from app.models import Caso, Execucao, Quinhao

from .conftest import c, em_paralelo


def _sofia_pronta(demo):
    cid, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "resgate"))
    demo.avancar(31)
    assert demo.estado(Quinhao, q["sofia"]) == "PRONTO"
    return cid, q


def test_fluxo_completo_almeida(demo):
    cid, q = _sofia_pronta(demo)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "sofia-1"))
    assert ex.tipo == "resgate" and ex.detalhes["cotas"] == 3000
    assert ex.detalhes["bruto_usd"] == 30000.0
    # Pedro: portabilidade para a própria carteira (A permite)
    demo.pedro_aprovado(q["pedro"])
    demo.a("pedro", lambda s, a: c.escolher_saida(s, demo.sb, a, q["pedro"], "portabilidade_propria"))
    demo.avancar(16)
    demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["pedro"], "pedro-1"))
    assert demo.estado(Caso, cid) == "ENCERRADO"


def test_execucao_antes_do_prazo_e_bloqueada_com_motivo(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "resgate"))
    e = demo.recusa("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "k"), RegraViolada)
    assert "prazo_vencido" in e.contexto["pendentes"]


def test_so_executor_executa(demo):
    _, q = _sofia_pronta(demo)
    for persona in ("ana", "sofia", "carlos", "auditoria"):
        demo.recusa(persona, lambda s, a: c.executar(s, demo.sb, a, q["sofia"], f"k-{persona}"), PermissaoNegada)


def test_24_vinte_execucoes_simultaneas_geram_uma(demo):
    _, q = _sofia_pronta(demo)
    funcoes = [lambda i=i: demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], f"chave-{i}"))
               for i in range(20)]
    resultados, erros = em_paralelo(funcoes)
    assert len(resultados) == 1 and len(erros) == 19
    assert all(isinstance(e, (JaExecutado, RegraViolada)) for e in erros)
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Execucao)) == 1


def test_24b_mesma_chave_repetida_devolve_a_mesma_execucao(demo):
    _, q = _sofia_pronta(demo)
    funcoes = [lambda: demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "duplo-clique"))
               for _ in range(5)]
    resultados, erros = em_paralelo(funcoes)
    assert not erros and len({r.id for r in resultados}) == 1


def test_25_revogacao_e_execucao_simultaneas_um_so_vencedor(demo):
    cid, q = _sofia_pronta(demo)
    revogar = lambda: demo.a("antonio", lambda s, a: c.provar_vida(s, demo.sb, a))  # noqa: E731
    executar = lambda: demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "corrida"))  # noqa: E731
    resultados, erros = em_paralelo([revogar, executar])
    assert len(resultados) == 1 and len(erros) == 1
    with demo.s() as s:
        execucoes = s.scalar(select(func.count()).select_from(Execucao))
        estado_caso = s.get(Caso, cid).estado
    if estado_caso == "REVOGADO":
        assert execucoes == 0
    else:
        assert execucoes == 1 and isinstance(erros[0], RegraViolada)


def test_revogacao_pelo_titular_antes_da_execucao(demo):
    """Titular estava vivo e internado: prova de vida derruba o caso, nada é transferido."""
    cid, q = _sofia_pronta(demo)
    r = demo.a("antonio", lambda s, a: c.provar_vida(s, demo.sb, a))
    assert r["caso_revogado"] == cid
    assert demo.estado(Caso, cid) == "REVOGADO"
    assert demo.estado(Quinhao, q["sofia"]) == "REVOGADO"
    demo.recusa("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "depois"), RegraViolada)


def test_penalidade_e_explicada(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    with demo.s() as s:
        sim = {x["saida"]: x for x in c.simular_saidas(s, s.get(Quinhao, q["sofia"]))}
    r = sim["resgate"]
    assert r["carencia_restante_meses"] == 15
    assert r["penalidade_percentual"] == 5.0 and r["penalidade_usd"] == 1500.0 and r["liquido_usd"] == 28490.0
    assert "8% × 15/24 = 5%" in r["explicacao"]
    assert sim["portabilidade_custodiante"]["penalidade_usd"] == 0.0


def test_chave_de_idempotencia_vale_por_sandbox(fabrica):
    """Dois visitantes da demo usam a mesma chave (a do roteiro): cada um tem a sua execução."""
    from .conftest import Demo
    for _ in range(2):
        d = Demo(fabrica)
        cid, q = d.almeida_partilha()
        d.pedro_aprovado(q["pedro"])
        d.a("pedro", lambda s, a: c.escolher_saida(s, d.sb, a, q["pedro"], "portabilidade_propria"))
        d.avancar(16)
        ex = d.a("eduardo", lambda s, a: c.executar(s, d.sb, a, q["pedro"], "tour-sofia-1"))
        assert ex.quinhao_id == q["pedro"]
        assert d.violacoes() == []
