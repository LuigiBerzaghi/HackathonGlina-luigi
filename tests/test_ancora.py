"""Âncora opcional na Sepolia: desligada sem configuração; ligada, assina a chamada certa e só em rede de teste."""
import pytest

from app.main import criar_app
from app.servicos import ancora
from tests.cliente import TestClient

eth_account = pytest.importorskip("eth_account")
from eth_account import Account  # noqa: E402
from eth_account.typed_transactions import TypedTransaction  # noqa: E402
from eth_utils import keccak, to_checksum_address  # noqa: E402
from hexbytes import HexBytes  # noqa: E402


@pytest.fixture
def api(tmp_path, monkeypatch):
    for v in ancora.VARIAVEIS:
        monkeypatch.delenv(v, raising=False)
    cliente = TestClient(criar_app(f"sqlite:///{tmp_path / 'ancora.db'}"))
    sb = cliente.post("/api/demo/sandbox").json()["sandbox"]
    return cliente, sb, (lambda p=None: {"X-Sandbox": sb, **({"X-Persona": p} if p else {})})


class NoFalso:
    """Nó JSON-RPC de mentira: guarda o que recebeu e responde como a Sepolia."""

    def __init__(self, chain_id=ancora.SEPOLIA_CHAIN_ID, falhar=None):
        self.chain_id, self.falhar, self.enviadas = chain_id, falhar, []

    def __call__(self, metodo, params):
        if metodo == self.falhar:
            raise ancora.ServicoExterno("O nó da Sepolia não respondeu (timeout). Tente de novo.")
        if metodo == "eth_chainId":
            return hex(self.chain_id)
        if metodo == "eth_getTransactionCount":
            return "0x7"
        if metodo == "eth_maxPriorityFeePerGas":
            return hex(1_000_000_000)
        if metodo == "eth_getBlockByNumber":
            return {"baseFeePerGas": hex(3_000_000_000)}
        if metodo == "eth_estimateGas":
            return hex(30_000)
        if metodo == "eth_sendRawTransaction":
            self.enviadas.append(params[0])
            return "0x" + "ab" * 32
        raise AssertionError(metodo)


@pytest.fixture
def configurada(monkeypatch):
    conta = Account.create()
    contrato = to_checksum_address("0x" + "c0ffee".ljust(40, "0"))
    monkeypatch.setenv("SEPOLIA_RPC_URL", "https://rpc.sepolia.exemplo")
    monkeypatch.setenv("ANCORA_PRIVATE_KEY", conta.key.hex())
    monkeypatch.setenv("ANCORA_CONTRATO", contrato)
    no = NoFalso()
    monkeypatch.setattr(ancora, "_rpc", no)
    return conta, contrato, no


def test_sem_variaveis_responde_ancora_desativada_e_nada_quebra(api):
    cliente, sb, h = api
    st = cliente.get("/api/auditoria/ancora", headers=h()).json()
    assert st["ativa"] is False and st["faltando"] == list(ancora.VARIAVEIS) and st["ancoragens"] == []
    r = cliente.post("/api/auditoria/ancorar", headers=h("auditoria"))
    assert r.status_code == 200 and r.json()["ancorado"] is False and "desativada" in r.json()["mensagem"]
    assert all(e["acao"] != "ancorar_trilha" for e in cliente.get("/api/auditoria", headers=h("auditoria")).json())
    assert cliente.post("/api/auditoria/ancorar", headers=h("sofia")).status_code == 403


def test_seletor_e_codificacao_abi_conferem_com_o_eth_abi():
    from eth_abi import encode
    assert ancora.SELETOR_ANCORAR == keccak(text="ancorar(bytes32,string)")[:4]
    h, sb = bytes(range(32)), "3f2a9c1e-0000-4000-8000-000000000000"
    assert ancora.codificar_ancorar(h, sb) == ancora.SELETOR_ANCORAR + encode(["bytes32", "string"], [h, sb])


def test_publica_o_ultimo_hash_da_trilha_assinado_para_o_contrato(api, configurada):
    cliente, sb, h = api
    conta, contrato, no = configurada
    ultimo = cliente.get("/api/auditoria/verificar", headers=h()).json()["ultimo_hash"]
    r = cliente.post("/api/auditoria/ancorar", headers=h("auditoria"))
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["ancorado"] is True and corpo["hash_ancorado"] == "0x" + ultimo
    assert corpo["explorador"].startswith("https://sepolia.etherscan.io/tx/")
    bruto = bytes.fromhex(no.enviadas[0][2:])
    assert Account.recover_transaction(bruto) == conta.address
    tx = TypedTransaction.from_bytes(HexBytes(bruto)).as_dict()
    assert tx["chainId"] == ancora.SEPOLIA_CHAIN_ID and to_checksum_address(tx["to"]) == contrato
    assert tx["data"] == ancora.codificar_ancorar(bytes.fromhex(ultimo), ancora.rotulo_publico(sb)) and tx["value"] == 0
    # o id do sandbox (que dá acesso a ele) nunca vai para a rede pública: só o rótulo derivado
    assert sb.encode() not in bruto and corpo["rotulo_publico"] == ancora.rotulo_publico(sb)
    st = cliente.get("/api/auditoria/ancora", headers=h()).json()
    assert st["ativa"] is True and st["ancoragens"][0]["hash_ancorado"] == "0x" + ultimo
    # a chave nunca aparece em resposta nem na trilha
    chave = conta.key.hex().removeprefix("0x")
    trilha = cliente.get("/api/auditoria", headers=h("auditoria")).text
    assert chave not in r.text and chave not in trilha and chave not in str(st)
    assert cliente.get("/api/auditoria/verificar", headers=h()).json()["integra"] is True


def test_nunca_assina_fora_da_rede_de_teste(api, configurada, monkeypatch):
    cliente, sb, h = api
    no = NoFalso(chain_id=1)                                   # rede principal
    monkeypatch.setattr(ancora, "_rpc", no)
    r = cliente.post("/api/auditoria/ancorar", headers=h("ana"))
    assert r.status_code == 422 and r.json()["regra"] == "so_rede_de_teste" and no.enviadas == []


def test_no_fora_do_ar_vira_502_amigavel(api, configurada, monkeypatch):
    cliente, sb, h = api
    monkeypatch.setattr(ancora, "_rpc", NoFalso(falhar="eth_estimateGas"))
    r = cliente.post("/api/auditoria/ancorar", headers=h("auditoria"))
    assert r.status_code == 502 and r.json()["erro"] == "servico_externo_indisponivel"


def test_nao_ancora_trilha_adulterada(api, configurada):
    cliente, sb, h = api
    conta, contrato, no = configurada
    cliente.post("/api/demo/simular-adulteracao", headers=h())
    r = cliente.post("/api/auditoria/ancorar", headers=h("auditoria"))
    assert r.status_code == 422 and r.json()["regra"] == "trilha_integra" and no.enviadas == []


def test_consulta_publica_sem_sandbox(api, configurada, monkeypatch):
    cliente, _, _ = api
    _, contrato, _ = configurada
    monkeypatch.setattr(ancora, "_rpc", lambda *args: pytest.fail("consulta pública chamou a rede"))
    r = cliente.get("/api/publico/ancora")
    assert r.status_code == 200
    assert r.json() == {"rede": "sepolia", "chain_id_esperado": 11155111, "configurada": True,
                        "automatica_configurada": True, "contrato_configurado": contrato,
                        "explorador_contrato": "https://sepolia.etherscan.io/address/" + contrato}
    monkeypatch.setenv("ANCORA_CONTRATO", "valor-invalido")
    status = cliente.get("/api/publico/ancora").json()
    assert not status["configurada"] and status["explorador_contrato"] is None
    for nome in ancora.VARIAVEIS:
        monkeypatch.delenv(nome)
    status = cliente.get("/api/publico/ancora").json()
    assert not status["configurada"] and status["contrato_configurado"] is None
