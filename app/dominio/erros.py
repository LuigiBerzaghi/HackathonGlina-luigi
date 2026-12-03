"""Erros de domínio. Cada um carrega uma mensagem em português para o usuário."""
from __future__ import annotations


class ErroDominio(Exception):
    status = 400
    codigo = "erro_dominio"

    def __init__(self, mensagem: str, **contexto):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.contexto = contexto

    def como_dict(self) -> dict:
        return {"erro": self.codigo, "mensagem": self.mensagem, **self.contexto}


class TransicaoInvalida(ErroDominio):
    status = 409
    codigo = "transicao_invalida"


class PermissaoNegada(ErroDominio):
    status = 403
    codigo = "permissao_negada"


class RegraViolada(ErroDominio):
    status = 422
    codigo = "regra_violada"


class NaoEncontrado(ErroDominio):
    status = 404
    codigo = "nao_encontrado"


class JaExecutado(ErroDominio):
    status = 409
    codigo = "ja_executado"


class LimiteExcedido(ErroDominio):
    status = 429
    codigo = "limite_excedido"


class SandboxExpirado(ErroDominio):
    """O X-Sandbox não vale mais: passou do prazo (SANDBOX_TTL_HORAS) ou o servidor não o conhece (foi limpo,
    ou a demo reiniciou e o banco efêmero do Render começou do zero). Nada é executado: crie outro sandbox."""
    status = 410
    codigo = "sandbox_expirado"
