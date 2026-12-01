"""Âncora da trilha na rede de TESTE Sepolia (opcional).

Publica o último hash da trilha de um sandbox chamando `AncoraAuditoria.ancorar(bytes32, string)`
(contrato em `contracts/`). Só liga se as TRÊS variáveis existirem:

    SEPOLIA_RPC_URL     URL de um nó RPC da Sepolia (ex.: de um provedor gratuito)
    ANCORA_PRIVATE_KEY  chave da conta que implantou o contrato (só com ETH de teste!)
    ANCORA_CONTRATO     endereço do AncoraAuditoria implantado

Sem elas, tudo responde "âncora desativada" e nada quebra. A chave nunca é registrada,
devolvida nem logada. Por segurança, só assina transação se o nó disser que é a Sepolia
(chainId 11155111): nunca uma rede principal.

Dependência opcional: `pip install -r requirements-ancora.txt` (eth-account, MIT).
O RPC é feito com a biblioteca padrão (urllib).
"""
from __future__ import annotations

import json
import os
import urllib.request

from app.dominio.erros import ErroDominio, RegraViolada

SEPOLIA_CHAIN_ID = 11155111
VARIAVEIS = ("SEPOLIA_RPC_URL", "ANCORA_PRIVATE_KEY", "ANCORA_CONTRATO")
# keccak256("ancorar(bytes32,string)")[:4]  — conferido em teste contra o keccak do eth-utils
SELETOR_ANCORAR = bytes.fromhex("11a5880a")


class ServicoExterno(ErroDominio):
    status = 502
    codigo = "servico_externo_indisponivel"


def faltando() -> list[str]:
    return [v for v in VARIAVEIS if not os.getenv(v, "").strip()]


def _eth_account_instalado() -> bool:
    try:
        import eth_account  # noqa: F401
        return True
    except ImportError:
        return False


def status() -> dict:
    falta = faltando()
    if falta:
        return {"ativa": False, "rede": "sepolia", "contrato": None, "faltando": falta,
                "mensagem": "Âncora desativada: configure " + ", ".join(falta) + " no servidor para publicar "
                            "o hash da trilha na rede de teste Sepolia. O resto do sistema funciona normalmente."}
    if not _eth_account_instalado():
        return {"ativa": False, "rede": "sepolia", "contrato": os.getenv("ANCORA_CONTRATO"), "faltando": [],
                "mensagem": "Âncora desativada: instale backend/requirements-ancora.txt (eth-account)."}
    return {"ativa": True, "rede": "sepolia", "contrato": os.getenv("ANCORA_CONTRATO"), "faltando": [],
            "mensagem": "Âncora ativa na rede de teste Sepolia."}


# ------------------------------------------------------------------ ABI (pura, sem dependências)
def codificar_ancorar(hash32: bytes, sandbox: str) -> bytes:
    """calldata de ancorar(bytes32 hash, string sandbox), na codificação ABI do Solidity."""
    if len(hash32) != 32:
        raise RegraViolada("O hash ancorado precisa ter 32 bytes.")
    texto = sandbox.encode("utf-8")
    preenchido = texto + b"\x00" * ((32 - len(texto) % 32) % 32)
    return (SELETOR_ANCORAR + hash32 + (64).to_bytes(32, "big")
            + len(texto).to_bytes(32, "big") + preenchido)


# ------------------------------------------------------------------ RPC
def _rpc(metodo: str, params: list):
    """Uma chamada JSON-RPC ao nó da Sepolia (substituída nos testes)."""
    corpo = json.dumps({"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params}).encode()
    req = urllib.request.Request(os.environ["SEPOLIA_RPC_URL"], data=corpo,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310 (URL vem da configuração)
            dados = json.loads(resp.read())
    except Exception as e:  # rede, DNS, TLS, timeout
        raise ServicoExterno(f"O nó da Sepolia não respondeu ({type(e).__name__}). Tente de novo.") from e
    if "error" in dados:
        raise ServicoExterno(f"O nó da Sepolia recusou '{metodo}': {dados['error'].get('message', 'erro')}.")
    return dados["result"]


def publicar(sandbox: str, hash_hex: str) -> dict:
    """Assina e envia ancorar(hash, sandbox). Devolve o hash da transação (sem esperar a mineração)."""
    st = status()
    if not st["ativa"]:
        raise RegraViolada(st["mensagem"], regra="ancora_desativada")
    from eth_account import Account
    from eth_utils import to_checksum_address

    chain_id = int(_rpc("eth_chainId", []), 16)
    if chain_id != SEPOLIA_CHAIN_ID:
        raise RegraViolada(f"O nó configurado é da rede {chain_id}, não da Sepolia ({SEPOLIA_CHAIN_ID}). "
                           "Por segurança, a âncora só publica em rede de teste.", regra="so_rede_de_teste")
    conta = Account.from_key(os.environ["ANCORA_PRIVATE_KEY"].strip())
    contrato = to_checksum_address(os.environ["ANCORA_CONTRATO"].strip())
    dados = codificar_ancorar(bytes.fromhex(hash_hex.removeprefix("0x")), sandbox)
    nonce = int(_rpc("eth_getTransactionCount", [conta.address, "pending"]), 16)
    gorjeta = int(_rpc("eth_maxPriorityFeePerGas", []), 16)
    base = int(_rpc("eth_getBlockByNumber", ["latest", False])["baseFeePerGas"], 16)
    gas = int(_rpc("eth_estimateGas", [{"from": conta.address, "to": contrato, "data": "0x" + dados.hex()}]), 16)
    tx = {"type": 2, "chainId": chain_id, "nonce": nonce, "to": contrato, "value": 0, "data": dados,
          "gas": gas * 12 // 10, "maxPriorityFeePerGas": gorjeta, "maxFeePerGas": 2 * base + gorjeta}
    bruto = conta.sign_transaction(tx).raw_transaction
    tx_hash = _rpc("eth_sendRawTransaction", ["0x" + bruto.hex()])
    return {"tx": tx_hash, "rede": "sepolia", "contrato": contrato, "hash_ancorado": "0x" + hash_hex.removeprefix("0x"),
            "explorador": f"https://sepolia.etherscan.io/tx/{tx_hash}"}
