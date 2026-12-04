"""Âncora da trilha na rede de TESTE Sepolia (opcional).

Publica o último hash da trilha de um sandbox chamando `AncoraAuditoria.ancorar(bytes32, string)`
(contrato em `contracts/`). Só liga se as TRÊS variáveis existirem:

    SEPOLIA_RPC_URL     URL de um nó RPC da Sepolia (ex.: de um provedor gratuito)
    ANCORA_PRIVATE_KEY  chave da conta que implantou o contrato (só com ETH de teste!)
    ANCORA_CONTRATO     endereço do AncoraAuditoria implantado

Sem elas, tudo responde "âncora desativada" e nada quebra. A chave nunca é registrada,
devolvida nem logada. Por segurança, só assina transação se o nó disser que é a Sepolia
(chainId 11155111): nunca uma rede principal.

Ancoragem AUTOMÁTICA (ligada por padrão quando as três variáveis existem):
depois de cada execução de quinhão, o servidor publica o hash da trilha daquele sandbox
em SEGUNDO PLANO. A resposta da execução não espera a rede e não muda de formato; se a rede
falhar, a execução continua valendo e só a âncora não acontece. Quando a transação é
confirmada, a trilha ganha o evento `ancorar_trilha` (papel "sistema") com o link do Etherscan.

    ANCORA_AUTOMATICA            "0" desliga (padrão "1")
    ANCORA_AUTO_MAX_POR_SANDBOX  quantas ancoragens automáticas por sandbox (padrão 3)
    ANCORA_AUTO_MAX_POR_HORA     teto global por hora, protege o ETH de teste (padrão 20)
    ANCORA_ESPERA_CONFIRMACAO_S  quanto esperar a confirmação na rede (padrão 60 s)

Dependência opcional: `pip install -r requirements-ancora.txt` (eth-account, MIT).
O RPC é feito com a biblioteca padrão (urllib).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import urllib.request
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor, wait
from datetime import datetime, timezone

from app.dominio.erros import ErroDominio, RegraViolada

SEPOLIA_CHAIN_ID = 11155111
VARIAVEIS = ("SEPOLIA_RPC_URL", "ANCORA_PRIVATE_KEY", "ANCORA_CONTRATO")
# keccak256("ancorar(bytes32,string)")[:4]  — conferido em teste contra o keccak do eth-utils
SELETOR_ANCORAR = bytes.fromhex("11a5880a")
EXPLORADOR_TX = "https://sepolia.etherscan.io/tx/"
TIMEOUT_RPC_S = 10

log = logging.getLogger("cartorio.ancora")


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


def _inteiro(nome: str, padrao: int) -> int:
    try:
        return max(0, int(os.getenv(nome, "").strip() or padrao))
    except ValueError:
        return padrao


def _decimal(nome: str, padrao: float) -> float:
    try:
        return max(0.0, float(os.getenv(nome, "").strip() or padrao))
    except ValueError:
        return padrao


def automatica_ligada() -> bool:
    """A chave da ancoragem automática (a âncora em si ainda precisa estar ativa)."""
    return os.getenv("ANCORA_AUTOMATICA", "1").strip().lower() not in {"0", "false", "nao", "não", "off", "no"}


def _info_automatica(ativa: bool) -> dict:
    return {"ligada": ativa and automatica_ligada(),
            "max_por_sandbox": _inteiro("ANCORA_AUTO_MAX_POR_SANDBOX", 3),
            "max_por_hora": _inteiro("ANCORA_AUTO_MAX_POR_HORA", 20),
            "ultima_falha": _ultima_falha}


def status() -> dict:
    falta = faltando()
    if falta:
        return {"ativa": False, "rede": "sepolia", "contrato": None, "faltando": falta,
                "mensagem": "Âncora desativada: configure " + ", ".join(falta) + " no servidor para publicar "
                            "o hash da trilha na rede de teste Sepolia. O resto do sistema funciona normalmente.",
                "automatica": _info_automatica(False)}
    if not _eth_account_instalado():
        return {"ativa": False, "rede": "sepolia", "contrato": os.getenv("ANCORA_CONTRATO"), "faltando": [],
                "mensagem": "Âncora desativada: instale requirements-ancora.txt (eth-account).",
                "automatica": _info_automatica(False)}
    return {"ativa": True, "rede": "sepolia", "contrato": os.getenv("ANCORA_CONTRATO"), "faltando": [],
            "mensagem": "Âncora ativa na rede de teste Sepolia.", "automatica": _info_automatica(True)}


def rotulo_publico(sandbox_id: str) -> str:
    """O que vai para a rede no lugar do id do sandbox. O id é o que dá acesso ao sandbox (X-Sandbox):
    publicá-lo numa rede pública deixaria qualquer um agir no sandbox de outra pessoa. O rótulo é um
    hash do id (irreversível: o id é um UUID aleatório) e aparece na trilha para quem quiser conferir."""
    return "sb-" + hashlib.sha256(f"meu-cartorio:{sandbox_id}".encode()).hexdigest()[:24]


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
        with urllib.request.urlopen(req, timeout=TIMEOUT_RPC_S) as resp:  # noqa: S310 (URL vem da configuração)
            dados = json.loads(resp.read())
    except Exception as e:  # rede, DNS, TLS, timeout
        raise ServicoExterno(f"O nó da Sepolia não respondeu ({type(e).__name__}). Tente de novo.") from e
    if "error" in dados:
        raise ServicoExterno(f"O nó da Sepolia recusou '{metodo}': {dados['error'].get('message', 'erro')}.")
    return dados["result"]


# Uma transação por vez por conta: o nonce é lido e usado dentro da trava. O último nonce usado fica
# guardado para o caso de o nó (atrás de um balanceador) ainda não enxergar a transação anterior.
_trava_envio = threading.Lock()
_ultimo_nonce: dict[str, int] = {}
_ERROS_DE_NONCE = ("nonce too low", "replacement transaction underpriced", "already known")


def publicar(sandbox: str, hash_hex: str) -> dict:
    """Assina e envia ancorar(hash, rótulo público do sandbox). Devolve o hash da transação (sem esperar a
    mineração). O id do sandbox nunca vai para a rede: só o rótulo (ver `rotulo_publico`)."""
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
    rotulo = rotulo_publico(sandbox)
    dados = codificar_ancorar(bytes.fromhex(hash_hex.removeprefix("0x")), rotulo)
    gas = int(_rpc("eth_estimateGas", [{"from": conta.address, "to": contrato, "data": "0x" + dados.hex()}]), 16)
    gorjeta = int(_rpc("eth_maxPriorityFeePerGas", []), 16)
    base = int(_rpc("eth_getBlockByNumber", ["latest", False])["baseFeePerGas"], 16)

    def assinar(nonce: int):
        tx = {"type": 2, "chainId": chain_id, "nonce": nonce, "to": contrato, "value": 0, "data": dados,
              "gas": gas * 12 // 10, "maxPriorityFeePerGas": gorjeta, "maxFeePerGas": 2 * base + gorjeta}
        return conta.sign_transaction(tx)

    with _trava_envio:
        pendente = int(_rpc("eth_getTransactionCount", [conta.address, "pending"]), 16)
        nonce = max(pendente, _ultimo_nonce.get(conta.address, -1) + 1)
        assinada = assinar(nonce)
        try:
            tx_hash = _rpc("eth_sendRawTransaction", ["0x" + assinada.raw_transaction.hex()])
        except ServicoExterno as erro:
            texto = erro.mensagem.lower()
            if "already known" in texto:          # o nó já tinha esta mesma transação: ela foi enviada
                tx_hash = "0x" + bytes(assinada.hash).hex()
            elif any(e in texto for e in _ERROS_DE_NONCE):
                nonce += 1                        # outra transação ocupou o nonce: tenta o próximo, uma vez
                assinada = assinar(nonce)
                tx_hash = _rpc("eth_sendRawTransaction", ["0x" + assinada.raw_transaction.hex()])
            else:
                raise
        _ultimo_nonce[conta.address] = nonce
    tx_hash = tx_hash if tx_hash.startswith("0x") else "0x" + tx_hash
    return {"tx": tx_hash, "rede": "sepolia", "contrato": contrato, "hash_ancorado": "0x" + hash_hex.removeprefix("0x"),
            "rotulo_publico": rotulo, "explorador": EXPLORADOR_TX + tx_hash}


def aguardar_confirmacao(tx_hash: str) -> dict:
    """Espera o recibo da transação por até ANCORA_ESPERA_CONFIRMACAO_S. Falha de rede aqui vira 'pendente'."""
    limite = time.monotonic() + _decimal("ANCORA_ESPERA_CONFIRMACAO_S", 60)
    intervalo = _decimal("ANCORA_INTERVALO_CONFIRMACAO_S", 3)
    while True:
        try:
            recibo = _rpc("eth_getTransactionReceipt", [tx_hash])
        except ServicoExterno:
            recibo = None
        if recibo:
            ok = int(str(recibo.get("status", "0x0")), 16) == 1
            return {"confirmacao_rede": "confirmada" if ok else "revertida",
                    "bloco": int(str(recibo.get("blockNumber", "0x0")), 16)}
        if time.monotonic() >= limite:
            return {"confirmacao_rede": "pendente"}
        time.sleep(intervalo)


# ------------------------------------------------------------------ ancoragem automática (segundo plano)
_executor: ThreadPoolExecutor | None = None
_trava_fila = threading.Lock()
_futuros: list[Future] = []
_janela_hora: deque[float] = deque()
_ultima_falha: dict | None = None


def _registrar_falha(sandbox_id: str, motivo: str) -> None:
    global _ultima_falha
    _ultima_falha = {"instante": datetime.now(timezone.utc).isoformat(), "sandbox": sandbox_id[:8], "motivo": motivo}
    log.warning("Ancoragem automática não feita (sandbox %s): %s", sandbox_id[:8], motivo)


def agendar_automatica(fabrica, sandbox_id: str, *, execucao_id: int, quinhao_id: int | None = None) -> Future | None:
    """Põe na fila a ancoragem da trilha deste sandbox. Não bloqueia e nunca levanta erro."""
    try:
        if not automatica_ligada() or not status()["ativa"]:
            return None
        global _executor
        with _trava_fila:
            if _executor is None:
                _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ancora")
            futuro = _executor.submit(_ancorar_automatica, fabrica, sandbox_id, execucao_id, quinhao_id)
            _futuros[:] = [f for f in _futuros if not f.done()] + [futuro]
        return futuro
    except Exception as e:  # pragma: no cover - a âncora nunca derruba a execução
        _registrar_falha(sandbox_id, f"não entrou na fila ({type(e).__name__})")
        return None


def esperar_automaticas(timeout: float = 30) -> None:
    """Espera a fila esvaziar (usado nos testes e no roteiro de verificação)."""
    with _trava_fila:
        pendentes = list(_futuros)
    wait(pendentes, timeout=timeout)


def _reservar_vaga_da_hora() -> bool:
    teto = _inteiro("ANCORA_AUTO_MAX_POR_HORA", 20)
    agora_m = time.monotonic()
    with _trava_fila:
        while _janela_hora and agora_m - _janela_hora[0] > 3600:
            _janela_hora.popleft()
        if len(_janela_hora) >= teto:
            return False
        _janela_hora.append(agora_m)
        return True


def _ancorar_automatica(fabrica, sandbox_id: str, execucao_id: int, quinhao_id: int | None) -> dict:
    try:
        return _ancorar_automatica_(fabrica, sandbox_id, execucao_id, quinhao_id)
    except ErroDominio as e:
        _registrar_falha(sandbox_id, e.mensagem)
        return {"ancorado": False, "motivo": e.mensagem}
    except Exception as e:  # nunca derruba o servidor: só fica registrado
        _registrar_falha(sandbox_id, f"erro inesperado ({type(e).__name__})")
        return {"ancorado": False, "motivo": type(e).__name__}


def _ancorar_automatica_(fabrica, sandbox_id: str, execucao_id: int, quinhao_id: int | None) -> dict:
    from sqlalchemy import select

    from app.db import transacao
    from app.models import Auditoria, Sandbox
    from app.servicos import auditoria

    # 1) Confere tudo no banco (rápido) e solta o banco antes de falar com a rede.
    with transacao(fabrica) as s:
        if s.get(Sandbox, sandbox_id) is None:
            return {"ancorado": False, "motivo": "sandbox_inexistente"}
        feitas = s.scalars(select(Auditoria.detalhe).where(
            Auditoria.sandbox_id == sandbox_id, Auditoria.acao == "ancorar_trilha",
            Auditoria.papel == "sistema")).all()
        if any((d or {}).get("execucao_id") == execucao_id for d in feitas):
            return {"ancorado": False, "motivo": "ja_ancorada"}
        if len(feitas) >= _inteiro("ANCORA_AUTO_MAX_POR_SANDBOX", 3):
            return {"ancorado": False, "motivo": "limite_por_sandbox"}
        cadeia = auditoria.verificar(s, sandbox_id)
    if not cadeia["integra"]:
        _registrar_falha(sandbox_id, "trilha adulterada: o hash não foi ancorado")
        return {"ancorado": False, "motivo": "trilha_adulterada"}
    if not _reservar_vaga_da_hora():
        _registrar_falha(sandbox_id, "teto de ancoragens automáticas por hora atingido")
        return {"ancorado": False, "motivo": "limite_por_hora"}

    # 2) Rede: envia e espera a confirmação, sem segurar o banco.
    res = publicar(sandbox_id, cadeia["ultimo_hash"])
    conf = aguardar_confirmacao(res["tx"])
    if conf["confirmacao_rede"] == "revertida":
        _registrar_falha(sandbox_id, f"a rede reverteu a transação {res['tx']}")
        return {"ancorado": False, "motivo": "revertida", "tx": res["tx"]}

    # 3) Registra na trilha (o hash ancorado cobre a trilha até o evento anterior a este registro).
    with transacao(fabrica) as s:
        if s.get(Sandbox, sandbox_id) is None:
            return {"ancorado": False, "motivo": "sandbox_inexistente", "tx": res["tx"]}
        auditoria.registrar(
            s, sandbox_id, objeto=f"sepolia_tx:{res['tx']}", acao="ancorar_trilha", papel="sistema",
            detalhe={"tx": res["tx"], "hash_ancorado": res["hash_ancorado"], "eventos_cobertos": cadeia["eventos"],
                     "rede": "sepolia", "contrato": res["contrato"], "explorador": res["explorador"],
                     "rotulo_publico": res["rotulo_publico"], "automatica": True,
                     "execucao_id": execucao_id, "quinhao_id": quinhao_id, **conf})
    log.info("Trilha do sandbox %s ancorada na Sepolia: %s", sandbox_id[:8], res["explorador"])
    return {"ancorado": True, **res, **conf}
