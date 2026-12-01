"""O render.yaml aponta para o que existe: pasta, healthcheck e Python fixado."""
import re
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.main import criar_app

RAIZ = Path(__file__).resolve().parents[2]


def test_render_yaml_coerente(tmp_path):
    bp = yaml.safe_load((RAIZ / "render.yaml").read_text(encoding="utf-8"))
    web = bp["services"][0]
    assert web["type"] == "web" and web["runtime"] == "python" and web["rootDir"] == "backend"
    assert (RAIZ / web["rootDir"] / "requirements.txt").exists()
    env = {e["key"]: e for e in web["envVars"]}
    assert re.fullmatch(r"3\.\d+\.\d+", env["PYTHON_VERSION"]["value"])      # versão completa, exigida pelo Render
    assert env["DEMO_MODE"]["value"] == "1"
    for segredo in ("SEPOLIA_RPC_URL", "ANCORA_PRIVATE_KEY", "ANCORA_CONTRATO"):
        assert env[segredo] == {"key": segredo, "sync": False}                # sem valor no repositório
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'saude.db'}"))
    assert api.get(web["healthCheckPath"]).json() == {"ok": True}


def test_dependencias_de_producao_fixadas():
    linhas = [ln.split("#")[0].strip() for ln in (RAIZ / "backend" / "requirements.txt").read_text().splitlines()]
    pacotes = [ln for ln in linhas if ln]
    assert pacotes and all("==" in p for p in pacotes), pacotes
