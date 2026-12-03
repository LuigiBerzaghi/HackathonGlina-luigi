"""Cada regra de transferência do mercado secundário no backend: um caso que PERMITE e um que BLOQUEIA.

São as mesmas regras, na mesma ordem e com os mesmos códigos dos contratos (contracts/test/*.t.sol
testa o lado da rede). Aqui o teste passa pelo serviço que a API usa.
"""
import random

from app.dominio.erros import PermissaoNegada, RegraViolada
from app.motor import mercado as m
from app.servicos import mercado

from .conftest import c


def _end(demo, rotulo):
    with demo.s() as s:
        return mercado.carteira(s, demo.sb, rotulo).endereco


def _cotas(demo, rotulo):
    with demo.s() as s:
        return mercado.carteira(s, demo.sb, rotulo).cotas


def _transferir(demo, de, para, q):
    destino = _end(demo, para)
    return demo.a(de, lambda s, a: mercado.transferir(s, demo.sb, a, destino, q))


def _bloqueio(demo, persona, fn, codigo):
    e = demo.recusa(persona, fn, RegraViolada)
    assert e.contexto["codigo_bloqueio"] == codigo and e.contexto["regra"] == f"mercado:{m.NOMES[codigo]}"
    return e


def _bloqueia_transferencia(demo, de, para, q, codigo):
    destino = _end(demo, para)
    return _bloqueio(demo, de, lambda s, a: mercado.transferir(s, demo.sb, a, destino, q), codigo)


def _aprovar(demo, rotulo, sim=True, motivo="cadastro_concluido"):
    e = _end(demo, rotulo)
    demo.a("ana", lambda s, a: mercado.gestor_definir_aprovacao(s, demo.sb, a, e, sim, motivo))


def _torneira(demo, rotulo, centavos):
    with demo.s() as s:
        mercado.mover_dolares(s, demo.sb, None, mercado.carteira(s, demo.sb, rotulo), centavos, tipo="emissao",
                              papel="estrutura")


# ----------------------------------------------------------------- R1 e R2: as DUAS carteiras aprovadas
def test_R1R2_permite_entre_duas_carteiras_aprovadas(demo):
    _transferir(demo, "ines", "antonio", 100)
    assert _cotas(demo, "antonio") == 5100


def test_R2_bloqueia_destino_fora_da_lista(demo):
    e = _bloqueia_transferencia(demo, "ines", "otto", 100, m.DESTINATARIO_NAO_APROVADO)
    assert "Próximo passo" in e.mensagem
    assert _cotas(demo, "otto") == 0


def test_R2_permite_depois_que_a_gestao_aprova(demo):
    _aprovar(demo, "otto")
    _transferir(demo, "ines", "otto", 100)
    assert _cotas(demo, "otto") == 100


def test_R1_bloqueia_origem_fora_da_lista(demo):
    _aprovar(demo, "ines", False, "cadastro_vencido")
    _bloqueia_transferencia(demo, "ines", "antonio", 100, m.REMETENTE_NAO_APROVADO)


def test_beneficiario_nao_verificado_ainda_nao_recebe(demo):
    """A Sofia é cliente da demo, mas só entra na lista quando o cartório verifica a identidade dela."""
    _bloqueia_transferencia(demo, "ines", "sofia", 100, m.DESTINATARIO_NAO_APROVADO)


# ----------------------------------------------------------------- R4: carteira em sucessão
def test_R4_carteira_do_titular_em_sucessao_nao_envia_nem_recebe(demo):
    demo.almeida_comunicado()
    _bloqueia_transferencia(demo, "antonio", "ines", 100, m.CARTEIRA_EM_SUCESSAO)
    _bloqueia_transferencia(demo, "ines", "antonio", 100, m.CARTEIRA_EM_SUCESSAO)


def test_R4_sem_evento_a_carteira_do_titular_movimenta(demo):
    _transferir(demo, "antonio", "ines", 100)


# ----------------------------------------------------------------- R5: prazo mínimo de permanência
def test_R5_bloqueia_com_faltam_12_dias_e_libera_depois(demo):
    _aprovar(demo, "otto")
    _transferir(demo, "ines", "otto", 10)
    demo.avancar(18)
    e = _bloqueia_transferencia(demo, "otto", "ines", 10, m.PERMANENCIA_MINIMA)
    assert e.mensagem == ("Faltam 12 dias do prazo mínimo de permanência depois da última entrada de cotas. "
                          "Próximo passo: tentar de novo depois do prazo.")
    demo.avancar(12)
    _transferir(demo, "otto", "ines", 10)


# ----------------------------------------------------------------- R6: saldo livre (reservas)
def test_R6_saldo_insuficiente_e_reserva_de_oferta(demo):
    _bloqueia_transferencia(demo, "ines", "antonio", 2001, m.SALDO_INSUFICIENTE)
    demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 1500))
    _bloqueia_transferencia(demo, "ines", "antonio", 501, m.SALDO_INSUFICIENTE)
    _transferir(demo, "ines", "antonio", 500)


# ----------------------------------------------------------------- R7: limite de concentração
def test_R7_bloqueia_acima_de_10_por_cento_e_permite_no_limite(demo):
    # a tesouraria (demais cotistas) não é persona da demo: o teste usa o serviço direto
    with demo.s() as s:
        tes, ines = mercado.carteira(s, demo.sb, "tesouraria"), mercado.carteira(s, demo.sb, "ines")
        b = mercado.checar_movimento(s, demo.sb, tes, ines, 8001)
        assert b.codigo == m.LIMITE_CONCENTRACAO
        assert mercado.checar_movimento(s, demo.sb, tes, ines, 8000) is None
        mercado.mover_cotas(s, demo.sb, tes, ines, 8000, tipo="transferencia", papel="estrutura")
    assert _cotas(demo, "ines") == 10_000


def test_R7_custodiante_isento_pode_concentrar(demo):
    with demo.s() as s:
        tes, cus = mercado.carteira(s, demo.sb, "tesouraria"), mercado.carteira(s, demo.sb, "custodiante")
        mercado.mover_cotas(s, demo.sb, tes, cus, 50_000, tipo="transferencia", papel="estrutura")


# ----------------------------------------------------------------- R8: quantidade
def test_R8_quantidade_zero(demo):
    _bloqueia_transferencia(demo, "ines", "antonio", 0, m.QUANTIDADE_INVALIDA)


# ----------------------------------------------------------------- gestão da lista (papéis)
def test_so_a_gestao_mexe_na_lista_e_o_motivo_e_um_codigo(demo):
    otto = _end(demo, "otto")
    for persona in ("eduardo", "carlos", "sofia", "ines"):
        demo.recusa(persona, lambda s, a: mercado.gestor_definir_aprovacao(s, demo.sb, a, otto, True, "ok"),
                    PermissaoNegada)
    demo.recusa("ana", lambda s, a: mercado.gestor_definir_aprovacao(s, demo.sb, a, otto, True,
                                                                     "Otto Brandt, passaporte 123"), RegraViolada)
    tes = _end(demo, "tesouraria")
    demo.recusa("ana", lambda s, a: mercado.gestor_definir_aprovacao(s, demo.sb, a, tes, False, "x"), RegraViolada)


def test_na_trilha_a_aprovacao_e_so_endereco_e_sim_ou_nao(demo):
    from app.models import Auditoria
    from sqlalchemy import select
    _aprovar(demo, "otto")
    with demo.s() as s:
        ev = s.scalars(select(Auditoria).where(Auditoria.sandbox_id == demo.sb, Auditoria.acao == "aprovar_carteira")
                       .order_by(Auditoria.seq.desc())).first()
        assert set(ev.detalhe) == {"endereco", "aprovada", "motivo"}
        assert "Otto" not in str(ev.detalhe) and "otto" not in str(ev.detalhe)


def test_lista_publica_nao_tem_nome_nem_pais(demo):
    with demo.s() as s:
        lista = mercado.lista_publica(s, demo.sb)
    assert lista and all(set(x) == {"endereco", "aprovada"} for x in lista)


# ----------------------------------------------------------------- mercado comum entre clientes
def test_mercado_comum_oferta_proposta_aceite_liquidacao_com_historico(demo):
    _aprovar(demo, "otto")
    _torneira(demo, "otto", 1_000_000)
    oid = demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 500)).id
    # as cotas da Inês já passaram da carência: sem penalidade, a faixa é só a tela (US$ 10,00)
    _bloqueio(demo, "otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 990), m.PRECO_ABAIXO_DO_PISO)
    p1 = demo.a("otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 1000)).id
    p2 = demo.a("otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 1000)).id
    _bloqueio(demo, "otto", lambda s, a: mercado.aceitar(s, demo.sb, a, p2), m.SOMENTE_PARTE)
    demo.a("ines", lambda s, a: mercado.aceitar(s, demo.sb, a, p2))
    _bloqueio(demo, "ines", lambda s, a: mercado.aceitar(s, demo.sb, a, p1), m.OFERTA_INDISPONIVEL)
    r = demo.a("otto", lambda s, a: mercado.liquidar(s, demo.sb, a, p2))
    assert r["liquido_usd"] == 4940.0 and r["spread_usd"] == 50.0 and r["tarifa_usd"] == 10.0
    assert _cotas(demo, "otto") == 500 and _cotas(demo, "ines") == 1500
    with demo.s() as s:
        hist = mercado.oferta(s, demo.sb, oid)["historico"]
    assert [h["proposta_id"] for h in hist] == [p1, p2] and hist[1]["estado"] == "LIQUIDADA"


def test_oferta_comum_abaixo_do_minimo_e_recusada_na_oferta(demo):
    # Inês já passou da carência: piso = tela (US$ 10,00); com spread de 1 % e tarifa de US$ 10,00 o mínimo é 2 cotas
    assert demo.a("ines", lambda s, a: mercado.minha_carteira(s, demo.sb, a))["oferta_minima_cotas"] == 2
    e = _bloqueio(demo, "ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 1), m.VALOR_MENOR_QUE_CUSTOS)
    assert e.contexto.get("minimo_cotas") == 2
    assert demo.a("ines", lambda s, a: mercado.minha_carteira(s, demo.sb, a))["reservado_em_ofertas"] == 0  # nada ficou reservado
    demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 2))


def test_oferta_sem_minimo_viavel_nao_reserva_cotas(demo, monkeypatch):
    monkeypatch.setattr(m, "cotas_minimas", lambda *args, **kw: 0)
    e = _bloqueio(demo, "ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 1), m.VALOR_MENOR_QUE_CUSTOS)
    assert e.contexto["minimo_cotas"] == 0
    assert demo.a("ines", lambda s, a: mercado.minha_carteira(s, demo.sb, a))["reservado_em_ofertas"] == 0


def test_mercado_comum_sem_dolares_nao_propoe(demo):
    _aprovar(demo, "otto")
    oid = demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 500)).id
    _bloqueio(demo, "otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 1000), m.SALDO_MOEDA_INSUFICIENTE)


def test_mercado_comum_comprador_desaprovado_antes_da_liquidacao(demo):
    _aprovar(demo, "otto")
    _torneira(demo, "otto", 1_000_000)
    oid = demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 500)).id
    pid = demo.a("otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 1000)).id
    demo.a("ines", lambda s, a: mercado.aceitar(s, demo.sb, a, pid))
    _aprovar(demo, "otto", False, "cadastro_vencido")
    _bloqueio(demo, "ines", lambda s, a: mercado.liquidar(s, demo.sb, a, pid), m.DESTINATARIO_NAO_APROVADO)
    assert _cotas(demo, "ines") == 2000


def test_mercado_comum_vendedor_cancela_e_quem_propos_desiste(demo):
    _aprovar(demo, "otto")
    _torneira(demo, "otto", 1_000_000)
    oid = demo.a("ines", lambda s, a: mercado.ofertar(s, demo.sb, a, 500)).id
    pid = demo.a("otto", lambda s, a: mercado.propor(s, demo.sb, a, oid, 1000)).id
    _bloqueio(demo, "ines", lambda s, a: mercado.cancelar_proposta(s, demo.sb, a, pid), m.SOMENTE_PARTE)
    demo.a("otto", lambda s, a: mercado.cancelar_proposta(s, demo.sb, a, pid))
    _bloqueio(demo, "otto", lambda s, a: mercado.cancelar_oferta(s, demo.sb, a, oid), m.SOMENTE_PARTE)
    demo.a("ines", lambda s, a: mercado.cancelar_oferta(s, demo.sb, a, oid))
    with demo.s() as s:
        assert mercado.carteira(s, demo.sb, "ines").reservado == 0


def test_a_oferta_de_sucessao_so_o_cartorio_cancela(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    demo.a("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "venda_secundario"))
    with demo.s() as s:
        from app.models import Quinhao
        oid = mercado.oferta_ativa_do_quinhao(s, s.get(Quinhao, q["sofia"])).id
    for persona in ("sofia", "antonio", "ines"):
        _bloqueio(demo, persona, lambda s, a: mercado.cancelar_oferta(s, demo.sb, a, oid), m.SOMENTE_PARTE)


# ----------------------------------------------------------------- consulta = execução (propriedade)
def test_consulta_e_execucao_concordam_em_sequencias_aleatorias(demo):
    """Para pares, quantidades e momentos aleatórios: `verificar` diz 'permitida' exatamente quando a
    transferência passa, e o código do bloqueio é o mesmo (como o fuzz de CotaLina.t.sol)."""
    rnd = random.Random(7)
    pessoas = ["ines", "antonio", "otto", "sofia", "pedro", "giulia"]
    _aprovar(demo, "otto")
    for passo in range(120):
        de, para = rnd.sample(pessoas, 2)
        q = rnd.choice([0, 1, 10, 500, 2500, 9000])
        if rnd.random() < 0.1:
            demo.avancar(rnd.choice([1, 7, 31]))
        if rnd.random() < 0.08:
            alvo = rnd.choice(pessoas)
            _aprovar(demo, alvo, rnd.random() < 0.5, "sorteio_do_teste")
        with demo.s() as s:
            previsto = mercado.verificar(s, demo.sb, _end_s(s, demo.sb, de), _end_s(s, demo.sb, para), q)
        destino = _end(demo, para)
        try:
            demo.a(de, lambda s, a: mercado.transferir(s, demo.sb, a, destino, q))
            assert previsto["permitida"], (passo, de, para, q, previsto)
        except RegraViolada as e:
            assert not previsto["permitida"], (passo, de, para, q)
            assert e.contexto["codigo_bloqueio"] == previsto["codigo"], (passo, e.mensagem, previsto)


def _end_s(s, sb, rotulo):
    return mercado.carteira(s, sb, rotulo).endereco
