"""Cartório Digital — API. Rode com:  uvicorn app.main:app --reload"""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.api import erros_http
from app.api.rotas import r
from app.db import criar_engine, criar_tabelas, fabrica_sessoes, transacao
from app.servicos import sandboxes

DESCRICAO = (
    "Cartório digital FICTÍCIO para sucessão de cotas tokenizadas entre jurisdições (Hacklab Glina 2026, D-6). "
    "Todos os dados, pessoas, documentos e regras são FICTÍCIOS e não representam leis de países reais."
)


log = logging.getLogger("cartorio")

if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


# A ligação do cartório com o mercado (D-9) em poucas chamadas: é o que qualquer cota permissionada
# precisa oferecer para ser ligada a este cartório. Detalhes em docs/interface-sucessao.md.
TAGS = [
    {"name": "interface de sucessão",
     "description": "As rotas do cartório que acionam a cota tokenizada (Interface de Sucessão, "
                    "`contracts/src/ISucessao.sol`): **identidade verificada** aprova a carteira do herdeiro na "
                    "lista; **falecimento comunicado** bloqueia a carteira do titular (`abrirSucessao`); "
                    "**execução do quinhão** move as cotas (`transferirPorSucessao` ou `resgatarPorSucessao`); "
                    "**prova de vida ou arquivamento** desbloqueia (`encerrarSucessao`). Qualquer cota que "
                    "implemente a interface pode ser ligada; a CotaLina é a implementação de referência e a venda "
                    "no mercado secundário é um uso a mais. Dados FICTÍCIOS."},
]


def _intervalo_limpeza_segundos() -> float:
    """SANDBOX_LIMPEZA_MINUTOS (padrão 30): de quanto em quanto tempo os sandboxes vencidos saem do banco.
    0 desliga a rotina (a limpeza ainda roda no startup e pela rota /api/sistema/limpar-sandboxes)."""
    return float(os.getenv("SANDBOX_LIMPEZA_MINUTOS", "30")) * 60


async def _limpeza_periodica(app: FastAPI, intervalo: float) -> None:
    """Apaga de verdade os sandboxes vencidos enquanto o servidor está no ar. O acesso a um sandbox vencido já
    é bloqueado na hora (410); esta rotina garante que os REGISTROS também saiam, sem esperar um reinício."""
    while True:
        await asyncio.sleep(intervalo)
        try:
            await run_in_threadpool(_limpar, app)
        except Exception:  # pragma: no cover - a rotina nunca derruba o servidor
            log.exception("falha na limpeza periódica de sandboxes")


def _limpar(app: FastAPI) -> int:
    with transacao(app.state.fabrica) as s:
        return sandboxes.limpar_antigos(s)


async def _recuperar_ancoras(app):
    from app.servicos.ancora import recuperar
    while True:
        try:
            await run_in_threadpool(recuperar, app.state.fabrica)
        except Exception:
            log.exception("falha ao recuperar a fila de ancoragem")
        await asyncio.sleep(15)


@asynccontextmanager
async def _ciclo_de_vida(app: FastAPI):
    intervalo = _intervalo_limpeza_segundos()
    tarefa = asyncio.create_task(_limpeza_periodica(app, intervalo)) if intervalo > 0 else None
    ancoras = asyncio.create_task(_recuperar_ancoras(app))
    app.state.limpeza_periodica = tarefa
    try:
        yield
    finally:
        ancoras.cancel()
        with suppress(asyncio.CancelledError):
            await ancoras
        if tarefa is not None:
            tarefa.cancel()
            with suppress(asyncio.CancelledError):
                await tarefa


def criar_app(url_banco: str | None = None) -> FastAPI:
    app = FastAPI(title="Cartório Digital — API", version="0.1.0", description=DESCRICAO, openapi_tags=TAGS,
                  lifespan=_ciclo_de_vida)
    engine = criar_engine(url_banco or os.getenv("DATABASE_URL", "sqlite:///./cartorio.db"))
    criar_tabelas(engine)
    app.state.engine = engine
    app.state.fabrica = fabrica_sessoes(engine)
    with transacao(app.state.fabrica) as s:  # limpeza no startup: o Render reinicia o serviço com frequência
        sandboxes.limpar_antigos(s)

    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    erros_http.instalar(app)
    app.include_router(r, prefix="/api")

    @app.get("/api/saude", tags=["demo"])
    def saude():
        return {"ok": True}

    # Respostas dependem de X-Sandbox e X-Persona, mesmo quando a URL é idêntica.
    # Em especial, HTTP 410 é cacheável por padrão: nunca reutilizar uma sessão expirada.
    @app.middleware("http")
    async def impedir_cache_api(request, call_next):
        response = await call_next(request)
        if request.url.path == "/api" or request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # Front compilado (frontend/dist) servido como fallback, sem montar um
    # catch-all antes de rotas que testes ou extensões registrem posteriormente.
    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if dist.exists():
        @app.middleware("http")
        async def servir_frontend(request, call_next):
            response = await call_next(request)
            if response.status_code != 404:
                return response

            caminho = request.url.path.lstrip("/")
            if not caminho:
                caminho = "index.html"
            # Rotas de API ausentes devem continuar retornando 404, não HTML.
            if caminho == "api" or caminho.startswith("api/"):
                return response

            arquivo = (dist / caminho).resolve()
            raiz = dist.resolve()
            if raiz in arquivo.parents and arquivo.is_file():
                return FileResponse(arquivo, headers={"Cache-Control": "no-cache"})
            # Fallback para rotas do cliente (SPA).
            if request.url.path == "/" or not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
                return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
            return response

    return app


app = criar_app()
