"""Modelo único de erro da API e os tratadores que garantem esse formato.

Toda resposta de erro tem o mesmo corpo:  {"erro": codigo, "mensagem": texto em PT, ...contexto}
Vale para erros de domínio (403, 404, 409, 410, 422, 429), para dados inválidos (422 do
Pydantic), para rotas inexistentes (404/405) e para falhas inesperadas (500).
"""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.dominio.erros import ErroDominio

log = logging.getLogger("cartorio")


class ErroOut(BaseModel):
    """Corpo de TODA resposta de erro. Campos extras trazem contexto (ex.: `regra`, `pendentes`)."""

    model_config = ConfigDict(extra="allow")
    erro: str = Field(description="Código estável do erro, para o front decidir o que mostrar.",
                      examples=["permissao_negada"])
    mensagem: str = Field(description="Explicação em português simples, pronta para a tela.",
                          examples=["Esta ação é exclusiva de: executor."])


def _resposta(descricao: str, exemplo: dict) -> dict:
    return {"model": ErroOut, "description": descricao,
            "content": {"application/json": {"example": exemplo}}}


RESPOSTAS_ERRO: dict[int | str, dict] = {
    403: _resposta("Permissão negada: a persona do cabeçalho X-Persona não pode fazer esta ação.",
                   {"erro": "permissao_negada", "mensagem": "Esta ação é exclusiva de: executor."}),
    404: _resposta("Não encontrado neste sandbox (pessoa, caso, quinhão, código ou rota).",
                   {"erro": "nao_encontrado", "mensagem": "Quinhao 99 não encontrado."}),
    409: _resposta("Conflito de estado: a transição não existe no estado atual, ou o quinhão já foi executado.",
                   {"erro": "transicao_invalida", "mensagem": "O caso está em EM_PARTILHA; não aceita confirmações agora.",
                    "maquina": "caso", "estado": "EM_PARTILHA"}),
    422: _resposta("Regra de negócio violada (`regra_violada`) ou dados da requisição inválidos (`dados_invalidos`).",
                   {"erro": "regra_violada", "mensagem": "Os percentuais somam 90%. Precisam somar exatamente 100%.",
                    "regra": "soma_100"}),
    500: _resposta("Falha inesperada. O corpo nunca traz stack trace; use `referencia` para achar o erro no log.",
                   {"erro": "erro_interno", "mensagem": "Algo deu errado do nosso lado. Tente de novo em instantes.",
                    "referencia": "3f2a9c1e"}),
}


def _campo(loc) -> str:
    return ".".join(str(p) for p in loc)


# ------------------------------------------------------------------ 422 do Pydantic em português
# O Pydantic responde em inglês e com o caminho técnico ("body.indicacoes.0.percentual: Input should be...").
# A tela mostra esta mensagem direto num aviso, então ela precisa ser legível por qualquer pessoa.
_NOMES_CAMPOS = {
    "data_nascimento": "data de nascimento", "percentual": "percentual", "dias": "dias",
    "valor_usd": "valor (US$)", "preco_por_cota_usd": "preço por cota", "cotas": "quantidade de cotas",
    "placar_facial_simulado": "semelhança facial", "codigo": "código", "saida": "forma de recebimento",
    "motivo": "motivo", "justificativa": "justificativa", "documento_externo": "documento externo",
    "nota": "anotação", "observacao": "observação", "canais": "canais de aviso", "canal": "canal",
    "resultado": "resultado do contato", "tipo_documento": "tipo de documento", "documento": "documento",
    "email": "e-mail", "telefone": "telefone", "nome": "nome", "jurisdicao": "jurisdição",
    "jurisdicao_obito": "jurisdição do óbito", "residencia": "residência", "idade": "idade",
    "quinhao_id": "número do quinhão", "caso_id": "número do caso", "caso": "número do caso",
    "oferta_id": "número da oferta", "proposta_id": "número da proposta", "contestacao_id": "número da contestação",
    "aprovada": "aprovação", "para": "carteira de destino", "de": "carteira de origem", "carteira": "carteira",
    "cpf": "CPF", "yaml": "regra em YAML", "titular": "titular", "decisao": "decisão",
    "beneficiario": "beneficiário", "representante": "representante", "guardioes": "guardiões",
    "indicacoes": "beneficiários", "documentos": "documentos", "outros_documentos": "documentos adicionais",
    "destinatario": "destinatário", "chave_pedido": "identificador do pedido", "vendedor": "vendedor",
    "invite": "convite",
}
_GRUPOS = {"indicacoes": "beneficiário", "guardioes": "guardião", "documentos": "documento"}
# Nomes das alternativas de uma união (ex.: `str | PessoaIndicadaIn`) que o Pydantic põe no caminho.
_RAMOS = {"str", "int", "float", "PessoaIndicadaIn", "function-after", "constrained-str"}


def _fmt(n) -> str:
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    return str(n).replace(".", ",") if isinstance(n, float) else str(n)


def _opcoes(ctx: dict) -> str:
    return str(ctx.get("expected", "")).replace("'", "").replace(" or ", " ou ")


def _problema_pt(e: dict) -> str:
    tipo, ctx = e.get("type", ""), e.get("ctx") or {}
    if tipo in ("greater_than", "greater_than_equal", "less_than", "less_than_equal") and isinstance(
            e.get("input"), float) and e["input"] != e["input"]:  # NaN
        return "precisa ser um número"
    textos = {
        "missing": "está faltando",
        "string_type": "precisa ser um texto",
        "int_type": "precisa ser um número inteiro", "int_parsing": "precisa ser um número inteiro",
        "int_from_float": "precisa ser um número inteiro, sem casas decimais",
        "float_type": "precisa ser um número", "float_parsing": "precisa ser um número",
        "finite_number": "precisa ser um número finito",
        "bool_type": "precisa ser sim ou não", "bool_parsing": "precisa ser sim ou não",
        "date_type": "precisa ser uma data válida (dd/mm/aaaa)",
        "date_parsing": "precisa ser uma data válida (dd/mm/aaaa)",
        "date_from_datetime_parsing": "precisa ser uma data válida (dd/mm/aaaa)",
        "date_from_datetime_inexact": "precisa ser uma data, sem horário",
        "list_type": "precisa ser uma lista", "dict_type": "está em um formato inválido",
        "model_type": "está em um formato inválido", "model_attributes_type": "está em um formato inválido",
        "json_invalid": "não é um JSON válido", "json_type": "não é um JSON válido",
        "extra_forbidden": "não é um campo aceito",
        "string_pattern_mismatch": "está em um formato inválido",
        "literal_error": "precisa ser uma destas opções: " + _opcoes(ctx),
        "enum": "precisa ser uma destas opções: " + _opcoes(ctx),
        "greater_than": f"precisa ser maior que {_fmt(ctx.get('gt'))}",
        "greater_than_equal": f"precisa ser maior ou igual a {_fmt(ctx.get('ge'))}",
        "less_than": f"precisa ser menor que {_fmt(ctx.get('lt'))}",
        "less_than_equal": f"pode ser no máximo {_fmt(ctx.get('le'))}",
        "string_too_short": f"precisa ter pelo menos {ctx.get('min_length')} caractere(s)",
        "string_too_long": f"pode ter no máximo {ctx.get('max_length')} caracteres",
        "too_short": f"precisa ter pelo menos {ctx.get('min_length')} item(ns)",
        "too_long": f"pode ter no máximo {ctx.get('max_length')} item(ns)",
    }
    return textos.get(tipo, "tem um valor inválido")


def _nome_campo(loc) -> str:
    partes = [p for p in loc if p not in ("body", "query", "path", "header") and p not in _RAMOS]
    if not partes or (len(partes) == 1 and isinstance(partes[0], int)):
        return "o corpo da requisição"
    contexto = [f"{_GRUPOS[partes[i - 1]]} {p + 1}" for i, p in enumerate(partes)
                if isinstance(p, int) and i > 0 and partes[i - 1] in _GRUPOS]
    ultimo = next((p for p in reversed(partes) if isinstance(p, str)), None)
    if ultimo is None or (ultimo in _GRUPOS and isinstance(partes[-1], int)):
        # o problema é o item inteiro (ex.: guardioes.2): "guardião 3"
        return contexto[-1] if contexto else "o campo"
    nome = _NOMES_CAMPOS.get(ultimo, ultimo.replace("_", " "))
    return f"{nome} ({', '.join(contexto)})" if contexto else nome


def traduzir_validacao(erros: list[dict]) -> tuple[str, list[dict]]:
    """Devolve (mensagem em português, campos) a partir dos erros do Pydantic."""
    # Numa união `str | PessoaIndicadaIn`, o Pydantic reclama dos dois ramos. Se há erro dentro do objeto,
    # o "precisa ser um texto" do outro ramo só confunde.
    com_objeto = {tuple(e.get("loc", ())[:-2]) for e in erros if "PessoaIndicadaIn" in e.get("loc", ())}
    uteis = [e for e in erros
             if not (e.get("loc", ())[-1:] == ("str",) and tuple(e.get("loc", ())[:-1]) in com_objeto)]
    campos, vistos = [], set()
    for e in uteis or erros:
        legivel = f"{_nome_campo(e.get('loc', ()))} {_problema_pt(e)}"
        if legivel in vistos:
            continue
        vistos.add(legivel)
        campos.append({"campo": _campo(e.get("loc", ())), "problema": legivel})
    resumo = "; ".join(c["problema"] for c in campos[:3])
    mais = len(campos) - 3
    mensagem = f"Confira os dados: {resumo}" + (f" (e mais {mais})." if mais > 0 else ".")
    return mensagem[:1].upper() + mensagem[1:], campos


def instalar(app: FastAPI) -> None:
    @app.exception_handler(ErroDominio)
    async def _erro_dominio(_req: Request, erro: ErroDominio):
        return JSONResponse(status_code=erro.status, content=erro.como_dict())

    @app.exception_handler(RequestValidationError)
    async def _dados_invalidos(_req: Request, erro: RequestValidationError):
        mensagem, campos = traduzir_validacao(list(erro.errors()))
        return JSONResponse(status_code=422, content={
            "erro": "dados_invalidos",
            "mensagem": mensagem,
            "campos": campos,
        })

    @app.exception_handler(StarletteHTTPException)
    async def _http(_req: Request, erro: StarletteHTTPException):
        codigos = {404: "nao_encontrado", 405: "metodo_nao_permitido"}
        mensagens = {404: "Rota não encontrada. Veja a documentação em /docs.",
                     405: "Método HTTP não permitido nesta rota."}
        return JSONResponse(status_code=erro.status_code, headers=getattr(erro, "headers", None), content={
            "erro": codigos.get(erro.status_code, f"http_{erro.status_code}"),
            "mensagem": mensagens.get(erro.status_code, str(erro.detail)),
        })

    @app.exception_handler(OverflowError)
    async def _numero_grande(_req: Request, _erro: OverflowError):
        # id ou número maior que o inteiro do banco (ex.: /casos/99999999999999999999): entrada inválida, não falha do servidor
        return JSONResponse(status_code=422, content={
            "erro": "dados_invalidos",
            "mensagem": "Número fora do intervalo permitido.",
        })

    @app.exception_handler(Exception)
    async def _inesperado(req: Request, erro: Exception):
        referencia = uuid.uuid4().hex[:8]
        # O detalhe técnico vai só para o log do servidor, nunca para a resposta.
        log.error("erro inesperado ref=%s %s %s", referencia, req.method, req.url.path,
                  exc_info=(type(erro), erro, erro.__traceback__))
        return JSONResponse(status_code=500, content={
            "erro": "erro_interno",
            "mensagem": "Algo deu errado do nosso lado. Tente de novo em instantes; se persistir, "
                        f"informe a referência {referencia}.",
            "referencia": referencia,
        })
