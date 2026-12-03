"""Ponte com o D-9: o mercado secundário ligado à sucessão.

A regra de preço (cotação de tela, spread da estrutura e penalidade de saída antecipada), a venda do
quinhão da Sofia de ponta a ponta (oferta do cartório, proposta, aceite e liquidação na execução) e as
outras saídas movendo cotas pelas mesmas regras: portabilidade, custódia e resgate.
"""
from datetime import date

import pytest
from sqlalchemy import func, select

from app.dominio.erros import JaExecutado, RegraViolada
from app.models import Execucao, OfertaMercado, Quinhao
from app.motor import mercado as m
from app.motor import penalidade
from app.motor import regras as motor_regras
from app.servicos import mercado

from .conftest import c, doc

EST = motor_regras.estrutura()


def _carteira(demo, rotulo):
    with demo.s() as s:
        cart = mercado.carteira(s, demo.sb, rotulo)
        return {"id": cart.id, "endereco": cart.endereco, "aprovada": cart.aprovada, "cotas": cart.cotas,
                "reservado": cart.reservado, "centavos": cart.centavos, "em_sucessao": cart.em_sucessao,
                "carencia_inicio": cart.carencia_inicio}


def _bloqueio(demo, persona, fn, codigo):
    e = demo.recusa(persona, fn, RegraViolada)
    assert e.contexto.get("codigo_bloqueio") == codigo, (e.contexto, e.mensagem)
    return e


# ====================================================================== regra econômica
def test_parametros_do_yaml_iguais_aos_dos_contratos():
    p = EST.mercado
    assert (p.tela_centavos, p.spread_bps, p.tarifa_centavos) == (1000, 100, 1000)
    assert (p.permanencia_minima_dias, p.limite_concentracao_bps) == (30, 1000)
    assert EST.penalidade_maxima_bps == 800 and EST.carencia_meses == 24


def test_faixa_e_conta_da_sofia():
    """15 de 24 meses: penalidade 5 %. Piso US$ 9,50 (resgate), teto US$ 10,00 (tela), referência US$ 9,75."""
    assert m.penalidade_residual_bps(15, 24, 800) == 500
    assert m.faixa(1000, 500) == (950, 1000, 975)
    assert m.liquidacao(975, 3000, 100, 1000) == (2_925_000, 29_250, 1000, 2_894_750)
    sim = {s["saida"]: s for s in penalidade.simular(["portabilidade_custodiante", "resgate", "venda_secundario"],
                                                     3000, date(2026, 3, 1), date(2026, 12, 1), EST)}
    v, r = sim["venda_secundario"], sim["resgate"]
    assert r["liquido_usd"] == 28490.0
    assert v["piso_usd"] == 9.5 and v["cotacao_tela_usd"] == 10.0 and v["preco_referencia_usd"] == 9.75
    assert v["spread_usd"] == 292.5 and v["tarifa_usd"] == 10.0 and v["liquido_usd"] == 28947.5
    assert v["diferenca_vs_resgate_usd"] == 457.5 and v["recebe"] == "dinheiro"
    assert "US$ 457,50 a mais" in v["explicacao"] and "(2,5%) é maior que o spread" in v["explicacao"]


def test_perto_do_fim_da_carencia_a_venda_perde_e_o_simulador_mostra():
    """Chiara: 4 de 24 meses (1,33 %). Metade da penalidade (0,67 %) é menor que o spread (1 %)."""
    sim = {s["saida"]: s for s in penalidade.simular(["resgate", "venda_secundario"], 600,
                                                     date(2025, 4, 1), date(2026, 12, 1), EST)}
    assert sim["resgate"]["liquido_usd"] == 5910.0
    assert sim["venda_secundario"]["preco_referencia_usd"] == 9.93
    assert sim["venda_secundario"]["liquido_usd"] == 5888.42
    assert sim["venda_secundario"]["diferenca_vs_resgate_usd"] == -21.58
    assert "a menos" in sim["venda_secundario"]["explicacao"] and "é menor que o spread" in sim["venda_secundario"][
        "explicacao"]


def test_depois_da_carencia_nao_ha_desagio_e_resgatar_e_melhor():
    v = penalidade.calcular("venda_secundario", 1000, date(2024, 1, 1), date(2026, 12, 1), EST)
    assert v["piso_usd"] == v["cotacao_tela_usd"] == 10.0 and v["desagio_usd"] == 0.0
    r = penalidade.calcular("resgate", 1000, date(2024, 1, 1), date(2026, 12, 1), EST)
    assert v["liquido_usd"] < r["liquido_usd"]  # sem penalidade a evitar, o spread não compensa


def test_comprar_no_piso_e_resgatar_na_hora_nao_da_lucro():
    for meses in range(0, 25):
        pen = m.penalidade_residual_bps(meses, 24, 800)
        piso, teto, _ = m.faixa(1000, pen)
        for q in (1, 7, 600, 3000):
            resgate = max(teto * q - teto * q * pen // 10_000 - 1000, 0)
            assert resgate <= piso * q


# ====================================================================== a venda do quinhão da Sofia
def _sofia_escolhe_vender(demo):
    cid, q = demo.almeida_partilha()
    assert _carteira(demo, "antonio")["em_sucessao"], "o evento bloqueia a carteira do titular"
    assert not _carteira(demo, "sofia")["aprovada"]
    demo.sofia_aprovada(q["sofia"])
    assert _carteira(demo, "sofia")["aprovada"], "identidade verificada -> carteira aprovada (sim/não)"
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "venda_secundario"))
    with demo.s() as s:
        oferta = mercado.oferta_ativa_do_quinhao(s, s.get(Quinhao, q["sofia"]))
        oid = oferta.id
        assert oferta.sucessao and oferta.quantidade == 3000 and oferta.referencia.startswith("0x")
    assert _carteira(demo, "antonio")["reservado"] == 3000
    return cid, q, oid


def test_venda_do_quinhao_da_sofia_de_ponta_a_ponta(demo):
    cid, q, oid = _sofia_escolhe_vender(demo)
    sb = demo.sb
    # quem não está na lista não propõe; preço fora da faixa é bloqueado com o motivo
    _bloqueio(demo, "otto", lambda s, a: mercado.propor(s, sb, a, oid, 975), m.DESTINATARIO_NAO_APROVADO)
    _bloqueio(demo, "ines", lambda s, a: mercado.propor(s, sb, a, oid, 949), m.PRECO_ABAIXO_DO_PISO)
    _bloqueio(demo, "ines", lambda s, a: mercado.propor(s, sb, a, oid, 1001), m.PRECO_ACIMA_DA_TELA)
    _bloqueio(demo, "sofia", lambda s, a: mercado.propor(s, sb, a, oid, 975), m.MESMA_CARTEIRA)
    pid = demo.a("ines", lambda s, a: mercado.propor(s, sb, a, oid, 975)).id
    # só a beneficiária (ou o cartório) aceita; ninguém liquida por fora da execução
    _bloqueio(demo, "pedro", lambda s, a: mercado.aceitar(s, sb, a, pid), m.SOMENTE_PARTE)
    demo.a("sofia", lambda s, a: mercado.aceitar(s, sb, a, pid))
    _bloqueio(demo, "ines", lambda s, a: mercado.liquidar(s, sb, a, pid), m.SOMENTE_PARTE)
    # antes do prazo de contestação, o executor não executa
    demo.recusa("eduardo", lambda s, a: c.executar(s, sb, a, q["sofia"], "venda-0"), RegraViolada)

    tesouraria_antes = _carteira(demo, "tesouraria")["centavos"]
    demo.avancar(31)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, sb, a, q["sofia"], "venda-1"))
    assert ex.tipo == "venda_secundario"
    d = ex.detalhes
    assert d["preco_por_cota_usd"] == 9.75 and d["bruto_venda_usd"] == 29250.0
    assert d["spread_usd"] == 292.5 and d["tarifa_usd"] == 10.0 and d["liquido_usd"] == 28947.5
    assert "US$ 9,75" in d["explicacao"] and "US$ 28.947,50" in d["explicacao"]
    assert d["desagio_percentual"] == 2.5
    assert d["comprador"] == _carteira(demo, "ines")["endereco"]
    assert _carteira(demo, "sofia")["centavos"] == 2_894_750
    assert _carteira(demo, "ines")["cotas"] == 5000 and _carteira(demo, "ines")["centavos"] == 10_000_000 - 2_925_000
    assert _carteira(demo, "antonio")["cotas"] == 2000 and _carteira(demo, "antonio")["reservado"] == 0
    assert _carteira(demo, "tesouraria")["centavos"] - tesouraria_antes == 30_250
    assert _carteira(demo, "ines")["carencia_inicio"] == _carteira(demo, "antonio")["carencia_inicio"], \
        "quem compra herda a carência"
    assert demo.estado(Quinhao, q["sofia"]) == "EXECUTADO"
    # a mesma execução não acontece duas vezes, nem pelo cartório nem pelo mercado
    demo.recusa("eduardo", lambda s, a: c.executar(s, sb, a, q["sofia"], "venda-2"), JaExecutado)
    _bloqueio(demo, "sofia", lambda s, a: mercado.aceitar(s, sb, a, pid), m.PROPOSTA_INDISPONIVEL)


def test_sem_proposta_aceita_a_venda_nao_executa(demo):
    _, q, oid = _sofia_escolhe_vender(demo)
    demo.avancar(31)
    with demo.s() as s:
        cond = {x["condicao"]: x for x in c.condicoes_execucao(s, s.get(Quinhao, q["sofia"]))}
        assert not cond["regras_de_transferencia"]["ok"]
        assert "proposta aceita" in cond["regras_de_transferencia"]["detalhe"]
    e = demo.recusa("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "k"), RegraViolada)
    assert "proposta aceita" in e.mensagem
    # a Sofia pode mudar de ideia enquanto nada foi executado: a oferta cai e as cotas são liberadas
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "portabilidade_custodiante"))
    with demo.s() as s:
        assert s.get(OfertaMercado, oid).estado == "CANCELADA"
    assert _carteira(demo, "antonio")["reservado"] == 0
    _bloqueio(demo, "ines", lambda s, a: mercado.propor(s, demo.sb, a, oid, 975), m.OFERTA_INDISPONIVEL)
    demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "k2"))
    assert _carteira(demo, "custodiante")["cotas"] == 3000


def test_prova_de_vida_cancela_a_oferta_e_desbloqueia_a_carteira(demo):
    _, q, oid = _sofia_escolhe_vender(demo)
    pid = demo.a("ines", lambda s, a: mercado.propor(s, demo.sb, a, oid, 975)).id
    demo.a("sofia", lambda s, a: mercado.aceitar(s, demo.sb, a, pid))
    demo.a("antonio", lambda s, a: c.provar_vida(s, demo.sb, a))
    with demo.s() as s:
        assert s.get(OfertaMercado, oid).estado == "CANCELADA"
    antonio = _carteira(demo, "antonio")
    assert not antonio["em_sucessao"] and antonio["reservado"] == 0 and antonio["cotas"] == 5000
    # vivo e desbloqueado, ele volta a poder transferir para carteiras aprovadas
    ines = _carteira(demo, "ines")["endereco"]
    demo.a("antonio", lambda s, a: mercado.transferir(s, demo.sb, a, ines, 100))


def test_titular_em_sucessao_nao_vende_nem_transfere_por_fora(demo):
    demo.almeida_partilha()
    ines = _carteira(demo, "ines")["endereco"]
    _bloqueio(demo, "antonio", lambda s, a: mercado.transferir(s, demo.sb, a, ines, 100), m.CARTEIRA_EM_SUCESSAO)
    _bloqueio(demo, "antonio", lambda s, a: mercado.ofertar(s, demo.sb, a, 100), m.CARTEIRA_EM_SUCESSAO)


def test_menor_nao_vende_e_a_carteira_dele_nunca_entra_na_lista(demo):
    _, q = demo.moretti_partilha()
    demo.a("marco", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["luca"], doc("marco", "identidade"), 0.95,
        [doc("marco", "vinculo"), doc("marco", "representante_legal")]))
    demo.a("ana", lambda s, a: c.revisar(s, demo.sb, a, q["luca"], "concluir", "ok"))
    assert not _carteira(demo, "luca")["aprovada"]
    with demo.s() as s:
        assert c.parecer_atual(s, s.get(Quinhao, q["luca"])).saidas_permitidas == ["custodia_menor"]
    demo.recusa("marco", lambda s, a: c.escolher_saida(s, demo.sb, a, q["luca"], "venda_secundario"))
    demo.a("marco", lambda s, a: c.escolher_saida(s, demo.sb, a, q["luca"], "custodia_menor"))
    demo.avancar(31)
    demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["luca"], "luca-1"))
    assert _carteira(demo, "custodiante")["cotas"] == 1400 and _carteira(demo, "luca")["cotas"] == 0


def test_portabilidade_vai_para_a_carteira_aprovada_e_herda_carencia_e_permanencia(demo):
    _, q = demo.almeida_partilha()
    demo.pedro_aprovado(q["pedro"])
    demo.a("pedro", lambda s, a: c.escolher_saida(s, demo.sb, a, q["pedro"], "portabilidade_propria"))
    demo.avancar(16)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["pedro"], "pedro-1"))
    pedro = _carteira(demo, "pedro")
    assert ex.detalhes["movimento"]["para"] == pedro["endereco"]
    assert pedro["cotas"] == 2000 and pedro["carencia_inicio"] == _carteira(demo, "antonio")["carencia_inicio"]
    # recebeu agora: o prazo mínimo de permanência vale para ele revender
    e = _bloqueio(demo, "pedro", lambda s, a: mercado.ofertar(s, demo.sb, a, 100), m.PERMANENCIA_MINIMA)
    assert e.mensagem.startswith("Faltam 30 dias do prazo mínimo de permanência")
    demo.avancar(30)
    demo.a("pedro", lambda s, a: mercado.ofertar(s, demo.sb, a, 100))


def test_resgate_queima_as_cotas_do_quinhao_e_paga_na_carteira(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    with demo.s() as s:
        total_antes = mercado.total_cotas(s, demo.sb)
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "resgate"))
    demo.avancar(31)
    ex = demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "res-1"))
    with demo.s() as s:
        assert mercado.total_cotas(s, demo.sb) == total_antes - 3000
    assert _carteira(demo, "sofia")["centavos"] == round(ex.detalhes["liquido_usd"] * 100)


def test_cada_quinhao_move_cotas_uma_vez_mesmo_chamando_o_mercado_direto(demo):
    _, q = demo.almeida_partilha()
    demo.pedro_aprovado(q["pedro"])
    demo.a("pedro", lambda s, a: c.escolher_saida(s, demo.sb, a, q["pedro"], "portabilidade_propria"))
    demo.avancar(16)
    demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["pedro"], "p-1"))

    def de_novo(s, a):
        qq = s.get(Quinhao, q["pedro"])
        return mercado.executar_saida(s, demo.sb, qq, "portabilidade_propria", {}, a.id)
    _bloqueio(demo, "eduardo", de_novo, m.REFERENCIA_JA_USADA)
    with demo.s() as s:
        assert s.scalar(select(func.count()).select_from(Execucao).where(Execucao.quinhao_id == q["pedro"])) == 1


@pytest.mark.parametrize("saida", ["portabilidade_custodiante", "resgate", "venda_secundario"])
def test_beneficiaria_desaprovada_pela_gestao_bloqueia_a_execucao(demo, saida):
    """A lista vale até o último instante: se a carteira sai da lista, nada é pago a ela."""
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], saida))
    if saida == "venda_secundario":
        with demo.s() as s:
            oid = mercado.oferta_ativa_do_quinhao(s, s.get(Quinhao, q["sofia"])).id
        pid = demo.a("ines", lambda s, a: mercado.propor(s, demo.sb, a, oid, 975)).id
        demo.a("sofia", lambda s, a: mercado.aceitar(s, demo.sb, a, pid))
    sofia = _carteira(demo, "sofia")["endereco"]
    demo.a("ana", lambda s, a: mercado.gestor_definir_aprovacao(s, demo.sb, a, sofia, False, "cadastro_vencido"))
    demo.avancar(31)
    if saida == "portabilidade_custodiante":  # o dinheiro não vai para a Sofia: a custódia continua possível
        demo.a("eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "x"))
        return
    e = _bloqueio(demo, "eduardo", lambda s, a: c.executar(s, demo.sb, a, q["sofia"], "x"),
                  m.DESTINATARIO_NAO_APROVADO)
    assert "lista de aprovados" in e.mensagem
    assert demo.estado(Quinhao, q["sofia"]) == "PRONTO", "bloqueio desfaz tudo"
    assert _carteira(demo, "antonio")["cotas"] == 5000
