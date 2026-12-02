"""Leituras para as telas. Cada visão confere quem pode ver o quê."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dominio import rotulos
from app.dominio.erros import PermissaoNegada
from app.models import (
    AlertaProvaDeVida,
    BuscaAtiva,
    ContatoAssessor,
    Auditoria,
    Caso,
    Confirmacao,
    Contestacao,
    Execucao,
    Indicacao,
    Instrucao,
    Mensagem,
    Pessoa,
    Posicao,
    Quinhao,
    Recusa,
    Sandbox,
)
from app.motor import regras as motor_regras
from app.servicos import cartorio, sandboxes
from app.servicos.relogio import agora, hoje, idade, utc

EQUIPE = {"analista", "executor", "auditor", "assessor"}


def _iso(dt):
    return utc(dt).isoformat() if dt else None


def personas(sessao: Session, sb: str) -> list[dict]:
    from app.servicos import mercado  # evita import circular

    pessoas = sessao.scalars(select(Pessoa).where(Pessoa.sandbox_id == sb).order_by(Pessoa.id)).all()
    saida = []
    for p in pessoas:
        c = mercado.carteira_da_pessoa(sessao, p.id)
        papel, tela = rotulos.PERSONAS.get(p.chave, (rotulos.PAPEIS_TRILHA.get(p.tipo, p.tipo), "services"))
        saida.append({"chave": p.chave, "nome": p.nome, "tipo": p.tipo, "jurisdicao": p.jurisdicao,
                      "idade": idade(p.data_nascimento, hoje(sessao, sb)),
                      "papel": papel, "tela_inicial": tela,
                      "carteira": None if c is None else {"endereco": c.endereco, "aprovada": c.aprovada}})
    return saida


def _instrucao_dict(sessao: Session, inst: Instrucao) -> dict:
    nome = lambda pid: sessao.get(Pessoa, pid).chave  # noqa: E731
    return {
        "id": inst.id, "versao": inst.versao, "estado": inst.estado, "observacao": inst.observacao,
        "publicada_em": _iso(inst.publicada_em), "hash": inst.hash,
        "indicacoes": [{"beneficiario": nome(i.beneficiario_id), "percentual": i.percentual_pb / 100,
                        "representante": nome(i.representante_id) if i.representante_id else None,
                        "observacao": i.observacao, "canais": list(i.canais or cartorio.CANAIS_PADRAO)}
                       for i in inst.indicacoes],
        "guardioes": [nome(g.pessoa_id) for g in inst.guardioes],
    }


def minha_sucessao(sessao: Session, sb: str, ator: Pessoa) -> dict:
    pos = sessao.scalars(select(Posicao).where(Posicao.titular_id == ator.id)).first()
    if pos is None:
        raise PermissaoNegada("Esta tela é do titular de uma posição.")
    est = motor_regras.estrutura()
    versoes = sessao.scalars(select(Instrucao).where(Instrucao.titular_id == ator.id)
                             .order_by(Instrucao.versao.desc())).all()
    alertas = sessao.scalars(select(AlertaProvaDeVida).where(AlertaProvaDeVida.titular_id == ator.id,
                                                             AlertaProvaDeVida.estado == "ABERTO")).all()
    caso = cartorio.caso_ativo(sessao, ator.id)
    executado = caso is not None and any(
        q.estado == "EXECUTADO" for q in sessao.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)))
    return {
        "titular": ator.chave,
        "posicao": {"cotas": pos.cotas, "valor_usd": pos.cotas * est.preco_cota_usd,
                    "data_aplicacao": pos.data_aplicacao.isoformat(), "ultimo_acesso": _iso(pos.ultimo_acesso)},
        "historico": [_instrucao_dict(sessao, v) for v in versoes],
        "alerta_prova_de_vida": bool(alertas),
        "caso_ativo": {"id": caso.id, "protocolo": caso.protocolo, "estado": caso.estado,
                       "comunicado_em": _iso(caso.comunicado_em)} if caso else None,
        "instrucao_congelada": caso is not None,
        # Mostrar o "Estou bem": há alerta de inatividade OU alguém comunicou o falecimento (alarme falso).
        # Depois que algum quinhão do caso aberto foi executado, desfazer exige processo humano: a API recusa
        # POST /titular/prova-de-vida, então o botão não aparece (mesmo que um alerta antigo siga aberto).
        "pode_provar_vida": (bool(alertas) or caso is not None) and not executado,
        "prova_de_vida_motivo": (None if executado else "caso_aberto" if caso is not None else
                                 "alerta_inatividade" if alertas else None),
    }


def caso(sessao: Session, sb: str, ator: Pessoa, caso_id: int) -> dict:
    c = cartorio._obter(sessao, Caso, caso_id, sb)
    inst = sessao.get(Instrucao, c.instrucao_id)
    guardioes = {g.pessoa_id for g in inst.guardioes}
    if not (ator.tipo in EQUIPE or ator.id in guardioes or ator.id == c.comunicante_id
            or ator.id in cartorio._partes_do_caso(sessao, c)):
        raise PermissaoNegada("Você não tem relação com este caso.")
    regra = cartorio._regra_caso(sessao, c)
    confirmacoes = sessao.scalars(select(Confirmacao).where(Confirmacao.caso_id == c.id)).all()
    recusas = sessao.scalars(select(Recusa).where(Recusa.caso_id == c.id)).all()
    ver_detalhes = ator.tipo in EQUIPE
    sou_guardiao = ator.id in guardioes
    sou_comunicante = ator.id == c.comunicante_id
    sou_parte = ator.id in cartorio._partes_do_caso(sessao, c)
    ja_manifestou = any(x.guardiao_id == ator.id for x in [*confirmacoes, *recusas])
    momento = agora(sessao, sb)
    quinhoes_caso = sessao.scalars(select(Quinhao).where(Quinhao.caso_id == c.id)).all()
    contestaveis = [q for q in quinhoes_caso if cartorio.quinhao_contestavel(q, momento)]
    prazos = [utc(q.prazo_fim) for q in contestaveis if q.prazo_fim]
    prazo_ate = max(prazos) if prazos else None
    return {
        "id": c.id, "protocolo": c.protocolo, "estado": c.estado,
        "titular": sessao.get(Pessoa, c.titular_id).nome,
        "titular_chave": sessao.get(Pessoa, c.titular_id).chave,
        "sou_comunicante": sou_comunicante,
        "sou_guardiao": sou_guardiao,
        "pode_manifestar": (sou_guardiao and not sou_comunicante and not ja_manifestou
                             and c.estado == "AGUARDANDO_CONFIRMACOES"),
        "pode_enviar_documentos_evento": (c.estado == "COMUNICADO"
                                         and (sou_comunicante or ator.tipo == "assessor")),
        "sou_parte": sou_parte,
        "minha_relacao": [nome for nome, sim in (("comunicante", sou_comunicante), ("guardiao", sou_guardiao),
                                                 ("parte", sou_parte), ("assessor", ator.tipo == "assessor"))
                          if sim],
        # Mesmas condições de POST /casos/{id}/contestacoes: parte interessada, caso em partilha e algum
        # quinhão ainda contestável (estado permite e prazo não terminou).
        "pode_contestar": sou_parte and c.estado == "EM_PARTILHA" and bool(contestaveis),
        "prazo_contestacao": {
            "aberto": c.estado == "EM_PARTILHA" and bool(contestaveis),
            "ate": prazo_ate.isoformat() if prazo_ate else None,
            "ate_brasilia": cartorio.formatar_brasilia(prazo_ate) if prazo_ate else None,
            "observacao": ("O prazo de cada quinhão começa quando o parecer aprova; pode haver quinhões "
                           "ainda sem prazo." if contestaveis and len(prazos) < len(contestaveis) else None),
        },
        "jurisdicao_obito": c.jurisdicao_obito,
        "instrucao_congelada_versao": inst.versao,
        "confirmacoes": {"feitas": len(confirmacoes), "necessarias": c.confirmacoes_necessarias,
                         "fontes": regra.confirmacoes.fontes,
                         "quem": [sessao.get(Pessoa, x.guardiao_id).chave for x in confirmacoes] if ver_detalhes else None},
        "recusas": {"feitas": len(recusas),
                    "quem": [sessao.get(Pessoa, x.guardiao_id).chave for x in recusas] if ver_detalhes else None},
        "minha_manifestacao": ("confirmou" if any(x.guardiao_id == ator.id for x in confirmacoes) else
                               "discordou" if any(x.guardiao_id == ator.id for x in recusas) else
                               "pendente" if ator.id in guardioes else None),
        "documentos_evento_faltando": cartorio._docs_evento_faltando(sessao, c, regra),
        "jurisdicoes": regra.jurisdicoes, "versoes_regras": regra.versoes,
        "contestacao_alcance": {"valor": regra.contestacao_suspende.valor, "fontes": regra.contestacao_suspende.fontes},
        "quinhoes": [
            {"id": q.id, "beneficiario": sessao.get(Pessoa, q.beneficiario_id).chave, "estado": q.estado}
            for q in sessao.scalars(select(Quinhao).where(Quinhao.caso_id == c.id))
        ] if ver_detalhes else None,
        "contestacoes": [
            {"id": x.id, "estado": x.estado, "alcance": x.alcance, "quinhao_id": x.quinhao_id,
             "decisao": x.decisao} for x in sessao.scalars(select(Contestacao).where(Contestacao.caso_id == c.id))
        ],
    }


def meus_casos(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    """Protocolos que a persona pode acompanhar: os que ela comunicou, os da instrução congelada em que é
    guardiã e aqueles em que é parte interessada (beneficiária ou representante de QUALQUER versão, como a
    Chiara, que só estava na versão 1 e pode contestar). O assessor acompanha todos os casos do sandbox.
    """
    resultado = []
    for c in sessao.scalars(select(Caso).where(Caso.sandbox_id == sb).order_by(Caso.id.desc())):
        inst = sessao.get(Instrucao, c.instrucao_id)
        if (ator.id == c.comunicante_id or any(g.pessoa_id == ator.id for g in inst.guardioes)
                or ator.tipo == "assessor" or ator.id in cartorio._partes_do_caso(sessao, c)):
            resultado.append(caso(sessao, sb, ator, c.id))
    return resultado


def casos(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    if ator.tipo not in EQUIPE:
        raise PermissaoNegada("Lista de casos é da equipe da estrutura.")
    return [{"id": c.id, "protocolo": c.protocolo, "estado": c.estado,
             "titular": sessao.get(Pessoa, c.titular_id).chave}
            for c in sessao.scalars(select(Caso).where(Caso.sandbox_id == sb).order_by(Caso.id))]


def quinhao(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int) -> dict:
    q = cartorio._obter(sessao, Quinhao, quinhao_id, sb)
    benef = sessao.get(Pessoa, q.beneficiario_id)
    eh_dono = ator.id in {q.beneficiario_id, q.representante_id}
    if not (eh_dono or ator.tipo in EQUIPE):
        raise PermissaoNegada("Só o beneficiário, seu representante ou a equipe veem este quinhão.")
    caso_ = sessao.get(Caso, q.caso_id)
    base = {"id": q.id, "caso_id": q.caso_id, "protocolo": caso_.protocolo, "estado": q.estado,
            "beneficiario": benef.chave, "identidade_verificada": q.identidade_verificada,
            "representante": sessao.get(Pessoa, q.representante_id).chave if q.representante_id else None}
    # Nada sobre patrimônio antes de a identidade ser verificada.
    if eh_dono and not q.identidade_verificada:
        return base | {"aviso": "Confirme sua identidade para ver os detalhes."}
    p = cartorio.parecer_atual(sessao, q)
    est = motor_regras.estrutura()
    linha_do_tempo = sessao.scalars(select(Auditoria).where(Auditoria.objeto == f"quinhao:{q.id}")
                                    .order_by(Auditoria.seq)).all()
    execucao = sessao.scalars(select(Execucao).where(Execucao.quinhao_id == q.id)).first()
    extra = {}
    if eh_dono:  # a instrução individual é só de quem recebe; nem a equipe precisa lê-la
        ind = sessao.scalars(select(Indicacao).where(Indicacao.instrucao_id == caso_.instrucao_id,
                                                     Indicacao.beneficiario_id == q.beneficiario_id)).first()
        extra["instrucao_do_titular"] = ind.observacao if ind else None
    return base | extra | {
        "titular": sessao.get(Pessoa, caso_.titular_id).nome,
        "percentual": q.percentual_pb / 100, "cotas": q.cotas, "valor_usd": q.cotas * est.preco_cota_usd,
        "revisao_status": q.revisao_status,
        "prazo_fim": _iso(q.prazo_fim), "saida_escolhida": q.saida_escolhida,
        "parecer": None if p is None else {
            "resultado": p.resultado, "itens": p.itens, "saidas_permitidas": p.saidas_permitidas,
            "versoes_regras": p.versoes_regras, "explicacao": p.explicacao, "instante": _iso(p.instante)},
        "linha_do_tempo": [{"acao": a.acao, "de": a.estado_anterior, "para": a.estado_novo,
                            "instante": _iso(a.instante)} for a in linha_do_tempo],
        "execucao": None if execucao is None else {"tipo": execucao.tipo, "detalhes": execucao.detalhes,
                                                   "instante": _iso(execucao.instante)},
        "oferta_no_mercado": _oferta_do_quinhao(sessao, sb, q),
    }


def _oferta_do_quinhao(sessao: Session, sb: str, q: Quinhao) -> dict | None:
    """Se o beneficiário escolheu vender, a oferta de sucessão com o histórico de propostas."""
    from app.models import OfertaMercado
    from app.servicos import mercado

    o = sessao.scalars(select(OfertaMercado).where(OfertaMercado.quinhao_id == q.id)
                       .order_by(OfertaMercado.id.desc())).first()
    return None if o is None else mercado.oferta(sessao, sb, o.id)


def meus_quinhoes(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    qs = sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb)).all()
    return [{"id": q.id, "estado": q.estado, "codigo_acesso_necessario": not q.identidade_verificada}
            for q in qs if ator.id in {q.beneficiario_id, q.representante_id}]


def fila_analista(sessao: Session, sb: str, ator: Pessoa) -> dict:
    if ator.tipo != "analista":
        raise PermissaoNegada("Fila exclusiva de analistas.")
    revisoes = sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb, Quinhao.estado == "EM_REVISAO")).all()
    contest = sessao.scalars(select(Contestacao).where(Contestacao.sandbox_id == sb,
                                                       Contestacao.estado == "ABERTA")).all()
    out_rev = []
    for q in revisoes:
        regra = cartorio.regra_do_quinhao(sessao, q)
        recusas = cartorio.total_recusas(sessao, q.caso_id)
        out_rev.append({"quinhao_id": q.id, "beneficiario": sessao.get(Pessoa, q.beneficiario_id).chave,
                        "revisao": "obrigatoria" if recusas else regra.revisao.valor,
                        "fontes": (["recusa_guardiao"] if recusas else []) + regra.revisao.fontes,
                        "pode_dispensar": regra.revisao.valor == "recomendada" and not recusas})
    casos_sb = {x.id: x for x in sessao.scalars(select(Caso).where(Caso.sandbox_id == sb))}
    recusas_out = [{"caso_id": x.caso_id, "protocolo": casos_sb[x.caso_id].protocolo,
                    "estado_caso": casos_sb[x.caso_id].estado,
                    "guardiao": sessao.get(Pessoa, x.guardiao_id).chave, "motivo": x.motivo,
                    "instante": _iso(x.instante)}
                   for x in sessao.scalars(select(Recusa).where(Recusa.caso_id.in_(list(casos_sb))).order_by(Recusa.id))
                   if casos_sb[x.caso_id].estado not in {"ENCERRADO", "REVOGADO", "ARQUIVADO"}]
    impasses = [{"caso_id": x.id, "protocolo": x.protocolo, "recusas": cartorio.total_recusas(sessao, x.id),
                 "confirmacoes_feitas": len(sessao.scalars(select(Confirmacao.id)
                                                           .where(Confirmacao.caso_id == x.id)).all()),
                 "necessarias": x.confirmacoes_necessarias}
                for x in casos_sb.values() if x.estado == "ANALISE_HUMANA"]
    return {"revisoes": out_rev, "impasses": impasses, "recusas": recusas_out,
            "contestacoes": [{"id": c.id, "caso_id": c.caso_id, "quinhao_id": c.quinhao_id, "alcance": c.alcance,
                              "autor": sessao.get(Pessoa, c.autor_id).chave, "motivo": c.motivo} for c in contest]}


def fila_executor(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    if ator.tipo != "executor":
        raise PermissaoNegada("Fila exclusiva do executor.")
    qs = sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb,
                                              Quinhao.estado.in_(["PRAZO_CONTESTACAO", "PRONTO"]))).all()
    return [{"quinhao_id": q.id, "beneficiario": sessao.get(Pessoa, q.beneficiario_id).chave, "estado": q.estado,
             "saida": q.saida_escolhida, "condicoes": cartorio.condicoes_execucao(sessao, q)} for q in qs]


def fila_assessor(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    """Buscas ativas abertas: quem não respondeu, por onde já se tentou e como contatar."""
    if ator.tipo != "assessor":
        raise PermissaoNegada("Fila exclusiva do assessor.")
    momento = agora(sessao, sb)
    saida = []
    for b in sessao.scalars(select(BuscaAtiva).where(BuscaAtiva.sandbox_id == sb, BuscaAtiva.estado == "ABERTA")
                            .order_by(BuscaAtiva.id)):
        q = sessao.get(Quinhao, b.quinhao_id)
        caso_ = sessao.get(Caso, q.caso_id)
        benef = sessao.get(Pessoa, q.beneficiario_id)
        contato = sessao.get(Pessoa, q.representante_id) if q.representante_id else benef
        tentativas = sessao.scalars(select(ContatoAssessor).where(ContatoAssessor.busca_id == b.id)
                                    .order_by(ContatoAssessor.id)).all()
        saida.append({
            "busca_id": b.id, "quinhao_id": q.id, "protocolo": caso_.protocolo,
            "beneficiario": benef.chave, "falar_com": {"chave": contato.chave, "nome": contato.nome,
                                                       "email": contato.email, "telefone": contato.telefone,
                                                       "e_representante": contato.id != benef.id},
            "canais_ja_usados": list(cartorio.canais_do_quinhao(sessao, q)),
            "notificado_em": _iso(q.notificado_em),
            "dias_sem_resposta": (momento - utc(q.notificado_em)).days if q.notificado_em else None,
            "aberta_em": _iso(b.aberta_em),
            "tentativas": [{"canal": t.canal, "resultado": t.resultado, "nota": t.nota,
                            "instante": _iso(t.instante)} for t in tentativas],
        })
    return saida


def caixa_de_entrada(sessao: Session, sb: str, ator: Pessoa) -> list[dict]:
    return [{"canal": m.canal, "assunto": m.assunto, "corpo": m.corpo, "instante": _iso(m.instante)}
            for m in sessao.scalars(select(Mensagem).where(Mensagem.destinatario_id == ator.id)
                                    .order_by(Mensagem.id.desc()))]


def trilha(sessao: Session, sb: str, ator: Pessoa, caso_id: int | None = None, limite: int = 500) -> list[dict]:
    if ator.tipo not in EQUIPE:
        raise PermissaoNegada("A trilha de auditoria tem acesso controlado (equipe e auditoria).")
    q = select(Auditoria).where(Auditoria.sandbox_id == sb)
    if caso_id is not None:
        q = q.where(Auditoria.caso_id == caso_id)
    return [{"seq": a.seq, "instante": _iso(a.instante), "caso_id": a.caso_id, "objeto": a.objeto,
             "ator_id": a.ator_id, "papel": a.papel, "acao": a.acao, "de": a.estado_anterior,
             "para": a.estado_novo, "versoes_regras": a.versoes_regras, "detalhe": a.detalhe,
             "hash": a.hash[:16]} for a in sessao.scalars(q.order_by(Auditoria.seq.desc()).limit(limite))]


def expiracao(sessao: Session, sb: str) -> dict:
    """Até quando o sandbox vale (relógio real). Depois disso, toda rota responde 410 sandbox_expirado."""
    s = sessao.get(Sandbox, sb)
    return {"expira_em": sandboxes.expira_em(s.criado_em).isoformat(), "ttl_horas": sandboxes.ttl_horas()}


def relogio(sessao: Session, sb: str) -> dict:
    from app.servicos import relogio as rel
    return rel.estado(sessao, sb) | expiracao(sessao, sb)
