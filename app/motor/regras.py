"""Regras por jurisdição: esquema, carga, vigência e combinação "a mais exigente".

O motor NÃO conhece nenhum país pelo nome. Ele só lê regras validadas por este
esquema. Um país novo = um YAML novo (POST /regras), sem mudar código.

Regras de conexão (fictícias):
  1. procedimento / validade da instrução  -> jurisdição da ESTRUTURA
  2. prova do evento                        -> jurisdição do REGISTRO DO ÓBITO (+ estrutura)
  3. capacidade e forma de receber          -> jurisdição de RESIDÊNCIA do beneficiário
     identidade e documentos do beneficiário -> ESTRUTURA + RESIDÊNCIA (a mais exigente)
  4. demais exigências em conflito          -> a MAIS EXIGENTE entre as envolvidas
     (confirmações, revisão humana, prazo de contestação)
  5. alcance da contestação                 -> o MAIS AMPLO entre as envolvidas
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dominio.erros import RegraViolada
from app.models import RegraJurisdicao

PASTA_REGRAS = Path(__file__).resolve().parents[2] / "regras"


# ------------------------------------------------------------------ esquema
class _Evento(BaseModel):
    documentos: list[str] = Field(min_length=1)


class _Beneficiario(BaseModel):
    documentos: list[str] = Field(min_length=1)
    facial_minimo: float = Field(ge=0.5, le=1)  # abaixo de 0,5 a "verificação" aceitaria qualquer rosto


class _Confirmacoes(BaseModel):
    necessarias: int = Field(ge=1)
    de: int = Field(ge=1)

    @model_validator(mode="after")
    def _coerente(self):
        if self.necessarias > self.de:
            raise ValueError("confirmacoes.necessarias não pode ser maior que confirmacoes.de")
        return self


class _Menor(BaseModel):
    destino: Literal["custodia"] = "custodia"
    resgate: Literal["permitido", "vedado"] = "vedado"
    revisao: Literal["recomendada", "obrigatoria"] = "obrigatoria"
    exige: list[str] = ["representante_legal"]


class Regra(BaseModel):
    jurisdicao: str = Field(pattern=r"^[A-Z]{1,8}$")
    nome: str
    versao: str
    vigente_desde: date
    vigente_ate: date | None = None
    evento: _Evento
    beneficiario: _Beneficiario
    confirmacoes: _Confirmacoes
    revisao_humana: Literal["recomendada", "obrigatoria"]
    revisao_obrigatoria_acima_usd: float | None = Field(None, ge=0, le=1_000_000_000, allow_inf_nan=False)
    prazo_contestacao_dias: int = Field(ge=0, le=3650)
    recebimento_direto: Literal["permitido", "vedado"]
    maioridade: int = Field(default=18, ge=12, le=25)
    menor: _Menor = _Menor()
    contestacao_suspende: Literal["quinhao", "caso"]


class MercadoSecundario(BaseModel):
    """Parâmetros do mercado secundário (ponte com o D-9). Os mesmos valores iniciais dos contratos."""
    cotacao_tela_usd: float = Field(default=10.0, gt=0)      # publicada pelo oráculo
    spread_bps: int = Field(default=100, ge=0, le=500)         # receita da estrutura (máx. 5 %, como no contrato)
    tarifa_usd: float = Field(default=10.0, ge=0, le=100)      # por liquidação
    permanencia_minima_dias: int = Field(default=30, ge=0, le=180)
    limite_concentracao_bps: int = Field(default=1000, ge=100, le=10_000)

    @property
    def tela_centavos(self) -> int:
        return round(self.cotacao_tela_usd * 100)

    @property
    def tarifa_centavos(self) -> int:
        return round(self.tarifa_usd * 100)


class Estrutura(BaseModel):
    nome: str
    jurisdicao: str
    preco_cota_usd: float
    carencia_meses: int
    penalidade_maxima: float
    tarifa_fixa_usd: float
    inatividade_dias: int
    localizacao_dias: int
    mercado: MercadoSecundario = MercadoSecundario()

    @property
    def penalidade_maxima_bps(self) -> int:
        return round(self.penalidade_maxima * 10_000)


@lru_cache
def estrutura() -> Estrutura:
    return Estrutura(**yaml.safe_load((PASTA_REGRAS / "estrutura.yaml").read_text(encoding="utf-8")))


def ler_yaml(texto: str) -> Regra:
    try:
        dados = yaml.safe_load(texto)
    except ValueError:
        # o YAML entende "2026-13-45" como data e o Python recusa: era um 500
        raise RegraViolada("Há uma data impossível na regra. Use o formato AAAA-MM-DD (ex.: 2026-01-01).",
                           regra="regra_yaml") from None
    except yaml.YAMLError as e:
        linha = getattr(getattr(e, "problem_mark", None), "line", None)
        onde = f" (perto da linha {linha + 1})" if linha is not None else ""
        raise RegraViolada(f"O texto não é um YAML válido{onde}. Confira a indentação e os dois-pontos.",
                           regra="regra_yaml") from None
    if not isinstance(dados, dict):
        raise RegraViolada("A regra precisa ser um mapa YAML, com um campo por linha (por exemplo "
                           "\"jurisdicao: C\", \"nome: Cora\", \"versao: ...\"). Use \"Carregar exemplo de Cora\" "
                           "como modelo.", regra="regra_yaml")
    try:
        return Regra(**dados)
    except ValidationError as e:
        problemas = [f"{'.'.join(str(p) for p in err.get('loc', ())) or 'regra'}: {_problema(err)}"
                     for err in e.errors()[:3]]
        mais = len(e.errors()) - len(problemas)
        raise RegraViolada("A regra está fora do formato esperado. " + "; ".join(problemas)
                           + (f" (e mais {mais})." if mais > 0 else "."), regra="regra_formato",
                           campos=problemas) from None
    except TypeError:
        raise RegraViolada("A regra está fora do formato esperado. Use \"Carregar exemplo de Cora\" como modelo.",
                           regra="regra_formato") from None


def _problema(err: dict) -> str:
    """Mensagem curta em português para um erro de validação da regra."""
    tipo = err.get("type", "")
    return {"missing": "campo obrigatório ausente", "extra_forbidden": "campo desconhecido",
            "int_parsing": "precisa ser um número inteiro", "float_parsing": "precisa ser um número",
            "literal_error": "valor fora das opções permitidas", "dict_type": "precisa ser um mapa",
            "list_type": "precisa ser uma lista", "string_type": "precisa ser um texto",
            "date_from_datetime_parsing": "precisa ser uma data AAAA-MM-DD",
            "date_parsing": "precisa ser uma data AAAA-MM-DD"}.get(tipo) or _limite(err)


def _limite(err: dict) -> str:
    ctx = err.get("ctx") or {}
    tipo = err.get("type", "")
    if tipo == "greater_than_equal":
        return f"precisa ser maior ou igual a {ctx.get('ge')}"
    if tipo == "less_than_equal":
        return f"pode ser no máximo {ctx.get('le')}"
    if tipo == "finite_number":
        return "precisa ser um número finito"
    if tipo == "string_pattern_mismatch":
        return "está em um formato inválido"
    if tipo == "value_error":
        return str(ctx.get("error") or err.get("msg", "valor inválido")).removeprefix("Value error, ")
    return "valor inválido"


def regras_padrao() -> list[Regra]:
    """A e B vêm carregadas em todo sandbox. C fica em regras/exemplos/."""
    return [ler_yaml(p.read_text(encoding="utf-8")) for p in sorted(PASTA_REGRAS.glob("*.yaml"))
            if p.name != "estrutura.yaml"]


def salvar(sessao: Session, sandbox_id: str, regra: Regra) -> RegraJurisdicao:
    existente = sessao.scalars(
        select(RegraJurisdicao).where(
            RegraJurisdicao.sandbox_id == sandbox_id,
            RegraJurisdicao.codigo == regra.jurisdicao,
            RegraJurisdicao.versao == regra.versao,
        )
    ).first()
    if existente:
        raise RegraViolada(f"Já existe a versão {regra.versao} da jurisdição {regra.jurisdicao}. Use outra versão.")
    linha = RegraJurisdicao(
        sandbox_id=sandbox_id,
        codigo=regra.jurisdicao,
        versao=regra.versao,
        vigente_desde=regra.vigente_desde,
        vigente_ate=regra.vigente_ate,
        conteudo=regra.model_dump(mode="json"),
    )
    sessao.add(linha)
    sessao.flush()
    return linha


def vigente(sessao: Session, sandbox_id: str, codigo: str, em: date) -> Regra:
    """A versão vigente na data; regra futura ou expirada não é aplicada."""
    candidatas = sessao.scalars(
        select(RegraJurisdicao)
        .where(RegraJurisdicao.sandbox_id == sandbox_id, RegraJurisdicao.codigo == codigo)
        .order_by(RegraJurisdicao.vigente_desde.desc(), RegraJurisdicao.id.desc())
    ).all()
    for c in candidatas:
        if c.vigente_desde <= em and (c.vigente_ate is None or em < c.vigente_ate):
            return Regra(**c.conteudo)
    raise RegraViolada(
        f"Não há regra vigente da jurisdição {codigo} em {em.isoformat()}. "
        "O caso não pode avançar sem regra aplicável.",
        jurisdicao=codigo,
    )


def listar(sessao: Session, sandbox_id: str) -> list[dict]:
    linhas = sessao.scalars(
        select(RegraJurisdicao).where(RegraJurisdicao.sandbox_id == sandbox_id).order_by(
            RegraJurisdicao.codigo, RegraJurisdicao.vigente_desde
        )
    ).all()
    return [l.conteudo for l in linhas]


# ------------------------------------------------------------------ combinação
@dataclass
class Exigencia:
    """Um requisito e as jurisdições que o exigem (para explicar o parecer)."""

    valor: object
    fontes: list[str] = field(default_factory=list)


@dataclass
class RegraCaso:
    jurisdicoes: list[str]
    versoes: dict[str, str]
    documentos_evento: dict[str, list[str]]       # doc -> jurisdições
    confirmacoes: Exigencia                        # int
    contestacao_suspende: Exigencia                # "quinhao" | "caso"


@dataclass
class RegraQuinhao:
    jurisdicoes: list[str]
    versoes: dict[str, str]
    residencia: str
    documentos: dict[str, list[str]]               # doc -> jurisdições
    facial_minimo: Exigencia
    revisao: Exigencia                             # "recomendada" | "obrigatoria"
    prazo_dias: Exigencia
    recebimento_direto: Exigencia
    menor: bool
    menor_regra: _Menor | None
    contestacao_suspende: Exigencia


def _uniao_docs(pares: list[tuple[str, list[str]]]) -> dict[str, list[str]]:
    docs: dict[str, list[str]] = {}
    for jur, lista in pares:
        for d in lista:
            docs.setdefault(d, [])
            if jur not in docs[d]:
                docs[d].append(jur)
    return docs


def _maximo(pares: list[tuple[str, float]]) -> Exigencia:
    alvo = max(v for _, v in pares)
    return Exigencia(alvo, [j for j, v in pares if v == alvo])


def combinar_caso(
    sessao: Session, sandbox_id: str, em: date, jurisdicao_obito: str, residencias: list[str]
) -> RegraCaso:
    est = estrutura().jurisdicao
    envolvidas = list(dict.fromkeys([est, jurisdicao_obito, *residencias]))
    regras = {j: vigente(sessao, sandbox_id, j, em) for j in envolvidas}
    docs = _uniao_docs([(j, regras[j].evento.documentos) for j in dict.fromkeys([est, jurisdicao_obito])])
    conf = _maximo([(j, r.confirmacoes.necessarias) for j, r in regras.items()])
    amplo = [j for j, r in regras.items() if r.contestacao_suspende == "caso"]
    contest = Exigencia("caso", amplo) if amplo else Exigencia("quinhao", envolvidas)
    return RegraCaso(envolvidas, {j: r.versao for j, r in regras.items()}, docs, conf, contest)


def combinar_quinhao(
    sessao: Session,
    sandbox_id: str,
    em: date,
    jurisdicao_obito: str,
    residencia: str,
    idade: int | None,
    valor_usd: float,
    contestacao_caso: Exigencia,
) -> RegraQuinhao:
    est = estrutura().jurisdicao
    envolvidas = list(dict.fromkeys([est, jurisdicao_obito, residencia]))
    regras = {j: vigente(sessao, sandbox_id, j, em) for j in envolvidas}
    res = regras[residencia]

    menor = idade is not None and idade < res.maioridade          # capacidade -> residência
    # quem é o beneficiário e como prova -> estrutura + residência (o óbito só rege a prova do evento)
    pessoais = {j: regras[j] for j in dict.fromkeys([est, residencia])}
    docs = _uniao_docs([(j, r.beneficiario.documentos) for j, r in pessoais.items()])
    if menor:
        for d in res.menor.exige:
            docs.setdefault(d, []).append(residencia)

    obrig = [j for j, r in regras.items() if r.revisao_humana == "obrigatoria"]
    obrig += [j for j, r in regras.items()
              if r.revisao_obrigatoria_acima_usd is not None and valor_usd > r.revisao_obrigatoria_acima_usd
              and j not in obrig]
    if menor and res.menor.revisao == "obrigatoria" and residencia not in obrig:
        obrig.append(residencia)
    revisao = Exigencia("obrigatoria", obrig) if obrig else Exigencia("recomendada", envolvidas)

    return RegraQuinhao(
        jurisdicoes=envolvidas,
        versoes={j: r.versao for j, r in regras.items()},
        residencia=residencia,
        documentos=docs,
        facial_minimo=_maximo([(j, r.beneficiario.facial_minimo) for j, r in pessoais.items()]),
        revisao=revisao,
        prazo_dias=_maximo([(j, r.prazo_contestacao_dias) for j, r in regras.items()]),
        recebimento_direto=Exigencia(res.recebimento_direto, [residencia]),
        menor=menor,
        menor_regra=res.menor if menor else None,
        contestacao_suspende=contestacao_caso,
    )
