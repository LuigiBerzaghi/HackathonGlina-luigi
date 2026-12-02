"""A ÚNICA porta de mudança de estado do sistema.

transicionar() confere se a transição existe na máquina, troca o estado e grava
o evento de auditoria na MESMA transação. Se a auditoria falhar, a mudança
também é desfeita. Permissões e condições de negócio são checadas pelos
serviços ANTES de chamar esta função.
"""
from __future__ import annotations

from app.dominio import estados
from app.dominio.erros import TransicaoInvalida
from app.models import Caso, Instrucao, Quinhao
from app.servicos import auditoria

_MAQUINA_DE = {Instrucao: "instrucao", Caso: "caso", Quinhao: "quinhao"}


def _caso_id(obj) -> int | None:
    if isinstance(obj, Caso):
        return obj.id
    if isinstance(obj, Quinhao):
        return obj.caso_id
    return None


def transicionar(
    sessao,
    obj,
    acao: str,
    para: str,
    *,
    papel: str,
    ator_id: int | None = None,
    versoes_regras: dict | None = None,
    detalhe: dict | None = None,
    instante=None,
) -> None:
    maquina = _MAQUINA_DE[type(obj)]
    permitidos = estados.destinos(maquina, obj.estado, acao)
    if para not in permitidos:
        raise TransicaoInvalida(
            f"Não é possível '{acao}' quando o {maquina} está em {obj.estado}.",
            maquina=maquina,
            estado=obj.estado,
            acao=acao,
        )
    anterior = obj.estado
    obj.estado = para
    sessao.flush()
    auditoria.registrar(
        sessao,
        obj.sandbox_id,
        objeto=f"{maquina}:{obj.id}",
        acao=acao,
        papel=papel,
        ator_id=ator_id,
        caso_id=_caso_id(obj),
        estado_anterior=anterior,
        estado_novo=para,
        versoes_regras=versoes_regras,
        detalhe=detalhe,
        instante=instante,
    )
