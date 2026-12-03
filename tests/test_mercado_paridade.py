"""O backend é espelho fiel dos contratos: mesmos códigos, mesmos motivos, mesmos parâmetros e mesmas contas.

Lê os arquivos Solidity de contracts/src e compara com app/motor/mercado.py e regras/estrutura.yaml.
Se alguém mudar um lado sem o outro, este teste falha.
"""
import re
from pathlib import Path

import pytest

from app.motor import mercado as m
from app.motor import regras as motor_regras

SRC = Path(__file__).resolve().parents[1] / "contracts" / "src"
pytestmark = pytest.mark.skipif(not SRC.exists(), reason="pasta contracts/ não está na raiz do repositório")


def _ler(nome: str) -> str:
    return (SRC / nome).read_text(encoding="utf-8")


def test_mesmos_codigos_de_bloqueio():
    sol = dict((n, int(v)) for n, v in re.findall(r"uint8 internal constant (\w+) = (\d+);", _ler("Bloqueios.sol")))
    py = {n: getattr(m, n) for n in sol}
    assert sol == py
    assert {v for v in sol.values()} == set(m.NOMES), "todo código do Python existe no contrato e vice-versa"
    assert all(m.NOMES[v] == n.lower() for n, v in sol.items())


def test_mesmos_motivos_em_portugues():
    texto = _ler("Bloqueios.sol")
    pares = re.findall(r"if \(codigo == (\w+)\)\s*\{?\s*return\s+unicode\"([^\"]+)\";", texto)
    assert len(pares) == len(m.NOMES)
    for nome, msg in pares:
        assert m.MENSAGENS[getattr(m, nome)] == msg, nome


def test_mesmo_motivo_dinamico_da_permanencia():
    texto = _ler("Bloqueios.sol")
    partes = re.findall(r'unicode"([^"]*)"', texto[texto.index("function mensagemPermanencia"):])[:2]
    assert m.mensagem_permanencia(12) == f"{partes[0]}12{partes[1]}"


def test_mesmos_parametros_iniciais():
    cota, mercado = _ler("CotaLina.sol"), _ler("MercadoSecundario.sol")
    est = motor_regras.estrutura()

    def num(texto, nome):
        bruto = re.search(rf"public {nome} = ([\d_]+)( days)?;", texto)
        v = int(bruto.group(1).replace("_", ""))
        return v * (86400 if bruto.group(2) else 1)

    assert num(cota, "permanenciaMinima") == est.mercado.permanencia_minima_dias * 86400
    assert num(cota, "limiteConcentracaoBps") == est.mercado.limite_concentracao_bps
    assert num(mercado, "spreadBps") == est.mercado.spread_bps
    assert num(mercado, "tarifaFixa") == est.mercado.tarifa_centavos
    assert num(mercado, "penalidadeMaximaBps") == est.penalidade_maxima_bps
    assert num(mercado, "carenciaTotal") == est.carencia_meses * 30 * 86400


def test_mesma_ordem_de_checagem_na_transferencia():
    """A ordem dos `return Bloqueios.X` em CotaLina._checar é a mesma dos `bloqueio(X)` em motor.checar."""
    sol = _ler("CotaLina.sol")
    corpo = sol[sol.index("function _checar"):sol.index("function _usarReferencia")]
    ordem_sol = re.findall(r"return Bloqueios\.(\w+);", corpo)
    py = Path(m.__file__).read_text(encoding="utf-8")
    corpo_py = py[py.index("def checar("):py.index("# ------------------------------------------------------------------ regra econômica")]
    ordem_py = re.findall(r"bloqueio\((\w+)", corpo_py)
    assert [x for x in ordem_sol if x != "OK"] == ordem_py


def test_cotas_minimas_cobrem_spread_e_tarifa():
    """Com piso de US$ 10,00, spread de 1 % e tarifa de US$ 10,00: 1 cota não cobre, 2 cotas cobrem."""
    assert m.cotas_minimas(1000, 100, 1000) == 2
    assert m.cotas_minimas(920, 100, 1000) == 2
    assert m.liquidacao(1000, 1, 100, 1000)[3] == 0 and m.liquidacao(1000, 2, 100, 1000)[3] > 0
    assert m.cotas_minimas(0, 100, 1000) == 0
    assert m.cotas_minimas(1000, 10_000, 0) == 0
    assert m.cotas_minimas(1, 0, 1_000_000) == 1_000_001
    assert m.cotas_minimas(1, 0, 1_000_000, limite=1_000_000) == 0
    for preco in (1, 9, 920, 1000):
        for spread in (0, 100, 9999):
            for tarifa in (0, 1, 1000):
                q = m.cotas_minimas(preco, spread, tarifa)
                assert m.liquidacao(preco, q, spread, tarifa)[3] > 0
                assert m.liquidacao(preco, q - 1, spread, tarifa)[3] == 0


def test_mesmas_contas_do_exemplo_numerico():
    """Os números que o teste Foundry confere (MercadoSecundario.t.sol) saem iguais daqui."""
    assert m.penalidade_residual_bps(15, 24, 800) == 500
    assert m.faixa(1000, 500) == (950, 1000, 975)
    assert m.liquidacao(975, 3000, 100, 1000) == (2_925_000, 29_250, 1000, 2_894_750)
    assert m.penalidade_residual_bps(4, 24, 800) == 133 and m.faixa(1000, 133) == (987, 1000, 993)
    teste_sol = (SRC.parent / "test" / "MercadoSecundario.t.sol").read_text(encoding="utf-8")
    for numero in ("2_894_750", "30_250", "2_849_000", "45_750"):
        assert numero in teste_sol
