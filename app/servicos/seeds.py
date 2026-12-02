"""Cria um sandbox com as duas famílias FICTÍCIAS, a equipe e as regras A e B.

Todas as datas relativas (aplicação, idade do Luca) são calculadas a partir de
"hoje", para a demo contar a mesma história em qualquer dia.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import Pessoa, Posicao, Sandbox
from app.motor import regras as motor_regras
from app.servicos import auditoria, documentos, mercado
from app.servicos.cartorio import publicar_instrucao
from app.servicos.relogio import agora_real


def _menos_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.year * 12 + d.month - 1 - meses, 12)
    return date(ano, mes + 1, min(d.day, 28))


# chave, nome, jurisdição, nascimento, tipo
PESSOAS = [
    # Família Almeida — titular em A, filha em B
    ("antonio", "António Almeida", "A", date(1958, 3, 12), "cliente"),
    ("marta", "Marta Almeida", "A", date(1961, 7, 4), "cliente"),
    ("sofia", "Sofia Almeida", "B", date(1992, 5, 20), "cliente"),
    ("pedro", "Pedro Almeida", "A", date(1996, 8, 2), "cliente"),
    ("helena", "Helena Almeida", "A", date(1955, 1, 30), "cliente"),
    ("rui", "Rui Costa", "A", date(1970, 11, 11), "cliente"),
    ("joana", "Joana Prates", "A", date(1966, 2, 14), "cliente"),
    ("beatriz", "Beatriz Lemos", "A", date(1980, 6, 6), "cliente"),
    # Família Moretti — titular em B, filho menor em A
    ("giulia", "Giulia Moretti", "B", date(1974, 9, 1), "cliente"),
    ("luca", "Luca Moretti", "A", None, "cliente"),          # 16 anos, calculado
    ("marco", "Marco Bellini", "A", date(1972, 4, 18), "cliente"),
    ("chiara", "Chiara Moretti", "B", date(1978, 12, 3), "cliente"),
    ("paolo", "Paolo Moretti", "B", date(1969, 10, 21), "cliente"),
    ("elena", "Elena Ricci", "B", date(1975, 3, 9), "cliente"),
    ("bianchi", "Dr. Bianchi", "B", date(1960, 8, 15), "cliente"),
    # Mercado secundário (ponte com o D-9): quem compra
    ("ines", "Inês Duarte (investidora)", "A", date(1985, 2, 10), "cliente"),         # carteira aprovada
    ("otto", "Otto Brandt (sem cadastro)", "B", date(1979, 7, 7), "cliente"),          # carteira NÃO aprovada
    # Equipe da estrutura
    ("carlos", "Carlos Lima (assessor)", "A", None, "assessor"),
    ("ana", "Ana Souza (analista)", "A", None, "analista"),
    ("bruno", "Bruno Reis (analista)", "A", None, "analista"),
    ("eduardo", "Eduardo Nunes (executor)", "A", None, "executor"),
    ("auditoria", "Auditoria interna", "A", None, "auditor"),
]


def criar_sandbox(sessao: Session, sandbox_id: str | None = None, origem_hash: str | None = None) -> str:
    sb = sandbox_id or str(uuid.uuid4())
    agora = agora_real()
    hoje = agora.date()
    sessao.add(Sandbox(id=sb, criado_em=agora, deslocamento_segundos=0, origem_hash=origem_hash))
    sessao.flush()

    for regra in motor_regras.regras_padrao():
        motor_regras.salvar(sessao, sb, regra)

    p: dict[str, Pessoa] = {}
    for chave, nome, jur, nasc, tipo in PESSOAS:
        if chave == "luca":
            nasc = date(hoje.year - 16, 1, 15) if (hoje.month, hoje.day) >= (1, 15) else date(hoje.year - 17, 1, 15)
        p[chave] = Pessoa(sandbox_id=sb, chave=chave, nome=nome, jurisdicao=jur, data_nascimento=nasc, tipo=tipo,
                          email=f"{chave}@exemplo.ficticio", telefone="+00 0000-0000")
        sessao.add(p[chave])
    sessao.flush()

    sessao.add(Posicao(sandbox_id=sb, titular_id=p["antonio"].id, cotas=5000,
                       data_aplicacao=_menos_meses(hoje, 9), ultimo_acesso=agora - timedelta(days=95)))
    sessao.add(Posicao(sandbox_id=sb, titular_id=p["giulia"].id, cotas=2000,
                       data_aplicacao=_menos_meses(hoje, 20), ultimo_acesso=agora - timedelta(days=2)))
    sessao.flush()

    def quando(d: date) -> datetime:
        return datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc)

    # Almeida: v1 Marta 100% -> v2 revoga Marta -> v3 muda % e troca guardiã
    publicar_instrucao(sessao, sb, p["antonio"], [{"beneficiario": "marta", "percentual": 100}],
                       ["helena", "rui", "joana"], "Primeira indicação", instante=quando(_menos_meses(hoje, 9)))
    publicar_instrucao(sessao, sb, p["antonio"],
                       [{"beneficiario": "sofia", "percentual": 50}, {"beneficiario": "pedro", "percentual": 50}],
                       ["helena", "rui", "joana"], "Revoga a indicação de Marta", instante=quando(_menos_meses(hoje, 6)))
    publicar_instrucao(sessao, sb, p["antonio"],
                       [{"beneficiario": "sofia", "percentual": 60,
                         "observacao": "Filha, guardei isto para o seu projeto da escola de música. "
                                       "O Carlos sabe de tudo e pode te ajudar. Com amor, pai. (FICTÍCIO)",
                         "canais": ["whatsapp", "email"]},
                        {"beneficiario": "pedro", "percentual": 40,
                         "observacao": "Pedro, cuide da parte burocrática com calma e apoie a sua irmã. (FICTÍCIO)"}],
                       ["helena", "rui", "beatriz"], "Novos percentuais; Joana substituída por Beatriz",
                       instante=quando(_menos_meses(hoje, 3)))

    # Moretti: v1 Chiara 100% -> v2 Luca 70% (menor, representante Marco) + Chiara 30%
    publicar_instrucao(sessao, sb, p["giulia"], [{"beneficiario": "chiara", "percentual": 100}],
                       ["paolo", "elena", "bianchi"], "Primeira indicação", instante=quando(_menos_meses(hoje, 18)))
    publicar_instrucao(sessao, sb, p["giulia"],
                       [{"beneficiario": "luca", "percentual": 70, "representante": "marco",
                         "observacao": "Para os estudos do Luca. Marco, administre até ele fazer 18 anos. (FICTÍCIO)",
                         "canais": ["email", "sms", "whatsapp"]},
                        {"beneficiario": "chiara", "percentual": 30}],
                       ["paolo", "elena", "bianchi"], "Inclui o filho Luca", instante=quando(_menos_meses(hoje, 8)))

    # Carteiras do mercado secundário: titulares e investidora aprovados; beneficiários entram na lista
    # quando o cartório verifica a identidade deles; o Otto nunca fez cadastro.
    mercado.semear(sessao, sb, p, {
        "antonio": (5000, _menos_meses(hoje, 9)),
        "giulia": (2000, _menos_meses(hoje, 20)),
        "ines": (2000, _menos_meses(hoje, 30)),
    })

    auditoria.registrar(sessao, sb, objeto=f"sandbox:{sb[:8]}", acao="criar_sandbox", papel="sistema",
                        detalhe={"familias": ["almeida", "moretti"], "dados": "FICTICIOS"})
    return sb


# ------------------------------------------------------------------ biblioteca de documentos FICTÍCIOS
def biblioteca(chave: str) -> list[dict]:
    """Documentos que cada persona "tem na gaveta" para usar na demo."""
    e = documentos.emitir
    docs: dict[str, list[dict]] = {
        "pedro": [
            e("atestado_obito", "registro-civil-A", "antonio", {"local": "Aurora", "ficticio": "sim"}),
            documentos.adulterar(e("atestado_obito", "registro-civil-A", "antonio", {"local": "Aurora"}),
                                 local="Aurora (data alterada)"),
            e("declaracao_testemunhas", "cartorio-C", "antonio", {"testemunhas": 2}),
            e("identidade", "identidade-A", "pedro"),
            e("vinculo", "registro-civil-A", "pedro", {"relacao": "filho"}),
        ],
        "carlos": [
            e("atestado_obito", "registro-civil-A", "antonio", {"local": "Aurora"}),
            e("atestado_obito", "registro-civil-B", "giulia", {"local": "Bruma"}),
            e("certidao_registro_apostilada", "registro-civil-B", "giulia", {"apostila": "AP-0001"}),
            # Exemplo adicional para completar um comunicado Almeida em Bruma.
            e("certidao_registro_apostilada", "registro-civil-B", "antonio", {"apostila": "AP-0002", "ficticio": "sim"}),
        ],
        "paolo": [
            e("atestado_obito", "registro-civil-B", "giulia", {"local": "Bruma"}),
            e("certidao_registro_apostilada", "registro-civil-B", "giulia", {"apostila": "AP-0001"}),
        ],
        "sofia": [
            e("identidade", "identidade-B", "sofia"),
            e("vinculo", "registro-civil-B", "sofia", {"relacao": "filha"}),
            e("residencia_fiscal", "fisco-B", "sofia", {"ano": 2026}),
        ],
        "chiara": [
            e("identidade", "identidade-B", "chiara"),
            e("vinculo", "registro-civil-B", "chiara", {"relacao": "irmã"}),
            e("residencia_fiscal", "fisco-B", "chiara", {"ano": 2026}),
        ],
        "marco": [
            e("identidade", "identidade-A", "marco"),
            e("vinculo", "registro-civil-A", "luca", {"relacao": "filho"}),
            e("representante_legal", "tribunal-A", "luca", {"representante": "marco"}),
        ],
    }
    return docs.get(chave, [])


def documento(chave: str, tipo: str, adulterado: bool = False) -> dict:
    for d in biblioteca(chave):
        if d["tipo"] == tipo and documentos.verificar(d) != adulterado:
            return d
    raise KeyError(f"{chave} não tem {tipo}{' adulterado' if adulterado else ''}")
