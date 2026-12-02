"""Documentos FICTÍCIOS assinados por emissores FICTÍCIOS (Ed25519).

Inspirado no modelo emissor -> titular -> verificador das Credenciais
Verificáveis do W3C. A assinatura prova AUTENTICIDADE (o documento veio do
emissor e não foi alterado). Ela NÃO prova o direito à herança nem diz qual
regra vale — isso é o motor de jurisdições e, em disputa, uma pessoa.
"""
from __future__ import annotations

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

EMISSORES = {
    "registro-civil-A": "A",
    "registro-civil-B": "B",
    "registro-civil-C": "C",
    "identidade-A": "A",
    "identidade-B": "B",
    "identidade-C": "C",
    "fisco-B": "B",
    "cartorio-C": "C",
    "tribunal-A": "A",
}


def _chave(emissor: str) -> Ed25519PrivateKey:
    # Chave determinística e pública por construção: é uma DEMO, não um segredo.
    semente = hashlib.sha256(f"emissor-ficticio:{emissor}".encode()).digest()
    return Ed25519PrivateKey.from_private_bytes(semente)


def _canonico(doc: dict) -> bytes:
    corpo = {k: v for k, v in doc.items() if k != "assinatura"}
    return json.dumps(corpo, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def emitir(tipo: str, emissor: str, sobre: str, dados: dict | None = None) -> dict:
    doc = {"tipo": tipo, "emissor": emissor, "sobre": sobre, "dados": dados or {}, "ficticio": True}
    doc["assinatura"] = base64.b64encode(_chave(emissor).sign(_canonico(doc))).decode()
    return doc


def verificar(doc: dict) -> bool:
    emissor = doc.get("emissor")
    if emissor not in EMISSORES or "assinatura" not in doc:
        return False
    try:
        _chave(emissor).public_key().verify(base64.b64decode(doc["assinatura"]), _canonico(doc))
        return True
    except (InvalidSignature, ValueError):
        return False


def hash_documento(doc: dict) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def adulterar(doc: dict, **mudancas) -> dict:
    """Para a demo: muda o conteúdo e mantém a assinatura antiga (que deixa de bater)."""
    falso = json.loads(json.dumps(doc))
    falso["dados"].update(mudancas)
    return falso
