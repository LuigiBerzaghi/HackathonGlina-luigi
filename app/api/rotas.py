"""Rotas REST. Cabeçalhos das rotas que acessam dados de um sandbox:
    X-Sandbox: id do sandbox do visitante
    X-Persona: chave da pessoa que está agindo (troca de persona da demo)
A permissão é conferida NO SERVIDOR, em cada ação, a partir da persona.
"""
from __future__ import annotations

import hashlib
import os
import re
import secrets
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from app.api.erros_http import RESPOSTAS_ERRO, ErroOut
from app.db import transacao
from app.dominio import estados, rotulos
from app.dominio.erros import ErroDominio, PermissaoNegada, RegraViolada, SandboxExpirado
from app.models import ConvitePortal, CpfTitular, DocumentoIndicado, Instrucao, Pessoa, Posicao, Sandbox
from app.motor import parecer as motor_parecer
from app.motor import regras as motor_regras
from app.servicos import auditoria, cartorio, consultas, mercado, relogio, sandboxes, seeds
from app.servicos.acoes import executar_acao

# Toda rota documenta 403, 404, 409 e 422 com o mesmo modelo de erro (ErroOut).
r = APIRouter(responses=RESPOSTAS_ERRO)


def _f(request: Request):
    return request.app.state.fabrica


def _acao(request: Request, sb: str, persona: str | None, acao: str, objeto: str, fn):
    return executar_acao(_f(request), sb, persona, acao, objeto, fn)


def _ler(request: Request, sb: str, persona: str | None, fn):
    with transacao(_f(request)) as s:
        ator = cartorio.pessoa(s, sb, persona) if persona else None
        return fn(s, ator)


def _sandbox_ativo(request: Request, sb: str = Header(..., alias="X-Sandbox")) -> str:
    """Todo X-Sandbox é conferido ANTES da rota: inexistente ou vencido -> 410 `sandbox_expirado`.
    Assim nenhuma rota responde com dados vazios, grava na trilha ou quebra para um sandbox que não vale."""
    with transacao(_f(request)) as s:
        sandboxes.conferir_ativo(s, sb)
    return sb


SB = Depends(_sandbox_ativo)
PERSONA = Header(..., alias="X-Persona")


# ------------------------------------------------------------------ corpos
class PessoaIndicadaIn(BaseModel):
    nome: str = Field(max_length=120)
    tipo_documento: Literal["CPF", "RG"]
    documento: str = Field(min_length=1, max_length=24)
    email: str | None = Field(None, max_length=120)
    telefone: str | None = Field(None, max_length=40)
    data_nascimento: date
    jurisdicao: str = Field(min_length=1, max_length=8)


class IndicacaoIn(BaseModel):
    beneficiario: str | PessoaIndicadaIn
    percentual: float = Field(allow_inf_nan=False)
    representante: str | PessoaIndicadaIn | None = None
    observacao: str | None = Field(
        None, max_length=500,
        description="Instrução do titular para ESTE beneficiário. Só ele (ou o representante) vê, "
                    "e só depois de verificar a identidade. Nunca entra na trilha de auditoria.")
    canais: list[Literal["email", "sms", "whatsapp"]] = Field(
        default=["email", "sms"], min_length=1,
        description="Por onde avisar este beneficiário (ou o representante) quando houver um evento.")


class InstrucaoIn(BaseModel):
    indicacoes: list[IndicacaoIn] = Field(max_length=50)
    guardioes: list[str | PessoaIndicadaIn] = Field(max_length=10)
    observacao: str | None = Field(None, max_length=500)


class EventoIn(BaseModel):
    titular: str = Field(max_length=64)
    jurisdicao_obito: str = Field(max_length=8)
    documentos: list[dict[str, Any]] = Field(default=[], max_length=20)


class DocumentoIn(BaseModel):
    documento: dict[str, Any]


class IdentidadeIn(BaseModel):
    documento: dict[str, Any]
    placar_facial_simulado: float = Field(ge=0, le=1)
    outros_documentos: list[dict[str, Any]] = []


class CodigoIn(BaseModel):
    codigo: str = Field(max_length=32)


class RevisaoIn(BaseModel):
    decisao: str = Field(max_length=20)  # concluir | dispensar | negar
    # Antes o texto era cortado em silêncio (só os 500 primeiros caracteres iam para a trilha).
    justificativa: str = Field(max_length=500)


class ContestacaoIn(BaseModel):
    motivo: str = Field(max_length=1000)  # o banco guarda até 1000; antes o resto sumia sem aviso
    quinhao_id: int | None = None


class ContatoIn(BaseModel):
    canal: str = Field(max_length=20, description="telefone | email | whatsapp | sms | presencial | carta")
    resultado: str = Field(max_length=40, description="localizado | sem_resposta | dados_desatualizados")
    nota: str | None = Field(None, max_length=500, description="Anotação livre. NÃO vai para a trilha.")


class RecusaIn(BaseModel):
    motivo: str = Field(min_length=1, max_length=1000)


class ArquivamentoIn(BaseModel):
    justificativa: str = Field(max_length=1000)
    documento_externo: str = Field(max_length=120)


class DecisaoIn(BaseModel):
    decisao: str = Field(max_length=20)  # procedente | improcedente
    justificativa: str = Field(max_length=1000)  # o banco guarda até 1000
    documento_externo: str = Field(max_length=120)  # o banco guarda até 120


class EscolhaIn(BaseModel):
    saida: str = Field(max_length=40)


class RelogioIn(BaseModel):
    dias: float = Field(gt=0, le=400, allow_inf_nan=False)


class RegraIn(BaseModel):
    yaml: str = Field(max_length=20_000)


class SimularIn(BaseModel):
    jurisdicao_obito: str = Field(max_length=8)
    residencia: str = Field(max_length=8)
    idade: int | None = Field(None, ge=0, le=150)
    valor_usd: float = Field(10000, ge=0, le=1_000_000_000, allow_inf_nan=False)


class SouBeneficiarioIn(BaseModel):
    nome: str = Field(max_length=180)
    data_nascimento: str = Field(max_length=10, description="AAAA-MM-DD")
    email: str | None = Field(default=None, max_length=160)


_NOME = re.compile(r"^[^\W\d_]+(?:[ '’.-][^\W\d_]+)*\.?$")


def _validar_contato_publico(nome: str, data_nascimento: str) -> None:
    """Nome de gente (letras, sem números) e data de nascimento possível. A resposta continua sempre a mesma."""
    nome = " ".join((nome or "").split())
    if len(nome) < 5 or len(nome.split()) < 2 or not _NOME.match(nome):
        raise RegraViolada("Informe o nome completo, só com letras (por exemplo, Maria da Silva).",
                           regra="nome_completo", campo="nome")
    try:
        nascimento = date.fromisoformat(data_nascimento)
    except (TypeError, ValueError):
        raise RegraViolada("Informe a data de nascimento no formato dd/mm/aaaa.", regra="data_nascimento",
                           campo="data_nascimento") from None
    hoje = relogio.agora_real().date()
    if not (date(1900, 1, 1) <= nascimento <= hoje):
        raise RegraViolada(f"A data de nascimento precisa estar entre 01/01/1900 e hoje ({hoje:%d/%m/%Y}).",
                           regra="data_nascimento", campo="data_nascimento")


class TransferenciaIn(BaseModel):
    para: str = Field(max_length=64, description="Endereço (0x…) da carteira de destino, como em GET /mercado/carteiras")
    cotas: int = Field(ge=0)


class OfertaIn(BaseModel):
    cotas: int = Field(ge=0, description="Quantas cotas pôr à venda (ficam reservadas até cancelar ou liquidar)")


class PropostaIn(BaseModel):
    preco_por_cota_usd: float = Field(gt=0, le=1_000_000, allow_inf_nan=False,
                                      description="Preço por cota, em dólares (ex.: 9.75)")


class AprovacaoIn(BaseModel):
    aprovada: bool
    motivo: str = Field(max_length=40, description="Código curto, sem dados pessoais: cadastro_concluido, cadastro_vencido…")


class VerificarIn(BaseModel):
    de: str = Field(max_length=64)
    para: str = Field(max_length=64)
    cotas: int = Field(ge=0)


def _centavos(usd: float) -> int:
    """Dólares -> centavos. Mais de 2 casas decimais é recusado: arredondar mudaria o preço sem avisar."""
    if usd != usd or usd in (float("inf"), float("-inf")) or usd <= 0:
        raise RegraViolada("Informe um preço por cota maior que zero.", regra="preco_invalido",
                           campo="preco_por_cota_usd")
    centavos = round(usd * 100)
    if abs(usd * 100 - centavos) > 1e-6:
        raise RegraViolada("Informe o preço com no máximo 2 casas decimais (ex.: 9,75).",
                           regra="preco_centavos", campo="preco_por_cota_usd")
    return centavos


# ------------------------------------------------------------------ demo
_resposta_429 = {"model": ErroOut, "description": "Limite de demos por IP por hora (SANDBOX_LIMITE_POR_HORA).",
                 "content": {"application/json": {"example": {
                     "erro": "limite_excedido", "mensagem": "Você já criou 20 demos na última hora (limite 20).",
                     "limite_por_hora": 20}}}}

RESPOSTA_410 = {"model": ErroOut,
                "description": "O sandbox do X-Sandbox não vale mais: passou de SANDBOX_TTL_HORAS ou o servidor não o "
                               "conhece (limpo, ou a demo reiniciou). Nada foi executado: crie outro em "
                               "POST /api/demo/sandbox.",
                "content": {"application/json": {"example": {
                    "erro": "sandbox_expirado", "motivo": "expirado", "expirou_em": "2026-12-03T17:26:05+00:00",
                    "mensagem": "Este sandbox de demonstração expirou (cada um vale 24 h). Crie outro em "
                                "POST /api/demo/sandbox; nada foi executado."}}}}


@r.post("/demo/sandbox", tags=["demo"], summary="Cria uma cópia só sua das duas famílias",
        responses={429: _resposta_429})
def criar_sandbox(request: Request):
    origem = sandboxes.hash_origem(sandboxes.ip_da_requisicao(request.headers,
                                                              request.client.host if request.client else None))
    with transacao(_f(request)) as s:
        sandboxes.conferir_limite(s, origem)
        sb = seeds.criar_sandbox(s, origem_hash=origem)
        return {"sandbox": sb, **consultas.expiracao(s, sb), "personas": consultas.personas(s, sb)}


def _nome_titular(nome: str) -> str:
    nome = " ".join(nome.split())
    if len(nome) < 5 or len(nome.split()) < 2 or not _NOME.fullmatch(nome):
        raise RegraViolada("Informe nome e sobrenome fictícios, sem números.", regra="nome_completo", campo="nome")
    return nome


def _cpf_valido(cpf: str) -> str:
    numero = re.sub(r"[.\s-]", "", cpf)
    if not re.fullmatch(r"[0-9]{11}", numero) or len(set(numero)) == 1:
        raise RegraViolada("Informe um CPF fictício de 11 dígitos válido.", regra="cpf_invalido", campo="cpf")
    for tamanho in (9, 10):
        soma = sum(int(numero[i]) * (tamanho + 1 - i) for i in range(tamanho))
        if int(numero[tamanho]) != (soma * 10 % 11) % 10:
            raise RegraViolada("Confira os dígitos verificadores do CPF.", regra="cpf_invalido", campo="cpf")
    return numero


def _registrar_cpf_titular(s, sb: str, titular: Pessoa, numero: str) -> None:
    resumo = hashlib.scrypt(f"CPF:{numero}".encode(), salt=sb.encode(), n=2**14, r=8, p=1, dklen=32).hex()
    atual = s.get(CpfTitular, titular.id)
    if atual is not None:
        if atual.resumo != resumo:
            raise RegraViolada("O CPF não corresponde ao cadastro do titular.", regra="cpf_invalido")
        return
    for modelo in (CpfTitular, DocumentoIndicado):
        outro = s.scalar(select(modelo).where(modelo.sandbox_id == sb, modelo.resumo == resumo))
        if outro is not None and outro.pessoa_id != titular.id:
            raise RegraViolada("Este CPF já identifica outra pessoa neste ambiente.", regra="cpf_duplicado")
    s.add(CpfTitular(pessoa_id=titular.id, sandbox_id=sb, resumo=resumo))
    s.flush()


class DadosTitularIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    jurisdicao: str = Field(min_length=1, max_length=8)
    cpf: str = Field(min_length=11, max_length=24)
    carteira: str = Field(min_length=42, max_length=42)


class AtivarTitularIn(BaseModel):
    carteira: str = Field(min_length=42, max_length=42)


class AbrirTitularIn(DadosTitularIn):
    chave_pedido: str = Field(pattern=r"^[a-f0-9]{32}$")


@r.post("/portal/titulares", tags=["titular"], summary="Abre uma posição fictícia própria, inicialmente sem cotas")
def abrir_titular(corpo: AbrirTitularIn, request: Request):
    nome = _nome_titular(corpo.nome)
    cpf = _cpf_valido(corpo.cpf)
    endereco = mercado.normalizar_endereco(corpo.carteira)
    origem = sandboxes.hash_origem(sandboxes.ip_da_requisicao(request.headers,
                                                              request.client.host if request.client else None))
    # A chave aleatória da conta torna uma repetição da abertura idempotente.
    sb = hashlib.sha256(("titular:" + corpo.chave_pedido).encode()).hexdigest()[:32]
    with transacao(_f(request)) as s:
        if s.get(Sandbox, sb) is None:
            sandboxes.conferir_limite(s, origem)
            agora = relogio.agora_real()
            s.add(Sandbox(id=sb, criado_em=agora, origem_hash=origem))
            s.flush()
            for regra in motor_regras.regras_padrao():
                motor_regras.salvar(s, sb, regra)
            motor_regras.vigente(s, sb, corpo.jurisdicao, agora.date())
            titular = Pessoa(sandbox_id=sb, chave="titular-portal", nome=nome, tipo="cliente",
                             jurisdicao=corpo.jurisdicao)
            s.add(titular)
            s.flush()
            s.add(Posicao(sandbox_id=sb, titular_id=titular.id, cotas=0,
                          data_aplicacao=agora.date(), ultimo_acesso=agora))
            mercado.vincular_carteira_titular(s, sb, titular, endereco)
            auditoria.registrar(s, sb, objeto="posicao", acao="abrir_posicao", papel="titular", ator_id=titular.id)
        sandboxes.conferir_ativo(s, sb)
        titular = cartorio.pessoa(s, sb, "titular-portal")
        if (titular.nome.casefold(), titular.jurisdicao) != (nome.casefold(), corpo.jurisdicao):
            raise RegraViolada("A solicitação já está associada a outros dados de cadastro.")
        _registrar_cpf_titular(s, sb, titular, cpf)
        mercado.vincular_carteira_titular(s, sb, titular, endereco, existente=True)
        return {"sandbox": sb, "personas": consultas.personas(s, sb), **consultas.expiracao(s, sb)}


@r.post("/portal/titulares/ativar", tags=["titular"], summary="Adiciona titularidade ao cliente fictício sem perder sua identidade")
def ativar_titular(corpo: AtivarTitularIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def ativar(s, ator):
        if ator.tipo != "cliente" or (ator.data_nascimento and relogio.idade(ator.data_nascimento, relogio.hoje(s, sb)) < 18):
            raise PermissaoNegada("A titularidade demonstrativa está disponível para clientes adultos.")
        _nome_titular(re.sub(r"\s*\([^)]*\)\s*$", "", ator.nome))
        # Os personagens semeados já possuem identidade fictícia. Novos clientes precisam
        # ter concluído o cadastro documental, sem redigitar o CPF/RG nesta etapa.
        if (ator.chave not in rotulos.PERSONAS and s.get(DocumentoIndicado, ator.id) is None
                and s.get(CpfTitular, ator.id) is None):
            raise RegraViolada("Conclua seu cadastro de identidade antes de abrir a titularidade.")
        motor_regras.vigente(s, sb, ator.jurisdicao, relogio.hoje(s, sb))
        pos = s.scalar(select(Posicao).where(Posicao.titular_id == ator.id))
        carteira = mercado.vincular_carteira_titular(s, sb, ator, corpo.carteira, existente=pos is not None)
        if pos is None:
            s.add(Posicao(sandbox_id=sb, titular_id=ator.id, cotas=carteira.cotas,
                          data_aplicacao=carteira.carencia_inicio or relogio.hoje(s, sb), ultimo_acesso=relogio.agora(s, sb)))
            auditoria.registrar(s, sb, objeto="posicao", acao="abrir_posicao", papel="titular", ator_id=ator.id)
        s.flush()
        return {"sandbox": sb, "personas": consultas.personas(s, sb), **consultas.expiracao(s, sb)}
    return _acao(request, sb, persona, "abrir_posicao", "posicao", ativar)


class IdentidadePortalIn(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    tipo_documento: Literal["CPF", "RG"]
    documento: str = Field(min_length=5, max_length=24)
    data_nascimento: date
    jurisdicao: str = Field(min_length=1, max_length=8)


class CidadaoPortalIn(IdentidadePortalIn):
    email: str = Field(max_length=120)
    chave_pedido: str = Field(pattern=r"^[a-f0-9]{32}$")


def _documento_portal(dados: IdentidadePortalIn) -> str:
    _validar_contato_publico(dados.nome, dados.data_nascimento.isoformat())
    numero = re.sub(r"[.\s-]", "", dados.documento).upper()
    if dados.tipo_documento == "CPF":
        return _cpf_valido(numero)
    if not re.fullmatch(r"(?=.*[0-9])[A-Z0-9]{5,14}", numero):
        raise RegraViolada("Informe o RG fictício com 5 a 14 letras ou dígitos.")
    return numero


def _conferir_identidade_portal(s, pessoa: Pessoa, dados: IdentidadePortalIn, *, registrar: bool) -> None:
    numero = _documento_portal(dados)
    nome = re.sub(r"\s*\([^)]*\)\s*$", "", pessoa.nome)
    if (" ".join(dados.nome.split()).casefold() != nome.casefold()
            or dados.jurisdicao != pessoa.jurisdicao
            or pessoa.data_nascimento != dados.data_nascimento):
        raise RegraViolada("Os dados de identidade não correspondem ao cadastro fictício.")
    resumo = hashlib.scrypt(f"{dados.tipo_documento}:{numero}".encode(), salt=pessoa.sandbox_id.encode(),
                            n=2**14, r=8, p=1, dklen=32).hex()
    registro = s.get(DocumentoIndicado, pessoa.id)
    if registro is not None:
        if registro.resumo != resumo:
            raise RegraViolada("O documento não corresponde ao cadastro fictício.")
        return
    cpf = s.get(CpfTitular, pessoa.id)
    if cpf is not None and dados.tipo_documento == "CPF" and cpf.resumo == resumo:
        return
    if not registrar:
        raise RegraViolada("Documento ainda não cadastrado.")
    for modelo in (DocumentoIndicado, CpfTitular):
        outro = s.scalar(select(modelo).where(modelo.sandbox_id == pessoa.sandbox_id, modelo.resumo == resumo))
        if outro is not None and outro.pessoa_id != pessoa.id:
            raise RegraViolada("Este documento identifica outra pessoa neste ambiente.")
    s.add(DocumentoIndicado(pessoa_id=pessoa.id, sandbox_id=pessoa.sandbox_id, resumo=resumo))
    if dados.tipo_documento == "CPF":
        _registrar_cpf_titular(s, pessoa.sandbox_id, pessoa, numero)
    s.flush()


@r.post("/portal/cidadaos", tags=["publico"], summary="Cadastra cidadão fictício com identidade, sem exigir convite")
def cadastrar_cidadao(corpo: CidadaoPortalIn, request: Request):
    nome = _nome_titular(corpo.nome)
    _documento_portal(corpo)
    email = corpo.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@(?:[^\s@]+\.test|exemplo\.ficticio)", email):
        raise RegraViolada("Use somente e-mail fictício.")
    origem = sandboxes.hash_origem(sandboxes.ip_da_requisicao(request.headers,
                                                              request.client.host if request.client else None))
    sb = hashlib.sha256(("cidadao:" + corpo.chave_pedido).encode()).hexdigest()[:32]
    with transacao(_f(request)) as s:
        if s.get(Sandbox, sb) is None:
            sandboxes.conferir_limite(s, origem)
            agora = relogio.agora_real()
            s.add(Sandbox(id=sb, criado_em=agora, origem_hash=origem))
            s.flush()
            for regra in motor_regras.regras_padrao():
                motor_regras.salvar(s, sb, regra)
            motor_regras.vigente(s, sb, corpo.jurisdicao, agora.date())
            pessoa = Pessoa(sandbox_id=sb, chave="cidadao-portal", nome=nome, tipo="cliente",
                            jurisdicao=corpo.jurisdicao, data_nascimento=corpo.data_nascimento, email=email)
            s.add(pessoa)
            s.flush()
            mercado.criar_carteira(s, sb, pessoa.chave, pessoa.id)
            _conferir_identidade_portal(s, pessoa, corpo, registrar=True)
            auditoria.registrar(s, sb, objeto="cadastro_portal", acao="cadastrar_cidadao", papel="cliente", ator_id=pessoa.id)
        sandboxes.conferir_ativo(s, sb)
        pessoa = cartorio.pessoa(s, sb, "cidadao-portal")
        if pessoa.email != email:
            raise RegraViolada("A solicitação já está associada a outro cadastro.")
        _conferir_identidade_portal(s, pessoa, corpo, registrar=False)
        return {"key": pessoa.chave, "role": "citizen", "workspace": sb}


class AceitarConviteIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=128)
    email: str = Field(min_length=1, max_length=160)
    identidade: IdentidadePortalIn | None = None
    origem_cidadao: str | None = Field(default=None, max_length=36)


def _resumo_convite(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


@r.post("/demo/convites", tags=["demo"], summary="Simula a entrega do convite individual à pessoa fictícia")
def emitir_convite(request: Request, sb: str = SB, persona: str = PERSONA):
    def emitir(s, ator):
        if not demo_ativa() or ator.chave not in rotulos.PERSONAS or ator.tipo != "cliente":
            raise PermissaoNegada("Escolha um cliente das famílias ou do mercado da demonstração para gerar um convite de teste.")
        sandboxes.conferir_ativo(s, sb)
        codigo = secrets.token_urlsafe(24)
        s.merge(ConvitePortal(pessoa_id=ator.id, sandbox_id=sb, resumo=_resumo_convite(codigo)))
        auditoria.registrar(s, sb, objeto="convite_portal", acao="emitir_convite", papel=ator.tipo, ator_id=ator.id)
        return {"codigo": codigo, "email": ator.email}
    return _acao(request, sb, persona, "emitir_convite", "convite_portal", emitir)


def _papel_indicado(inst, pessoa_id: int) -> str | None:
    if inst is None:
        return None
    if any(g.pessoa_id == pessoa_id for g in inst.guardioes):
        return "guardian"
    if any(pessoa_id in (i.beneficiario_id, i.representante_id) for i in inst.indicacoes):
        return "citizen"
    return None


class ConviteIndicadoIn(BaseModel):
    destinatario: str = Field(pattern=r"^ind-[a-f0-9]{24}$")


@r.post("/titular/convites", tags=["titular"], summary="Gera convite fictício para pessoa da instrução vigente")
def emitir_convite_indicado(corpo: ConviteIndicadoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def emitir(s, ator):
        if not demo_ativa():
            raise PermissaoNegada("Convites disponíveis somente no ambiente demonstrativo.")
        inst = cartorio.instrucao_vigente(s, ator.id)
        pessoa = cartorio.pessoa(s, sb, corpo.destinatario)
        if pessoa.tipo != "cliente" or not _papel_indicado(inst, pessoa.id):
            raise PermissaoNegada("Só o titular pode convidar uma pessoa da sua instrução vigente.")
        if not pessoa.email or not re.fullmatch(r"[^\s@]+@(?:[^\s@]+\.test|exemplo\.ficticio)", pessoa.email):
            raise RegraViolada("O vínculo ao portal exige um e-mail fictício cadastrado. O telefone continua válido para avisos simulados.")
        codigo = secrets.token_urlsafe(24)
        s.merge(ConvitePortal(pessoa_id=pessoa.id, sandbox_id=sb, resumo=_resumo_convite(codigo)))
        auditoria.registrar(s, sb, objeto="convite_portal", acao="emitir_convite", papel="titular", ator_id=ator.id)
        return {"codigo": codigo, "email": pessoa.email}
    return _acao(request, sb, persona, "emitir_convite", "convite_portal", emitir)


@r.post("/portal/convites/aceitar", tags=["publico"], summary="Resolve o vínculo fictício de um convite de uso único")
def aceitar_convite(corpo: AceitarConviteIn, request: Request):
    with transacao(_f(request)) as s:
        convite = s.scalar(select(ConvitePortal).where(ConvitePortal.resumo == _resumo_convite(corpo.codigo)))
        pessoa = s.get(Pessoa, convite.pessoa_id) if convite else None
        if not pessoa or corpo.email.strip().lower() != pessoa.email:
            raise RegraViolada("Confira o e-mail e o código do convite. Se já foi usado, gere outro no sandbox.",
                               regra="convite_invalido")
        try:
            sandboxes.conferir_ativo(s, convite.sandbox_id)
        except SandboxExpirado as erro:
            raise RegraViolada("O convite expirou. Gere outro no sandbox.", regra="convite_invalido") from erro
        if corpo.identidade is not None:
            if corpo.origem_cidadao:
                sandboxes.conferir_ativo(s, corpo.origem_cidadao)
                origem = cartorio.pessoa(s, corpo.origem_cidadao, "cidadao-portal")
                if origem.email != pessoa.email or s.scalar(select(Posicao).where(Posicao.titular_id == origem.id)) is not None:
                    raise RegraViolada("O vínculo não pode substituir uma titularidade existente.")
                _conferir_identidade_portal(s, origem, corpo.identidade, registrar=False)
            _conferir_identidade_portal(s, pessoa, corpo.identidade, registrar=True)
        elif corpo.origem_cidadao:
            raise RegraViolada("Informe os dados de identidade para vincular a conta.")
        if pessoa.chave.startswith("ind-"):
            papeis = {_papel_indicado(inst, pessoa.id) for inst in s.scalars(
                select(Instrucao).where(Instrucao.sandbox_id == convite.sandbox_id, Instrucao.estado == "VIGENTE"))}
            papeis.discard(None)
            if not papeis:
                raise RegraViolada("O vínculo não consta mais de uma instrução vigente.", regra="convite_invalido")
            papel = "guardian" if "guardian" in papeis else "citizen"
        else:
            tela = rotulos.PERSONAS[pessoa.chave][1]
            papel = "owner" if tela == "owner" else "guardian" if tela == "guardian" or pessoa.chave == "joana" else "citizen"
        auditoria.registrar(s, convite.sandbox_id, objeto="convite_portal", acao="aceitar_convite",
                            papel=pessoa.tipo, ator_id=pessoa.id)
        s.delete(convite)
        return {"key": pessoa.chave, "role": papel, **({"workspace": pessoa.sandbox_id} if pessoa.chave.startswith("ind-") or corpo.identidade is not None else {})}


@r.get("/demo/personas", tags=["demo"])
def personas(request: Request, sb: str = SB, incluir_perfis: bool = False):
    return _ler(request, sb, None, lambda s, _: consultas.personas(s, sb, incluir_perfis))


@r.get("/demo/documentos", tags=["demo"], summary="Documentos FICTÍCIOS que a persona tem para enviar")
def biblioteca(persona: str = PERSONA):
    from app.servicos import documentos
    return [d | {"assinatura_confere": documentos.verificar(d)} for d in seeds.biblioteca(persona)]


@r.get("/demo/relogio", tags=["demo"], summary="Hora do sandbox em UTC e em Brasília, e quanto está adiantado")
def ver_relogio(request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: consultas.relogio(s, sb))


@r.get("/demo/roteiro", tags=["demo"],
        summary="Passos das jornadas da Sofia e da família Moretti (persona, rota, corpo, o que esperar)")
def roteiro_demo():
    from app.servicos import roteiro
    return roteiro.roteiro()


@r.post("/demo/roteiro/{jornada}/passos/{n}", tags=["demo"],
        summary="Tour guiado: o servidor executa o passo n da jornada no seu sandbox",
        description="Executa o passo `n` da jornada (`sofia`, `moretti` ou `extras`) chamando a própria rota do "
                    "passo, com as mesmas permissões e regras de uma chamada normal, e confere o resultado com o "
                    "`espera` do roteiro. **O passo 1 cria um sandbox novo** (o X-Sandbox é ignorado) e devolve "
                    "o id em `sandbox`: use-o no X-Sandbox dos passos seguintes. Os passos andam em ordem: "
                    "pular, repetir ou dois cliques ao mesmo tempo dão 409 com o `proximo` passo. A resposta "
                    "traz a tela do front (`passo.tela`), o resultado, as variáveis guardadas (id do caso, "
                    "código da mensagem...) e o `proximo_passo`. Dados FICTÍCIOS.",
        responses={429: _resposta_429, 410: RESPOSTA_410})
async def executar_passo_roteiro(jornada: str, n: int, request: Request,
                                 sb: str | None = Header(None, alias="X-Sandbox")):
    from app.servicos import tour
    return await tour.executar_passo(request, jornada, n, sb)


@r.get("/demo/roteiro/{jornada}/progresso", tags=["demo"],
       summary="Tour guiado: em que passo da jornada este sandbox está (para retomar depois de recarregar)")
async def progresso_roteiro(jornada: str, request: Request, sb: str = SB):
    from app.servicos import tour
    return await tour.progresso(request, jornada, sb)


@r.get("/demo/rotulos", tags=["demo"],
       summary="Rótulos em português para estados, ações da trilha, documentos, saídas e condições")
def rotulos_demo():
    from app.dominio import rotulos
    return rotulos.tudo()


@r.post("/demo/relogio/avancar", tags=["demo"], summary="Avança o relógio do sandbox (pular prazos)")
def avancar_relogio(corpo: RelogioIn, request: Request, sb: str = SB):
    def fn(s, _):
        novo = relogio.avancar(s, sb, corpo.dias)
        auditoria.registrar(s, sb, objeto=f"sandbox:{sb[:8]}", acao="avancar_relogio_demo", papel="sistema",
                            detalhe={"dias": corpo.dias})
        prontos = cartorio.sincronizar(s, sb)
        return relogio.estado(s, sb) | consultas.expiracao(s, sb) | {"quinhoes_prontos": prontos}
    return _acao(request, sb, None, "avancar_relogio", "sandbox", fn)


@r.post("/demo/relogio/voltar", tags=["demo"],
        summary="Zera o avanço do relógio (auditado). Nunca volta antes do último registro da trilha")
def voltar_relogio(request: Request, sb: str = SB):
    def fn(s, _):
        res = relogio.voltar(s, sb)
        auditoria.registrar(s, sb, objeto=f"sandbox:{sb[:8]}", acao="voltar_relogio_demo", papel="sistema",
                            detalhe=res)
        est = relogio.estado(s, sb)
        msg = ("Relógio de volta ao horário real." if res["zerado"] else
               f"Já há registros feitos com o relógio adiantado; ele voltou só até o último deles "
               f"(ainda {est['adiantado_em_dias']:g} dia(s) à frente) para a trilha nunca andar para trás. "
               "Para recomeçar do zero, crie um sandbox novo.")
        return est | consultas.expiracao(s, sb) | res | {"mensagem": msg}
    return _acao(request, sb, None, "voltar_relogio", "sandbox", fn)


def demo_ativa() -> bool:
    """DEMO_MODE=1 (padrão na demo pública) liga as rotas que só existem para demonstração."""
    return os.getenv("DEMO_MODE", "1") == "1"


@r.post("/demo/simular-adulteracao", tags=["demo"],
        summary="⚠️ ROTA DE DEMONSTRAÇÃO: simula um invasor alterando a trilha direto no banco",
        description="**Rota de demonstração.** Só funciona com a variável `DEMO_MODE=1` (o padrão na demo "
                    "pública); com qualquer outro valor responde 403. Simula alguém com acesso direto ao banco "
                    "alterando uma linha antiga da trilha, para mostrar que `GET /auditoria/verificar` detecta. "
                    "Afeta só o sandbox do cabeçalho `X-Sandbox`. Nunca habilite fora da demo.")
def simular_adulteracao(request: Request, sb: str = SB):
    if not demo_ativa():
        raise PermissaoNegada("Rota de demonstração desativada neste servidor (DEMO_MODE diferente de 1).",
                              regra="demo_mode")
    with transacao(_f(request)) as s:
        # registra ANTES que a adulteração é uma simulação da demo (a cadeia vai quebrar numa linha antiga)
        auditoria.registrar(s, sb, objeto=f"sandbox:{sb[:8]}", acao="simular_adulteracao_demo", papel="sistema",
                            detalhe={"aviso": "adulteracao simulada para demonstracao"})
        s.execute(text("DROP TRIGGER IF EXISTS auditoria_sem_update"))
        s.execute(text("UPDATE auditoria SET papel = 'adulterado' WHERE seq = (SELECT MIN(seq) FROM auditoria "
                       "WHERE sandbox_id = :sb AND acao = 'publicar')"), {"sb": sb})
        from app.db import TRIGGERS_AUDITORIA
        s.execute(text(TRIGGERS_AUDITORIA[0]))
    return {"feito": True, "dica": "Agora chame GET /auditoria/verificar"}


@r.post("/publico/sou-beneficiario", tags=["publico"],
        summary="Para quem acha que é beneficiário. NUNCA confirma se existe algo.")
def sou_beneficiario(corpo: SouBeneficiarioIn):
    _validar_contato_publico(corpo.nome, corpo.data_nascimento)
    if corpo.email is not None and not re.fullmatch(r"[^\s@]+@(?:[^\s@]+\.test|exemplo\.ficticio)", corpo.email, re.I):
        raise RegraViolada("Informe um e-mail de teste, como maria@cartorio.test.", regra="email_teste", campo="email")
    return {"mensagem": "Consulta simulada. Nenhum dado foi armazenado e nenhum contato real será feito. "
                        "Em um serviço real, a estrutura procuraria o beneficiário pelos canais cadastrados "
                        "pelo titular. Esta resposta nunca revela patrimônio."}


# ------------------------------------------------------------------ titular
@r.get("/titular/sucessao", tags=["titular"])
def minha_sucessao(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.minha_sucessao(s, sb, a))


def _resolver_indicado(s, sb, dados):
    if isinstance(dados, str):  # instruções já cadastradas e roteiros por chave
        return dados
    nome = " ".join(dados.nome.split())
    _validar_contato_publico(nome, dados.data_nascimento.isoformat())
    motor_regras.vigente(s, sb, dados.jurisdicao, relogio.hoje(s, sb))
    numero = re.sub(r"[.\s-]", "", dados.documento).upper()
    if dados.tipo_documento == "CPF":
        numero = _cpf_valido(numero)
    elif not re.fullmatch(r"(?=.*[0-9])[A-Z0-9]{5,14}", numero):
        raise RegraViolada("Informe o RG com 5 a 14 letras ou dígitos.")
    email = (dados.email or "").strip().lower() or None
    tel = (dados.telefone or "").strip()
    if not email and not tel:
        raise RegraViolada("Informe pelo menos um contato: e-mail ou telefone.")
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise RegraViolada("Confira o e-mail informado.")
    telefone = re.sub(r"[()\s.-]", "", tel) or None
    if tel and not re.fullmatch(r"\+?[0-9]{8,15}", telefone or ""):
        raise RegraViolada("Informe um telefone com DDD ou código do país.")
    resumo = hashlib.scrypt(f"{dados.tipo_documento}:{numero}".encode(), salt=sb.encode(),
                            n=2**14, r=8, p=1, dklen=32).hex()
    registro = s.scalar(select(DocumentoIndicado).where(DocumentoIndicado.sandbox_id == sb,
                                                        DocumentoIndicado.resumo == resumo))
    if registro is None and dados.tipo_documento == "CPF":
        registro = s.scalar(select(CpfTitular).where(CpfTitular.sandbox_id == sb, CpfTitular.resumo == resumo))
    if registro:
        pessoa = s.get(Pessoa, registro.pessoa_id)
        if (pessoa.nome.casefold(), pessoa.data_nascimento, pessoa.jurisdicao, pessoa.email, pessoa.telefone) != (
                nome.casefold(), dados.data_nascimento, dados.jurisdicao, email, telefone):
            raise RegraViolada("O documento já foi usado com outros dados. Confira a indicação.")
        return pessoa.chave
    if email and s.scalar(select(Pessoa.id).where(Pessoa.sandbox_id == sb, Pessoa.email == email)):
        raise RegraViolada("Este e-mail já está associado a outra identificação neste ambiente.")
    pessoa = Pessoa(sandbox_id=sb, chave="ind-" + secrets.token_hex(12), nome=nome, tipo="cliente",
                    jurisdicao=dados.jurisdicao, data_nascimento=dados.data_nascimento, email=email, telefone=telefone)
    s.add(pessoa)
    s.flush()
    s.add(DocumentoIndicado(pessoa_id=pessoa.id, sandbox_id=sb, resumo=resumo))
    s.flush()
    return pessoa.chave


@r.post("/titular/instrucoes", tags=["titular"], summary="Publica nova versão (a anterior vira SUBSTITUIDA)")
def publicar(corpo: InstrucaoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        indicacoes = []
        for item in corpo.indicacoes:
            indicacao = item.model_dump()
            indicacao["beneficiario"] = _resolver_indicado(s, sb, item.beneficiario)
            if item.representante is not None:
                indicacao["representante"] = _resolver_indicado(s, sb, item.representante)
            destinatario = item.representante or item.beneficiario
            if isinstance(destinatario, PessoaIndicadaIn) or (
                item.representante and isinstance(item.beneficiario, PessoaIndicadaIn)
            ):
                chave = indicacao["representante"] or indicacao["beneficiario"]
                dados = cartorio.pessoa(s, sb, chave)
                disponiveis = (["email"] if dados.email else []) + (["sms", "whatsapp"] if dados.telefone else [])
                canais = list(dict.fromkeys(c for c in item.canais if c in disponiveis))
                if not canais:
                    raise RegraViolada("Escolha um canal de aviso compatível com o contato do destinatário.")
                indicacao["canais"] = canais
            indicacoes.append(indicacao)
        guardioes = [_resolver_indicado(s, sb, g) for g in corpo.guardioes]
        inst = cartorio.publicar_instrucao(s, sb, a, indicacoes, guardioes, corpo.observacao)
        return consultas._instrucao_dict(s, inst)
    return _acao(request, sb, persona, "publicar_instrucao", f"titular:{persona}", fn)


@r.post("/titular/instrucoes/revogar", tags=["titular"])
def revogar(request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "revogar_instrucao", f"titular:{persona}",
                 lambda s, a: consultas._instrucao_dict(s, cartorio.revogar_instrucao(s, sb, a)))


@r.post("/titular/prova-de-vida", tags=["titular", "interface de sucessão"],
        summary="Estou bem: fecha alertas e revoga caso aberto")
def prova_de_vida(request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "provar_vida", f"titular:{persona}",
                 lambda s, a: cartorio.provar_vida(s, sb, a))


# ------------------------------------------------------------------ sistema
@r.post("/sistema/verificar-inatividade", tags=["sistema"])
def inatividade(request: Request, sb: str = SB):
    return _acao(request, sb, None, "verificar_inatividade", "sistema",
                 lambda s, _: {"alertas_abertos": cartorio.verificar_inatividade(s, sb)})


@r.post("/sistema/limpar-sandboxes", tags=["sistema"],
        summary="Apaga sandboxes com mais de SANDBOX_TTL_HORAS (24 h). Também roda ao iniciar o servidor")
def limpar_sandboxes(request: Request):
    with transacao(_f(request)) as s:
        return {"removidos": sandboxes.limpar_antigos(s), "ttl_horas": sandboxes.ttl_horas()}


@r.post("/sistema/busca-ativa", tags=["sistema"],
        summary="Abre a busca ativa de quem não usou o código em `localizacao_dias` (também roda no sincronizar)")
def busca_ativa(request: Request, sb: str = SB):
    return _acao(request, sb, None, "busca_ativa", "sistema",
                 lambda s, _: {"buscas_abertas": cartorio.atualizar_buscas_ativas(s, sb)})


# ------------------------------------------------------------------ assessor
@r.get("/assessor/fila", tags=["assessor"], summary="Busca ativa: beneficiários que não responderam")
def fila_assessor(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.fila_assessor(s, sb, a))


@r.post("/quinhoes/{quinhao_id}/contatos", tags=["assessor"],
        summary="Assessor registra uma tentativa de contato (auditada; 'localizado' reenvia o código)")
def contato(quinhao_id: int, corpo: ContatoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        ct = cartorio.registrar_contato(s, sb, a, quinhao_id, corpo.canal, corpo.resultado, corpo.nota)
        return {"contato_id": ct.id, "resultado": ct.resultado,
                "busca_concluida": ct.resultado == "localizado"}
    return _acao(request, sb, persona, "registrar_contato", f"quinhao:{quinhao_id}", fn)


# ------------------------------------------------------------------ evento / caso
@r.post("/eventos", tags=["caso", "interface de sucessão"], summary="Comunicar falecimento (gera protocolo)")
def comunicar(corpo: EventoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        c = cartorio.comunicar_evento(s, sb, a, corpo.titular, corpo.jurisdicao_obito, corpo.documentos)
        return {"caso_id": c.id, "protocolo": c.protocolo, "estado": c.estado}
    return _acao(request, sb, persona, "comunicar_evento", f"titular:{corpo.titular}", fn)


@r.post("/casos/{caso_id}/documentos", tags=["caso"])
def doc_evento(caso_id: int, corpo: DocumentoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "enviar_documento_evento", f"caso:{caso_id}",
                 lambda s, a: {"estado": cartorio.enviar_documento_evento(s, sb, a, caso_id, corpo.documento).estado})


@r.get("/casos", tags=["caso"])
def listar_casos(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.casos(s, sb, a))


@r.get("/meus-casos", tags=["caso"], summary="Protocolos do comunicante, guardião ou assessor")
def listar_meus_casos(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.meus_casos(s, sb, a))


@r.get("/casos/{caso_id}", tags=["caso"])
def ver_caso(caso_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.caso(s, sb, a, caso_id))


@r.post("/casos/{caso_id}/confirmacoes", tags=["caso"], summary="Guardião confirma o evento")
def confirmar(caso_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "confirmar_evento", f"caso:{caso_id}",
                 lambda s, a: {"estado": cartorio.confirmar_evento(s, sb, a, caso_id).estado})


@r.post("/casos/{caso_id}/recusas", tags=["caso"],
        summary="Guardião DISCORDA do evento (vai para a trilha e para o analista)")
def recusar(caso_id: int, corpo: RecusaIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        caso = cartorio.recusar_evento(s, sb, a, caso_id, corpo.motivo)
        return {"estado": caso.estado, "recusas": cartorio.total_recusas(s, caso.id),
                "confirmacoes_necessarias": caso.confirmacoes_necessarias}
    return _acao(request, sb, persona, "recusar_evento", f"caso:{caso_id}", fn)


@r.post("/casos/{caso_id}/arquivamento", tags=["analista", "interface de sucessão"],
        summary="Analista arquiva caso em impasse, citando documento externo (nada é executado)")
def arquivar(caso_id: int, corpo: ArquivamentoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "arquivar_caso", f"caso:{caso_id}",
                 lambda s, a: {"estado": cartorio.arquivar_caso(s, sb, a, caso_id, corpo.justificativa,
                                                                 corpo.documento_externo).estado})


@r.post("/casos/{caso_id}/contestacoes", tags=["caso"])
def contestar(caso_id: int, corpo: ContestacaoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        c = cartorio.contestar(s, sb, a, caso_id, corpo.motivo, corpo.quinhao_id)
        return {"contestacao_id": c.id, "alcance": c.alcance}
    return _acao(request, sb, persona, "contestar", f"caso:{caso_id}", fn)


@r.post("/contestacoes/{contestacao_id}/decisao", tags=["analista"])
def decidir(contestacao_id: int, corpo: DecisaoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        c = cartorio.decidir_contestacao(s, sb, a, contestacao_id, corpo.decisao, corpo.justificativa,
                                         corpo.documento_externo)
        return {"estado": c.estado, "decisao": c.decisao}
    return _acao(request, sb, persona, "decidir_contestacao", f"contestacao:{contestacao_id}", fn)


# ------------------------------------------------------------------ beneficiário
@r.post("/acesso", tags=["beneficiario"], summary="Entrar com o código da mensagem")
def acessar(corpo: CodigoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "acessar", "acesso",
                 lambda s, a: {"quinhao_id": cartorio.acessar_por_codigo(s, sb, a, corpo.codigo).id})


@r.get("/meus-quinhoes", tags=["beneficiario"])
def meus(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.meus_quinhoes(s, sb, a))


@r.get("/caixa-de-entrada", tags=["beneficiario"], summary="E-mail, SMS e WhatsApp simulados")
def caixa(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.caixa_de_entrada(s, sb, a))


@r.get("/quinhoes/{quinhao_id}", tags=["beneficiario"])
def ver_quinhao(quinhao_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.quinhao(s, sb, a, quinhao_id))


@r.post("/quinhoes/{quinhao_id}/identidade", tags=["beneficiario", "interface de sucessão"])
def identidade(quinhao_id: int, corpo: IdentidadeIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "enviar_identidade", f"quinhao:{quinhao_id}",
                 lambda s, a: {"estado": cartorio.enviar_identidade(
                     s, sb, a, quinhao_id, corpo.documento, corpo.placar_facial_simulado,
                     corpo.outros_documentos).estado})


@r.post("/quinhoes/{quinhao_id}/documentos", tags=["beneficiario"])
def doc_quinhao(quinhao_id: int, corpo: DocumentoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "enviar_documento", f"quinhao:{quinhao_id}",
                 lambda s, a: {"estado": cartorio.enviar_documento(s, sb, a, quinhao_id, corpo.documento).estado})


@r.get("/quinhoes/{quinhao_id}/simulacao", tags=["beneficiario"], summary="Portabilidade × resgate, com a conta")
def simulacao(quinhao_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        consultas.quinhao(s, sb, a, quinhao_id)  # mesma checagem de acesso
        q = cartorio._obter(s, cartorio.Quinhao, quinhao_id, sb)
        if a.id in {q.beneficiario_id, q.representante_id} and not q.identidade_verificada:
            raise PermissaoNegada("Confirme sua identidade primeiro.", regra="identidade_pendente")
        return cartorio.simular_saidas(s, q)
    return _ler(request, sb, persona, fn)


@r.post("/quinhoes/{quinhao_id}/escolha", tags=["beneficiario"])
def escolher(quinhao_id: int, corpo: EscolhaIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "escolher_saida", f"quinhao:{quinhao_id}",
                 lambda s, a: {"estado": cartorio.escolher_saida(s, sb, a, quinhao_id, corpo.saida).estado})


# ------------------------------------------------------------------ analista / executor
@r.get("/analista/fila", tags=["analista"])
def fila_analista(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.fila_analista(s, sb, a))


@r.post("/quinhoes/{quinhao_id}/revisao", tags=["analista"])
def revisar(quinhao_id: int, corpo: RevisaoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "revisar", f"quinhao:{quinhao_id}",
                 lambda s, a: {"estado": cartorio.revisar(s, sb, a, quinhao_id, corpo.decisao,
                                                          corpo.justificativa).estado})


@r.get("/executor/fila", tags=["executor"])
def fila_executor(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.fila_executor(s, sb, a))


@r.post("/quinhoes/{quinhao_id}/executar", tags=["executor", "interface de sucessão"])
def executar(quinhao_id: int, request: Request, sb: str = SB, persona: str = PERSONA,
             chave: str = Header(..., alias="Idempotency-Key")):
    from app.servicos import ancora

    def fn(s, a):
        ex = cartorio.executar(s, sb, a, quinhao_id, chave)
        if ancora.status()["automatica"]["ligada"]:
            ancora.enfileirar(s, sb, ex.id, quinhao_id)
        return {"execucao_id": ex.id, "tipo": ex.tipo, "detalhes": ex.detalhes}
    resultado = _acao(request, sb, persona, "executar", f"quinhao:{quinhao_id}", fn)
    # Com a âncora configurada, a trilha vai para a Sepolia em segundo plano (a resposta não espera
    # e não muda de formato). Sem configuração, não faz nada. Repetição idempotente não ancora de novo.
    ancora.agendar_automatica(_f(request), sb, execucao_id=resultado["execucao_id"], quinhao_id=quinhao_id)
    return resultado


# ------------------------------------------------------------------ auditoria
@r.get("/auditoria", tags=["auditoria"])
def trilha(request: Request, caso: int | None = None, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: consultas.trilha(s, sb, a, caso))


@r.get("/auditoria/verificar", tags=["auditoria"], summary="Recalcula a cadeia de hash")
def verificar(request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: auditoria.verificar(s, sb))


@r.get("/auditoria/invariantes", tags=["auditoria"], summary="Confere as 8 invariantes agora")
def invariantes(request: Request, sb: str = SB):
    from app.servicos import invariantes as inv

    def fn(s, _):
        violacoes = inv.checar(s, sb)
        return {"ok": not violacoes, "violacoes": violacoes,
                "invariantes": {str(k): t for k, t in inv.DESCRICAO.items()}}
    return _ler(request, sb, None, fn)


@r.get("/publico/ancora", tags=["auditoria"], summary="Configuração pública da âncora Sepolia")
def ancora_publica():
    from app.servicos import ancora

    status = ancora.status()
    contrato = (status["contrato"] or "").strip()
    endereco_valido = bool(re.fullmatch(r"0x[0-9a-fA-F]{40}", contrato)) and int(contrato, 16) != 0
    configurada = status["ativa"] and endereco_valido
    return {
        "rede": "sepolia",
        "chain_id_esperado": ancora.SEPOLIA_CHAIN_ID,
        "configurada": configurada,
        "automatica_configurada": configurada and status["automatica"]["ligada"],
        "contrato_configurado": contrato if endereco_valido else None,
        "explorador_contrato": f"https://sepolia.etherscan.io/address/{contrato}" if endereco_valido else None,
    }


@r.get("/auditoria/ancora", tags=["auditoria"],
        summary="Estado da âncora na Sepolia e as ancoragens deste sandbox (opcional)")
def ancora_status(request: Request, sb: str = SB):
    from app.models import Auditoria, ReciboAncora
    from app.servicos import ancora
    from sqlalchemy import select as _select

    def fn(s, _):
        eventos = s.execute(_select(Auditoria, ReciboAncora)
            .outerjoin(ReciboAncora, ReciboAncora.evento_id == Auditoria.seq)
            .where(Auditoria.sandbox_id == sb, Auditoria.acao.in_(["ancorar_trilha", "reverter_ancora"]))
            .order_by(Auditoria.seq.desc()))
        ancoragens = []
        for evento, recibo in eventos:
            detalhe = dict(evento.detalhe, seq=evento.seq, instante=consultas._iso(evento.instante))
            if recibo and recibo.resultado:
                detalhe.update(recibo.resultado)
            ancoragens.append(detalhe)
        return ancora.status() | {"ancoragens": ancoragens}
    return _ler(request, sb, None, fn)


@r.post("/auditoria/ancorar", tags=["auditoria"],
        summary="Publica o último hash da trilha na Sepolia. Sem configuração, responde 'âncora desativada'",
        responses={502: {"model": ErroOut, "description": "O nó RPC da Sepolia não respondeu ou recusou."}})
def ancorar(request: Request, sb: str = SB, persona: str = PERSONA):
    from app.servicos import ancora

    # 1) Permissão e integridade, numa transação curta.
    def conferir(s, a):
        if a is None or a.tipo not in {"auditor", "analista"}:
            raise PermissaoNegada("Só a auditoria ou um analista ancoram a trilha.")
        st = ancora.status()
        if not st["ativa"]:
            return st | {"ancorado": False}
        cadeia = auditoria.verificar(s, sb)
        if not cadeia["integra"]:
            raise RegraViolada(f"A trilha não fecha (quebra no evento {cadeia['quebra_no_seq']}). "
                               "Não ancoramos o hash de uma trilha adulterada.", regra="trilha_integra")
        return {"st": st, "cadeia": cadeia}
    pronto = _acao(request, sb, persona, "ancorar_trilha", "auditoria", conferir)
    if "cadeia" not in pronto:
        return pronto
    st, cadeia = pronto["st"], pronto["cadeia"]

    # 2) A rede, FORA da transação: o SQLite não fica travado enquanto a Sepolia responde.
    try:
        res = ancora.publicar(sb, cadeia["ultimo_hash"], fabrica=_f(request))
    except ErroDominio as erro:  # a recusa fica na trilha, como antes
        def recusar(s, a, erro=erro):
            raise erro
        return _acao(request, sb, persona, "ancorar_trilha", "auditoria", recusar)

    # 3) O registro. O hash ancorado cobre a trilha ATÉ o evento anterior a este registro.
    def registrar(s, a):
        auditoria.registrar(s, sb, objeto=f"sandbox:{sb[:8]}", acao="ancorar_trilha", papel=a.tipo, ator_id=a.id,
                            detalhe={"tx": res["tx"], "hash_ancorado": res["hash_ancorado"],
                                     "eventos_cobertos": cadeia["eventos"], "rede": "sepolia",
                                     "contrato": res["contrato"], "explorador": res["explorador"],
                                     "rotulo_publico": res["rotulo_publico"], "confirmacao_rede": "pendente"})
        return st | res | {"ancorado": True, "confirmacao_rede": "pendente", "eventos_cobertos": cadeia["eventos"]}
    return _acao(request, sb, persona, "ancorar_trilha", "auditoria", registrar)


# ------------------------------------------------------------------ mercado secundário (ponte com o D-9)
@r.get("/mercado", tags=["mercado"],
       summary="Parâmetros, regra de preço e ofertas com o histórico de propostas")
def mercado_painel(request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: mercado.painel(s, sb))


@r.get("/mercado/carteiras", tags=["mercado"],
       summary="A lista de aprovados como a rede a veria: endereço -> sim/não, sem nome nem país")
def mercado_carteiras(request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: mercado.lista_publica(s, sb))


@r.get("/mercado/minha-carteira", tags=["mercado"],
       summary="Saldo, reservado, permanência, carência herdada e movimentos da persona")
def mercado_minha_carteira(request: Request, sb: str = SB, persona: str = PERSONA):
    return _ler(request, sb, persona, lambda s, a: mercado.minha_carteira(s, sb, a))


@r.get("/mercado/ofertas/{oferta_id}", tags=["mercado"], summary="Uma oferta e o histórico de propostas")
def mercado_oferta(oferta_id: int, request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: mercado.oferta(s, sb, oferta_id))


@r.get("/mercado/simulacao", tags=["mercado"],
       summary="A regra econômica com números: faixa de preço, conta da venda e comparação com o resgate")
def mercado_simulacao(request: Request, vendedor: str, cotas: int, preco_por_cota_usd: float | None = None,
                      sb: str = SB):
    preco = None if preco_por_cota_usd is None else _centavos(preco_por_cota_usd)
    return _ler(request, sb, None, lambda s, _: mercado.simular_preco(s, sb, vendedor, cotas, preco))


@r.post("/mercado/verificar", tags=["mercado"],
        summary="Esta transferência passaria agora? Se não, o código e o motivo (como explicarTransferencia)")
def mercado_verificar(corpo: VerificarIn, request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: mercado.verificar(s, sb, corpo.de, corpo.para, corpo.cotas))


@r.post("/mercado/transferencias", tags=["mercado"],
        summary="Transferência direta entre clientes: só passa se as duas carteiras estão aprovadas e as regras deixam")
def mercado_transferir(corpo: TransferenciaIn, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "transferir_cotas", "mercado",
                 lambda s, a: mercado.transferir(s, sb, a, corpo.para, corpo.cotas))


@r.post("/mercado/ofertas", tags=["mercado"], summary="Pôr cotas à venda (ficam reservadas)")
def mercado_ofertar(corpo: OfertaIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        o = mercado.ofertar(s, sb, a, corpo.cotas)
        return mercado.oferta(s, sb, o.id)
    return _acao(request, sb, persona, "ofertar", "mercado", fn)


@r.post("/mercado/ofertas/{oferta_id}/propostas", tags=["mercado"],
        summary="Propor um preço por cota, dentro da faixa [piso, cotação de tela]")
def mercado_propor(oferta_id: int, corpo: PropostaIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        p = mercado.propor(s, sb, a, oferta_id, _centavos(corpo.preco_por_cota_usd))
        return {"proposta_id": p.id, "estado": p.estado, "oferta": mercado.oferta(s, sb, oferta_id)}
    return _acao(request, sb, persona, "propor", f"oferta:{oferta_id}", fn)


@r.post("/mercado/propostas/{proposta_id}/aceite", tags=["mercado"],
        summary="Quem vende aceita (na venda de um quinhão, o beneficiário ou o representante)")
def mercado_aceitar(proposta_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        p = mercado.aceitar(s, sb, a, proposta_id)
        return {"proposta_id": p.id, "estado": p.estado, "oferta": mercado.oferta(s, sb, p.oferta_id)}
    return _acao(request, sb, persona, "aceitar_proposta", f"proposta:{proposta_id}", fn)


@r.post("/mercado/propostas/{proposta_id}/liquidacao", tags=["mercado"],
        summary="Liquida a proposta aceita (oferta comum). A venda de um quinhão é liquidada pelo executor")
def mercado_liquidar(proposta_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "liquidar", f"proposta:{proposta_id}",
                 lambda s, a: mercado.liquidar(s, sb, a, proposta_id))


@r.post("/mercado/ofertas/{oferta_id}/cancelamento", tags=["mercado"], summary="Quem vende cancela a oferta")
def mercado_cancelar_oferta(oferta_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "cancelar_oferta", f"oferta:{oferta_id}",
                 lambda s, a: {"estado": mercado.cancelar_oferta(s, sb, a, oferta_id).estado})


@r.post("/mercado/propostas/{proposta_id}/cancelamento", tags=["mercado"],
        summary="Quem propôs desiste de uma proposta pendente")
def mercado_cancelar_proposta(proposta_id: int, request: Request, sb: str = SB, persona: str = PERSONA):
    return _acao(request, sb, persona, "cancelar_proposta", f"proposta:{proposta_id}",
                 lambda s, a: {"estado": mercado.cancelar_proposta(s, sb, a, proposta_id).estado})


@r.post("/mercado/carteiras/{endereco}/aprovacao", tags=["mercado"],
        summary="Gestão (analista) põe ou tira uma carteira da lista de aprovados")
def mercado_aprovacao(endereco: str, corpo: AprovacaoIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        c = mercado.gestor_definir_aprovacao(s, sb, a, endereco, corpo.aprovada, corpo.motivo)
        return {"endereco": c.endereco, "aprovada": c.aprovada}
    return _acao(request, sb, persona, "definir_aprovacao", "mercado", fn)


@r.get("/mercado/codigos", tags=["mercado"],
       summary="Os códigos de bloqueio (iguais aos dos contratos) com o motivo em português")
def mercado_codigos():
    from app.motor import mercado as motor_mercado
    return [{"codigo": c, "nome": motor_mercado.NOMES[c], "motivo": motor_mercado.MENSAGENS[c]}
            for c in sorted(motor_mercado.NOMES) if c != motor_mercado.OK]


# ------------------------------------------------------------------ regras e motor
@r.get("/regras", tags=["regras"])
def listar_regras(request: Request, sb: str = SB):
    return _ler(request, sb, None, lambda s, _: motor_regras.listar(s, sb))


@r.get("/regras/exemplo-C", tags=["regras"], summary="O YAML da Jurisdição C, para colar ao vivo")
def exemplo_c():
    return {"yaml": (motor_regras.PASTA_REGRAS / "exemplos" / "C.yaml").read_text(encoding="utf-8")}


@r.post("/regras", tags=["regras"], summary="Adiciona jurisdição ou nova versão — sem reprogramar")
def nova_regra(corpo: RegraIn, request: Request, sb: str = SB, persona: str = PERSONA):
    def fn(s, a):
        if a is None or a.tipo != "analista":
            raise PermissaoNegada("Só analistas cadastram regras.")
        regra = motor_regras.ler_yaml(corpo.yaml)
        motor_regras.salvar(s, sb, regra)
        auditoria.registrar(s, sb, objeto=f"regra:{regra.jurisdicao}", acao="cadastrar_regra", papel="analista",
                            ator_id=a.id, versoes_regras={regra.jurisdicao: regra.versao})
        return regra.model_dump(mode="json")
    return _acao(request, sb, persona, "cadastrar_regra", "regras", fn)


@r.post("/motor/simular", tags=["regras"], summary="E se? Combina regras sem mexer em nenhum caso")
def simular(corpo: SimularIn, request: Request, sb: str = SB):
    def fn(s, _):
        em = relogio.hoje(s, sb)
        rc = motor_regras.combinar_caso(s, sb, em, corpo.jurisdicao_obito, [corpo.residencia])
        rq = motor_regras.combinar_quinhao(s, sb, em, corpo.jurisdicao_obito, corpo.residencia, corpo.idade,
                                           corpo.valor_usd, rc.contestacao_suspende)
        return {
            "jurisdicoes": rq.jurisdicoes, "versoes": rq.versoes,
            "documentos_evento": rc.documentos_evento,
            "confirmacoes": {"necessarias": rc.confirmacoes.valor, "fontes": rc.confirmacoes.fontes},
            "documentos_beneficiario": rq.documentos,
            "facial_minimo": {"valor": rq.facial_minimo.valor, "fontes": rq.facial_minimo.fontes},
            "revisao": {"valor": rq.revisao.valor, "fontes": rq.revisao.fontes},
            "prazo_contestacao_dias": {"valor": rq.prazo_dias.valor, "fontes": rq.prazo_dias.fontes},
            "recebimento_direto": rq.recebimento_direto.valor, "menor": rq.menor,
            "contestacao_suspende": {"valor": rc.contestacao_suspende.valor, "fontes": rc.contestacao_suspende.fontes},
            "saidas_permitidas": motor_parecer.saidas_permitidas(rq),
        }
    return _ler(request, sb, None, fn)


@r.get("/maquinas", tags=["regras"], summary="As máquinas de estados, como dados")
def maquinas():
    return {nome: estados.descrever(nome) for nome in estados.MAQUINAS}


# Toda rota que depende do X-Sandbox documenta o 410 no /docs (o sandbox pode ter expirado).
for _rota in r.routes:
    if any(d.call is _sandbox_ativo for d in getattr(getattr(_rota, "dependant", None), "dependencies", [])):
        _rota.responses.setdefault(410, RESPOSTA_410)
