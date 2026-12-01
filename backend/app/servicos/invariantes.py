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
    Caso,
    Confirmacao,
    Contestacao,
    Execucao,
    Instrucao,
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
}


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
