"""Robustez da demo pública: limite de sandboxes por origem e limpeza dos antigos.

Configuração por variável de ambiente (lida a cada chamada):
    SANDBOX_LIMITE_POR_HORA  máximo de sandboxes por IP por hora (padrão 20)
    SANDBOX_TTL_HORAS        idade a partir da qual o sandbox é apagado (padrão 24)
    SANDBOX_SAL              sal do hash do IP (padrão: um sal aleatório por processo)
O IP nunca é guardado: só um hash com sal, suficiente para contar.
"""
from __future__ import annotations

import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.dominio.erros import LimiteExcedido, SandboxExpirado
from app.models import Sandbox
from app.servicos.relogio import agora_real, utc

log = logging.getLogger("cartorio")
_SAL_PROCESSO = secrets.token_hex(16)

# Ordem de remoção respeitando as chaves estrangeiras. ":sb" é o sandbox expirado.
_LIMPEZA = [
    "DELETE FROM tarefa_ancora WHERE sandbox_id = :sb",
    "DELETE FROM tour_progresso WHERE sandbox_id = :sb",
    "DELETE FROM movimento_mercado WHERE sandbox_id = :sb",
    "DELETE FROM proposta_mercado WHERE sandbox_id = :sb",
    "DELETE FROM oferta_mercado WHERE sandbox_id = :sb",
    "DELETE FROM carteira WHERE sandbox_id = :sb",
    "DELETE FROM contato_assessor WHERE sandbox_id = :sb",
    "DELETE FROM busca_ativa WHERE sandbox_id = :sb",
    "DELETE FROM execucao WHERE sandbox_id = :sb",
    "DELETE FROM parecer WHERE quinhao_id IN (SELECT id FROM quinhao WHERE sandbox_id = :sb)",
    "DELETE FROM evidencia WHERE sandbox_id = :sb",
    "DELETE FROM contestacao WHERE sandbox_id = :sb",
    "DELETE FROM confirmacao WHERE caso_id IN (SELECT id FROM caso WHERE sandbox_id = :sb)",
    "DELETE FROM recusa WHERE caso_id IN (SELECT id FROM caso WHERE sandbox_id = :sb)",
    "DELETE FROM mensagem WHERE sandbox_id = :sb",
    "DELETE FROM quinhao WHERE sandbox_id = :sb",
    "DELETE FROM caso WHERE sandbox_id = :sb",
    "DELETE FROM guardiao WHERE instrucao_id IN (SELECT id FROM instrucao WHERE sandbox_id = :sb)",
    "DELETE FROM indicacao WHERE instrucao_id IN (SELECT id FROM instrucao WHERE sandbox_id = :sb)",
    "DELETE FROM instrucao WHERE sandbox_id = :sb",
    "DELETE FROM alerta_prova_de_vida WHERE sandbox_id = :sb",
    "DELETE FROM posicao WHERE sandbox_id = :sb",
    "DELETE FROM regra_jurisdicao WHERE sandbox_id = :sb",
    "DELETE FROM documento_indicado WHERE sandbox_id = :sb",
    "DELETE FROM cpf_titular WHERE sandbox_id = :sb",
    "DELETE FROM convite_portal WHERE sandbox_id = :sb",
    "DELETE FROM pessoa WHERE sandbox_id = :sb",
    "DELETE FROM auditoria WHERE sandbox_id = :sb",
    "DELETE FROM sandbox WHERE id = :sb",
]


def limite_por_hora() -> int:
    return int(os.getenv("SANDBOX_LIMITE_POR_HORA", "20"))


def ttl_horas() -> float:
    return float(os.getenv("SANDBOX_TTL_HORAS", "24"))


def hash_origem(ip: str | None) -> str:
    sal = os.getenv("SANDBOX_SAL") or _SAL_PROCESSO
    return hashlib.sha256(f"{sal}:{ip or 'desconhecido'}".encode()).hexdigest()


def ip_da_requisicao(cabecalhos, cliente_host: str | None) -> str | None:
    """Atrás do proxy do Render, o IP visto pelo proxy é o ÚLTIMO item de X-Forwarded-For
    (os anteriores podem ter sido escritos pelo próprio visitante, então não confiamos neles)."""
    xff = cabecalhos.get("x-forwarded-for")
    if xff:
        return xff.split(",")[-1].strip()
    return cliente_host


def conferir_limite(sessao: Session, origem: str) -> None:
    limite = limite_por_hora()
    desde = agora_real() - timedelta(hours=1)
    n = sessao.scalar(select(func.count()).select_from(Sandbox).where(
        Sandbox.origem_hash == origem, Sandbox.criado_em >= desde)) or 0
    if n >= limite:
        raise LimiteExcedido(
            f"Você já criou {n} demos na última hora (limite {limite}). Use uma das que já tem "
            "(guarde o X-Sandbox) ou tente de novo mais tarde.", limite_por_hora=limite)


def expira_em(criado_em) -> datetime:
    """Quando o sandbox deixa de valer: criação + SANDBOX_TTL_HORAS, no relógio REAL (adiantar o relógio da
    demo para pular prazos não encurta a vida do sandbox). É o mesmo critério da limpeza."""
    return utc(criado_em) + timedelta(hours=ttl_horas())


def conferir_ativo(sessao: Session, sandbox_id: str) -> Sandbox:
    """Toda rota com X-Sandbox passa por aqui antes de fazer qualquer coisa.
    Sandbox vencido ou desconhecido -> 410 sandbox_expirado, e nada é executado nem gravado na trilha."""
    sb = sessao.get(Sandbox, sandbox_id) if sandbox_id else None
    if sb is None:
        raise SandboxExpirado(
            "Este sandbox de demonstração não existe mais (expirou, foi limpo ou a demo reiniciou). "
            "Crie outro em POST /api/demo/sandbox; nada foi executado.", motivo="nao_encontrado", expirou_em=None)
    fim = expira_em(sb.criado_em)
    if agora_real() >= fim:
        raise SandboxExpirado(
            f"Este sandbox de demonstração expirou (cada um vale {ttl_horas():g} h). Crie outro em "
            "POST /api/demo/sandbox; nada foi executado.", motivo="expirado", expirou_em=fim.isoformat())
    return sb


def limpar_antigos(sessao: Session, horas: float | None = None) -> int:
    """Apaga sandboxes com mais de `horas` (padrão SANDBOX_TTL_HORAS). Devolve quantos saíram."""
    limite = agora_real() - timedelta(hours=ttl_horas() if horas is None else horas)
    antigos = list(sessao.scalars(select(Sandbox.id).where(Sandbox.criado_em < limite)))
    for sb in antigos:
        sessao.execute(text("INSERT OR IGNORE INTO limpeza_autorizada (sandbox_id) VALUES (:sb)"), {"sb": sb})
        for sql in _LIMPEZA:
            sessao.execute(text(sql), {"sb": sb})
        sessao.execute(text("DELETE FROM limpeza_autorizada WHERE sandbox_id = :sb"), {"sb": sb})
    if antigos:
        log.info("limpeza de sandboxes: %d removido(s) com mais de %s h", len(antigos), ttl_horas())
    return len(antigos)
