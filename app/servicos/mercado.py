"""Mercado secundário (ponte com o D-9): carteiras aprovadas, transferências e ofertas. Tudo FICTÍCIO.

Espelho dos contratos de `contracts/src/`: toda movimentação passa por `mover_cotas`, que aplica as
MESMAS regras, na mesma ordem, da CotaLina (motor/mercado.py), grava o movimento no livro e registra
na trilha de auditoria só endereços e valores.

Ligações com o cartório — a Interface de Sucessão (contracts/src/ISucessao.sol, docs/interface-sucessao.md):
  - identidade verificada  -> a carteira do beneficiário adulto entra na lista de aprovados (sim/não)
                              [aprovar_por_identidade]
  - evento comunicado       -> a carteira do titular fica bloqueada: só o cartório a movimenta
                              [bloquear_para_sucessao = abrirSucessao]
  - execução do quinhão     -> portabilidade, custódia, resgate ou liquidação da venda, com a referência
                               do quinhão usada uma única vez [executar_saida = transferir/resgatarPorSucessao]
  - prova de vida/arquivo   -> desbloqueia e cancela as ofertas de sucessão do caso
                              [encerrar_sucessao = encerrarSucessao]
Uso a mais (não faz parte da interface): escolha "venda" -> o cartório oferta o quinhão; quem compra propõe;
o beneficiário aceita; a execução liquida.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dominio.erros import NaoEncontrado, PermissaoNegada, RegraViolada
from app.models import Carteira, Caso, MovimentoMercado, OfertaMercado, Pessoa, PropostaMercado, Quinhao
from app.motor import mercado as m
from app.motor import regras as motor_regras
from app.servicos import auditoria
from app.servicos.relogio import agora, hoje, idade, meses_entre, utc

TESOURARIA = "tesouraria"
CUSTODIANTE = "custodiante"
OFERTA_ATIVA = ("ABERTA", "COMPROMETIDA")
SAIDAS_PARA_CUSTODIANTE = ("portabilidade_custodiante", "custodia_menor")


# ====================================================================== apoio
def endereco_ficticio(sb: str, rotulo: str) -> str:
    """Endereço pseudônimo e determinístico por sandbox. Não deriva de nenhum dado pessoal."""
    return "0x" + hashlib.sha256(f"lina:{sb}:{rotulo}".encode()).hexdigest()[:40]


def normalizar_endereco(endereco: str) -> str:
    """Validação estrutural EVM, não prova de posse ou consulta à blockchain."""
    valor = (endereco or "").strip()
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", valor) or int(valor[2:], 16) == 0:
        raise RegraViolada("Informe um endereço de carteira de teste válido: 0x e 40 dígitos hexadecimais.",
                           regra="carteira_invalida", campo="carteira")
    return valor.lower()


def vincular_carteira_titular(sessao: Session, sb: str, ator: Pessoa, endereco: str, *, existente: bool = False) -> Carteira:
    """Vincula o endereço uma vez, sem alterar saldo, aprovação ou histórico de outra carteira."""
    endereco = normalizar_endereco(endereco)
    c = carteira_da_pessoa(sessao, ator.id)
    outra = sessao.scalar(select(Carteira).where(Carteira.sandbox_id == sb, Carteira.endereco == endereco))
    if outra is not None and (c is None or outra.id != c.id):
        raise RegraViolada("Esta carteira já está vinculada a outra pessoa ou à estrutura.",
                           regra="carteira_duplicada", campo="carteira")
    if c is not None and c.endereco == endereco:
        return c
    if c is not None:
        tem_movimentos = sessao.scalar(select(MovimentoMercado.id).where(
            (MovimentoMercado.de_id == c.id) | (MovimentoMercado.para_id == c.id)).limit(1)) is not None
        tem_ofertas = sessao.scalar(select(OfertaMercado.id).where(
            (OfertaMercado.vendedor_id == c.id) | (OfertaMercado.recebedor_id == c.id)).limit(1)) is not None
        tem_propostas = sessao.scalar(select(PropostaMercado.id).where(
            PropostaMercado.comprador_id == c.id).limit(1)) is not None
        if existente or c.aprovada or c.em_sucessao or c.cotas or c.reservado or c.centavos or tem_movimentos or tem_ofertas or tem_propostas:
            raise RegraViolada("A carteira já possui titularidade ou histórico. Informe seu endereço atual.",
                               regra="carteira_vinculada", campo="carteira")
    else:
        c = criar_carteira(sessao, sb, ator.chave, ator.id)
    anterior = c.endereco
    c.endereco = endereco
    sessao.flush()
    auditoria.registrar(sessao, sb, objeto=f"carteira:{c.id}", acao="vincular_carteira", papel="titular",
                        ator_id=ator.id, detalhe={"endereco_anterior": anterior, "endereco": endereco,
                                                "validacao": "formato_evm", "posse_verificada": False})
    return c


def referencia_do_quinhao(sb: str, quinhao_id: int) -> str:
    """O que iria para a rede no lugar do quinhão: um hash, sem dado pessoal (bytes32 no contrato)."""
    return "0x" + hashlib.sha256(f"lina:{sb}:quinhao:{quinhao_id}".encode()).hexdigest()


def bloquear(b: m.Bloqueio, **extra) -> None:
    raise RegraViolada(b.motivo, regra=f"mercado:{b.nome}", codigo_bloqueio=b.codigo, **extra)


def _usd(centavos: int) -> float:
    return round(centavos / 100, 2)


def carteira(sessao: Session, sb: str, rotulo: str) -> Carteira:
    c = sessao.scalars(select(Carteira).where(Carteira.sandbox_id == sb, Carteira.rotulo == rotulo)).first()
    if c is None:
        raise NaoEncontrado(f"Carteira '{rotulo}' não existe nesta demo.")
    return c


def carteira_por_endereco(sessao: Session, sb: str, endereco: str) -> Carteira:
    c = sessao.scalars(select(Carteira).where(Carteira.sandbox_id == sb,
                                              Carteira.endereco == (endereco or "").strip().lower())).first()
    if c is None:
        raise NaoEncontrado("Endereço não encontrado nesta demo.")
    return c


def carteira_da_pessoa(sessao: Session, pessoa_id: int) -> Carteira | None:
    return sessao.scalars(select(Carteira).where(Carteira.pessoa_id == pessoa_id)).first()


def carteira_do_ator(sessao: Session, ator: Pessoa | None) -> Carteira:
    c = carteira_da_pessoa(sessao, ator.id) if ator else None
    if c is None:
        raise PermissaoNegada("Só clientes da estrutura têm carteira no mercado secundário.")
    return c


def _estado(c: Carteira | None) -> m.EstadoCarteira | None:
    if c is None:
        return None
    return m.EstadoCarteira(aprovada=c.aprovada, em_sucessao=c.em_sucessao, isenta=c.isenta_concentracao,
                            cotas=c.cotas, reservado=c.reservado, ultima_entrada=utc(c.ultima_entrada))


def total_cotas(sessao: Session, sb: str) -> int:
    return int(sessao.scalar(select(func.coalesce(func.sum(Carteira.cotas), 0)).where(Carteira.sandbox_id == sb)))


def _menor(sessao: Session, sb: str, p: Pessoa) -> bool:
    i = idade(p.data_nascimento, hoje(sessao, sb))
    return i is not None and i < 18


def meses_de_carencia_restantes(sessao: Session, sb: str, c: Carteira) -> int:
    if c.carencia_inicio is None:
        return 0
    est = motor_regras.estrutura()
    return max(est.carencia_meses - meses_entre(c.carencia_inicio, hoje(sessao, sb)), 0)


def faixa_de(sessao: Session, sb: str, vendedor: Carteira) -> dict:
    est = motor_regras.estrutura()
    meses = meses_de_carencia_restantes(sessao, sb, vendedor)
    pen = m.penalidade_residual_bps(meses, est.carencia_meses, est.penalidade_maxima_bps)
    piso, teto, ref = m.faixa(est.mercado.tela_centavos, pen)
    return {"meses_de_carencia_restantes": meses, "penalidade_residual_bps": pen,
            "piso_centavos": piso, "teto_centavos": teto, "referencia_centavos": ref,
            "piso_usd": _usd(piso), "cotacao_tela_usd": _usd(teto), "referencia_usd": _usd(ref)}


def checar_movimento(sessao: Session, sb: str, de: Carteira | None, para: Carteira | None, quantidade: int,
                     modo: int = m.MODO_NORMAL) -> m.Bloqueio | None:
    p = motor_regras.estrutura().mercado
    return m.checar(_estado(de), _estado(para), quantidade, total_cotas=total_cotas(sessao, sb),
                    agora=agora(sessao, sb), permanencia_dias=p.permanencia_minima_dias,
                    limite_concentracao_bps=p.limite_concentracao_bps, modo=modo)


def _registrar(sessao: Session, sb: str, ativo: str, tipo: str, de: Carteira | None, para: Carteira | None,
               quantidade: int, *, modo: int, papel: str, ator_id: int | None, oferta: OfertaMercado | None,
               quinhao: Quinhao | None, ref: str | None) -> MovimentoMercado:
    mov = MovimentoMercado(sandbox_id=sb, ativo=ativo, tipo=tipo, modo=modo, de_id=de.id if de else None,
                           para_id=para.id if para else None, quantidade=quantidade,
                           oferta_id=oferta.id if oferta else None, quinhao_id=quinhao.id if quinhao else None,
                           ref_sucessao=ref if ativo == "COTA" else None, instante=agora(sessao, sb))
    sessao.add(mov)
    sessao.flush()
    auditoria.registrar(sessao, sb, objeto=f"movimento:{mov.id}", acao=f"mover_{ativo.lower()}", papel=papel,
                        ator_id=ator_id, caso_id=quinhao.caso_id if quinhao else None,
                        detalhe={"tipo": tipo, "modo": modo, "de": de.endereco if de else None,
                                 "para": para.endereco if para else None, "quantidade": quantidade,
                                 "oferta": oferta.id if oferta else None, "referencia": ref})
    return mov


# ====================================================================== movimentos (o núcleo)
def mover_cotas(sessao: Session, sb: str, de: Carteira | None, para: Carteira | None, quantidade: int, *,
                tipo: str, papel: str, modo: int = m.MODO_NORMAL, ator_id: int | None = None,
                oferta: OfertaMercado | None = None, quinhao: Quinhao | None = None,
                ref: str | None = None) -> MovimentoMercado:
    """A ÚNICA porta de movimentação de cotas. Confere as regras (como a CotaLina) e registra."""
    b = checar_movimento(sessao, sb, de, para, quantidade, modo)
    if b:
        bloquear(b)
    if de is not None:
        if modo & m.MODO_RESERVA:
            de.reservado -= quantidade
        de.cotas -= quantidade
    if para is not None:
        para.cotas += quantidade
        para.ultima_entrada = agora(sessao, sb)
        # quem recebe herda a carência mais tardia (a penalidade de saída antecipada viaja com as cotas)
        if de is not None and de.carencia_inicio and (para.carencia_inicio is None
                                                     or de.carencia_inicio > para.carencia_inicio):
            para.carencia_inicio = de.carencia_inicio
    return _registrar(sessao, sb, "COTA", tipo, de, para, quantidade, modo=modo, papel=papel, ator_id=ator_id,
                      oferta=oferta, quinhao=quinhao, ref=ref)


def mover_dolares(sessao: Session, sb: str, de: Carteira | None, para: Carteira | None, centavos: int, *,
                  tipo: str, papel: str, ator_id: int | None = None, oferta: OfertaMercado | None = None,
                  quinhao: Quinhao | None = None) -> MovimentoMercado | None:
    """Dólar de teste: como o DolarTeste, só circula entre carteiras aprovadas. `de=None` = o fundo paga."""
    if centavos <= 0:
        return None
    if de is not None and not de.aprovada:
        bloquear(m.bloqueio(m.REMETENTE_NAO_APROVADO))
    if para is not None and not para.aprovada:
        bloquear(m.bloqueio(m.DESTINATARIO_NAO_APROVADO))
    if de is not None and de.centavos < centavos:
        bloquear(m.bloqueio(m.SALDO_MOEDA_INSUFICIENTE))
    if de is not None:
        de.centavos -= centavos
    if para is not None:
        para.centavos += centavos
    return _registrar(sessao, sb, "USD", tipo, de, para, centavos, modo=m.MODO_NORMAL, papel=papel,
                      ator_id=ator_id, oferta=oferta, quinhao=quinhao, ref=None)


def _referencia_usada(sessao: Session, sb: str, ref: str) -> bool:
    return sessao.scalar(select(func.count()).select_from(MovimentoMercado).where(
        MovimentoMercado.sandbox_id == sb, MovimentoMercado.ref_sucessao == ref)) > 0


def _usar_referencia(sessao: Session, sb: str, titular: Carteira, ref: str) -> None:
    """Como `_usarReferencia` no contrato: caso aberto, referência não vazia e nunca usada."""
    if not titular.em_sucessao:
        bloquear(m.bloqueio(m.SEM_CASO_DE_SUCESSAO))
    if not ref:
        bloquear(m.bloqueio(m.REFERENCIA_INVALIDA))
    if _referencia_usada(sessao, sb, ref):
        bloquear(m.bloqueio(m.REFERENCIA_JA_USADA))


# ====================================================================== lista de aprovados
def definir_aprovacao(sessao: Session, sb: str, c: Carteira, aprovada: bool, *, papel: str, motivo: str,
                      ator_id: int | None = None) -> Carteira:
    if c.aprovada == aprovada:
        return c
    c.aprovada = aprovada
    auditoria.registrar(sessao, sb, objeto=f"carteira:{c.id}",
                        acao="aprovar_carteira" if aprovada else "desaprovar_carteira", papel=papel,
                        ator_id=ator_id, detalhe={"endereco": c.endereco, "aprovada": aprovada, "motivo": motivo})
    return c


def gestor_definir_aprovacao(sessao: Session, sb: str, ator: Pessoa | None, endereco: str, aprovada: bool,
                             motivo: str) -> Carteira:
    """A analista faz o papel de gestora da lista (no contrato: GESTOR_ROLE). O motivo é um código curto,
    nunca um dado pessoal: ex. 'cadastro_concluido', 'cadastro_vencido', 'pedido_do_cliente'."""
    if ator is None or ator.tipo != "analista":
        raise PermissaoNegada("Só a gestão da estrutura (analista) mexe na lista de carteiras aprovadas.")
    motivo = (motivo or "").strip()
    if not motivo or len(motivo) > 40 or " " in motivo:
        raise RegraViolada("Informe o motivo como um código curto, sem espaços e sem dados pessoais "
                           "(ex.: cadastro_concluido).", regra="motivo_codigo")
    c = carteira_por_endereco(sessao, sb, endereco)
    if c.rotulo in (TESOURARIA, CUSTODIANTE):
        raise RegraViolada("A carteira da tesouraria e a do custodiante são infraestrutura e ficam sempre aprovadas.")
    return definir_aprovacao(sessao, sb, c, aprovada, papel="gestor", motivo=motivo, ator_id=ator.id)


def aprovar_por_identidade(sessao: Session, sb: str, q: Quinhao) -> Carteira | None:
    """Identidade verificada pelo cartório -> a carteira do beneficiário ADULTO entra na lista.
    A do menor nunca entra: ele só recebe em custódia (invariante 7)."""
    benef = sessao.get(Pessoa, q.beneficiario_id)
    if _menor(sessao, sb, benef):
        return None
    c = carteira_da_pessoa(sessao, benef.id)
    if c is None:
        c = criar_carteira(sessao, sb, benef.chave, benef.id)
    return definir_aprovacao(sessao, sb, c, True, papel="cartorio", motivo="identidade_verificada")


def bloquear_para_sucessao(sessao: Session, sb: str, caso: Caso) -> None:
    c = carteira_da_pessoa(sessao, caso.titular_id)
    if c is not None and not c.em_sucessao:
        # Ofertas normais não podem manter reservas que impeçam a partilha.
        for oferta in sessao.scalars(select(OfertaMercado).where(
            OfertaMercado.sandbox_id == sb, OfertaMercado.vendedor_id == c.id,
            OfertaMercado.sucessao.is_(False), OfertaMercado.estado.in_(OFERTA_ATIVA))).all():
            _cancelar(sessao, sb, oferta, papel="cartorio", motivo="abertura_sucessao")
        c.em_sucessao = True
        auditoria.registrar(sessao, sb, objeto=f"carteira:{c.id}", acao="bloquear_carteira", papel="cartorio",
                            caso_id=caso.id, detalhe={"endereco": c.endereco})


def encerrar_sucessao(sessao: Session, sb: str, caso: Caso, motivo: str) -> None:
    """Prova de vida ou arquivamento: cancela as ofertas de sucessão do caso e desbloqueia a carteira."""
    for o in sessao.scalars(select(OfertaMercado).join(Quinhao, OfertaMercado.quinhao_id == Quinhao.id).where(
            Quinhao.caso_id == caso.id, OfertaMercado.estado.in_(OFERTA_ATIVA))):
        _cancelar(sessao, sb, o, papel="cartorio", motivo=motivo)
    c = carteira_da_pessoa(sessao, caso.titular_id)
    if c is not None and c.em_sucessao:
        c.em_sucessao = False
        auditoria.registrar(sessao, sb, objeto=f"carteira:{c.id}", acao="desbloquear_carteira", papel="cartorio",
                            caso_id=caso.id, detalhe={"endereco": c.endereco, "motivo": motivo})


# ====================================================================== ofertas, propostas, aceite, liquidação
def _reservar(sessao: Session, sb: str, c: Carteira, quantidade: int, por_sucessao: bool) -> None:
    if por_sucessao:
        b = None if c.em_sucessao else m.bloqueio(m.SEM_CASO_DE_SUCESSAO)
        b = b or checar_movimento(sessao, sb, c, None, quantidade, m.MODO_CARTORIO)
    else:
        b = checar_movimento(sessao, sb, c, None, quantidade, m.MODO_NORMAL)
    if b:
        bloquear(b)
    c.reservado += quantidade


def _nova_oferta(sessao: Session, sb: str, vendedor: Carteira, recebedor: Carteira, quantidade: int, *,
                 papel: str, ator_id: int | None, quinhao: Quinhao | None = None,
                 ref: str | None = None) -> OfertaMercado:
    o = OfertaMercado(sandbox_id=sb, vendedor_id=vendedor.id, recebedor_id=recebedor.id, quantidade=quantidade,
                      estado="ABERTA", sucessao=quinhao is not None, quinhao_id=quinhao.id if quinhao else None,
                      referencia=ref, criada_em=agora(sessao, sb))
    sessao.add(o)
    sessao.flush()
    auditoria.registrar(sessao, sb, objeto=f"oferta:{o.id}", acao="ofertar", papel=papel, ator_id=ator_id,
                        caso_id=quinhao.caso_id if quinhao else None, estado_novo=None,
                        detalhe={"vendedor": vendedor.endereco, "recebedor": recebedor.endereco,
                                 "quantidade": quantidade, "sucessao": o.sucessao, "referencia": ref})
    return o


def _minimo_de_cotas(sessao: Session, sb: str, vendedor: Carteira) -> int:
    """Menor oferta comum que ainda cobre spread e tarifa mesmo no piso da faixa (qualquer preço válido serve)."""
    p = motor_regras.estrutura().mercado
    piso = faixa_de(sessao, sb, vendedor)["piso_centavos"]
    return m.cotas_minimas(piso, p.spread_bps, p.tarifa_centavos)


def _exigir_venda_cobre_custos(sessao: Session, sb: str, vendedor: Carteira, quantidade: int) -> None:
    """Oferta comum: a venda deve cobrir spread e tarifa mesmo no piso da faixa
    (código 27 na proposta). Recusa já na oferta e diz o mínimo. Não vale para a oferta de sucessão: o quinhão
    é o que é, e o cartório não escolhe o tamanho."""
    minimo = _minimo_de_cotas(sessao, sb, vendedor)
    if minimo == 0 or quantidade < minimo:
        bloquear(m.bloqueio(m.VALOR_MENOR_QUE_CUSTOS), minimo_cotas=minimo, quantidade=quantidade)


def ofertar(sessao: Session, sb: str, ator: Pessoa | None, quantidade: int) -> OfertaMercado:
    """Qualquer cliente com carteira aprovada põe cotas à venda (elas ficam reservadas)."""
    c = carteira_do_ator(sessao, ator)
    # primeiro as regras de transferência (as mesmas da reserva, na mesma ordem do contrato); depois o mínimo
    b = checar_movimento(sessao, sb, c, None, quantidade, m.MODO_NORMAL)
    if b:
        bloquear(b)
    _exigir_venda_cobre_custos(sessao, sb, c, quantidade)
    _reservar(sessao, sb, c, quantidade, por_sucessao=False)
    return _nova_oferta(sessao, sb, c, c, quantidade, papel="cliente", ator_id=ator.id)


def _recebedor_do_quinhao(sessao: Session, sb: str, q: Quinhao) -> Carteira:
    benef = sessao.get(Pessoa, q.beneficiario_id)
    if _menor(sessao, sb, benef):
        return carteira(sessao, sb, CUSTODIANTE)
    c = carteira_da_pessoa(sessao, benef.id)
    return c if c is not None else criar_carteira(sessao, sb, benef.chave, benef.id)


def oferta_ativa_do_quinhao(sessao: Session, q: Quinhao) -> OfertaMercado | None:
    return sessao.scalars(select(OfertaMercado).where(OfertaMercado.quinhao_id == q.id,
                                                      OfertaMercado.estado.in_(OFERTA_ATIVA))).first()


def ofertar_por_sucessao(sessao: Session, sb: str, q: Quinhao, ator_id: int | None = None) -> OfertaMercado:
    """O beneficiário escolheu vender: o cartório põe o quinhão à venda (como `ofertarPorSucessao`)."""
    caso = sessao.get(Caso, q.caso_id)
    titular = carteira_da_pessoa(sessao, caso.titular_id)
    recebedor = _recebedor_do_quinhao(sessao, sb, q)
    ref = referencia_do_quinhao(sb, q.id)
    if _referencia_usada(sessao, sb, ref) or oferta_ativa_do_quinhao(sessao, q) is not None:
        bloquear(m.bloqueio(m.REFERENCIA_JA_USADA))
    if not recebedor.aprovada:
        bloquear(m.bloqueio(m.DESTINATARIO_NAO_APROVADO))
    if recebedor.id == titular.id:
        bloquear(m.bloqueio(m.MESMA_CARTEIRA))
    _reservar(sessao, sb, titular, q.cotas, por_sucessao=True)
    return _nova_oferta(sessao, sb, titular, recebedor, q.cotas, papel="cartorio", ator_id=ator_id, quinhao=q,
                        ref=ref)


def _oferta_disponivel(sessao: Session, o: OfertaMercado) -> bool:
    if o.estado != "ABERTA":
        return False
    if o.sucessao:
        q = sessao.get(Quinhao, o.quinhao_id)
        return q.estado in ("PRAZO_CONTESTACAO", "PRONTO") and q.saida_escolhida == "venda_secundario"
    return True


def _exigir_preco_na_faixa(sessao: Session, sb: str, vendedor: Carteira, preco: int) -> dict:
    f = faixa_de(sessao, sb, vendedor)
    b = m.checar_preco(preco, f["piso_centavos"], f["teto_centavos"])
    if b:
        bloquear(b, faixa={"piso_usd": f["piso_usd"], "cotacao_tela_usd": f["cotacao_tela_usd"]})
    return f


def _obter(sessao: Session, modelo, id_: int, sb: str):
    obj = sessao.get(modelo, id_)
    if obj is None or obj.sandbox_id != sb:
        raise NaoEncontrado(f"{modelo.__name__} {id_} não encontrada.")
    return obj


def propor(sessao: Session, sb: str, ator: Pessoa | None, oferta_id: int, preco_centavos: int) -> PropostaMercado:
    o = _obter(sessao, OfertaMercado, oferta_id, sb)
    if not _oferta_disponivel(sessao, o):
        bloquear(m.bloqueio(m.OFERTA_INDISPONIVEL))
    comprador = carteira_do_ator(sessao, ator)
    if not comprador.aprovada:
        bloquear(m.bloqueio(m.DESTINATARIO_NAO_APROVADO))
    if comprador.id in (o.vendedor_id, o.recebedor_id):
        bloquear(m.bloqueio(m.MESMA_CARTEIRA))
    vendedor = sessao.get(Carteira, o.vendedor_id)
    _exigir_preco_na_faixa(sessao, sb, vendedor, preco_centavos)
    p = motor_regras.estrutura().mercado
    bruto, _, _, liquido = m.liquidacao(preco_centavos, o.quantidade, p.spread_bps, p.tarifa_centavos)
    if liquido == 0:
        bloquear(m.bloqueio(m.VALOR_MENOR_QUE_CUSTOS))
    if comprador.centavos < bruto:
        bloquear(m.bloqueio(m.SALDO_MOEDA_INSUFICIENTE))
    prop = PropostaMercado(sandbox_id=sb, oferta_id=o.id, comprador_id=comprador.id, preco_centavos=preco_centavos,
                           estado="PENDENTE", criada_em=agora(sessao, sb))
    sessao.add(prop)
    sessao.flush()
    auditoria.registrar(sessao, sb, objeto=f"proposta:{prop.id}", acao="propor", papel="cliente", ator_id=ator.id,
                        detalhe={"oferta": o.id, "comprador": comprador.endereco, "preco_centavos": preco_centavos})
    return prop


def _quem_age_no_quinhao(sessao: Session, sb: str, q: Quinhao) -> Pessoa | None:
    benef = sessao.get(Pessoa, q.beneficiario_id)
    if _menor(sessao, sb, benef):
        return sessao.get(Pessoa, q.representante_id) if q.representante_id else None
    return benef


def aceitar(sessao: Session, sb: str, ator: Pessoa | None, proposta_id: int) -> PropostaMercado:
    p = _obter(sessao, PropostaMercado, proposta_id, sb)
    if p.estado != "PENDENTE":
        bloquear(m.bloqueio(m.PROPOSTA_INDISPONIVEL))
    o = sessao.get(OfertaMercado, p.oferta_id)
    if not _oferta_disponivel(sessao, o):
        bloquear(m.bloqueio(m.OFERTA_INDISPONIVEL))
    if ator is None:
        parte = False
    elif o.sucessao:
        agente = _quem_age_no_quinhao(sessao, sb, sessao.get(Quinhao, o.quinhao_id))
        parte = (agente is not None and ator.id == agente.id) or ator.tipo == "executor"
    else:
        c = carteira_da_pessoa(sessao, ator.id)
        parte = c is not None and c.id == o.vendedor_id
    if not parte:
        bloquear(m.bloqueio(m.SOMENTE_PARTE))
    _exigir_preco_na_faixa(sessao, sb, sessao.get(Carteira, o.vendedor_id), p.preco_centavos)
    p.estado, o.estado, o.proposta_aceita_id = "ACEITA", "COMPROMETIDA", p.id
    auditoria.registrar(sessao, sb, objeto=f"proposta:{p.id}", acao="aceitar_proposta", papel="cliente",
                        ator_id=ator.id, caso_id=sessao.get(Quinhao, o.quinhao_id).caso_id if o.sucessao else None,
                        detalhe={"oferta": o.id, "preco_centavos": p.preco_centavos})
    return p


def _liquidar(sessao: Session, sb: str, o: OfertaMercado, p: PropostaMercado, *, papel: str,
              ator_id: int | None, quinhao: Quinhao | None = None) -> dict:
    """Como `liquidar` no contrato: confere preço e custos, troca cotas e dólares numa só transação."""
    vendedor = sessao.get(Carteira, o.vendedor_id)
    comprador = sessao.get(Carteira, p.comprador_id)
    recebedor = sessao.get(Carteira, o.recebedor_id)
    faixa = _exigir_preco_na_faixa(sessao, sb, vendedor, p.preco_centavos)
    par = motor_regras.estrutura().mercado
    bruto, spread, tarifa, liquido = m.liquidacao(p.preco_centavos, o.quantidade, par.spread_bps, par.tarifa_centavos)
    if liquido == 0:
        bloquear(m.bloqueio(m.VALOR_MENOR_QUE_CUSTOS))
    if comprador.centavos < bruto:
        bloquear(m.bloqueio(m.SALDO_MOEDA_INSUFICIENTE))
    p.estado, o.estado = "LIQUIDADA", "LIQUIDADA"
    if o.sucessao:
        _usar_referencia(sessao, sb, vendedor, o.referencia)
        mov = mover_cotas(sessao, sb, vendedor, comprador, o.quantidade, tipo="liquidacao", papel=papel,
                          modo=m.MODO_RESERVA | m.MODO_CARTORIO, ator_id=ator_id, oferta=o, quinhao=quinhao,
                          ref=o.referencia)
    else:
        mov = mover_cotas(sessao, sb, vendedor, comprador, o.quantidade, tipo="liquidacao", papel=papel,
                          modo=m.MODO_RESERVA, ator_id=ator_id, oferta=o)
    tesouraria = carteira(sessao, sb, TESOURARIA)
    mover_dolares(sessao, sb, comprador, recebedor, liquido, tipo="pagamento", papel=papel, ator_id=ator_id,
                  oferta=o, quinhao=quinhao)
    mover_dolares(sessao, sb, comprador, tesouraria, spread + tarifa, tipo="spread", papel=papel, ator_id=ator_id,
                  oferta=o, quinhao=quinhao)
    tela = faixa["teto_centavos"]
    return {"oferta_id": o.id, "proposta_id": p.id, "movimento_id": mov.id, "comprador": comprador.endereco,
            "recebedor": recebedor.endereco, "cotas": o.quantidade,
            "preco_por_cota_usd": _usd(p.preco_centavos), "cotacao_tela_usd": _usd(tela),
            "desagio_usd": _usd((tela - p.preco_centavos) * o.quantidade),
            "bruto_venda_usd": _usd(bruto), "spread_usd": _usd(spread), "tarifa_usd": _usd(tarifa),
            "liquido_usd": _usd(liquido), "referencia": o.referencia}


def liquidar(sessao: Session, sb: str, ator: Pessoa | None, proposta_id: int) -> dict:
    """Oferta comum: quem vende ou quem compra liquida. Oferta de sucessão: só o cartório, ao executar."""
    p = _obter(sessao, PropostaMercado, proposta_id, sb)
    if p.estado != "ACEITA":
        bloquear(m.bloqueio(m.PROPOSTA_INDISPONIVEL))
    o = sessao.get(OfertaMercado, p.oferta_id)
    c = carteira_da_pessoa(sessao, ator.id) if ator else None
    if o.sucessao or c is None or c.id not in (o.vendedor_id, p.comprador_id):
        bloquear(m.bloqueio(m.SOMENTE_PARTE))
    r = _liquidar(sessao, sb, o, p, papel="cliente", ator_id=ator.id)
    auditoria.registrar(sessao, sb, objeto=f"proposta:{p.id}", acao="liquidar", papel="cliente", ator_id=ator.id,
                        detalhe={k: r[k] for k in ("oferta_id", "preco_por_cota_usd", "liquido_usd", "spread_usd")})
    return r


def _cancelar(sessao: Session, sb: str, o: OfertaMercado, *, papel: str, motivo: str,
              ator_id: int | None = None) -> None:
    if o.proposta_aceita_id:
        aceita = sessao.get(PropostaMercado, o.proposta_aceita_id)
        if aceita.estado == "ACEITA":
            aceita.estado = "CANCELADA"
    vendedor = sessao.get(Carteira, o.vendedor_id)
    vendedor.reservado = max(vendedor.reservado - o.quantidade, 0)
    o.estado = "CANCELADA"
    auditoria.registrar(sessao, sb, objeto=f"oferta:{o.id}", acao="cancelar_oferta", papel=papel, ator_id=ator_id,
                        caso_id=sessao.get(Quinhao, o.quinhao_id).caso_id if o.sucessao else None,
                        detalhe={"motivo": motivo, "quantidade_liberada": o.quantidade})


def cancelar_oferta(sessao: Session, sb: str, ator: Pessoa | None, oferta_id: int) -> OfertaMercado:
    o = _obter(sessao, OfertaMercado, oferta_id, sb)
    if o.estado not in OFERTA_ATIVA:
        bloquear(m.bloqueio(m.OFERTA_INDISPONIVEL))
    c = carteira_da_pessoa(sessao, ator.id) if ator else None
    if o.sucessao or c is None or c.id != o.vendedor_id:
        # a oferta de sucessão é do cartório: ela cai quando o beneficiário muda de saída ou o caso é revogado
        bloquear(m.bloqueio(m.SOMENTE_PARTE))
    _cancelar(sessao, sb, o, papel="cliente", motivo="pedido_do_vendedor", ator_id=ator.id)
    return o


def cancelar_proposta(sessao: Session, sb: str, ator: Pessoa | None, proposta_id: int) -> PropostaMercado:
    p = _obter(sessao, PropostaMercado, proposta_id, sb)
    if p.estado != "PENDENTE":
        bloquear(m.bloqueio(m.PROPOSTA_INDISPONIVEL))
    c = carteira_da_pessoa(sessao, ator.id) if ator else None
    if c is None or c.id != p.comprador_id:
        bloquear(m.bloqueio(m.SOMENTE_PARTE))
    p.estado = "CANCELADA"
    auditoria.registrar(sessao, sb, objeto=f"proposta:{p.id}", acao="cancelar_proposta", papel="cliente",
                        ator_id=ator.id, detalhe={"oferta": p.oferta_id})
    return p


def transferir(sessao: Session, sb: str, ator: Pessoa | None, para_endereco: str, quantidade: int) -> dict:
    """Transferência direta entre dois clientes: só passa se as DUAS carteiras estão aprovadas e as regras
    permitem (sucessão, permanência, saldo livre, concentração)."""
    de = carteira_do_ator(sessao, ator)
    para = carteira_por_endereco(sessao, sb, para_endereco)
    mov = mover_cotas(sessao, sb, de, para, quantidade, tipo="transferencia", papel="cliente", ator_id=ator.id)
    return {"movimento_id": mov.id, "de": de.endereco, "para": para.endereco, "cotas": quantidade}


def verificar(sessao: Session, sb: str, de_endereco: str, para_endereco: str, quantidade: int) -> dict:
    """Consulta (como `explicarTransferencia`): passaria agora? Se não, o código e o motivo."""
    de = carteira_por_endereco(sessao, sb, de_endereco)
    para = carteira_por_endereco(sessao, sb, para_endereco)
    b = checar_movimento(sessao, sb, de, para, quantidade)
    return {"permitida": b is None, **(b.como_dict() if b else m.Bloqueio(m.OK, m.MENSAGENS[m.OK]).como_dict())}


# ====================================================================== ponte com o cartório
def sincronizar_escolha(sessao: Session, sb: str, q: Quinhao, ator_id: int | None) -> OfertaMercado | None:
    """Chamada quando o beneficiário escolhe a saída: abre ou cancela a oferta de sucessão do quinhão."""
    ativa = oferta_ativa_do_quinhao(sessao, q)
    if q.saida_escolhida == "venda_secundario":
        return ativa or ofertar_por_sucessao(sessao, sb, q, ator_id)
    if ativa is not None:
        _cancelar(sessao, sb, ativa, papel="cartorio", motivo="beneficiario_mudou_de_saida")
    return None


def limpar_ofertas_de_sucessao(sessao: Session, sb: str) -> int:
    """Ofertas de quinhões negados ou revogados caem (o contrato faria isso pelo cartório)."""
    n = 0
    for o in sessao.scalars(select(OfertaMercado).where(OfertaMercado.sandbox_id == sb, OfertaMercado.sucessao,
                                                        OfertaMercado.estado.in_(OFERTA_ATIVA))):
        q = sessao.get(Quinhao, o.quinhao_id)
        if q.estado in ("NEGADO", "REVOGADO") or q.saida_escolhida != "venda_secundario":
            _cancelar(sessao, sb, o, papel="cartorio", motivo=f"quinhao_{q.estado.lower()}")
            n += 1
    return n


def _destino_da_execucao(sessao: Session, sb: str, q: Quinhao, saida: str) -> Carteira | None:
    if saida == "portabilidade_propria":
        return _recebedor_do_quinhao(sessao, sb, q)
    if saida in SAIDAS_PARA_CUSTODIANTE:
        return carteira(sessao, sb, CUSTODIANTE)
    return None


def checar_execucao(sessao: Session, sb: str, q: Quinhao, saida: str | None) -> m.Bloqueio | None:
    """Simula, sem mudar nada, se o movimento da execução passaria pelas regras (fila do executor)."""
    if saida is None:
        return None
    caso = sessao.get(Caso, q.caso_id)
    titular = carteira_da_pessoa(sessao, caso.titular_id)
    if titular is None:
        return None
    if not titular.em_sucessao:
        return m.bloqueio(m.SEM_CASO_DE_SUCESSAO)
    if _referencia_usada(sessao, sb, referencia_do_quinhao(sb, q.id)):
        return m.bloqueio(m.REFERENCIA_JA_USADA)
    if saida == "venda_secundario":
        o = oferta_ativa_do_quinhao(sessao, q)
        if o is None or o.estado != "COMPROMETIDA":
            return m.Bloqueio(m.PROPOSTA_INDISPONIVEL, "A venda ainda não tem proposta aceita. Próximo passo: o "
                                                       "beneficiário aceita uma proposta no mercado secundário.")
        p = sessao.get(PropostaMercado, o.proposta_aceita_id)
        f = faixa_de(sessao, sb, titular)
        b = m.checar_preco(p.preco_centavos, f["piso_centavos"], f["teto_centavos"])
        comprador = sessao.get(Carteira, p.comprador_id)
        b = b or checar_movimento(sessao, sb, titular, comprador, o.quantidade, m.MODO_RESERVA | m.MODO_CARTORIO)
        return b or _checar_recebedor(sessao.get(Carteira, o.recebedor_id))
    if saida == "resgate":
        return (checar_movimento(sessao, sb, titular, None, q.cotas, m.MODO_CARTORIO)
                or _checar_recebedor(_recebedor_existente(sessao, sb, q)))
    destino = _destino_da_execucao(sessao, sb, q, saida)
    return checar_movimento(sessao, sb, titular, destino, q.cotas, m.MODO_CARTORIO)


def _checar_recebedor(c: Carteira | None) -> m.Bloqueio | None:
    """Os dólares de teste também só entram em carteira aprovada (como no DolarTeste)."""
    return None if c is not None and c.aprovada else m.bloqueio(m.DESTINATARIO_NAO_APROVADO)


def _recebedor_existente(sessao: Session, sb: str, q: Quinhao) -> Carteira | None:
    benef = sessao.get(Pessoa, q.beneficiario_id)
    return carteira(sessao, sb, CUSTODIANTE) if _menor(sessao, sb, benef) else carteira_da_pessoa(sessao, benef.id)


def executar_saida(sessao: Session, sb: str, q: Quinhao, saida: str, valores: dict, ator_id: int) -> dict:
    """O movimento da execução do quinhão, com a referência usada uma única vez (como no contrato)."""
    caso = sessao.get(Caso, q.caso_id)
    titular = carteira_da_pessoa(sessao, caso.titular_id)
    ref = referencia_do_quinhao(sb, q.id)
    if saida == "venda_secundario":
        o = oferta_ativa_do_quinhao(sessao, q)
        if o is None or o.estado != "COMPROMETIDA":
            raise RegraViolada("A venda ainda não tem proposta aceita. Próximo passo: o beneficiário aceita uma "
                               "proposta no mercado secundário (ou muda a escolha antes do fim do prazo).",
                               regra="mercado:proposta_indisponivel", codigo_bloqueio=m.PROPOSTA_INDISPONIVEL)
        return _liquidar(sessao, sb, o, sessao.get(PropostaMercado, o.proposta_aceita_id), papel="executor",
                         ator_id=ator_id, quinhao=q)
    _usar_referencia(sessao, sb, titular, ref)
    if saida == "resgate":
        mov = mover_cotas(sessao, sb, titular, None, q.cotas, tipo="resgate", papel="executor",
                          modo=m.MODO_CARTORIO, ator_id=ator_id, quinhao=q, ref=ref)
        recebedor = _recebedor_do_quinhao(sessao, sb, q)
        mover_dolares(sessao, sb, None, recebedor, round(valores["liquido_usd"] * 100), tipo="resgate",
                      papel="executor", ator_id=ator_id, quinhao=q)
        return {"movimento_id": mov.id, "de": titular.endereco, "recebedor": recebedor.endereco,
                "cotas_queimadas": q.cotas, "referencia": ref}
    destino = _destino_da_execucao(sessao, sb, q, saida)
    mov = mover_cotas(sessao, sb, titular, destino, q.cotas, tipo="sucessao", papel="executor",
                      modo=m.MODO_CARTORIO, ator_id=ator_id, quinhao=q, ref=ref)
    return {"movimento_id": mov.id, "de": titular.endereco, "para": destino.endereco, "cotas": q.cotas,
            "referencia": ref}


# ====================================================================== criação (seeds)
def criar_carteira(sessao: Session, sb: str, rotulo: str, pessoa_id: int | None = None, *,
                   isenta: bool = False) -> Carteira:
    c = Carteira(sandbox_id=sb, pessoa_id=pessoa_id, rotulo=rotulo, endereco=endereco_ficticio(sb, rotulo),
                 aprovada=False, em_sucessao=False, isenta_concentracao=isenta, cotas=0, reservado=0, centavos=0)
    sessao.add(c)
    sessao.flush()
    return c


def emitir(sessao: Session, sb: str, c: Carteira, cotas: int, carencia_inicio, entrada: datetime) -> None:
    mover_cotas(sessao, sb, None, c, cotas, tipo="emissao", papel="estrutura")
    c.carencia_inicio = carencia_inicio
    c.ultima_entrada = entrada


def semear(sessao: Session, sb: str, pessoas: dict[str, Pessoa], aplicacoes: dict[str, tuple[int, object]]) -> None:
    """Carteiras da demo: uma por cliente (não aprovadas), tesouraria e custodiante (infraestrutura),
    as posições dos titulares e da investidora, e dólares de teste para quem compra."""
    momento = agora(sessao, sb)
    tes = criar_carteira(sessao, sb, TESOURARIA, isenta=True)
    cus = criar_carteira(sessao, sb, CUSTODIANTE, isenta=True)
    for c in (tes, cus):
        definir_aprovacao(sessao, sb, c, True, papel="estrutura", motivo="infraestrutura")
    carteiras = {chave: criar_carteira(sessao, sb, chave, p.id) for chave, p in pessoas.items() if p.tipo == "cliente"}
    for chave in aplicacoes:
        definir_aprovacao(sessao, sb, carteiras[chave], True, papel="estrutura", motivo="cadastro_inicial")
    # demais cotistas primeiro (isentos), para as posições individuais caberem no limite de concentração
    emitir(sessao, sb, tes, 91_000, None, momento - timedelta(days=365))
    for chave, (cotas, aplicacao) in aplicacoes.items():
        entrada = datetime(aplicacao.year, aplicacao.month, aplicacao.day, 12, tzinfo=timezone.utc)
        emitir(sessao, sb, carteiras[chave], cotas, aplicacao, entrada)
    mover_dolares(sessao, sb, None, carteiras["ines"], 10_000_000, tipo="emissao", papel="estrutura")


# ====================================================================== consultas
def _carteira_publica(c: Carteira) -> dict:
    """O que a rede de teste mostraria: endereço e sim/não (e saldos). Nada de nome ou país."""
    return {"endereco": c.endereco, "aprovada": c.aprovada, "cotas": c.cotas, "dolares_usd": _usd(c.centavos)}


def _oferta_dict(sessao: Session, sb: str, o: OfertaMercado) -> dict:
    vendedor = sessao.get(Carteira, o.vendedor_id)
    propostas = sessao.scalars(select(PropostaMercado).where(PropostaMercado.oferta_id == o.id)
                               .order_by(PropostaMercado.id)).all()
    return {
        "id": o.id, "estado": o.estado, "disponivel": _oferta_disponivel(sessao, o), "sucessao": o.sucessao,
        "quinhao_id": o.quinhao_id, "vendedor": vendedor.endereco,
        "recebedor": sessao.get(Carteira, o.recebedor_id).endereco, "quantidade": o.quantidade,
        "cotas": o.quantidade,  # mesmo valor de "quantidade" (nome que o front usa)
        "referencia": o.referencia, "faixa": faixa_de(sessao, sb, vendedor), "proposta_aceita_id": o.proposta_aceita_id,
        "historico": [{"proposta_id": p.id, "comprador": sessao.get(Carteira, p.comprador_id).endereco,
                       "preco_por_cota_usd": _usd(p.preco_centavos), "estado": p.estado,
                       "instante": utc(p.criada_em).isoformat()} for p in propostas],
    }


def painel(sessao: Session, sb: str) -> dict:
    est = motor_regras.estrutura()
    par = est.mercado
    ofertas = sessao.scalars(select(OfertaMercado).where(OfertaMercado.sandbox_id == sb)
                             .order_by(OfertaMercado.id.desc())).all()
    return {
        "parametros": {"cotacao_tela_usd": par.cotacao_tela_usd, "spread_percentual": par.spread_bps / 100,
                       "tarifa_usd": par.tarifa_usd, "permanencia_minima_dias": par.permanencia_minima_dias,
                       "limite_concentracao_percentual": par.limite_concentracao_bps / 100,
                       "penalidade_maxima_percentual": est.penalidade_maxima * 100,
                       "carencia_meses": est.carencia_meses},
        "regra_de_preco": ("piso = cotação de tela × (1 − penalidade de saída antecipada que falta), que é o valor "
                           "de resgate de hoje; teto = cotação de tela; referência = meio da faixa. Quem vende recebe "
                           "preço × cotas − spread da estrutura − tarifa. Quem compra herda a carência que falta."),
        "ofertas": [_oferta_dict(sessao, sb, o) for o in ofertas],
        "ofertas_abertas": sum(1 for o in ofertas if o.estado == "ABERTA"),
        "total_cotas": total_cotas(sessao, sb),
    }


def lista_publica(sessao: Session, sb: str) -> list[dict]:
    """A lista de aprovados como a rede a veria: endereço -> sim/não. Sem nome, país ou documento."""
    return [{"endereco": c.endereco, "aprovada": c.aprovada}
            for c in sessao.scalars(select(Carteira).where(Carteira.sandbox_id == sb).order_by(Carteira.endereco))]


def minha_carteira(sessao: Session, sb: str, ator: Pessoa | None) -> dict:
    c = carteira_do_ator(sessao, ator)
    f = faixa_de(sessao, sb, c)
    movs = sessao.scalars(select(MovimentoMercado).where(
        (MovimentoMercado.de_id == c.id) | (MovimentoMercado.para_id == c.id)).order_by(MovimentoMercado.id)).all()
    par = motor_regras.estrutura().mercado
    dias = m.dias_de_permanencia_faltando(_estado(c), agora(sessao, sb), par.permanencia_minima_dias)
    return _carteira_publica(c) | {
        "em_sucessao": c.em_sucessao, "reservado_em_ofertas": c.reservado, "livre": max(c.cotas - c.reservado, 0),
        "dias_de_permanencia_faltando": dias, "carencia": f,
        "oferta_minima_cotas": _minimo_de_cotas(sessao, sb, c),
        "movimentos": [{"id": x.id, "ativo": x.ativo, "tipo": x.tipo, "entrada": x.para_id == c.id,
                        "quantidade": x.quantidade if x.ativo == "COTA" else _usd(x.quantidade),
                        "instante": utc(x.instante).isoformat()} for x in movs],
    }


def oferta(sessao: Session, sb: str, oferta_id: int) -> dict:
    return _oferta_dict(sessao, sb, _obter(sessao, OfertaMercado, oferta_id, sb))


def simular_preco(sessao: Session, sb: str, endereco_vendedor: str, quantidade: int,
                  preco_centavos: int | None = None) -> dict:
    """A regra econômica com números: faixa, conta da venda e comparação com o resgate de hoje."""
    vendedor = carteira_por_endereco(sessao, sb, endereco_vendedor)
    f = faixa_de(sessao, sb, vendedor)
    preco = preco_centavos if preco_centavos is not None else f["referencia_centavos"]
    est = motor_regras.estrutura()
    par = est.mercado
    bruto, spread, tarifa, liquido = m.liquidacao(preco, quantidade, par.spread_bps, par.tarifa_centavos)
    tela_total = f["teto_centavos"] * quantidade
    penalidade = tela_total * f["penalidade_residual_bps"] // 10_000
    resgate = max(tela_total - penalidade - par.tarifa_centavos, 0)
    b = m.checar_preco(preco, f["piso_centavos"], f["teto_centavos"])
    return {"faixa": f, "preco_por_cota_usd": _usd(preco), "dentro_da_faixa": b is None,
            "bloqueio": b.como_dict() if b else None, "bruto_usd": _usd(bruto), "spread_usd": _usd(spread),
            "tarifa_usd": _usd(tarifa), "liquido_venda_usd": _usd(liquido), "resgate_hoje_usd": _usd(resgate),
            "venda_menos_resgate_usd": _usd(liquido - resgate),
            "estrutura_recebe_usd": _usd(spread + tarifa)}
