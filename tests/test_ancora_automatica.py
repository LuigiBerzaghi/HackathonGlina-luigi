"""Ancoragem automática na Sepolia, em segundo plano, depois de cada execução de quinhão.

O que precisa valer:
- sem configuração (ou com ANCORA_AUTOMATICA=0), nada é agendado e tudo segue igual;
- configurada, a execução responde igual (mesmo formato, sem esperar a rede) e, logo depois, a trilha
  ganha `ancorar_trilha` (papel "sistema") com o hash certo, o link do Etherscan e a confirmação;
- a rede fora do ar nunca afeta a execução; trilha adulterada nunca é ancorada;
- limites por sandbox e por hora, sem ancorar duas vezes a mesma execução;
- uma transação por vez por conta (nonces distintos, mesmo com o nó atrasado) e o banco nunca fica
  travado enquanto a rede responde.
"""
import sqlite3
import threading

import pytest
from sqlalchemy import select

from app.db import transacao
from app.main import criar_app
from app.models import Auditoria, Quinhao
from app.servicos import ancora
from tests.cliente import TestClient

eth_account = pytest.importorskip("eth_account")
from eth_account import Account  # noqa: E402
from eth_account.typed_transactions import TypedTransaction  # noqa: E402
from eth_utils import keccak, to_checksum_address  # noqa: E402
from hexbytes import HexBytes  # noqa: E402


class No:
    """Nó JSON-RPC de mentira, como a Sepolia: guarda as transações e devolve recibos."""

    def __init__(self, recibo="0x1", nonce_pendente=7, falhar=None, erro_envio=None):
        self.recibo, self.nonce_pendente, self.falhar = recibo, nonce_pendente, falhar
        self.erro_envio = list(erro_envio or [])      # mensagens de erro para os próximos envios
        self.enviadas: list[bytes] = []
        self.trava = threading.Lock()
        self.ao_enviar = None                           # gancho chamado no envio (teste do banco)

    def __call__(self, metodo, params):
        if metodo == self.falhar:
            raise ancora.ServicoExterno("O nó da Sepolia não respondeu (timeout). Tente de novo.")
        if metodo == "eth_chainId":
            return hex(ancora.SEPOLIA_CHAIN_ID)
        if metodo == "eth_getTransactionCount":
            return hex(self.nonce_pendente)
        if metodo == "eth_maxPriorityFeePerGas":
            return hex(1_000_000_000)
        if metodo == "eth_getBlockByNumber":
            return {"baseFeePerGas": hex(3_000_000_000)}
        if metodo == "eth_estimateGas":
            return hex(30_000)
        if metodo == "eth_sendRawTransaction":
            if self.ao_enviar:
                self.ao_enviar()
            with self.trava:
                if self.erro_envio:
                    raise ancora.ServicoExterno(f"O nó da Sepolia recusou 'eth_sendRawTransaction': "
                                                f"{self.erro_envio.pop(0)}.")
                bruto = bytes.fromhex(params[0][2:])
                self.enviadas.append(bruto)
                return "0x" + keccak(bruto).hex()
        if metodo == "eth_getTransactionReceipt":
            return None if self.recibo is None else {"status": self.recibo, "blockNumber": hex(5_000_000)}
        raise AssertionError(metodo)

    def txs(self):
        return [TypedTransaction.from_bytes(HexBytes(b)).as_dict() for b in self.enviadas]


@pytest.fixture(autouse=True)
def estado_limpo(monkeypatch):
    for v in (*ancora.VARIAVEIS, "ANCORA_AUTOMATICA", "ANCORA_AUTO_MAX_POR_SANDBOX", "ANCORA_AUTO_MAX_POR_HORA"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("ANCORA_ESPERA_CONFIRMACAO_S", "0.2")
    monkeypatch.setenv("ANCORA_INTERVALO_CONFIRMACAO_S", "0.01")
    ancora._ultimo_nonce.clear()
    monkeypatch.setattr(ancora, "_ultima_falha", None)
    yield
    ancora.esperar_automaticas(10)


@pytest.fixture
def app(tmp_path):
    return criar_app(f"sqlite:///{tmp_path / 'auto.db'}")


@pytest.fixture
def api(app):
    return TestClient(app)


@pytest.fixture
def configurada(monkeypatch):
    conta = Account.create()
    contrato = to_checksum_address("0x" + "a1c0ba".ljust(40, "0"))
    monkeypatch.setenv("SEPOLIA_RPC_URL", "https://rpc.sepolia.exemplo")
    monkeypatch.setenv("ANCORA_PRIVATE_KEY", conta.key.hex())
    monkeypatch.setenv("ANCORA_CONTRATO", contrato)
    no = No()
    monkeypatch.setattr(ancora, "_rpc", no)
    return conta, contrato, no


def _jornada(api, nome, ate=None):
    """Roda a jornada pelo tour do servidor (até o passo `ate`) e devolve o sandbox e as execuções.
    Na jornada da Sofia, o passo 28 simula de propósito uma adulteração; os testes param antes dele."""
    r = api.post(f"/api/demo/roteiro/{nome}/passos/1")
    assert r.status_code == 200, r.text
    sb, total = r.json()["sandbox"], r.json()["total"]
    execucoes = []
    for n in range(2, (ate or total) + 1):
        js = api.post(f"/api/demo/roteiro/{nome}/passos/{n}", headers={"X-Sandbox": sb}).json()
        assert js["confere"], f"{nome} passo {n}: {js['divergencias']}"
        if js["rota_chamada"].endswith("/executar") and js["resposta"]["status"] == 200:
            execucoes.append(js["resposta"]["corpo"])
    return sb, execucoes


def _ancoragens(app, sb):
    with transacao(app.state.fabrica) as s:
        return s.scalars(select(Auditoria).where(Auditoria.sandbox_id == sb, Auditoria.acao == "ancorar_trilha")
                         .order_by(Auditoria.seq)).all()


def _hash_do_evento(app, sb, posicao):
    with transacao(app.state.fabrica) as s:
        return s.scalars(select(Auditoria.hash).where(Auditoria.sandbox_id == sb)
                         .order_by(Auditoria.seq).offset(posicao - 1).limit(1)).one()


def _sandbox(api):
    return api.post("/api/demo/sandbox").json()["sandbox"]


# ------------------------------------------------------------------ desligada
def test_sem_configuracao_nada_e_agendado_e_a_execucao_segue_igual(app, api):
    assert ancora.agendar_automatica(app.state.fabrica, "x", execucao_id=1) is None
    sb, execucoes = _jornada(api, "sofia")
    assert execucoes and set(execucoes[0]) == {"execucao_id", "tipo", "detalhes"}
    assert _ancoragens(app, sb) == []
    st = api.get("/api/auditoria/ancora", headers={"X-Sandbox": sb}).json()
    assert st["ativa"] is False and st["automatica"]["ligada"] is False


def test_chave_ancora_automatica_zero_desliga_mesmo_configurada(app, api, configurada, monkeypatch):
    monkeypatch.setenv("ANCORA_AUTOMATICA", "0")
    assert ancora.agendar_automatica(app.state.fabrica, _sandbox(api), execucao_id=1) is None
    assert configurada[2].enviadas == []
    assert ancora.status()["ativa"] is True and ancora.status()["automatica"]["ligada"] is False


# ------------------------------------------------------------------ ligada: o caminho feliz
def test_execucao_pelo_tour_ancora_a_trilha_em_segundo_plano(app, api, configurada):
    conta, contrato, no = configurada
    sb, execucoes = _jornada(api, "sofia", ate=27)
    # a resposta da execução não muda de formato (o front lê só estes campos)
    assert execucoes and all(set(e) == {"execucao_id", "tipo", "detalhes"} for e in execucoes)
    ancora.esperar_automaticas(10)

    eventos = _ancoragens(app, sb)
    assert len(eventos) == 1                       # a repetição idempotente da execução não ancora de novo
    ev = eventos[0]
    d = ev.detalhe
    assert ev.papel == "sistema" and ev.objeto == f"sepolia_tx:{d['tx']}"
    assert d["automatica"] is True and d["execucao_id"] == execucoes[0]["execucao_id"]
    assert d["explorador"] == "https://sepolia.etherscan.io/tx/" + d["tx"]
    assert d["confirmacao_rede"] == "confirmada" and d["bloco"] == 5_000_000
    # o hash ancorado é exatamente o da trilha no evento coberto
    assert d["hash_ancorado"] == "0x" + _hash_do_evento(app, sb, d["eventos_cobertos"])

    # a transação foi assinada pela conta configurada, para o contrato, na Sepolia, com a chamada certa
    assert len(no.enviadas) == 1
    assert Account.recover_transaction(no.enviadas[0]) == conta.address
    tx = no.txs()[0]
    assert tx["chainId"] == ancora.SEPOLIA_CHAIN_ID and to_checksum_address(tx["to"]) == contrato
    assert tx["data"] == ancora.codificar_ancorar(bytes.fromhex(d["hash_ancorado"][2:]), ancora.rotulo_publico(sb))
    assert tx["value"] == 0 and sb.encode() not in no.enviadas[0] and d["rotulo_publico"] == ancora.rotulo_publico(sb)

    # trilha íntegra, invariantes ok e a rota de status mostra a ancoragem
    h = {"X-Sandbox": sb}
    assert api.get("/api/auditoria/verificar", headers=h).json()["integra"] is True
    assert api.get("/api/auditoria/invariantes", headers=h).json()["ok"] is True
    st = api.get("/api/auditoria/ancora", headers=h).json()
    assert st["ativa"] is True and st["automatica"]["ligada"] is True
    assert st["ancoragens"][0]["tx"] == d["tx"] and st["ancoragens"][0]["automatica"] is True
    # o evento aparece na trilha que o front lista, com o rótulo que o front já tem
    trilha = api.get("/api/auditoria", headers={**h, "X-Persona": "auditoria"}).json()
    assert any(e["acao"] == "ancorar_trilha" and e["papel"] == "sistema" for e in trilha)
    # a chave nunca aparece em lugar nenhum
    chave = conta.key.hex().removeprefix("0x")
    assert chave not in str(trilha) and chave not in str(st)

    # depois, a adulteração simulada (passo 28) é detectada; o hash publicado na rede segue sendo a prova
    r = api.post("/api/demo/roteiro/sofia/passos/28", headers=h).json()
    assert r["confere"] and api.get("/api/auditoria/verificar", headers=h).json()["integra"] is False


def test_jornada_moretti_tambem_ancora(app, api, configurada):
    sb, execucoes = _jornada(api, "moretti")
    ancora.esperar_automaticas(10)
    assert execucoes and len(_ancoragens(app, sb)) == len({e["execucao_id"] for e in execucoes})


def test_recibo_que_nao_chega_registra_como_pendente(app, api, configurada):
    configurada[2].recibo = None
    sb = _sandbox(api)
    res = ancora._ancorar_automatica(app.state.fabrica, sb, 1, None)
    assert res["ancorado"] is True and res["confirmacao_rede"] == "pendente"
    assert _ancoragens(app, sb)[0].detalhe["confirmacao_rede"] == "pendente"


# ------------------------------------------------------------------ falhas nunca afetam a execução
def test_rede_fora_do_ar_nao_afeta_a_execucao(app, api, configurada, monkeypatch):
    monkeypatch.setattr(ancora, "_rpc", No(falhar="eth_sendRawTransaction"))
    sb, execucoes = _jornada(api, "sofia", ate=27)
    ancora.esperar_automaticas(10)
    assert execucoes
    with transacao(app.state.fabrica) as s:
        q = s.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb, Quinhao.estado == "EXECUTADO")).all()
    assert q                                              # a execução valeu
    assert _ancoragens(app, sb) == []                     # só a âncora não aconteceu
    falha = api.get("/api/auditoria/ancora", headers={"X-Sandbox": sb}).json()["automatica"]["ultima_falha"]
    assert falha and falha["sandbox"] == sb[:8] and "não respondeu" in falha["motivo"]
    assert api.get("/api/auditoria/verificar", headers={"X-Sandbox": sb}).json()["integra"] is True


def test_transacao_revertida_nao_vira_ancoragem(app, api, configurada):
    configurada[2].recibo = "0x0"
    sb = _sandbox(api)
    res = ancora._ancorar_automatica(app.state.fabrica, sb, 1, None)
    assert res["ancorado"] is False and res["motivo"] == "revertida" and _ancoragens(app, sb) == []
    assert "reverteu" in ancora.status()["automatica"]["ultima_falha"]["motivo"]


def test_nunca_assina_fora_da_sepolia(app, api, configurada, monkeypatch):
    no = No()
    monkeypatch.setattr(ancora, "_rpc", lambda m, p: hex(1) if m == "eth_chainId" else no(m, p))
    sb = _sandbox(api)
    res = ancora._ancorar_automatica(app.state.fabrica, sb, 1, None)
    assert res["ancorado"] is False and no.enviadas == [] and _ancoragens(app, sb) == []


def test_trilha_adulterada_nao_e_ancorada(app, api, configurada):
    sb = _sandbox(api)
    api.post("/api/demo/simular-adulteracao", headers={"X-Sandbox": sb})
    res = ancora._ancorar_automatica(app.state.fabrica, sb, 1, None)
    assert res == {"ancorado": False, "motivo": "trilha_adulterada"} and configurada[2].enviadas == []


def test_sandbox_que_nao_existe_e_ignorado(app, configurada):
    res = ancora._ancorar_automatica(app.state.fabrica, "nao-existe", 1, None)
    assert res["motivo"] == "sandbox_inexistente" and configurada[2].enviadas == []


# ------------------------------------------------------------------ limites (protegem o ETH de teste)
def test_mesma_execucao_nao_ancora_duas_vezes(app, api, configurada):
    sb = _sandbox(api)
    assert ancora._ancorar_automatica(app.state.fabrica, sb, 7, None)["ancorado"] is True
    assert ancora._ancorar_automatica(app.state.fabrica, sb, 7, None)["motivo"] == "ja_ancorada"
    assert len(configurada[2].enviadas) == 1


def test_limite_por_sandbox(app, api, configurada, monkeypatch):
    monkeypatch.setenv("ANCORA_AUTO_MAX_POR_SANDBOX", "2")
    sb = _sandbox(api)
    feitos = [ancora._ancorar_automatica(app.state.fabrica, sb, i, None) for i in (1, 2, 3)]
    assert [f.get("motivo") for f in feitos] == [None, None, "limite_por_sandbox"]
    assert len(_ancoragens(app, sb)) == 2 and len(configurada[2].enviadas) == 2


def test_teto_global_por_hora(app, api, configurada, monkeypatch):
    monkeypatch.setenv("ANCORA_AUTO_MAX_POR_HORA", "2")
    sbs = [_sandbox(api) for _ in range(3)]
    feitos = [ancora._ancorar_automatica(app.state.fabrica, sb, 1, None) for sb in sbs]
    assert [f.get("motivo") for f in feitos] == [None, None, "limite_por_hora"]
    assert "por hora" in ancora.status()["automatica"]["ultima_falha"]["motivo"]


def test_rotulo_publico_e_estavel_e_nao_revela_o_id():
    a, b = ancora.rotulo_publico("3f2a9c1e-0000-4000-8000-000000000000"), ancora.rotulo_publico("outro")
    assert a == ancora.rotulo_publico("3f2a9c1e-0000-4000-8000-000000000000") and a != b
    assert a.startswith("sb-") and len(a) == 27 and "3f2a9c1e" not in a


# ------------------------------------------------------------------ nonce e concorrência
def test_nonce_avanca_mesmo_com_o_no_atrasado(configurada):
    no = configurada[2]                                   # o nó sempre diz "pendente = 7"
    for _ in range(3):
        ancora.publicar("sb", "11" * 32)
    assert [t["nonce"] for t in no.txs()] == [7, 8, 9]


def test_nonce_ocupado_tenta_o_proximo_uma_vez(configurada):
    no = configurada[2]
    no.erro_envio = ["nonce too low"]
    ancora.publicar("sb", "22" * 32)
    assert [t["nonce"] for t in no.txs()] == [8]


def test_transacao_ja_conhecida_conta_como_enviada(configurada):
    no = configurada[2]
    no.erro_envio = ["already known"]
    res = ancora.publicar("sb", "33" * 32)
    assert res["tx"].startswith("0x") and len(res["tx"]) == 66 and no.enviadas == []


def test_outro_erro_de_envio_sobe_como_502(configurada):
    configurada[2].erro_envio = ["insufficient funds for gas * price + value"]
    with pytest.raises(ancora.ServicoExterno):
        ancora.publicar("sb", "44" * 32)


def test_envios_concorrentes_usam_nonces_distintos(configurada):
    no = configurada[2]
    threads = [threading.Thread(target=ancora.publicar, args=(f"sb{i}", f"{i:02d}" * 32)) for i in range(1, 9)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(t["nonce"] for t in no.txs()) == list(range(7, 15))


def test_ancoragem_manual_nao_trava_o_banco_enquanto_a_rede_responde(app, api, configurada, tmp_path):
    no = configurada[2]
    conseguiu = []

    def outra_escrita():
        con = sqlite3.connect(tmp_path / "auto.db", timeout=1)
        try:
            con.isolation_level = None
            con.execute("BEGIN IMMEDIATE")
            con.execute("ROLLBACK")
            conseguiu.append(True)
        except sqlite3.OperationalError:
            conseguiu.append(False)
        finally:
            con.close()
    no.ao_enviar = outra_escrita
    sb = _sandbox(api)
    r = api.post("/api/auditoria/ancorar", headers={"X-Sandbox": sb, "X-Persona": "auditoria"})
    assert r.status_code == 200 and r.json()["ancorado"] is True
    assert conseguiu == [True]
    assert r.json()["explorador"].startswith("https://sepolia.etherscan.io/tx/")
    assert api.get("/api/auditoria/verificar", headers={"X-Sandbox": sb}).json()["integra"] is True


def test_falha_da_rede_na_manual_continua_registrando_a_recusa(app, api, configurada, monkeypatch):
    monkeypatch.setattr(ancora, "_rpc", No(falhar="eth_sendRawTransaction"))
    sb = _sandbox(api)
    h = {"X-Sandbox": sb, "X-Persona": "auditoria"}
    r = api.post("/api/auditoria/ancorar", headers=h)
    assert r.status_code == 502 and r.json()["erro"] == "servico_externo_indisponivel"
    trilha = api.get("/api/auditoria", headers=h).json()
    assert trilha[0]["acao"] == "recusado:ancorar_trilha"
    assert not any(e["acao"] == "ancorar_trilha" for e in trilha)


@pytest.mark.parametrize("resultado,esperado", [("0x1", "confirmada"), ("0x0", "revertida")])
def test_reinicio_reconcilia_sem_reenviar(app, api, configurada, resultado, esperado):
    from app.models import TarefaAncora

    sb = _sandbox(api)
    with transacao(app.state.fabrica) as s:
        ancora.enfileirar(s, sb, 31, None)
    outro = criar_app(str(app.state.engine.url))
    no = configurada[2]
    no.recibo = None
    ancora.recuperar(outro.state.fabrica)
    original = _ancoragens(app, sb)[0]
    assert original.detalhe["confirmacao_rede"] == "pendente"
    from app.models import ReciboAncora
    with transacao(app.state.fabrica) as s:
        s.get(ReciboAncora, original.seq).proxima = 0
        assert s.get(TarefaAncora, (sb, 31)).estado == "enviada"
    no.recibo = resultado
    ancora.recuperar(outro.state.fabrica)
    ancora.recuperar(app.state.fabrica)
    with transacao(app.state.fabrica) as s:
        eventos = s.scalars(select(Auditoria).where(Auditoria.acao == "reconciliar_ancora")).all()
        assert len(eventos) == 1 and eventos[0].detalhe["confirmacao_rede"] == esperado
    h = {"X-Sandbox": sb}
    assert api.get("/api/auditoria/ancora", headers=h).json()["ancoragens"][0]["confirmacao_rede"] == esperado
    assert api.get("/api/auditoria/verificar", headers=h).json()["integra"]
    assert len(no.enviadas) == 1


def test_reenvio_apos_resposta_perdida_usa_mesmos_bytes(app, api, configurada, monkeypatch):
    from app.models import TarefaAncora

    no = configurada[2]
    no.recibo = None
    sb = _sandbox(api)

    def resposta_perdida(m, p):
        resultado = no(m, p)
        if m == "eth_sendRawTransaction":
            raise ancora.ServicoExterno("resposta perdida")
        return resultado

    monkeypatch.setattr(ancora, "_rpc", resposta_perdida)
    ancora._ancorar_automatica(app.state.fabrica, sb, 1, None)
    with transacao(app.state.fabrica) as s:
        job = s.get(TarefaAncora, (sb, 1))
        job.proxima = 0
        tx = job.envio["tx"]
    monkeypatch.setattr(ancora, "_rpc", no)
    outra = criar_app(str(app.state.engine.url))
    ancora.recuperar(outra.state.fabrica)
    assert len(no.enviadas) == 2 and no.enviadas[0] == no.enviadas[1]
    assert _ancoragens(app, sb)[0].detalhe["tx"] == tx


def test_workers_compartilham_teto_e_idempotencia(app, api, configurada, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    outro = criar_app(str(app.state.engine.url))
    monkeypatch.setenv("ANCORA_AUTO_MAX_POR_HORA", "1")
    sb = _sandbox(api)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futuros = [pool.submit(ancora._ancorar_automatica, f, sb, i, None)
                   for f, i in [(app.state.fabrica, 1), (outro.state.fabrica, 1), (outro.state.fabrica, 2)]]
        for futuro in futuros:
            futuro.result()
    assert len(configurada[2].enviadas) == len(_ancoragens(app, sb)) == 1


def _worker_em_processo(url, sb, execucao, inicio, saida):
    from app.db import criar_engine, fabrica_sessoes

    fabrica = fabrica_sessoes(criar_engine(url))
    no = No()
    ancora._rpc = no
    inicio.wait(timeout=30)
    ancora._ancorar_automatica(fabrica, sb, execucao, None)
    saida.put([tx["nonce"] for tx in no.txs()])


def test_teto_e_nonce_em_processos_independentes(app, api, configurada, monkeypatch):
    import multiprocessing

    monkeypatch.setenv("ANCORA_AUTO_MAX_POR_HORA", "2")
    ctx = multiprocessing.get_context("spawn")
    inicio, saida = ctx.Barrier(4), ctx.Queue()
    sb = _sandbox(api)
    processos = [ctx.Process(target=_worker_em_processo,
                             args=(str(app.state.engine.url), sb, i, inicio, saida)) for i in (1, 1, 2, 3)]
    for processo in processos:
        processo.start()
    for processo in processos:
        processo.join(timeout=40)
        assert processo.exitcode == 0
    nonces = [nonce for _ in processos for nonce in saida.get(timeout=2)]
    assert sorted(nonces) == [7, 8]
    assert len(_ancoragens(app, sb)) == 2
