"""As 8 invariantes — o que NUNCA pode acontecer — checadas de forma independente.

Este verificador NÃO reaproveita a lógica dos serviços: ele relê o banco e a
trilha e reconstrói os fatos. Se um serviço tiver bug, o verificador acusa.
Usado pelos testes (sequências aleatórias) e pela rota GET /api/auditoria/invariantes.
"""
from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Auditoria,
    Carteira,
    Caso,
    Confirmacao,
    Contestacao,
    Execucao,
    Instrucao,
    MovimentoMercado,
    OfertaMercado,
    Parecer,
    Pessoa,
    Quinhao,
    Recusa,
)
from app.servicos import auditoria
from app.servicos.relogio import idade, utc

DESCRICAO = {
    1: "Nenhuma execução sem evento confirmado, parecer favorável, revisão, prazo vencido sem contestação e escolha.",
    2: "No máximo uma execução por quinhão.",
    3: "Toda instrução vigente soma 100% e não repete beneficiário; uma vigente por titular.",
    4: "O caso usa a instrução vigente no momento do evento; mudanças posteriores nunca entram.",
    5: "Confirmações e recusas: cada guardião se manifesta uma vez (confirma OU discorda), só guardiões da "
       "instrução congelada, nunca quem comunicou.",
    6: "Caso revogado ou arquivado nunca executa.",
    7: "Menor nunca recebe em carteira própria, resgata nem vende no mercado secundário.",
    8: "Toda mudança de estado está na trilha e a cadeia de hash fecha.",
    9: "Mercado secundário: nenhuma cota ou dólar de teste se move se a carteira de origem ou a de destino não "
       "estava na lista de aprovados naquele momento; a carteira do titular em sucessão só se move pelo cartório.",
    10: "Mercado secundário: cotas e dólares se conservam (o saldo de cada carteira é a soma dos seus movimentos) "
        "e o reservado em ofertas nunca passa do saldo.",
    11: "Sucessão no mercado: cada quinhão movimenta cotas uma única vez, sempre junto com a sua execução, para o "
        "destino que a saída escolhida manda (beneficiário, custodiante, queima no resgate ou comprador na venda).",
    12: "A soma das cotas dos quinhões corresponde ao saldo congelado ao abrir a partilha.",
}

# ação na trilha -> efeito na lista de aprovados / no bloqueio de sucessão (relidos de forma independente)
_LISTA = {"aprovar_carteira": True, "desaprovar_carteira": False}
_SUCESSAO = {"bloquear_carteira": True, "desbloquear_carteira": False}
_DESTINO_DA_SAIDA = {"portabilidade_propria": "beneficiario", "portabilidade_custodiante": "custodiante",
                     "custodia_menor": "custodiante", "resgate": None, "venda_secundario": "comprador"}


def checar(s: Session, sb: str) -> list[str]:
    v: list[str] = []
    execs = s.scalars(select(Execucao).where(Execucao.sandbox_id == sb)).all()

    # I2
    for qid, n in Counter(e.quinhao_id for e in execs).items():
        if n > 1:
            v.append(f"I2: quinhão {qid} executado {n} vezes")

    for ex in execs:
        q = s.get(Quinhao, ex.quinhao_id)
        caso = s.get(Caso, q.caso_id)
        t = utc(ex.instante)
        # I1
        conf = [c for c in s.scalars(select(Confirmacao).where(Confirmacao.caso_id == caso.id))
                if utc(c.instante) <= t]
        if len({c.guardiao_id for c in conf}) < caso.confirmacoes_necessarias:
            v.append(f"I1: execução {ex.id} sem confirmações suficientes")
        pareceres = [p for p in s.scalars(select(Parecer).where(Parecer.quinhao_id == q.id).order_by(Parecer.id))
                     if utc(p.instante) <= t]
        ultimo = pareceres[-1] if pareceres else None
        if ultimo is None or ultimo.resultado != "APROVA" or ex.tipo not in ultimo.saidas_permitidas:
            v.append(f"I1: execução {ex.id} sem parecer APROVA com a saída permitida")
        elif not any(i["codigo"] == "revisao_humana" and i["status"] == "cumprido" for i in ultimo.itens):
            v.append(f"I1: execução {ex.id} sem revisão concluída")
        if q.prazo_fim is None or utc(q.prazo_fim) > t:
            v.append(f"I1: execução {ex.id} antes do fim do prazo de contestação")
        for c in s.scalars(select(Contestacao).where(Contestacao.caso_id == caso.id)):
            atinge = c.alcance == "caso" or c.quinhao_id in (None, q.id)
            aberta_no_momento = utc(c.aberta_em) <= t and (c.decidida_em is None or utc(c.decidida_em) > t)
            if atinge and aberta_no_momento:
                v.append(f"I1: execução {ex.id} com contestação {c.id} aberta")
        escolha = s.scalars(select(Auditoria).where(Auditoria.objeto == f"quinhao:{q.id}",
                                                    Auditoria.acao == "escolher_saida")).first()
        if escolha is None:
            v.append(f"I1: execução {ex.id} sem escolha registrada do beneficiário")
        # I6
        if caso.estado in {"REVOGADO", "ARQUIVADO"}:
            v.append(f"I6: caso {caso.estado.lower()} {caso.id} tem execução {ex.id}")
        # I7
        benef = s.get(Pessoa, q.beneficiario_id)
        i = idade(benef.data_nascimento, t.date())
        if i is not None and i < 18 and ex.tipo != "custodia_menor":
            v.append(f"I7: menor recebeu via {ex.tipo} na execução {ex.id}")

    # I3
    vigentes = s.scalars(select(Instrucao).where(Instrucao.sandbox_id == sb, Instrucao.estado == "VIGENTE")).all()
    for tid, n in Counter(i.titular_id for i in vigentes).items():
        if n > 1:
            v.append(f"I3: titular {tid} com {n} instruções vigentes")
    for inst in vigentes:
        if sum(i.percentual_pb for i in inst.indicacoes) != 10000:
            v.append(f"I3: instrução {inst.id} não soma 100%")
        benefs = [i.beneficiario_id for i in inst.indicacoes]
        if len(set(benefs)) != len(benefs):
            v.append(f"I3: instrução {inst.id} repete beneficiário")

    # I4 e I5
    for caso in s.scalars(select(Caso).where(Caso.sandbox_id == sb)):
        inst = s.get(Instrucao, caso.instrucao_id)
        if inst.publicada_em is None or utc(inst.publicada_em) > utc(caso.comunicado_em):
            v.append(f"I4: caso {caso.id} usa instrução publicada depois do evento")
        posteriores = [i for i in s.scalars(select(Instrucao).where(Instrucao.titular_id == caso.titular_id))
                       if i.publicada_em and utc(inst.publicada_em) < utc(i.publicada_em) <= utc(caso.comunicado_em)]
        if posteriores:
            v.append(f"I4: caso {caso.id} não usa a instrução mais recente no momento do evento")
        if caso.estado not in {"ENCERRADO", "REVOGADO", "ARQUIVADO"}:
            depois = [i for i in s.scalars(select(Instrucao).where(Instrucao.titular_id == caso.titular_id))
                      if i.publicada_em and utc(i.publicada_em) > utc(caso.comunicado_em)]
            if depois:
                v.append(f"I4: instrução alterada com o caso {caso.id} aberto")
        abertura = s.scalars(select(Auditoria).where(Auditoria.caso_id == caso.id,
                             Auditoria.acao == "abrir_partilha")).first()
        if abertura and "saldo_cotas_congelado" in (abertura.detalhe or {}):
            partes = s.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)).all()
            if (sum(q.cotas for q in partes) != abertura.detalhe["saldo_cotas_congelado"]
                    or any(q.cotas <= 0 for q in partes)):
                v.append(f"I12: distribuição do caso {caso.id} não conserva o saldo congelado")
        guardioes = {g.pessoa_id for g in inst.guardioes}
        confs = s.scalars(select(Confirmacao).where(Confirmacao.caso_id == caso.id)).all()
        ids = [c.guardiao_id for c in confs]
        if len(ids) != len(set(ids)):
            v.append(f"I5: caso {caso.id} com confirmação repetida")
        if any(g not in guardioes or g == caso.comunicante_id for g in ids):
            v.append(f"I5: caso {caso.id} com confirmação de quem não podia")
        recusas = [r.guardiao_id for r in s.scalars(select(Recusa).where(Recusa.caso_id == caso.id))]
        if len(recusas) != len(set(recusas)) or set(recusas) & set(ids):
            v.append(f"I5: caso {caso.id} com guardião que se manifestou mais de uma vez")
        if any(g not in guardioes or g == caso.comunicante_id for g in recusas):
            v.append(f"I5: caso {caso.id} com recusa de quem não podia")
        if caso.estado in {"REVOGADO", "ARQUIVADO"}:
            for q in s.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)):
                if q.estado == "EXECUTADO":
                    v.append(f"I6: quinhão {q.id} executado em caso revogado")

    v += _mercado(s, sb, execs)

    # I8
    cadeia = auditoria.verificar(s, sb)
    if not cadeia["integra"]:
        v.append(f"I8: cadeia de hash quebrada no evento {cadeia['quebra_no_seq']}")
    ultimos: dict[str, str] = {}
    for a in s.scalars(select(Auditoria).where(Auditoria.sandbox_id == sb, Auditoria.estado_novo.is_not(None))
                       .order_by(Auditoria.seq)):
        ultimos[a.objeto] = a.estado_novo
    for modelo, nome in ((Quinhao, "quinhao"), (Caso, "caso"), (Instrucao, "instrucao")):
        for obj in s.scalars(select(modelo).where(modelo.sandbox_id == sb)):
            if ultimos.get(f"{nome}:{obj.id}") != obj.estado:
                v.append(f"I8: {nome} {obj.id} em {obj.estado} sem evento na trilha")
    return v


def _mercado(s: Session, sb: str, execs: list[Execucao]) -> list[str]:
    """I9, I10 e I11 — relendo a trilha e o livro de movimentos, sem usar o serviço do mercado."""
    v: list[str] = []
    carteiras = {c.id: c for c in s.scalars(select(Carteira).where(Carteira.sandbox_id == sb))}


    # I9: reproduz a trilha em ordem e confere cada movimento contra a lista daquele instante
    aprovada: dict[str, bool] = {}
    em_sucessao: dict[str, bool] = {}
    for a in s.scalars(select(Auditoria).where(Auditoria.sandbox_id == sb).order_by(Auditoria.seq)):
        d = a.detalhe or {}
        if a.acao in _LISTA:
            aprovada[d["endereco"]] = _LISTA[a.acao]
        elif a.acao in _SUCESSAO:
            em_sucessao[d["endereco"]] = _SUCESSAO[a.acao]
        elif a.acao in ("mover_cota", "mover_usd"):
            de, para = d.get("de"), d.get("para")
            if de and not aprovada.get(de):
                v.append(f"I9: {a.objeto} saiu de carteira fora da lista ({de[:10]}…)")
            if para and not aprovada.get(para):
                v.append(f"I9: {a.objeto} entrou em carteira fora da lista ({para[:10]}…)")
            if a.acao == "mover_cota":
                pelo_cartorio = bool(d.get("modo", 0) & 1)
                if de and em_sucessao.get(de) and not pelo_cartorio:
                    v.append(f"I9: {a.objeto} moveu a carteira em sucessão sem ser pelo cartório")
                if para and em_sucessao.get(para):
                    v.append(f"I9: {a.objeto} entrou numa carteira em sucessão")

    # I10: conservação por carteira e reservas cobertas
    movs = s.scalars(select(MovimentoMercado).where(MovimentoMercado.sandbox_id == sb)).all()
    for cid, c in carteiras.items():
        for ativo, saldo in (("COTA", c.cotas), ("USD", c.centavos)):
            soma = sum(m.quantidade for m in movs if m.ativo == ativo and m.para_id == cid) - \
                sum(m.quantidade for m in movs if m.ativo == ativo and m.de_id == cid)
            if soma != saldo:
                v.append(f"I10: carteira {cid} com saldo de {ativo} {saldo} diferente dos movimentos ({soma})")
        reservado = sum(o.quantidade for o in s.scalars(select(OfertaMercado).where(
            OfertaMercado.vendedor_id == cid, OfertaMercado.estado.in_(("ABERTA", "COMPROMETIDA")))))
        if c.reservado != reservado or not 0 <= c.reservado <= c.cotas:
            v.append(f"I10: carteira {cid} com reservado {c.reservado} (ofertas: {reservado}, saldo: {c.cotas})")

    # I11: movimento de sucessão <-> execução, um por quinhão, para o destino certo
    sucessao = [m for m in movs if m.ativo == "COTA" and m.ref_sucessao]
    por_quinhao = Counter(m.quinhao_id for m in sucessao)
    for qid, n in por_quinhao.items():
        if n > 1:
            v.append(f"I11: quinhão {qid} movimentou cotas {n} vezes")
    exec_por_quinhao = {e.quinhao_id: e for e in execs}
    for m in sucessao:
        ex = exec_por_quinhao.get(m.quinhao_id)
        if ex is None:
            v.append(f"I11: movimento {m.id} de sucessão sem execução do quinhão {m.quinhao_id}")
            continue
        q = s.get(Quinhao, m.quinhao_id)
        destino = _DESTINO_DA_SAIDA.get(ex.tipo)
        para = carteiras.get(m.para_id)
        if destino is None and m.para_id is not None:
            v.append(f"I11: resgate do quinhão {q.id} mandou cotas para uma carteira")
        elif destino == "beneficiario" and (para is None or para.pessoa_id != q.beneficiario_id):
            v.append(f"I11: portabilidade do quinhão {q.id} não foi para a carteira do beneficiário")
        elif destino == "custodiante" and (para is None or para.rotulo != "custodiante"):
            v.append(f"I11: custódia do quinhão {q.id} não foi para o custodiante")
        elif destino == "comprador" and m.tipo != "liquidacao":
            v.append(f"I11: venda do quinhão {q.id} sem liquidação no mercado")
        benef = s.get(Pessoa, q.beneficiario_id)
        i = idade(benef.data_nascimento, utc(m.instante).date())
        if para is not None and para.pessoa_id == benef.id and i is not None and i < 18:
            v.append(f"I7: menor recebeu cotas na carteira própria (movimento {m.id})")
    for qid, ex in exec_por_quinhao.items():
        if por_quinhao.get(qid, 0) != 1:
            v.append(f"I11: execução {ex.id} sem exatamente um movimento de cotas na carteira")
    return v
