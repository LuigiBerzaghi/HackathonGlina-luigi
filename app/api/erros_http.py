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


def instalar(app: FastAPI) -> None:
    @app.exception_handler(ErroDominio)
    async def _erro_dominio(_req: Request, erro: ErroDominio):
        return JSONResponse(status_code=erro.status, content=erro.como_dict())

    @app.exception_handler(RequestValidationError)
    async def _dados_invalidos(_req: Request, erro: RequestValidationError):
        campos = [{"campo": _campo(e.get("loc", ())), "problema": e.get("msg", "")} for e in erro.errors()]
        resumo = "; ".join(f"{c['campo']}: {c['problema']}" for c in campos[:3])
        return JSONResponse(status_code=422, content={
            "erro": "dados_invalidos",
            "mensagem": f"Dados da requisição inválidos. {resumo}".strip(),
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
