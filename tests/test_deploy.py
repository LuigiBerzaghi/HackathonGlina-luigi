"""O render.yaml aponta para o que existe: pasta, healthcheck e Python fixado."""
import re
from pathlib import Path

import yaml
from tests.cliente import TestClient

from app.main import criar_app

RAIZ = Path(__file__).resolve().parents[1]


def test_render_yaml_coerente(tmp_path):
    bp = yaml.safe_load((RAIZ / "render.yaml").read_text(encoding="utf-8"))
    web = bp["services"][0]
    assert web["type"] == "web" and web["runtime"] == "python" and "rootDir" not in web          # a API fica na raiz
    arquivo = web["buildCommand"].split("-r ")[1].strip()
    assert (RAIZ / arquivo).exists()
    env = {e["key"]: e for e in web["envVars"]}
    assert re.fullmatch(r"3\.\d+\.\d+", env["PYTHON_VERSION"]["value"])      # versão completa, exigida pelo Render
    assert env["DEMO_MODE"]["value"] == "1"
    for segredo in ("SEPOLIA_RPC_URL", "ANCORA_PRIVATE_KEY", "ANCORA_CONTRATO"):
        assert env[segredo] == {"key": segredo, "sync": False}                # sem valor no repositório
    # ancoragem automática ligada, com tetos numéricos que protegem o ETH de teste
    assert env["ANCORA_AUTOMATICA"]["value"] == "1"
    assert int(env["ANCORA_AUTO_MAX_POR_SANDBOX"]["value"]) >= 1 and int(env["ANCORA_AUTO_MAX_POR_HORA"]["value"]) >= 1
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'saude.db'}"))
    assert api.get(web["healthCheckPath"]).json() == {"ok": True}


def test_dependencias_de_producao_fixadas():
    linhas = [ln.split("#")[0].strip() for f in ("requirements.txt", "requirements-ancora.txt")
              for ln in (RAIZ / f).read_text().splitlines()]
    pacotes = [ln for ln in linhas if ln and not ln.startswith("-r")]
    assert pacotes and all("==" in p for p in pacotes), pacotes


def test_sem_dependencia_copyleft_conhecida_nos_requirements():
    """httpx puxa certifi (MPL-2.0) e Hypothesis é MPL-2.0: nenhum dos dois pode voltar."""
    texto = "\n".join((RAIZ / f).read_text().lower() for f in ("requirements.txt", "requirements-dev.txt"))
    pacotes = {ln.split("#")[0].split("==")[0].strip() for ln in texto.splitlines()}
    assert not pacotes & {"httpx", "hypothesis", "certifi", "requests"}
    assert (RAIZ / "docs" / "licencas.md").exists()


def test_cache_nao_reutiliza_sessao_expirada(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'cache.db'}"))
    antigo = api.get("/api/demo/relogio", headers={"X-Sandbox": "inexistente"})
    assert antigo.status_code == 410
    assert antigo.headers["cache-control"] == "no-store"
    novo = api.post("/api/demo/sandbox")
    assert novo.status_code == 200
    assert novo.headers["cache-control"] == "no-store"
    relogio = api.get("/api/demo/relogio", headers={"X-Sandbox": novo.json()["sandbox"]})
    assert relogio.status_code == 200
    assert relogio.headers["cache-control"] == "no-store"
    assert api.get("/").headers["cache-control"] == "no-cache"
    assert api.get("/app.js").headers["cache-control"] == "no-cache"
    # A versão muda a cada atualização do front-end; não fixe uma release antiga.
    pagina = api.get("/").text
    padrao = r'<script\s+src="(/app\.js\?v=[A-Za-z0-9][A-Za-z0-9._-]*)"'
    versao = re.search(padrao, pagina)
    assert versao, "O JavaScript servido precisa de uma versão para invalidar o cache"
    fonte = re.search(padrao, (RAIZ / "frontend" / "src" / "index.html").read_text(encoding="utf-8"))
    assert fonte and fonte.group(1) == versao.group(1), "Versão servida diferente da fonte"
    javascript = api.get(versao.group(1))
    assert javascript.status_code == 200
    assert javascript.headers["cache-control"] == "no-cache"
    assert javascript.text == (RAIZ / "frontend" / "src" / "app.js").read_text(encoding="utf-8")


def test_titular_do_portal_tem_posicao_propria(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'titular.db'}"))
    pedido = {"nome": "Maria Exemplo", "jurisdicao": "B", "cpf": "12345678909", "carteira": "0x" + "1" * 40, "chave_pedido": "a" * 32}
    resposta = api.post("/api/portal/titulares", json=pedido)
    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    assert [p["nome"] for p in dados["personas"]] == ["Maria Exemplo"]
    assert api.post("/api/portal/titulares", json=pedido).json()["sandbox"] == dados["sandbox"]
    outro = api.post("/api/portal/titulares", json={**pedido, "chave_pedido": "b" * 32}).json()
    assert outro["sandbox"] != dados["sandbox"]
    headers = {"X-Sandbox": dados["sandbox"], "X-Persona": "titular-portal"}
    sucessao = api.get("/api/titular/sucessao", headers=headers).json()
    assert sucessao["historico"] == [] and sucessao["posicao"]["cotas"] == 0
