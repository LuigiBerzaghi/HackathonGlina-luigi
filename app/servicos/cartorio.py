"""Ações do cartório digital. Cada função = uma ação de um ator.

Padrão de toda ação:
  1. conferir PERMISSÃO (quem é o ator e que papel ele tem aqui)
  2. conferir CONDIÇÕES de negócio (regras, prazos, segregação de funções)
  3. mudar estado SÓ via transicionar(), que grava a auditoria junto
Tudo roda numa transação serializada: ou acontece inteiro, ou nada acontece.
"""
from __future__ import annotations

import secrets
from math import isfinite
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dominio import estados, rotulos
from app.dominio.erros import JaExecutado, NaoEncontrado, PermissaoNegada, RegraViolada, TransicaoInvalida
from app.models import (
    AlertaProvaDeVida,
    Auditoria,
    BuscaAtiva,
    Caso,
    Confirmacao,
    ContatoAssessor,
    Contestacao,
    Evidencia,
    Execucao,
    Guardiao,
    Indicacao,
    Instrucao,
    Mensagem,
    Parecer,
    Pessoa,
    Posicao,
    Quinhao,
    Recusa,
)
from app.motor import parecer as motor_parecer
from app.motor import penalidade
from app.motor import regras as motor_regras
from app.servicos import auditoria, documentos, mercado
from app.servicos import relogio  # noqa: F401  (usado pelos testes de invariantes)
from app.servicos.relogio import BRASILIA, agora, hoje, idade, utc
from app.servicos.transicoes import transicionar

# ====================================================================== apoio


def pessoa(sessao: Session, sandbox_id: str, chave: str) -> Pessoa:
    p = sessao.scalars(select(Pessoa).where(Pessoa.sandbox_id == sandbox_id, Pessoa.chave == chave)).first()
    if not p:
        raise NaoEncontrado(f"Pessoa '{chave}' não existe nesta demo.")
    return p


def _obter(sessao: Session, modelo, id_: int, sandbox_id: str):
    obj = sessao.get(modelo, id_)
    if obj is None or getattr(obj, "sandbox_id", sandbox_id) != sandbox_id:
        raise NaoEncontrado(f"{modelo.__name__} {id_} não encontrado.")
    return obj


def _exigir_tipo(ator: Pessoa | None, *tipos: str) -> Pessoa:
    if ator is None or ator.tipo not in tipos:
        nomes = [rotulos.PAPEIS_TRILHA.get(t, t).lower() for t in tipos]
        raise PermissaoNegada(f"Esta ação é exclusiva de: {', '.join(nomes)}.", papeis=list(tipos))
    return ator


def _estado(maquina: str, codigo: str | None) -> str:
    """Nome do estado para a tela ("em partilha", não EM_PARTILHA)."""
    return rotulos.estado(maquina, codigo).lower() if codigo else "nenhum"


def _no_estado(codigo: str) -> str:
    """"em partilha", "revogado (prova de vida)"... já com a preposição certa para o caso."""
    nome = _estado("caso", codigo)
    return nome if nome.startswith(("em ", "aguardando")) else f"na situação \"{nome}\""


def instrucao_vigente(sessao: Session, titular_id: int) -> Instrucao | None:
    return sessao.scalars(
        select(Instrucao).where(Instrucao.titular_id == titular_id, Instrucao.estado == "VIGENTE")
    ).first()


def caso_ativo(sessao: Session, titular_id: int) -> Caso | None:
    return sessao.scalars(
        select(Caso).where(Caso.titular_id == titular_id, Caso.estado.in_(estados.CASO_ATIVOS))
    ).first()


CANAIS_AVISO = {"email", "sms", "whatsapp"}
CANAIS_PADRAO = ("email", "sms")


def _canais_guardiao(pessoa: Pessoa, preferidos=CANAIS_PADRAO) -> tuple[str, ...]:
    """Avisa o guardião por um canal cadastrado; perfis antigos sem contato usam a simulação."""
    disponiveis = (("email",) if pessoa.email else ()) + (("sms",) if pessoa.telefone else ())
    return tuple(c for c in preferidos if c in disponiveis) or disponiveis or preferidos


def _mensagem(sessao: Session, sb: str, destinatario: Pessoa, assunto: str, corpo: str, canais=("email", "sms")):
    for canal in canais:
        sessao.add(Mensagem(sandbox_id=sb, destinatario_id=destinatario.id, canal=canal,
                            assunto=assunto, corpo=corpo, instante=agora(sessao, sb)))


def _primeiro_nome(p: Pessoa) -> str:
    return p.nome.split()[0]


def _menor(sessao: Session, p: Pessoa) -> bool:
    i = idade(p.data_nascimento, hoje(sessao, p.sandbox_id))
    return i is not None and i < 18


# ====================================================================== instrução


def publicar_instrucao(
    sessao: Session,
    sb: str,
    ator: Pessoa,
    indicacoes: list[dict],
    guardioes: list[str],
    observacao: str | None = None,
    instante: datetime | None = None,
) -> Instrucao:
    """Cria uma nova versão e a publica. A versão anterior vira SUBSTITUIDA.

    indicacoes: [{"beneficiario": "sofia", "percentual": 60, "representante": None,
                  "observacao": "texto livre para este beneficiário"}, ...]
    """
    posicao = sessao.scalars(select(Posicao).where(Posicao.titular_id == ator.id)).first()
    if posicao is None:
        raise PermissaoNegada("Só o titular de uma posição pode cadastrar beneficiários.")
    if caso_ativo(sessao, ator.id):
        raise RegraViolada(
            "Há um caso sucessório aberto para este titular. A instrução está congelada; "
            "nenhuma alteração entra depois do evento.", regra="instrucao_congelada"
        )
    if not indicacoes:
        raise RegraViolada("Indique ao menos um beneficiário.")

    chaves = [i["beneficiario"] for i in indicacoes]
    if len(set(chaves)) != len(chaves):
        raise RegraViolada("Beneficiário duplicado na mesma instrução.", regra="beneficiario_duplicado")

    pbs = []
    for i in indicacoes:
        percentual = float(i["percentual"])
        if not isfinite(percentual) or not 0 < percentual <= 100:
            raise RegraViolada("Percentual inválido.", regra="percentual_invalido")
        pontos = percentual * 100
        pb = round(pontos)
        if abs(pontos - pb) > 1e-6 or pb <= 0:
            raise RegraViolada("Percentuais devem ser positivos e ter no máximo duas casas decimais.")
        pbs.append(pb)
    if sum(pbs) != 10000:
        raise RegraViolada(f"Os percentuais somam {rotulos.br(sum(pbs) / 100).rstrip('0').rstrip(',')}%. "
                           "Precisam somar exatamente 100%.",
                           regra="soma_100")

    if len(guardioes) != 3 or len(set(guardioes)) != 3:
        raise RegraViolada("Indique exatamente 3 guardiões, pessoas distintas.", regra="tres_guardioes")
    if set(guardioes) & set(chaves):
        raise RegraViolada("Um guardião não pode ser beneficiário da mesma instrução (conflito de interesse).",
                           regra="guardiao_nao_beneficiario")
    if ator.chave in chaves or ator.chave in guardioes:
        raise RegraViolada("O titular não pode ser beneficiário nem guardião de si mesmo.")

    benefs = [pessoa(sessao, sb, c) for c in chaves]
    guards = [pessoa(sessao, sb, c) for c in guardioes]
    if any(_menor(sessao, g) for g in guards):
        raise RegraViolada("Guardiões devem ser maiores de idade.", regra="guardiao_maior")
    for p in benefs + guards:
        if p.tipo != "cliente":
            raise RegraViolada(f"{p.nome} faz parte da equipe da estrutura e não pode ser indicado.")

    reps: list[Pessoa | None] = []
    for i, b in zip(indicacoes, benefs):
        rep = pessoa(sessao, sb, i["representante"]) if i.get("representante") else None
        if _menor(sessao, b) and rep is None:
            raise RegraViolada(f"{b.nome} é menor de idade: indique um representante legal.", regra="menor_representante")
        if rep is not None:
            idade_rep = idade(rep.data_nascimento, hoje(sessao, sb))
            if rep.id == b.id or rep.tipo != "cliente" or idade_rep is None or idade_rep < 18:
                raise RegraViolada("O representante precisa ser outra pessoa, maior de idade.")
        reps.append(rep)

    obs, canais = [], []
    for i in indicacoes:
        texto = (i.get("observacao") or "").strip()
        if len(texto) > 500:
            raise RegraViolada("A instrução para cada beneficiário tem no máximo 500 caracteres.")
        obs.append(texto or None)
        cs = list(dict.fromkeys(i.get("canais") or CANAIS_PADRAO))
        if not set(cs) <= CANAIS_AVISO:
            raise RegraViolada(f"Canais de aviso permitidos: {', '.join(sorted(CANAIS_AVISO))}.")
        canais.append(cs)

    quando = instante or agora(sessao, sb)
    ultima = sessao.scalar(select(func.max(Instrucao.versao)).where(Instrucao.titular_id == ator.id)) or 0
    nova = Instrucao(sandbox_id=sb, titular_id=ator.id, versao=ultima + 1, estado="RASCUNHO",
                     observacao=observacao, criada_em=quando)
    for b, pb, rep, ob, cs in zip(benefs, pbs, reps, obs, canais):
        nova.indicacoes.append(Indicacao(beneficiario_id=b.id, percentual_pb=pb,
                                         representante_id=rep.id if rep else None, observacao=ob, canais=cs))
    for g in guards:
        nova.guardioes.append(Guardiao(pessoa_id=g.id))
    sessao.add(nova)
    sessao.flush()

    anterior = instrucao_vigente(sessao, ator.id)
    if anterior is not None:
        transicionar(sessao, anterior, "substituir", "SUBSTITUIDA", papel="titular", ator_id=ator.id,
                     detalhe={"substituida_por_versao": nova.versao}, instante=quando)

    nova.publicada_em = quando
    nova.hash = auditoria.calcular_hash("", {
        "titular": ator.id, "versao": nova.versao,
        "indicacoes": [[b.id, pb, rep.id if rep else None] for b, pb, rep in zip(benefs, pbs, reps)],
        "guardioes": [g.id for g in guards],
        # o texto das instruções entra só como hash: integridade sem expor conteúdo
        "observacoes": [auditoria.calcular_hash("", {"t": ob}) if ob else None for ob in obs],
    })
    transicionar(sessao, nova, "publicar", "VIGENTE", papel="titular", ator_id=ator.id, instante=quando,
                 detalhe={"versao": nova.versao, "indicacoes": len(benefs), "hash_instrucao": nova.hash,
                         "com_instrucao_individual": sum(1 for ob in obs if ob)})
    return nova


def revogar_instrucao(sessao: Session, sb: str, ator: Pessoa) -> Instrucao:
    if sessao.scalars(select(Posicao).where(Posicao.titular_id == ator.id)).first() is None:
        raise PermissaoNegada("Só o titular de uma posição pode revogar a própria instrução.")
    vig = instrucao_vigente(sessao, ator.id)
    if vig is None:
        raise RegraViolada("Não há instrução vigente para revogar.")
    if caso_ativo(sessao, ator.id):
        raise RegraViolada("Há um caso aberto; a instrução está congelada.", regra="instrucao_congelada")
    transicionar(sessao, vig, "revogar", "REVOGADA", papel="titular", ator_id=ator.id)
    return vig


# ====================================================================== inatividade e prova de vida


def verificar_inatividade(sessao: Session, sb: str) -> list[int]:
    """Inatividade NUNCA transfere nada: só pede prova de vida e avisa os guardiões."""
    est = motor_regras.estrutura()
    limite = agora(sessao, sb) - timedelta(days=est.inatividade_dias)
    abertos = []
    for pos in sessao.scalars(select(Posicao).where(Posicao.sandbox_id == sb)):
        if utc(pos.ultimo_acesso) > limite or caso_ativo(sessao, pos.titular_id):
            continue
        ja = sessao.scalars(select(AlertaProvaDeVida).where(
            AlertaProvaDeVida.titular_id == pos.titular_id, AlertaProvaDeVida.estado == "ABERTO")).first()
        if ja:
            continue
        titular = sessao.get(Pessoa, pos.titular_id)
        alerta = AlertaProvaDeVida(sandbox_id=sb, titular_id=titular.id, aberto_em=agora(sessao, sb))
        sessao.add(alerta)
        sessao.flush()
        _mensagem(sessao, sb, titular, "Está tudo bem?",
                  f"Olá, {_primeiro_nome(titular)}. Aqui é a Lina. Faz {est.inatividade_dias} dias que você não acessa "
                  "sua conta. Entre no app e toque em 'Estou bem' para confirmar. Mensagem FICTÍCIA.")
        vig = instrucao_vigente(sessao, titular.id)
        for g in (vig.guardioes if vig else []):
            guardiao = sessao.get(Pessoa, g.pessoa_id)
            _mensagem(sessao, sb, guardiao, "Aviso de inatividade",
                      "Uma pessoa que indicou você como guardião(ã) está sem acessar a conta. Nada será transferido "
                      "por isso. Se souber de algo, fale com a estrutura. Mensagem FICTÍCIA.",
                      canais=_canais_guardiao(guardiao, ("email",)))
        auditoria.registrar(sessao, sb, objeto=f"titular:{titular.id}", acao="alerta_prova_de_vida",
                            papel="sistema", detalhe={"dias_sem_acesso_min": est.inatividade_dias,
                                                      "transferencia": "nenhuma"})
        abertos.append(alerta.id)
    return abertos


def provar_vida(sessao: Session, sb: str, ator: Pessoa) -> dict:
    """Titular prova que está vivo: fecha alertas e REVOGA qualquer caso em andamento."""
    pos = sessao.scalars(select(Posicao).where(Posicao.titular_id == ator.id)).first()
    if pos is None:
        raise PermissaoNegada("Só o titular pode fazer prova de vida.")
    pos.ultimo_acesso = agora(sessao, sb)
    fechados = 0
    for al in sessao.scalars(select(AlertaProvaDeVida).where(
            AlertaProvaDeVida.titular_id == ator.id, AlertaProvaDeVida.estado == "ABERTO")):
        al.estado, al.respondido_em = "RESPONDIDO", agora(sessao, sb)
        fechados += 1
    if fechados:
        auditoria.registrar(sessao, sb, objeto=f"titular:{ator.id}", acao="prova_de_vida", papel="titular",
                            ator_id=ator.id, detalhe={"alertas_fechados": fechados})
    caso = caso_ativo(sessao, ator.id)
    if caso is None:
        return {"alertas_fechados": fechados, "caso_revogado": None}
    quinhoes = sessao.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)).all()
    if any(q.estado == "EXECUTADO" for q in quinhoes):
        raise RegraViolada("Já houve execução neste caso. Desfazer exige processo humano e jurídico.",
                           regra="revogacao_apos_execucao")
    transicionar(sessao, caso, "revogar", "REVOGADO", papel="titular", ator_id=ator.id,
                 detalhe={"motivo": "prova_de_vida"})
    for q in quinhoes:
        if q.estado not in estados.QUINHAO_FINAIS:
            transicionar(sessao, q, "revogar", "REVOGADO", papel="titular", ator_id=ator.id)
    mercado.encerrar_sucessao(sessao, sb, caso, "prova_de_vida")  # carteira volta a movimentar; ofertas caem
    return {"alertas_fechados": fechados, "caso_revogado": caso.id}


# ====================================================================== evento sucessório


def _regra_caso(sessao: Session, caso: Caso) -> motor_regras.RegraCaso:
    inst = sessao.get(Instrucao, caso.instrucao_id)
    residencias = [sessao.get(Pessoa, i.beneficiario_id).jurisdicao for i in inst.indicacoes]
    return motor_regras.combinar_caso(sessao, caso.sandbox_id, hoje(sessao, caso.sandbox_id),
                                      caso.jurisdicao_obito, residencias)


def _registrar_evidencia(sessao: Session, sb: str, caso: Caso, quinhao: Quinhao | None, doc: dict,
                         ator: Pessoa, sobre_esperado: set[str], placar: float | None = None) -> Evidencia:
    if not isinstance(doc, dict) or "tipo" not in doc:
        raise RegraViolada("Documento em formato inválido.")
    if doc.get("sobre") not in sobre_esperado:
        raise RegraViolada("Este documento é sobre outra pessoa e não serve para este pedido.",
                           regra="documento_pertinente")
    ev = Evidencia(sandbox_id=sb, caso_id=caso.id, quinhao_id=quinhao.id if quinhao else None,
                   tipo=doc["tipo"], emissor=doc.get("emissor"), hash=documentos.hash_documento(doc),
                   assinatura_valida=documentos.verificar(doc), placar_facial=placar,
                   enviada_por_id=ator.id, instante=agora(sessao, sb))
    sessao.add(ev)
    sessao.flush()
    auditoria.registrar(sessao, sb, objeto=f"evidencia:{ev.id}", acao="enviar_documento",
                        papel="beneficiario" if quinhao else "comunicante", ator_id=ator.id, caso_id=caso.id,
                        detalhe={"tipo": ev.tipo, "hash": ev.hash, "assinatura_valida": ev.assinatura_valida})
    return ev


def _docs_validos(sessao: Session, caso_id: int, quinhao_id: int | None) -> tuple[set[str], set[str]]:
    q = select(Evidencia).where(Evidencia.caso_id == caso_id, Evidencia.quinhao_id.is_(None)
                                if quinhao_id is None else Evidencia.quinhao_id == quinhao_id)
    validos, invalidos = set(), set()
    for ev in sessao.scalars(q):
        (validos if ev.assinatura_valida else invalidos).add(ev.tipo)
    return validos, invalidos


def _docs_evento_faltando(sessao: Session, caso: Caso, regra: motor_regras.RegraCaso) -> list[str]:
    validos, _ = _docs_validos(sessao, caso.id, None)
    return [d for d in regra.documentos_evento if d not in validos]


def comunicar_evento(sessao: Session, sb: str, ator: Pessoa, titular_chave: str, jurisdicao_obito: str,
                     docs: list[dict]) -> Caso:
    titular = pessoa(sessao, sb, titular_chave)
    if titular.id == ator.id:
        raise RegraViolada("O próprio titular não pode comunicar o seu falecimento.")
    if caso_ativo(sessao, titular.id):
        raise RegraViolada("Já existe um caso aberto para este titular.", regra="caso_unico")
    inst = instrucao_vigente(sessao, titular.id)
    if inst is None:
        raise RegraViolada("Não há instrução vigente: a sucessão segue o processo jurídico tradicional.")
    carteira = mercado.carteira_da_pessoa(sessao, titular.id)
    if carteira is None or carteira.cotas <= 0:
        raise RegraViolada("Não há cotas disponíveis para sucessão nesta estrutura.", regra="saldo_sucessao")
    if any(n <= 0 for n in distribuir_cotas(carteira.cotas, inst.indicacoes)):
        raise RegraViolada("A posição é pequena demais para dividir em cotas inteiras conforme a instrução. "
                           "A divisão depende de atendimento humano.", regra="saldo_sucessao")
    caso = Caso(sandbox_id=sb, protocolo=f"SUC-{secrets.token_hex(3).upper()}", titular_id=titular.id,
                instrucao_id=inst.id, comunicante_id=ator.id, jurisdicao_obito=jurisdicao_obito,
                estado="COMUNICADO", comunicado_em=agora(sessao, sb))
    sessao.add(caso)
    sessao.flush()
    regra = _regra_caso(sessao, caso)  # valida que há regra vigente para todas as jurisdições
    caso.confirmacoes_necessarias = int(regra.confirmacoes.valor)
    auditoria.registrar(sessao, sb, objeto=f"caso:{caso.id}", acao="comunicar_evento",
                        papel="assessor" if ator.tipo == "assessor" else "comunicante", ator_id=ator.id,
                        caso_id=caso.id, estado_novo="COMUNICADO", versoes_regras=regra.versoes,
                        detalhe={"instrucao_congelada_versao": inst.versao,
                                 "confirmacoes_necessarias": caso.confirmacoes_necessarias})
    for d in docs:
        _registrar_evidencia(sessao, sb, caso, None, d, ator, {titular.chave})
    # a carteira do titular para de se mover sozinha: só o cartório a movimenta (mercado secundário)
    mercado.bloquear_para_sucessao(sessao, sb, caso)
    _talvez_aceitar_documentos_evento(sessao, caso, regra)
    _mensagem(sessao, sb, titular, "Comunicado de sucessão registrado",
              f"Foi registrado o protocolo fictício {caso.protocolo}. Se você está vivo, acesse Minha sucessão "
              "e registre a prova de vida. Nenhum patrimônio é transferido pelo comunicado isolado.")
    return caso


def enviar_documento_evento(sessao: Session, sb: str, ator: Pessoa, caso_id: int, doc: dict) -> Caso:
    caso = _obter(sessao, Caso, caso_id, sb)
    if caso.estado != "COMUNICADO":
        raise TransicaoInvalida("Os documentos do evento já foram aceitos ou o caso está encerrado.")
    if ator.id != caso.comunicante_id and ator.tipo != "assessor":
        raise PermissaoNegada("Só quem comunicou o evento ou um assessor pode completar os documentos.")
    titular = sessao.get(Pessoa, caso.titular_id)
    _registrar_evidencia(sessao, sb, caso, None, doc, ator, {titular.chave})
    _talvez_aceitar_documentos_evento(sessao, caso, _regra_caso(sessao, caso))
    return caso


def _talvez_aceitar_documentos_evento(sessao: Session, caso: Caso, regra: motor_regras.RegraCaso) -> None:
    if _docs_evento_faltando(sessao, caso, regra):
        return
    transicionar(sessao, caso, "aceitar_documentos_evento", "AGUARDANDO_CONFIRMACOES", papel="sistema",
                 versoes_regras=regra.versoes,
                 detalhe={"documentos": sorted(regra.documentos_evento)})
    inst = sessao.get(Instrucao, caso.instrucao_id)
    for g in inst.guardioes:
        guardiao = sessao.get(Pessoa, g.pessoa_id)
        _mensagem(sessao, caso.sandbox_id, guardiao, "Pedido de confirmação",
                  f"Olá, {_primeiro_nome(guardiao)}. Você foi indicado(a) como pessoa de confiança. "
                  f"Precisamos que confirme um evento no portal (protocolo {caso.protocolo}). Se você souber "
                  "que a informação não é verdadeira, registre que discorda. Mensagem FICTÍCIA.",
                  canais=_canais_guardiao(guardiao))
    _talvez_impasse(sessao, caso)


# ---------------------------------------------------------------- recusa do guardião e impasse


def _recusou(sessao: Session, caso_id: int, guardiao_id: int) -> bool:
    return sessao.scalars(select(Recusa).where(Recusa.caso_id == caso_id,
                                               Recusa.guardiao_id == guardiao_id)).first() is not None


def total_recusas(sessao: Session, caso_id: int) -> int:
    return sessao.scalar(select(func.count()).select_from(Recusa).where(Recusa.caso_id == caso_id)) or 0


def _confirmacoes_possiveis(sessao: Session, caso: Caso) -> int:
    """Quantas confirmações ainda podem existir: guardiões aptos (não comunicante) que não recusaram."""
    inst = sessao.get(Instrucao, caso.instrucao_id)
    aptos = {g.pessoa_id for g in inst.guardioes} - {caso.comunicante_id}
    recusaram = set(sessao.scalars(select(Recusa.guardiao_id).where(Recusa.caso_id == caso.id)))
    return len(aptos - recusaram)


def _talvez_impasse(sessao: Session, caso: Caso) -> None:
    """Se as recusas tornam MATEMATICAMENTE impossível chegar a k confirmações, o caso vai para análise humana."""
    if caso.estado != "AGUARDANDO_CONFIRMACOES":
        return
    possiveis = _confirmacoes_possiveis(sessao, caso)
    if possiveis >= caso.confirmacoes_necessarias:
        return
    transicionar(sessao, caso, "impasse", "ANALISE_HUMANA", papel="sistema",
                 detalhe={"confirmacoes_possiveis": possiveis, "necessarias": caso.confirmacoes_necessarias,
                          "recusas": total_recusas(sessao, caso.id)})
    for analista in sessao.scalars(select(Pessoa).where(Pessoa.sandbox_id == caso.sandbox_id,
                                                        Pessoa.tipo == "analista")):
        _mensagem(sessao, caso.sandbox_id, analista, "Caso em análise humana",
                  f"O protocolo {caso.protocolo} não pode mais chegar às {caso.confirmacoes_necessarias} confirmações "
                  "exigidas. Nada será executado: analise e, se for o caso, arquive citando o documento externo.",
                  canais=("email",))


def recusar_evento(sessao: Session, sb: str, ator: Pessoa, caso_id: int, motivo: str) -> Caso:
    """Guardião DISCORDA do evento. A recusa vai para a trilha, avisa os analistas e torna a revisão
    humana obrigatória. Se impedir chegar a k confirmações, o caso vai para ANALISE_HUMANA."""
    caso = _obter(sessao, Caso, caso_id, sb)
    inst = sessao.get(Instrucao, caso.instrucao_id)
    if ator.id not in {g.pessoa_id for g in inst.guardioes}:
        raise PermissaoNegada("Só os guardiões da instrução congelada podem se manifestar sobre o evento.")
    if ator.id == caso.comunicante_id:
        raise PermissaoNegada("Quem comunicou o evento não pode se manifestar como guardião (segregação de funções).",
                              regra="segregacao")
    if caso.estado != "AGUARDANDO_CONFIRMACOES":
        raise TransicaoInvalida(f"O caso está {_no_estado(caso.estado)}; não aceita manifestação de guardiões agora. "
                                "Se discorda de algo, fale com a estrutura.")
    if not (motivo or "").strip():
        raise RegraViolada("Conte, em poucas palavras, por que você discorda.")
    ja_confirmou = sessao.scalars(select(Confirmacao).where(Confirmacao.caso_id == caso.id,
                                                            Confirmacao.guardiao_id == ator.id)).first()
    if ja_confirmou or _recusou(sessao, caso.id, ator.id):
        raise RegraViolada("Você já se manifestou neste caso. Cada guardião confirma OU discorda, uma única vez.",
                           regra="guardiao_ja_se_manifestou")
    sessao.add(Recusa(caso_id=caso.id, guardiao_id=ator.id, motivo=motivo.strip()[:1000], instante=agora(sessao, sb)))
    sessao.flush()
    total_conf = sessao.scalar(select(func.count()).select_from(Confirmacao).where(Confirmacao.caso_id == caso.id))
    # o motivo NÃO vai para a trilha (pode ter dado pessoal); fica na tabela, visível ao analista
    auditoria.registrar(sessao, sb, objeto=f"caso:{caso.id}", acao="recusar_evento", papel="guardiao",
                        ator_id=ator.id, caso_id=caso.id,
                        detalhe={"recusas": total_recusas(sessao, caso.id), "confirmacoes": total_conf,
                                 "necessarias": caso.confirmacoes_necessarias,
                                 "confirmacoes_possiveis": _confirmacoes_possiveis(sessao, caso),
                                 "efeito": "revisao_humana_obrigatoria"})
    for analista in sessao.scalars(select(Pessoa).where(Pessoa.sandbox_id == sb, Pessoa.tipo == "analista")):
        _mensagem(sessao, sb, analista, "Guardião discordou do evento",
                  f"Um guardião discordou do evento no protocolo {caso.protocolo}. A revisão humana passa a ser "
                  "obrigatória em todos os quinhões. Veja o motivo na sua fila.", canais=("email",))
    _talvez_impasse(sessao, caso)
    return caso


def arquivar_caso(sessao: Session, sb: str, ator: Pessoa, caso_id: int, justificativa: str,
                  documento_externo: str) -> Caso:
    """Analista encerra um caso em impasse. O sistema não decide: cita o documento externo e nada é executado."""
    _exigir_tipo(ator, "analista")
    caso = _obter(sessao, Caso, caso_id, sb)
    if ator.id in _partes_do_caso(sessao, caso) | _envolvidos_operacionais(sessao, caso):
        raise PermissaoNegada("Analista ligado ao caso não pode arquivá-lo.", regra="segregacao")
    if caso.estado != "ANALISE_HUMANA":
        raise TransicaoInvalida(f"Só casos em análise humana podem ser arquivados (este está {_no_estado(caso.estado)}).")
    if not (justificativa or "").strip() or not (documento_externo or "").strip():
        raise RegraViolada("O arquivamento exige justificativa e referência ao documento externo (fictício).")
    transicionar(sessao, caso, "arquivar", "ARQUIVADO", papel="analista", ator_id=ator.id,
                 detalhe={"documento_externo": documento_externo.strip()[:120], "recusas": total_recusas(sessao, caso.id)})
    mercado.encerrar_sucessao(sessao, sb, caso, "arquivamento")
    _mensagem(sessao, sb, sessao.get(Pessoa, caso.comunicante_id), "Atualização do seu comunicado",
              f"O protocolo {caso.protocolo} foi encerrado sem nenhuma transferência. A sucessão segue pelo "
              "processo jurídico tradicional. Mensagem FICTÍCIA.")
    return caso


def confirmar_evento(sessao: Session, sb: str, ator: Pessoa, caso_id: int) -> Caso:
    caso = _obter(sessao, Caso, caso_id, sb)
    inst = sessao.get(Instrucao, caso.instrucao_id)
    if ator.id not in {g.pessoa_id for g in inst.guardioes}:
        raise PermissaoNegada("Só os guardiões da instrução congelada podem confirmar o evento.")
    if ator.id == caso.comunicante_id:
        raise PermissaoNegada("Quem comunicou o evento não pode confirmá-lo (segregação de funções).",
                              regra="segregacao")
    if caso.estado != "AGUARDANDO_CONFIRMACOES":
        raise TransicaoInvalida(f"O caso está {_no_estado(caso.estado)}; não aceita confirmações agora.")
    ja = sessao.scalars(select(Confirmacao).where(Confirmacao.caso_id == caso.id,
                                                  Confirmacao.guardiao_id == ator.id)).first()
    if ja:
        raise RegraViolada("Você já confirmou. Cada guardião conta uma única vez.", regra="confirmacao_unica")
    if _recusou(sessao, caso.id, ator.id):
        raise RegraViolada("Você já registrou que discorda deste evento. Cada guardião se manifesta uma única vez.",
                           regra="guardiao_ja_se_manifestou")
    sessao.add(Confirmacao(caso_id=caso.id, guardiao_id=ator.id, instante=agora(sessao, sb)))
    sessao.flush()
    total = sessao.scalar(select(func.count()).select_from(Confirmacao).where(Confirmacao.caso_id == caso.id))
    auditoria.registrar(sessao, sb, objeto=f"caso:{caso.id}", acao="confirmar", papel="guardiao",
                        ator_id=ator.id, caso_id=caso.id,
                        detalhe={"confirmacoes": total, "necessarias": caso.confirmacoes_necessarias})
    if total >= caso.confirmacoes_necessarias:
        regra = _regra_caso(sessao, caso)
        transicionar(sessao, caso, "confirmar_evento", "EVENTO_CONFIRMADO", papel="sistema",
                     versoes_regras=regra.versoes, detalhe={"confirmacoes": total})
        _abrir_partilha(sessao, caso, regra)
    return caso


def distribuir_cotas(total: int, indicacoes) -> list[int]:
    """Maiores restos, com desempate determinístico pela ordem dos IDs."""
    indicacoes = sorted(indicacoes, key=lambda i: i.id)
    cotas = [total * i.percentual_pb // 10000 for i in indicacoes]
    restos = [total * i.percentual_pb % 10000 for i in indicacoes]
    for idx in sorted(range(len(indicacoes)), key=lambda j: (-restos[j], indicacoes[j].id))[:total - sum(cotas)]:
        cotas[idx] += 1
    return cotas


def _abrir_partilha(sessao: Session, caso: Caso, regra: motor_regras.RegraCaso) -> None:
    carteira = mercado.carteira_da_pessoa(sessao, caso.titular_id)
    inst = sessao.get(Instrucao, caso.instrucao_id)
    indicacoes = sorted(inst.indicacoes, key=lambda i: i.id)
    cotas = distribuir_cotas(carteira.cotas, indicacoes)
    if not cotas or any(n <= 0 for n in cotas) or sum(cotas) != carteira.cotas:
        raise RegraViolada("Não foi possível dividir integralmente a posição em cotas positivas.", regra="saldo_sucessao")
    transicionar(sessao, caso, "abrir_partilha", "EM_PARTILHA", papel="sistema", versoes_regras=regra.versoes,
                 detalhe={"saldo_cotas_congelado": carteira.cotas})
    for ind, quantidade in zip(indicacoes, cotas):
        q = Quinhao(sandbox_id=caso.sandbox_id, caso_id=caso.id, beneficiario_id=ind.beneficiario_id,
                    representante_id=ind.representante_id, percentual_pb=ind.percentual_pb,
                    cotas=quantidade, estado="LOCALIZANDO",
                    codigo_acesso=f"{secrets.token_hex(1).upper()}-{secrets.token_hex(2).upper()}")
        sessao.add(q)
        sessao.flush()
        auditoria.registrar(sessao, caso.sandbox_id, objeto=f"quinhao:{q.id}", acao="criar_quinhao",
                            papel="sistema", caso_id=caso.id, estado_novo="LOCALIZANDO",
                            detalhe={"percentual_pb": q.percentual_pb, "cotas": q.cotas})
        benef = sessao.get(Pessoa, ind.beneficiario_id)
        destinatario = sessao.get(Pessoa, ind.representante_id) if ind.representante_id else benef
        canais = tuple(ind.canais or CANAIS_PADRAO)   # o canal sai do cadastro do titular
        _mensagem(sessao, caso.sandbox_id, destinatario, "Um assunto importante para você",
                  f"Olá, {_primeiro_nome(destinatario)}. Aqui é a Lina, da estrutura Lina Global. Temos um assunto "
                  "importante envolvendo uma pessoa que indicou você. Por segurança, não damos detalhes por aqui. "
                  f"Acesse o portal com o código {q.codigo_acesso} ou fale com o assessor Carlos. Mensagem FICTÍCIA.",
                  canais=canais)
        q.notificado_em = agora(sessao, caso.sandbox_id)
        transicionar(sessao, q, "notificar", "NOTIFICADO", papel="sistema",
                     detalhe={"canais": list(canais), "via_representante": bool(ind.representante_id)})


# ====================================================================== quinhão


def _quem_age(sessao: Session, q: Quinhao) -> Pessoa:
    """Beneficiário maior age por si; menor age pelo representante."""
    benef = sessao.get(Pessoa, q.beneficiario_id)
    if _menor(sessao, benef):
        return sessao.get(Pessoa, q.representante_id)
    return benef


def _exigir_beneficiario(sessao: Session, ator: Pessoa, q: Quinhao) -> str:
    agente = _quem_age(sessao, q)
    if agente is None or ator.id != agente.id:
        benef = sessao.get(Pessoa, q.beneficiario_id)
        if ator.id == benef.id and _menor(sessao, benef):
            raise PermissaoNegada("Beneficiário menor de idade: quem age é o representante legal.", regra="menor")
        raise PermissaoNegada("Só o beneficiário (ou seu representante legal) pode agir neste quinhão.")
    return "representante" if ator.id != q.beneficiario_id else "beneficiario"


def regra_do_quinhao(sessao: Session, q: Quinhao) -> motor_regras.RegraQuinhao:
    caso = sessao.get(Caso, q.caso_id)
    benef = sessao.get(Pessoa, q.beneficiario_id)
    est = motor_regras.estrutura()
    return motor_regras.combinar_quinhao(
        sessao, q.sandbox_id, hoje(sessao, q.sandbox_id), caso.jurisdicao_obito, benef.jurisdicao,
        idade(benef.data_nascimento, hoje(sessao, q.sandbox_id)), q.cotas * est.preco_cota_usd,
        _regra_caso(sessao, caso).contestacao_suspende,
    )


def normalizar_codigo(codigo: str) -> str:
    """O código da mensagem tem o formato XX-XXXX (ex.: 6C-E8BE). Aceita minúsculas, espaços e sem hífen."""
    limpo = "".join((codigo or "").split()).upper()
    if len(limpo) == 6 and "-" not in limpo:
        limpo = f"{limpo[:2]}-{limpo[2:]}"
    return limpo


def acessar_por_codigo(sessao: Session, sb: str, ator: Pessoa, codigo: str) -> Quinhao:
    q = sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb,
                                             Quinhao.codigo_acesso == normalizar_codigo(codigo))).first()
    if q is None:
        raise NaoEncontrado("Código não encontrado. Confira a mensagem ou fale com o assessor.")
    _exigir_beneficiario(sessao, ator, q)
    if q.codigo_usado_em is None:
        q.codigo_usado_em = agora(sessao, sb)
        auditoria.registrar(sessao, sb, objeto=f"quinhao:{q.id}", acao="usar_codigo", papel="beneficiario",
                            ator_id=ator.id, caso_id=q.caso_id)
        _concluir_busca(sessao, q, "codigo_usado")
    return q


def enviar_identidade(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, doc_identidade: dict,
                      placar_facial: float, outros_docs: list[dict] | None = None) -> Quinhao:
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    papel = _exigir_beneficiario(sessao, ator, q)
    if q.estado != "NOTIFICADO":
        raise TransicaoInvalida(f"Identidade já enviada (etapa atual do quinhão: {_estado('quinhao', q.estado)}).")
    if doc_identidade.get("tipo") != "identidade":
        raise RegraViolada("Envie um documento de identidade.")
    regra = regra_do_quinhao(sessao, q)
    minimo = float(regra.facial_minimo.valor)
    caso = sessao.get(Caso, q.caso_id)
    if not documentos.verificar(doc_identidade):
        raise RegraViolada("Documento de identidade sem assinatura válida do emissor.", regra="autenticidade")
    if placar_facial < minimo:
        raise RegraViolada(
            f"Reconhecimento facial (simulado) com semelhança {rotulos.br(placar_facial)}, abaixo do mínimo "
            f"{rotulos.br(minimo)} exigido por {motor_parecer.nomes_jurisdicoes(regra.facial_minimo.fontes)}. "
            "Tente de novo com boa luz ou procure o assessor.",
            regra="facial_minimo", fontes=regra.facial_minimo.fontes, minimo=minimo, placar=placar_facial)
    _registrar_evidencia(sessao, sb, caso, q, doc_identidade, ator, {ator.chave}, placar=placar_facial)
    q.identidade_verificada = True
    transicionar(sessao, q, "verificar_identidade", "EM_VERIFICACAO", papel=papel, ator_id=ator.id,
                 versoes_regras=regra.versoes, detalhe={"placar_facial": placar_facial, "minimo": minimo})
    # identidade verificada: a carteira do beneficiário adulto entra na lista de aprovados (um sim, na rede)
    mercado.aprovar_por_identidade(sessao, sb, q)
    for d in outros_docs or []:
        _registrar_doc_quinhao(sessao, sb, ator, q, d)
    reavaliar(sessao, q)
    return q


def _registrar_doc_quinhao(sessao: Session, sb: str, ator: Pessoa, q: Quinhao, doc: dict) -> None:
    benef = sessao.get(Pessoa, q.beneficiario_id)
    sobre = {benef.chave}
    if doc.get("tipo") == "identidade":
        sobre = {ator.chave}
    _registrar_evidencia(sessao, sb, sessao.get(Caso, q.caso_id), q, doc, ator, sobre)


def enviar_documento(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, doc: dict) -> Quinhao:
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    _exigir_beneficiario(sessao, ator, q)
    if q.estado not in {"NOTIFICADO", "PEDE_DOCUMENTOS"}:
        raise TransicaoInvalida(f"O quinhão está na etapa \"{_estado('quinhao', q.estado)}\" e não aceita documentos agora.")
    _registrar_doc_quinhao(sessao, sb, ator, q, doc)
    if q.estado == "PEDE_DOCUMENTOS":
        reavaliar(sessao, q)
    return q


def _fatos(sessao: Session, q: Quinhao) -> motor_parecer.Fatos:
    caso = sessao.get(Caso, q.caso_id)
    validos, invalidos = _docs_validos(sessao, caso.id, q.id)
    regra_caso = _regra_caso(sessao, caso)
    total_conf = sessao.scalar(select(func.count()).select_from(Confirmacao).where(Confirmacao.caso_id == caso.id))
    return motor_parecer.Fatos(
        identidade_verificada=q.identidade_verificada,
        docs_validos=validos,
        docs_invalidos=invalidos,
        representante_definido=q.representante_id is not None,
        revisao_status=q.revisao_status,
        confirmacoes=total_conf,
        confirmacoes_necessarias=caso.confirmacoes_necessarias,
        docs_evento_ok=not _docs_evento_faltando(sessao, caso, regra_caso),
        recusas_guardioes=total_recusas(sessao, caso.id),
    )


def calcular_parecer(sessao: Session, q: Quinhao) -> motor_parecer.Resultado:
    return motor_parecer.avaliar(regra_do_quinhao(sessao, q), _fatos(sessao, q))


_DESTINO = {"NEGA": "NEGADO", "PEDE_DOCUMENTOS": "PEDE_DOCUMENTOS", "PENDENTE": "EM_REVISAO",
            "APROVA": "PRAZO_CONTESTACAO"}


def reavaliar(sessao: Session, q: Quinhao) -> Parecer:
    """-> EM_ANALISE -> parecer -> próximo estado. Sempre registra as versões das regras."""
    transicionar(sessao, q, "analisar", "EM_ANALISE", papel="sistema")
    return _emitir_de_analise(sessao, q)


def _partes_do_caso(sessao: Session, caso: Caso) -> set[int]:
    """Quem está ligado à sucessão: beneficiários e representantes de QUALQUER versão + guardiões."""
    ids: set[int] = set()
    for inst in sessao.scalars(select(Instrucao).where(Instrucao.titular_id == caso.titular_id)):
        for i in inst.indicacoes:
            ids.add(i.beneficiario_id)
            if i.representante_id:
                ids.add(i.representante_id)
    return ids


def _envolvidos_operacionais(sessao: Session, caso: Caso) -> set[int]:
    ids = {caso.comunicante_id}
    ids |= set(sessao.scalars(select(Confirmacao.guardiao_id).where(Confirmacao.caso_id == caso.id)))
    ids |= set(sessao.scalars(select(Recusa.guardiao_id).where(Recusa.caso_id == caso.id)))
    return ids


def revisar(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, decisao: str, justificativa: str) -> Quinhao:
    _exigir_tipo(ator, "analista")
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    caso = sessao.get(Caso, q.caso_id)
    if ator.id in _partes_do_caso(sessao, caso) | _envolvidos_operacionais(sessao, caso):
        raise PermissaoNegada("Analista ligado ao caso não pode revisá-lo.", regra="segregacao")
    if q.estado != "EM_REVISAO":
        raise TransicaoInvalida(f"O quinhão está na etapa \"{_estado('quinhao', q.estado)}\", não em revisão.")
    if not (justificativa or "").strip():
        raise RegraViolada("Toda decisão de revisão exige justificativa registrada.")
    regra = regra_do_quinhao(sessao, q)
    if decisao == "dispensar":
        if total_recusas(sessao, caso.id):
            raise RegraViolada("Um guardião discordou do evento: a revisão não pode ser dispensada.",
                               regra="recusa_guardiao")
        if regra.revisao.valor == "obrigatoria":
            raise RegraViolada(
                f"Revisão obrigatória pela regra de {motor_parecer.nomes_jurisdicoes(regra.revisao.fontes)}: "
                "não pode ser dispensada.",
                regra="revisao_obrigatoria")
        q.revisao_status = "dispensada"
        transicionar(sessao, q, "dispensar_revisao", "EM_ANALISE", papel="analista", ator_id=ator.id,
                     versoes_regras=regra.versoes, detalhe={"justificativa": justificativa[:500]})
    elif decisao == "concluir":
        q.revisao_status = "concluida"
        transicionar(sessao, q, "concluir_revisao", "EM_ANALISE", papel="analista", ator_id=ator.id,
                     versoes_regras=regra.versoes, detalhe={"justificativa": justificativa[:500]})
    elif decisao == "negar":
        transicionar(sessao, q, "negar", "NEGADO", papel="analista", ator_id=ator.id,
                     versoes_regras=regra.versoes, detalhe={"justificativa": justificativa[:500]})
        _talvez_encerrar(sessao, caso)
        return q
    else:
        raise RegraViolada("Decisão deve ser 'concluir', 'dispensar' ou 'negar'.")
    # volta de EM_ANALISE para o próximo estado com novo parecer
    _emitir_de_analise(sessao, q)
    return q


def _emitir_de_analise(sessao: Session, q: Quinhao) -> Parecer:
    """Parte de EM_ANALISE: calcula o parecer, guarda e move para o estado que ele manda."""
    regra = regra_do_quinhao(sessao, q)
    res = motor_parecer.avaliar(regra, _fatos(sessao, q))
    p = Parecer(quinhao_id=q.id, resultado=res.resultado, itens=[i.como_dict() for i in res.itens],
                saidas_permitidas=res.saidas_permitidas, versoes_regras=res.versoes,
                explicacao=res.explicacao, instante=agora(sessao, q.sandbox_id))
    sessao.add(p)
    sessao.flush()
    destino = _DESTINO[res.resultado]
    if destino == "EM_REVISAO":
        q.revisao_status = "pendente"
    if destino == "PRAZO_CONTESTACAO":
        q.prazo_fim = agora(sessao, q.sandbox_id) + timedelta(days=int(regra.prazo_dias.valor))
    transicionar(sessao, q, "emitir_parecer", destino, papel="sistema", versoes_regras=res.versoes,
                 detalhe={"parecer_id": p.id, "resultado": res.resultado,
                          "itens_faltando": [i.codigo for i in res.faltando],
                          "prazo_fim": q.prazo_fim.isoformat() if destino == "PRAZO_CONTESTACAO" else None})
    if destino == "NEGADO":
        _talvez_encerrar(sessao, sessao.get(Caso, q.caso_id))
    return p


def parecer_atual(sessao: Session, q: Quinhao) -> Parecer | None:
    return sessao.scalars(select(Parecer).where(Parecer.quinhao_id == q.id).order_by(Parecer.id.desc())).first()


# ---------------------------------------------------------------- contestação


def quinhao_contestavel(q: Quinhao, momento: datetime) -> bool:
    """O quinhão aceita contestação agora: o estado permite e o prazo (se já começou) não terminou."""
    return (q.estado, "contestar") in estados.QUINHAO and (q.prazo_fim is None or momento < utc(q.prazo_fim))


def contestar(sessao: Session, sb: str, ator: Pessoa, caso_id: int, motivo: str,
              quinhao_id: int | None = None) -> Contestacao:
    caso = _obter(sessao, Caso, caso_id, sb)
    if ator.id not in _partes_do_caso(sessao, caso):
        raise PermissaoNegada("Só partes interessadas (beneficiários de qualquer versão ou representantes) "
                              "podem contestar.")
    if caso.estado != "EM_PARTILHA":
        raise TransicaoInvalida(f"O caso está {_no_estado(caso.estado)}; não aceita contestação agora.",
                                maquina="caso", estado=caso.estado)
    if not (motivo or "").strip():
        raise RegraViolada("Informe o motivo da contestação.")
    quinhoes = sessao.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)).all()
    if quinhao_id is not None:
        alvos = [q for q in quinhoes if q.id == quinhao_id]
        if not alvos:
            raise NaoEncontrado("Quinhão não pertence a este caso.")
    else:
        alvos = list(quinhoes)
    momento = agora(sessao, sb)
    no_prazo = [q for q in alvos if quinhao_contestavel(q, momento)]
    if not no_prazo:
        raise RegraViolada("O prazo de contestação já terminou (ou não há parte contestável).",
                           regra="prazo_contestacao")
    alcance = str(_regra_caso(sessao, caso).contestacao_suspende.valor)
    c = Contestacao(sandbox_id=sb, caso_id=caso.id, quinhao_id=quinhao_id, alcance=alcance, autor_id=ator.id,
                    motivo=motivo[:1000], aberta_em=momento)
    sessao.add(c)
    sessao.flush()
    regra_c = _regra_caso(sessao, caso)
    auditoria.registrar(sessao, sb, objeto=f"contestacao:{c.id}", acao="contestar", papel="parte_interessada",
                        ator_id=ator.id, caso_id=caso.id, versoes_regras=regra_c.versoes,
                        detalhe={"alcance": alcance, "quinhao_id": quinhao_id,
                                 "fontes": regra_c.contestacao_suspende.fontes})
    if alcance == "caso":
        transicionar(sessao, caso, "suspender", "SUSPENSO", papel="sistema", versoes_regras=regra_c.versoes,
                     detalhe={"contestacao_id": c.id})
        afetados = [q for q in quinhoes if quinhao_contestavel(q, momento)]
    else:
        afetados = no_prazo
    for q in afetados:
        transicionar(sessao, q, "contestar", "CONTESTADO", papel="sistema", detalhe={"contestacao_id": c.id})
    return c


def decidir_contestacao(sessao: Session, sb: str, ator: Pessoa, contestacao_id: int, decisao: str,
                        justificativa: str, documento_externo: str) -> Contestacao:
    _exigir_tipo(ator, "analista")
    c = _obter(sessao, Contestacao, contestacao_id, sb)
    caso = sessao.get(Caso, c.caso_id)
    if ator.id in _partes_do_caso(sessao, caso) | _envolvidos_operacionais(sessao, caso):
        raise PermissaoNegada("Analista ligado ao caso não pode decidir a contestação.", regra="segregacao")
    if c.estado != "ABERTA":
        raise TransicaoInvalida("Contestação já decidida.")
    if decisao not in {"procedente", "improcedente"}:
        raise RegraViolada("Decisão deve ser 'procedente' ou 'improcedente'.")
    if not (justificativa or "").strip() or not (documento_externo or "").strip():
        raise RegraViolada("A decisão exige justificativa e referência ao documento externo "
                           "(acordo ou decisão judicial, fictícios). O sistema não decide quem tem razão.")
    c.estado, c.decisao, c.justificativa = "DECIDIDA", decisao, justificativa[:1000]
    c.documento_externo, c.decidida_por_id, c.decidida_em = documento_externo[:120], ator.id, agora(sessao, sb)
    auditoria.registrar(sessao, sb, objeto=f"contestacao:{c.id}", acao="decidir_contestacao", papel="analista",
                        ator_id=ator.id, caso_id=caso.id,
                        detalhe={"decisao": decisao, "documento_externo": c.documento_externo})
    abertas = sessao.scalars(select(Contestacao).where(Contestacao.caso_id == caso.id,
                                                       Contestacao.estado == "ABERTA")).all()
    if caso.estado == "SUSPENSO" and not abertas:
        transicionar(sessao, caso, "retomar", "EM_PARTILHA", papel="analista", ator_id=ator.id,
                     detalhe={"contestacao_id": c.id})
    contestados = sessao.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id,
                                                       Quinhao.estado == "CONTESTADO")).all()
    if decisao == "procedente":
        negados = [q for q in contestados if c.quinhao_id is None or q.id == c.quinhao_id]
        for q in negados:
            transicionar(sessao, q, "decidir_procedente", "NEGADO", papel="analista", ator_id=ator.id,
                         detalhe={"contestacao_id": c.id})
    if not abertas:  # sem outra contestação aberta: o que sobrou volta para a análise
        for q in [q for q in contestados if q.estado == "CONTESTADO"]:
            if not q.identidade_verificada:   # ainda nem tinha começado: volta a esperar o beneficiário
                transicionar(sessao, q, "retomar_notificacao", "NOTIFICADO", papel="analista", ator_id=ator.id,
                             detalhe={"contestacao_id": c.id})
                continue
            transicionar(sessao, q, "retomar_analise", "EM_ANALISE", papel="analista", ator_id=ator.id,
                         detalhe={"contestacao_id": c.id})
            _emitir_de_analise(sessao, q)
    _talvez_encerrar(sessao, caso)
    return c


# ---------------------------------------------------------------- escolha, prazo e execução


def simular_saidas(sessao: Session, q: Quinhao) -> list[dict]:
    p = parecer_atual(sessao, q)
    saidas = p.saidas_permitidas if p else motor_parecer.saidas_permitidas(regra_do_quinhao(sessao, q))
    pos = sessao.scalars(select(Posicao).where(Posicao.titular_id == sessao.get(Caso, q.caso_id).titular_id)).first()
    carteira = mercado.carteira_da_pessoa(sessao, pos.titular_id)
    inicio = carteira.carencia_inicio if carteira and carteira.carencia_inicio else pos.data_aplicacao
    return penalidade.simular(saidas, q.cotas, inicio, hoje(sessao, q.sandbox_id),
                              motor_regras.estrutura())


def escolher_saida(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, saida: str) -> Quinhao:
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    papel = _exigir_beneficiario(sessao, ator, q)
    if q.estado not in ("PRAZO_CONTESTACAO", "PRONTO"):
        raise TransicaoInvalida("A escolha só é feita depois da aprovação (durante o prazo de contestação ou "
                                "enquanto a execução não acontece).")
    p = parecer_atual(sessao, q)
    if p is None or p.resultado != "APROVA" or saida not in p.saidas_permitidas:
        permitidas = [rotulos.SAIDAS.get(x, x).lower() for x in (p.saidas_permitidas if p else [])]
        raise RegraViolada(f"A forma de recebimento \"{rotulos.SAIDAS.get(saida, saida).lower()}\" não é "
                           f"permitida pelo parecer. Permitidas: {', '.join(permitidas) or 'nenhuma'}.",
                           regra="saida_permitida")
    q.saida_escolhida = saida
    oferta = mercado.sincronizar_escolha(sessao, sb, q, ator.id)  # venda: o cartório oferta o quinhão
    sim = next(s for s in simular_saidas(sessao, q) if s["saida"] == saida)
    auditoria.registrar(sessao, sb, objeto=f"quinhao:{q.id}", acao="escolher_saida", papel=papel,
                        ator_id=ator.id, caso_id=q.caso_id, versoes_regras=p.versoes_regras,
                        detalhe={"saida": saida, "penalidade_usd": sim["penalidade_usd"],
                                 "desagio_usd": sim.get("desagio_usd", 0.0),
                                 "liquido_usd": sim["liquido_usd"],
                                 "oferta_mercado": oferta.id if oferta else None,
                                 "formula": "mercado_v2" if saida == "venda_secundario" else "penalidade_v1"})
    sincronizar(sessao, sb)
    return q


def sincronizar(sessao: Session, sb: str) -> int:
    """Relógio: quinhões com prazo vencido, sem contestação aberta e com escolha -> PRONTO.
    Também abre (e fecha) as buscas ativas do assessor."""
    momento = agora(sessao, sb)
    atualizar_buscas_ativas(sessao, sb)
    mercado.limpar_ofertas_de_sucessao(sessao, sb)
    n = 0
    for q in sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb, Quinhao.estado == "PRAZO_CONTESTACAO")):
        caso = sessao.get(Caso, q.caso_id)
        if caso.estado != "EM_PARTILHA" or q.saida_escolhida is None or momento < utc(q.prazo_fim):
            continue
        if _contestacoes_abertas(sessao, q):
            continue
        transicionar(sessao, q, "expirar_prazo", "PRONTO", papel="sistema",
                     detalhe={"prazo_fim": utc(q.prazo_fim).isoformat()})
        n += 1
    return n


# ---------------------------------------------------------------- busca ativa do assessor

CANAIS_CONTATO = {"telefone", "email", "whatsapp", "sms", "presencial", "carta"}
RESULTADOS_CONTATO = {"localizado", "sem_resposta", "dados_desatualizados"}


def canais_do_quinhao(sessao: Session, q: Quinhao) -> tuple[str, ...]:
    """Os canais que o titular cadastrou para este beneficiário, na instrução congelada do caso."""
    caso = sessao.get(Caso, q.caso_id)
    ind = sessao.scalars(select(Indicacao).where(Indicacao.instrucao_id == caso.instrucao_id,
                                                 Indicacao.beneficiario_id == q.beneficiario_id)).first()
    return tuple(ind.canais or CANAIS_PADRAO) if ind else CANAIS_PADRAO


def _busca_aberta(sessao: Session, q: Quinhao) -> BuscaAtiva | None:
    return sessao.scalars(select(BuscaAtiva).where(BuscaAtiva.quinhao_id == q.id,
                                                   BuscaAtiva.estado == "ABERTA")).first()


def _concluir_busca(sessao: Session, q: Quinhao, motivo: str, ator: Pessoa | None = None) -> None:
    busca = _busca_aberta(sessao, q)
    if busca is None:
        return
    busca.estado, busca.concluida_em, busca.motivo_conclusao = "CONCLUIDA", agora(sessao, q.sandbox_id), motivo
    auditoria.registrar(sessao, q.sandbox_id, objeto=f"quinhao:{q.id}", acao="concluir_busca_ativa",
                        papel="assessor" if ator else "sistema", ator_id=ator.id if ator else None,
                        caso_id=q.caso_id, detalhe={"busca_id": busca.id, "motivo": motivo})


def atualizar_buscas_ativas(sessao: Session, sb: str) -> int:
    """Quinhão NOTIFICADO há mais de `localizacao_dias` sem uso do código -> fila do assessor.
    Quem já respondeu (saiu de NOTIFICADO) tem a busca encerrada automaticamente."""
    est = motor_regras.estrutura()
    momento = agora(sessao, sb)
    abertas = 0
    for busca in sessao.scalars(select(BuscaAtiva).where(BuscaAtiva.sandbox_id == sb, BuscaAtiva.estado == "ABERTA")):
        q = sessao.get(Quinhao, busca.quinhao_id)
        if q.estado != "NOTIFICADO":
            _concluir_busca(sessao, q, "beneficiario_respondeu" if q.estado not in estados.QUINHAO_FINAIS
                            else "quinhao_encerrado")
    for q in sessao.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb, Quinhao.estado == "NOTIFICADO",
                                                  Quinhao.codigo_usado_em.is_(None))):
        if q.notificado_em is None or momento - utc(q.notificado_em) < timedelta(days=est.localizacao_dias):
            continue
        if sessao.scalars(select(BuscaAtiva).where(BuscaAtiva.quinhao_id == q.id)).first():
            continue
        caso = sessao.get(Caso, q.caso_id)
        busca = BuscaAtiva(sandbox_id=sb, quinhao_id=q.id, aberta_em=momento)
        sessao.add(busca)
        sessao.flush()
        auditoria.registrar(sessao, sb, objeto=f"quinhao:{q.id}", acao="abrir_busca_ativa", papel="sistema",
                            caso_id=q.caso_id, detalhe={"busca_id": busca.id,
                                                        "dias_sem_resposta_min": est.localizacao_dias})
        for assessor in sessao.scalars(select(Pessoa).where(Pessoa.sandbox_id == sb, Pessoa.tipo == "assessor")):
            _mensagem(sessao, sb, assessor, "Busca ativa",
                      f"Um beneficiário do protocolo {caso.protocolo} não respondeu em {est.localizacao_dias} dias. "
                      "Veja a sua fila e tente outro canal.", canais=("email",))
        abertas += 1
    return abertas


def registrar_contato(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, canal: str, resultado: str,
                      nota: str | None = None) -> ContatoAssessor:
    _exigir_tipo(ator, "assessor")
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    busca = _busca_aberta(sessao, q)
    if busca is None:
        raise TransicaoInvalida("Não há busca ativa aberta para este quinhão.")
    if canal not in CANAIS_CONTATO:
        raise RegraViolada(f"Canal deve ser um destes: {', '.join(sorted(CANAIS_CONTATO))}.")
    if resultado not in RESULTADOS_CONTATO:
        raise RegraViolada(f"Resultado deve ser um destes: {', '.join(sorted(RESULTADOS_CONTATO))}.")
    contato = ContatoAssessor(sandbox_id=sb, busca_id=busca.id, assessor_id=ator.id, canal=canal,
                              resultado=resultado, nota=(nota or "").strip()[:500] or None,
                              instante=agora(sessao, sb))
    sessao.add(contato)
    sessao.flush()
    reenviado = resultado == "localizado"
    # na trilha: só canal e resultado (a nota pode ter dado pessoal)
    auditoria.registrar(sessao, sb, objeto=f"quinhao:{q.id}", acao="registrar_contato", papel="assessor",
                        ator_id=ator.id, caso_id=q.caso_id,
                        detalhe={"busca_id": busca.id, "canal": canal, "resultado": resultado,
                                 "codigo_reenviado": reenviado})
    if reenviado:
        benef = sessao.get(Pessoa, q.beneficiario_id)
        destinatario = sessao.get(Pessoa, q.representante_id) if q.representante_id else benef
        _mensagem(sessao, sb, destinatario, "Seu código de acesso",
                  f"Olá, {_primeiro_nome(destinatario)}. Conforme falamos, aqui está o seu código de acesso ao "
                  f"portal: {q.codigo_acesso}. Mensagem FICTÍCIA.", canais=canais_do_quinhao(sessao, q))
        _concluir_busca(sessao, q, "localizado", ator)
    return contato


def _contestacoes_abertas(sessao: Session, q: Quinhao) -> list[Contestacao]:
    return [c for c in sessao.scalars(select(Contestacao).where(Contestacao.caso_id == q.caso_id,
                                                                Contestacao.estado == "ABERTA"))
            if c.alcance == "caso" or c.quinhao_id in (None, q.id)]


def condicoes_execucao(sessao: Session, q: Quinhao) -> list[dict]:
    """Checagem independente (defesa em profundidade) antes de executar."""
    caso = sessao.get(Caso, q.caso_id)
    p = parecer_atual(sessao, q)
    momento = agora(sessao, q.sandbox_id)
    conf = sessao.scalar(select(func.count()).select_from(Confirmacao).where(Confirmacao.caso_id == caso.id))
    revisao_item = next((i for i in (p.itens if p else []) if i["codigo"] == "revisao_humana"), None)
    benef = sessao.get(Pessoa, q.beneficiario_id)
    menor = _menor(sessao, benef)
    prazo = utc(q.prazo_fim) if q.prazo_fim else None
    # Uma decisão anterior não autoriza execução sob outra versão normativa.
    # Mudança de política exige revisão jurídica fora deste fluxo demonstrativo.
    evento = sessao.scalars(select(Auditoria).where(
        Auditoria.sandbox_id == q.sandbox_id, Auditoria.caso_id == caso.id,
        Auditoria.acao == "comunicar_evento").order_by(Auditoria.seq)).first()
    try:
        regras_estaveis = bool(evento and evento.versoes_regras == _regra_caso(sessao, caso).versoes
                               and p and p.versoes_regras == regra_do_quinhao(sessao, q).versoes)
    except RegraViolada:
        regras_estaveis = False
    abertas = _contestacoes_abertas(sessao, q)
    condicoes = [
        {"condicao": "caso_em_partilha", "ok": caso.estado == "EM_PARTILHA",
         "detalhe": f"Situação do caso: {_estado('caso', caso.estado)} (não pode estar suspenso nem revogado)."},
        {"condicao": "evento_confirmado", "ok": conf >= caso.confirmacoes_necessarias,
         "detalhe": f"{conf} de {caso.confirmacoes_necessarias} guardiões distintos confirmaram."},
        {"condicao": "parecer_aprova", "ok": bool(p and p.resultado == "APROVA" and regras_estaveis),
         "detalhe": ("A versão de uma regra mudou ou não está vigente. Encaminhe para revisão jurídica; nenhuma transferência pode usar o parecer anterior.") if p and not regras_estaveis else
                    f"Último parecer: {rotulos.RESULTADOS_PARECER.get(p.resultado, p.resultado).lower() if p else 'nenhum'}."},
        {"condicao": "revisao_concluida", "ok": bool(revisao_item and revisao_item["status"] == "cumprido"),
         "detalhe": "Revisão humana concluída (ou dispensada, quando a regra permite)."
                    if revisao_item and revisao_item["status"] == "cumprido" else "Falta a revisão humana da analista."},
        {"condicao": "prazo_vencido", "ok": bool(prazo and momento >= prazo),
         "detalhe": f"Prazo de contestação até {formatar_brasilia(prazo)}." if prazo else
                    "O prazo de contestação ainda não começou.",
         "prazo_fim": prazo.isoformat() if prazo else None},
        {"condicao": "sem_contestacao_aberta", "ok": not abertas,
         "detalhe": "Nenhuma contestação aberta atinge este quinhão." if not abertas else
                    f"Contestação {', '.join(f'#{c.id}' for c in abertas)} aberta: aguarda a decisão da analista."},
        {"condicao": "saida_escolhida", "ok": bool(q.saida_escolhida and p and q.saida_escolhida in p.saidas_permitidas),
         "detalhe": f"Forma de recebimento escolhida: "
                    f"{rotulos.SAIDAS.get(q.saida_escolhida, q.saida_escolhida).lower() if q.saida_escolhida else 'nenhuma'}."},
        {"condicao": "menor_em_custodia", "ok": (not menor) or q.saida_escolhida == "custodia_menor",
         "detalhe": "Beneficiário maior de idade: não se aplica." if not menor else
                    "Beneficiário menor: recebe só em conta de custódia."},
        _condicao_mercado(sessao, q),
    ]
    for c in condicoes:
        c["nome"] = rotulos.CONDICOES.get(c["condicao"], c["condicao"])
    return condicoes


def formatar_brasilia(momento: datetime) -> str:
    """Data e hora legíveis no horário de Brasília, ex.: 01/01/2027 14:26 (Brasília)."""
    return utc(momento).astimezone(BRASILIA).strftime("%d/%m/%Y %H:%M") + " (Brasília)"


def _condicao_mercado(sessao: Session, q: Quinhao) -> dict:
    """As regras de transferência do mercado (as mesmas do contrato) também precisam deixar o movimento passar."""
    b = mercado.checar_execucao(sessao, q.sandbox_id, q, q.saida_escolhida)
    return {"condicao": "regras_de_transferencia", "ok": b is None, "codigo_bloqueio": b.codigo if b else 0,
            "detalhe": b.motivo if b else "Carteiras aprovadas e regras de transferência permitem o movimento."}


def executar(sessao: Session, sb: str, ator: Pessoa, quinhao_id: int, chave_idempotencia: str) -> Execucao:
    _exigir_tipo(ator, "executor")
    if not chave_idempotencia or len(chave_idempotencia) > 80:
        raise RegraViolada("Informe uma chave de idempotência (até 80 caracteres).")
    repetida = sessao.scalars(select(Execucao).where(Execucao.sandbox_id == sb,
                                                     Execucao.chave_idempotencia == chave_idempotencia)).first()
    if repetida:
        if repetida.quinhao_id != quinhao_id:
            raise RegraViolada("Chave de idempotência já usada em outra operação.")
        return repetida  # mesmo pedido repetido: devolve o mesmo resultado, sem nova execução
    q = _obter(sessao, Quinhao, quinhao_id, sb)
    caso = sessao.get(Caso, q.caso_id)
    if ator.id in _envolvidos_operacionais(sessao, caso) | _partes_do_caso(sessao, caso):
        raise PermissaoNegada("Quem comunicou, confirmou ou é parte não pode executar.", regra="segregacao")
    sincronizar(sessao, sb)
    if q.estado == "EXECUTADO":
        raise JaExecutado("Este quinhão já foi executado. Nenhuma execução duplicada.")
    pendentes = [c for c in condicoes_execucao(sessao, q) if not c["ok"]]
    if q.estado != "PRONTO" or pendentes:
        extra = {"codigo_bloqueio": c["codigo_bloqueio"] for c in pendentes if c.get("codigo_bloqueio")}
        raise RegraViolada("Execução bloqueada: " + "; ".join(c["detalhe"] for c in pendentes) if pendentes
                           else f"Execução bloqueada: o quinhão está na etapa \"{_estado('quinhao', q.estado)}\".",
                           regra="condicoes_execucao", pendentes=[c["condicao"] for c in pendentes], **extra)
    pos = sessao.scalars(select(Posicao).where(Posicao.titular_id == caso.titular_id)).first()
    carteira = mercado.carteira_da_pessoa(sessao, caso.titular_id)
    inicio = carteira.carencia_inicio if carteira and carteira.carencia_inicio else pos.data_aplicacao
    valores = penalidade.calcular(q.saida_escolhida, q.cotas, inicio, hoje(sessao, sb),
                                  motor_regras.estrutura())
    if q.saida_escolhida == "resgate" and valores["liquido_usd"] <= 0:
        raise RegraViolada("O valor do resgate não cobre os custos. Nenhuma cota foi queimada.", regra="custos_resgate")
    # o movimento na carteira (portabilidade, custódia, resgate ou liquidação da venda), pelas regras do mercado
    movimento = mercado.executar_saida(sessao, sb, q, q.saida_escolhida, valores, ator.id)
    if q.saida_escolhida == "venda_secundario":
        valores = valores | movimento | {"preco_referencia_usd": valores["preco_referencia_usd"]}
        valores |= _conta_da_venda(valores)
    else:
        valores = valores | {"movimento": movimento}
    ex = Execucao(sandbox_id=sb, quinhao_id=q.id, chave_idempotencia=chave_idempotencia,
                  tipo=q.saida_escolhida, detalhes=valores, executor_id=ator.id, instante=agora(sessao, sb))
    sessao.add(ex)
    sessao.flush()
    p = parecer_atual(sessao, q)
    transicionar(sessao, q, "executar", "EXECUTADO", papel="executor", ator_id=ator.id,
                 versoes_regras=p.versoes_regras,
                 detalhe={"execucao_id": ex.id, "tipo": ex.tipo, "cotas": q.cotas,
                          "liquido_usd": valores["liquido_usd"], "penalidade_usd": valores["penalidade_usd"]})
    _talvez_encerrar(sessao, caso)
    return ex


def _conta_da_venda(v: dict) -> dict:
    """A conta da venda com o preço da proposta ACEITA (não o de referência do simulador)."""
    preco, tela = v["preco_por_cota_usd"], v["cotacao_tela_usd"]
    u, n = penalidade.usd, penalidade.num
    desagio_pct = round((tela - preco) * 100 / tela, 2) if tela else 0.0
    return {
        "desagio_percentual": desagio_pct,
        "explicacao": (
            f"Venda de {n(v['cotas'])} cotas a {u(preco)} por cota (a proposta que você aceitou) = "
            f"{u(v['bruto_venda_usd'])}; menos o spread da estrutura ({u(v['spread_usd'])}) e a tarifa "
            f"({u(v['tarifa_usd'])}) = {u(v['liquido_usd'])} líquidos. A cotação de tela era {u(tela)} por cota "
            f"(deságio de {penalidade.pct(desagio_pct)}); quem comprou herdou a carência que faltava. FICTÍCIO."),
    }


def _talvez_encerrar(sessao: Session, caso: Caso) -> None:
    qs = sessao.scalars(select(Quinhao).where(Quinhao.caso_id == caso.id)).all()
    if caso.estado == "EM_PARTILHA" and qs and all(q.estado in estados.QUINHAO_FINAIS for q in qs):
        transicionar(sessao, caso, "encerrar", "ENCERRADO", papel="sistema")
