"""Demo pública: limite de sandboxes por IP por hora e limpeza dos que passaram de 24 h."""
from datetime import timedelta

import pytest
from tests.cliente import TestClient
from sqlalchemy import func, select, text

from app.db import criar_engine, criar_tabelas, fabrica_sessoes, transacao
from app.main import criar_app
from app.models import Auditoria, Sandbox
from app.servicos import auditoria, sandboxes, seeds
from app.servicos.relogio import agora_real

from .conftest import Demo


TABELAS = ["contato_assessor", "busca_ativa", "execucao", "evidencia", "contestacao", "mensagem", "quinhao",
           "caso", "instrucao", "alerta_prova_de_vida", "posicao", "regra_jurisdicao", "pessoa", "auditoria",
           "carteira", "oferta_mercado", "proposta_mercado", "movimento_mercado"]


def _envelhecer(fabrica, sb, horas):
    with transacao(fabrica) as s:
        s.get(Sandbox, sb).criado_em = agora_real() - timedelta(hours=horas)


def test_limpeza_apaga_so_os_antigos_e_preserva_a_trilha_dos_outros(fabrica):
    velho, novo = Demo(fabrica), Demo(fabrica)
    velho.almeida_partilha()                       # gera caso, quinhões, mensagens, trilha...
    novo.almeida_partilha()
    _envelhecer(fabrica, velho.sb, 25)
    with transacao(fabrica) as s:
        assert sandboxes.limpar_antigos(s) == 1
    with transacao(fabrica) as s:
        assert s.get(Sandbox, velho.sb) is None and s.get(Sandbox, novo.sb) is not None
        for t in TABELAS:
            assert s.execute(text(f"SELECT COUNT(*) FROM {t} WHERE sandbox_id = :sb"), {"sb": velho.sb}).scalar() == 0
        assert auditoria.verificar(s, novo.sb)["integra"] is True
        assert s.execute(text("SELECT COUNT(*) FROM limpeza_autorizada")).scalar() == 0
    assert novo.violacoes() == []


def test_trilha_continua_imune_a_delete_fora_da_limpeza(fabrica):
    d = Demo(fabrica)
    with pytest.raises(Exception, match="somente insercao"):
        with transacao(fabrica) as s:
            s.execute(text("DELETE FROM auditoria WHERE sandbox_id = :sb"), {"sb": d.sb})
    with transacao(fabrica) as s:
        assert s.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.sandbox_id == d.sb)) > 0


def test_limpeza_roda_no_startup(tmp_path):
    url = f"sqlite:///{tmp_path / 'start.db'}"
    engine = criar_engine(url)
    criar_tabelas(engine)
    f = fabrica_sessoes(engine)
    with transacao(f) as s:
        sb = seeds.criar_sandbox(s)
    _envelhecer(f, sb, 30)
    engine.dispose()
    criar_app(url)                                 # sobe o servidor de novo
    engine = criar_engine(url)
    with transacao(fabrica_sessoes(engine)) as s:
        assert s.get(Sandbox, sb) is None
    engine.dispose()


def test_ttl_configuravel_e_rota_de_sistema(tmp_path, monkeypatch):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'ttl.db'}"))
    api.post("/api/demo/sandbox")
    assert api.post("/api/sistema/limpar-sandboxes").json() == {"removidos": 0, "ttl_horas": 24.0}
    monkeypatch.setenv("SANDBOX_TTL_HORAS", "0")
    assert api.post("/api/sistema/limpar-sandboxes").json()["removidos"] == 1


def test_limite_por_ip_por_hora(tmp_path, monkeypatch):
    monkeypatch.setenv("SANDBOX_LIMITE_POR_HORA", "2")
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'lim.db'}"))
    ip1, ip2 = {"X-Forwarded-For": "203.0.113.7"}, {"X-Forwarded-For": "198.51.100.9"}
    assert api.post("/api/demo/sandbox", headers=ip1).status_code == 200
    assert api.post("/api/demo/sandbox", headers=ip1).status_code == 200
    r = api.post("/api/demo/sandbox", headers=ip1)
    assert r.status_code == 429 and r.json()["erro"] == "limite_excedido" and r.json()["limite_por_hora"] == 2
    assert api.post("/api/demo/sandbox", headers=ip2).status_code == 200    # outra origem não é afetada
    # forjar um X-Forwarded-For não adianta: vale o último item, o que o proxy viu
    forjado = {"X-Forwarded-For": "1.2.3.4, 203.0.113.7"}
    assert api.post("/api/demo/sandbox", headers=forjado).status_code == 429


def test_ip_nunca_e_guardado(tmp_path):
    api = TestClient(criar_app(f"sqlite:///{tmp_path / 'ip.db'}"))
    sb = api.post("/api/demo/sandbox", headers={"X-Forwarded-For": "203.0.113.7"}).json()["sandbox"]
    engine = criar_engine(f"sqlite:///{tmp_path / 'ip.db'}")
    with engine.connect() as conn:
        linha = conn.execute(text("SELECT * FROM sandbox WHERE id = :sb"), {"sb": sb}).mappings().one()
        assert "203.0.113.7" not in str(dict(linha)) and len(linha["origem_hash"]) == 64
    engine.dispose()


def test_criacao_antiga_nao_conta_para_o_limite(fabrica, monkeypatch):
    monkeypatch.setenv("SANDBOX_LIMITE_POR_HORA", "1")
    origem = sandboxes.hash_origem("203.0.113.50")
    with transacao(fabrica) as s:
        sb = seeds.criar_sandbox(s, origem_hash=origem)
    _envelhecer(fabrica, sb, 2)
    with transacao(fabrica) as s:
        sandboxes.conferir_limite(s, origem)       # não levanta: a criação foi há 2 h
