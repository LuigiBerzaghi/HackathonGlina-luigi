"""Testes 12–20: verificação de identidade e motor de jurisdições."""
from datetime import date

import pytest

from app.dominio.erros import RegraViolada
from app.models import Parecer, Quinhao
from app.motor import regras as motor_regras
from app.servicos import seeds

from .conftest import c, doc


def _parecer(demo, qid):
    with demo.s() as s:
        return c.parecer_atual(s, s.get(Quinhao, qid))


def test_12_facial_abaixo_do_minimo_e_recusado(demo):
    _, q = demo.almeida_partilha()
    e = demo.recusa("sofia", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.87), RegraViolada)
    assert e.contexto["regra"] == "facial_minimo" and "0,90" in e.mensagem   # B exige 0,90 (formato brasileiro)
    assert e.contexto["fontes"] == ["B"] and "Bruma" in e.mensagem
    assert demo.estado(Quinhao, q["sofia"]) == "NOTIFICADO"
    # Pedro mora em A: 0,87 passa (mínimo de A é 0,85)
    demo.a("pedro", lambda s, a: c.enviar_identidade(s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.87))


def test_13_documento_autentico_mas_insuficiente_pede_documentos(demo):
    """Identidade e vínculo da Sofia são autênticos, mas B também exige residência fiscal."""
    _, q = demo.almeida_partilha()
    demo.a("sofia", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.95, [doc("sofia", "vinculo")]))
    p = _parecer(demo, q["sofia"])
    assert p.resultado == "PEDE_DOCUMENTOS"
    falta = [i for i in p.itens if i["status"] == "faltando"]
    assert [i["codigo"] for i in falta][0] == "doc:residencia_fiscal"
    assert falta[0]["fontes"] == ["B·documentos"]
    assert demo.estado(Quinhao, q["sofia"]) == "PEDE_DOCUMENTOS"


def test_13b_documento_adulterado_gera_nega(demo):
    _, q = demo.almeida_partilha()
    falso = seeds.documentos.adulterar(doc("pedro", "vinculo"), relacao="filho único")
    demo.a("pedro", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.9, [falso]))
    p = _parecer(demo, q["pedro"])
    assert p.resultado == "NEGA" and "assinatura válida" in p.explicacao
    assert demo.estado(Quinhao, q["pedro"]) == "NEGADO"


def test_13c_documento_de_outra_pessoa_e_recusado(demo):
    _, q = demo.almeida_partilha()
    e = demo.recusa("sofia", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.95, [doc("pedro", "vinculo")]), RegraViolada)
    assert e.contexto["regra"] == "documento_pertinente"


def test_14_sofia_em_B_nao_recebe_em_carteira_propria(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    p = _parecer(demo, q["sofia"])
    assert p.resultado == "APROVA"
    assert "portabilidade_propria" not in p.saidas_permitidas
    assert set(p.saidas_permitidas) == {"portabilidade_custodiante", "resgate", "venda_secundario"}
    e = demo.recusa("sofia", lambda s, a: c.escolher_saida(s, demo.sb, a, q["sofia"], "portabilidade_propria"),
                    RegraViolada)
    assert e.contexto["regra"] == "saida_permitida"


def test_15_pedro_em_A_pode_receber_direto(demo):
    _, q = demo.almeida_partilha()
    demo.pedro_aprovado(q["pedro"])
    p = _parecer(demo, q["pedro"])
    assert p.resultado == "APROVA" and "portabilidade_propria" in p.saidas_permitidas


def test_16_caso_B_sem_analista_fica_pendente_mesmo_com_duas_confirmacoes(demo):
    """O exemplo do guia: em B, faltando a revisão do analista, o caso não avança."""
    _, q = demo.almeida_partilha()
    demo.a("sofia", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.95,
        [doc("sofia", "vinculo"), doc("sofia", "residencia_fiscal")]))
    p = _parecer(demo, q["sofia"])
    assert p.resultado == "PENDENTE"
    item = next(i for i in p.itens if i["codigo"] == "revisao_humana")
    assert item["status"] == "faltando" and item["fontes"] == ["B·revisao_humana"]
    evento = next(i for i in p.itens if i["codigo"] == "evento_confirmado")
    assert evento["status"] == "cumprido"
    assert demo.estado(Quinhao, q["sofia"]) == "EM_REVISAO"


def test_17_revisao_recomendada_em_A_dispensada_com_justificativa(demo):
    _, q = demo.almeida_partilha()
    demo.a("pedro", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["pedro"], doc("pedro", "identidade"), 0.9, [doc("pedro", "vinculo")]))
    demo.recusa("ana", lambda s, a: c.revisar(s, demo.sb, a, q["pedro"], "dispensar", "  "), RegraViolada)
    demo.a("ana", lambda s, a: c.revisar(s, demo.sb, a, q["pedro"], "dispensar", "Só jurisdição A, docs ok"))
    assert demo.estado(Quinhao, q["pedro"]) == "PRAZO_CONTESTACAO"


def test_18_revisao_obrigatoria_em_B_nao_pode_ser_dispensada(demo):
    _, q = demo.almeida_partilha()
    demo.a("sofia", lambda s, a: c.enviar_identidade(
        s, demo.sb, a, q["sofia"], doc("sofia", "identidade"), 0.95,
        [doc("sofia", "vinculo"), doc("sofia", "residencia_fiscal")]))
    e = demo.recusa("ana", lambda s, a: c.revisar(s, demo.sb, a, q["sofia"], "dispensar", "pressa"), RegraViolada)
    assert e.contexto["regra"] == "revisao_obrigatoria"
    assert demo.estado(Quinhao, q["sofia"]) == "EM_REVISAO"


def test_19_regra_fora_de_vigencia_nao_e_aplicada(demo):
    """Uma versão futura de B (que liberaria recebimento direto) ainda não vale."""
    with demo.s() as s:
        texto = (motor_regras.PASTA_REGRAS / "B.yaml").read_text(encoding="utf-8")
        futura = motor_regras.ler_yaml(texto.replace('versao: "2026.11.1"', 'versao: "2099.1.1"')
                                       .replace("vigente_desde: 2026-01-01", "vigente_desde: 2099-01-01")
                                       .replace("recebimento_direto: vedado", "recebimento_direto: permitido"))
        motor_regras.salvar(s, demo.sb, futura)
        r = motor_regras.vigente(s, demo.sb, "B", date(2026, 12, 1))
        assert r.versao == "2026.11.1" and r.recebimento_direto == "vedado"
        with pytest.raises(RegraViolada):
            motor_regras.vigente(s, demo.sb, "B", date(2025, 6, 1))   # antes de qualquer versão


def test_20_jurisdicao_C_entra_por_yaml_sem_mudar_codigo(demo):
    with demo.s() as s:
        antes = motor_regras.combinar_caso(s, demo.sb, date(2026, 12, 1), "A", ["A"])
        assert antes.confirmacoes.valor == 2
        with pytest.raises(RegraViolada):
            motor_regras.combinar_caso(s, demo.sb, date(2026, 12, 1), "A", ["C"])  # C ainda não existe
        texto = (motor_regras.PASTA_REGRAS / "exemplos" / "C.yaml").read_text(encoding="utf-8")
        motor_regras.salvar(s, demo.sb, motor_regras.ler_yaml(texto))
        depois = motor_regras.combinar_caso(s, demo.sb, date(2026, 12, 1), "A", ["C"])
        assert depois.confirmacoes.valor == 3 and depois.confirmacoes.fontes == ["C"]
        rq = motor_regras.combinar_quinhao(s, demo.sb, date(2026, 12, 1), "A", "C", 40, 30000,
                                           depois.contestacao_suspende)
        assert rq.revisao.valor == "obrigatoria" and rq.revisao.fontes == ["C"]   # acima de US$ 25.000
        assert rq.prazo_dias.valor == 45


def test_20b_yaml_invalido_e_recusado(demo):
    with pytest.raises(RegraViolada):
        motor_regras.ler_yaml("jurisdicao: D\nconfirmacoes: {necessarias: 4, de: 3}\n")


def test_parecer_guarda_versoes_das_regras(demo):
    _, q = demo.almeida_partilha()
    demo.sofia_aprovada(q["sofia"])
    with demo.s() as s:
        pareceres = s.query(Parecer).filter_by(quinhao_id=q["sofia"]).all()
        assert all(p.versoes_regras == {"A": "2026.11.1", "B": "2026.11.1"} for p in pareceres)
