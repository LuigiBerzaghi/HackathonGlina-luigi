"""Cartório Digital — API. Rode com:  uvicorn app.main:app --reload"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.rotas import r
from app.db import criar_engine, criar_tabelas, fabrica_sessoes
from app.dominio.erros import ErroDominio

DESCRICAO = (
    "Cartório digital FICTÍCIO para sucessão de cotas tokenizadas entre jurisdições (Hacklab Glina 2026, D-6). "
    "Todos os dados, pessoas, documentos e regras são FICTÍCIOS e não representam leis de países reais."
)


def criar_app(url_banco: str | None = None) -> FastAPI:
    app = FastAPI(title="Cartório Digital — API", version="0.1.0", description=DESCRICAO)
    engine = criar_engine(url_banco or os.getenv("DATABASE_URL", "sqlite:///./cartorio.db"))
    criar_tabelas(engine)
    app.state.engine = engine
    app.state.fabrica = fabrica_sessoes(engine)

    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(ErroDominio)
    async def _erro_dominio(_req: Request, erro: ErroDominio):
        return JSONResponse(status_code=erro.status, content=erro.como_dict())

    app.include_router(r, prefix="/api")

    @app.get("/api/saude", tags=["demo"])
    def saude():
        return {"ok": True}

    # Front compilado (frontend/dist) servido pelo mesmo serviço, se existir.
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="front")
    return app


app = criar_app()
