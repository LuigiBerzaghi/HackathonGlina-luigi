"""Tour guiado executado pelo servidor: um passo do roteiro por chamada.

    POST /api/demo/roteiro/{jornada}/passos/{n}
    GET  /api/demo/roteiro/{jornada}/progresso

O front só mostra o passo e um botão. O servidor:
  1. confere que é o próximo passo da jornada NESTE sandbox (nada de pular, repetir ou dois cliques ao mesmo tempo);
  2. troca as {variaveis} pelo que os passos anteriores guardaram;
  3. chama a PRÓPRIA rota do passo por dentro do app (mesmas permissões, regras, trilha e erros de uma chamada
     normal: o tour não tem atalho nenhum);
  4. confere o resultado com o 'espera' do roteiro e guarda as variáveis novas.

O passo 1 de toda jornada cria um sandbox NOVO (como o roteiro pede) e respeita o mesmo limite por IP.
A resposta traz o id desse sandbox: o front passa a usá-lo no X-Sandbox.

Tudo é FICTÍCIO.
"""
from __future__ import annotations

import asyncio
import json
import re
from datetime import timedelta
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.db import transacao
from app.dominio import rotulos
from app.dominio.erros import NaoEncontrado, RegraViolada, TransicaoInvalida
from app.models import TourProgresso
from app.servicos import roteiro, sandboxes
from app.servicos.relogio import agora_real, utc

_VAR = re.compile(r"\{(\w+)\}")
# Trava de execução de um passo. Enquanto o passo roda, o servidor RENOVA a trava a cada PULSO_SEGUNDOS
# (batimento). Só é considerada abandonada a trava sem batimento há mais de TRAVA_SEGUNDOS, ou seja, a de um
# servidor que caiu no meio do passo. Um passo lento (70 s, 5 min...) continua batendo e nunca é executado
# de novo por outro clique. No mesmo processo, um registro em memória recusa o segundo clique na hora.
TRAVA_SEGUNDOS = 60
PULSO_SEGUNDOS = 10
_EM_ANDAMENTO: dict[tuple[str, str], int] = {}   # (sandbox, jornada) -> passo rodando NESTE processo
VARIAVEIS_OCULTAS = {"yaml_c"}  # grandes demais para devolver; continuam guardadas para os passos seguintes


# ------------------------------------------------------------------ apoio puro (testável sem servidor)
class VariavelAusente(Exception):
    def __init__(self, nome: str):
        super().__init__(nome)
        self.nome = nome


def substituir(valor, vars_: dict):
    """Troca {variavel} pelo valor guardado. Uma string que é exatamente "{var}" vira o valor com o tipo original."""
    if isinstance(valor, str):
        inteiro = _VAR.fullmatch(valor)
        if inteiro:
            if inteiro.group(1) not in vars_:
                raise VariavelAusente(inteiro.group(1))
            return vars_[inteiro.group(1)]

        def troca(m):
            if m.group(1) not in vars_:
                raise VariavelAusente(m.group(1))
            return str(vars_[m.group(1)])
        return _VAR.sub(troca, valor)
    if isinstance(valor, list):
        return [substituir(v, vars_) for v in valor]
    if isinstance(valor, dict):
        return {k: substituir(v, vars_) for k, v in valor.items()}
    return valor


_SEM_VALOR = object()


def pegar(dado, caminho: str):
    """Caminho com ponto ("oferta_no_mercado.faixa.referencia_usd", "0.corpo"). _SEM_VALOR se não existir."""
    for parte in caminho.split("."):
        try:
            dado = dado[int(parte)] if isinstance(dado, list) else dado[parte]
        except (KeyError, IndexError, ValueError, TypeError):
            return _SEM_VALOR
    return dado


def conferir(espera: dict, status: int, corpo, vars_: dict) -> list[str]:
    """Diferenças entre o que o roteiro espera e o que veio. Lista vazia = confere."""
    divergencias = []
    if status != espera["status"]:
        divergencias.append(f"status: esperado {espera['status']}, veio {status}")
    for caminho, esperado in (espera.get("campos") or {}).items():
        try:
            esperado = substituir(esperado, vars_)
        except VariavelAusente as e:
            divergencias.append(f"{caminho}: falta a variável {e.nome}")
            continue
        veio = pegar(corpo, caminho)
        if veio is _SEM_VALOR:
            divergencias.append(f"{caminho}: esperado {esperado!r}, campo ausente")
        elif veio != esperado:
            divergencias.append(f"{caminho}: esperado {esperado!r}, veio {veio!r}")
    return divergencias


def guardar(regras: dict, corpo) -> tuple[dict, list[str]]:
    """Valores novos que o passo produz (ex.: caso_id, código da mensagem). Devolve (valores, faltando)."""
    novos, faltando = {}, []
    for nome, cfg in (regras or {}).items():
        valor = pegar(corpo, cfg["caminho"])
        if valor is not _SEM_VALOR and cfg.get("regex") and isinstance(valor, str):
            m = re.search(cfg["regex"], valor)
            valor = m.group(1) if m else _SEM_VALOR
        if valor is _SEM_VALOR or valor is None:
            faltando.append(nome)
        else:
            novos[nome] = valor
    return novos, faltando


def _resumo_passo(p: dict | None) -> dict | None:
    if p is None:
        return None
    return {"n": p["n"], "descricao": p["descricao"], "persona": p["persona"], "persona_nome": p["persona_nome"],
            "tela": p["tela"], "metodo": p["metodo"], "rota": p["rota"], **({"fala": p["fala"]} if "fala" in p else {})}


def _visiveis(vars_: dict) -> dict:
    return {k: v for k, v in vars_.items() if k not in VARIAVEIS_OCULTAS}


def _jornada(jornada_id: str) -> dict:
    j = roteiro.jornada(jornada_id)
    if j is None:
        raise NaoEncontrado(f"Jornada '{jornada_id}' não existe. Use sofia, moretti ou extras.")
    return j


# ------------------------------------------------------------------ chamada interna ao próprio app
async def _chamar(app, metodo: str, rota: str, cabecalhos: dict, corpo, cliente) -> tuple[int, object]:
    """Executa a rota do passo dentro do mesmo app ASGI (com middlewares, permissões e tratamento de erros)."""
    partes = urlsplit(rota)
    dados = b"" if corpo is None else json.dumps(corpo).encode()
    headers = [(b"host", b"tour.interno")]
    if corpo is not None:
        headers += [(b"content-type", b"application/json"), (b"content-length", str(len(dados)).encode())]
    headers += [(str(k).lower().encode(), str(v).encode()) for k, v in cabecalhos.items()]
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": metodo.upper(),
        "scheme": "http", "path": partes.path, "raw_path": partes.path.encode(), "root_path": "",
        "query_string": partes.query.encode(), "headers": headers,
        "client": cliente or ("tour.interno", 0), "server": ("tour.interno", 80), "state": {},
    }
    fim = asyncio.Event()
    entregue = False
    estado = {"status": None, "corpo": bytearray()}

    async def receive():
        nonlocal entregue
        if not entregue:
            entregue = True
            return {"type": "http.request", "body": dados, "more_body": False}
        await fim.wait()
        return {"type": "http.disconnect"}

    async def send(msg):
        if msg["type"] == "http.response.start":
            estado["status"] = msg["status"]
        elif msg["type"] == "http.response.body":
            estado["corpo"] += msg.get("body", b"")
            if not msg.get("more_body", False):
                fim.set()

    await app(scope, receive, send)
    texto = bytes(estado["corpo"]).decode("utf-8", errors="replace")
    try:
        corpo_resp = json.loads(texto) if texto else None
    except json.JSONDecodeError:
        corpo_resp = {"texto": texto[:500]}
    return estado["status"] or 500, corpo_resp


def _cabecalhos_de_origem(request: Request) -> dict:
    """O limite de sandboxes por IP vale também para o tour: repassa o X-Forwarded-For do visitante."""
    xff = request.headers.get("x-forwarded-for")
    return {"X-Forwarded-For": xff} if xff else {}


# ------------------------------------------------------------------ banco (rodam no threadpool)
def _ler_progresso(fabrica, sb: str, jornada_id: str) -> dict | None:
    with transacao(fabrica) as s:
        sandboxes.conferir_ativo(s, sb)  # vencido ou desconhecido -> 410, nada é executado
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb,
                                                  TourProgresso.jornada == jornada_id)).first()
        if t is None:
            return None
        return {"proximo": t.proximo, "em_execucao": t.em_execucao, "variaveis": dict(t.variaveis or {}),
                "historico": list(t.historico or [])}


def _iniciar(fabrica, sb: str, jornada_id: str, variaveis: dict, registro: dict) -> None:
    with transacao(fabrica) as s:
        s.add(TourProgresso(sandbox_id=sb, jornada=jornada_id, proximo=2, variaveis=variaveis,
                            historico=[registro], atualizado_em=agora_real()))


def _reservar(fabrica, sb: str, jornada_id: str, n: int) -> dict:
    """Marca o passo n como em execução (transação serializada). Só passa se n for o próximo passo."""
    with transacao(fabrica) as s:
        sandboxes.conferir_ativo(s, sb)  # vencido ou desconhecido -> 410, nada é executado
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb,
                                                  TourProgresso.jornada == jornada_id)).first()
        if t is None:
            raise TransicaoInvalida(
                f"A jornada '{jornada_id}' ainda não começou neste sandbox. Execute o passo 1 (ele cria um "
                "sandbox novo só para a jornada).", proximo=1)
        agora = agora_real()
        if t.em_execucao is not None and t.em_execucao_desde is not None \
                and agora - utc(t.em_execucao_desde) < timedelta(seconds=TRAVA_SEGUNDOS):
            raise TransicaoInvalida(f"O passo {t.em_execucao} ainda está em execução. Aguarde a resposta.",
                                    proximo=t.proximo, em_execucao=t.em_execucao)
        if n != t.proximo:
            raise TransicaoInvalida(
                f"O próximo passo da jornada '{jornada_id}' é o {t.proximo}"
                + (" (a jornada já terminou)." if t.proximo > len(_jornada(jornada_id)["passos"]) else "."),
                proximo=t.proximo)
        t.em_execucao, t.em_execucao_desde, t.atualizado_em = n, agora, agora
        return dict(t.variaveis or {})


def _renovar(fabrica, sb: str, jornada_id: str, n: int) -> None:
    """Batimento: o passo n continua rodando, a trava não está abandonada."""
    with transacao(fabrica) as s:
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb,
                                                  TourProgresso.jornada == jornada_id)).first()
        if t is not None and t.em_execucao == n:
            t.em_execucao_desde = agora_real()


async def _bater(fabrica, sb: str, jornada_id: str, n: int) -> None:
    while True:
        await asyncio.sleep(PULSO_SEGUNDOS)
        await run_in_threadpool(_renovar, fabrica, sb, jornada_id, n)


def _concluir(fabrica, sb: str, jornada_id: str, n: int, novos: dict, registro: dict | None) -> None:
    """Libera a trava. O passo só AVANÇA se foi chamado e conferiu com o roteiro (registro["confere"]).
    Um resultado inesperado (500, 403 onde se esperava 200, campo diferente...) fica no histórico, mas a
    jornada não anda: o próximo clique é no MESMO passo (ou recomeça a jornada pelo passo 1)."""
    with transacao(fabrica) as s:
        t = s.scalars(select(TourProgresso).where(TourProgresso.sandbox_id == sb,
                                                  TourProgresso.jornada == jornada_id)).first()
        if t is None or t.em_execucao != n:
            return
        if registro is not None:
            t.historico = [*(t.historico or []), registro]
            if registro["confere"]:
                t.variaveis = {**(t.variaveis or {}), **novos}
                t.proximo = n + 1
        t.em_execucao, t.em_execucao_desde, t.atualizado_em = None, None, agora_real()


# ------------------------------------------------------------------ rotas
def _resposta(j: dict, n: int, sb: str, rota: str, status: int, corpo, esperado: dict, divergencias: list[str],
              vars_: dict, guardado: list[str], faltando: list[str]) -> dict:
    passos = j["passos"]
    passo = passos[n - 1]
    avancou = not divergencias
    if not avancou:  # não confere: a jornada fica parada neste passo
        return {
            "jornada": j["id"], "titulo": j["titulo"], "n": n, "total": len(passos), "sandbox": sb,
            "passo": _resumo_passo(passo), "rota_chamada": rota,
            "resposta": {"status": status, "corpo": corpo}, "esperado": esperado,
            "confere": False, "avancou": False, "divergencias": divergencias,
            "guardado": [], "nao_guardado": faltando, "variaveis": _visiveis(vars_),
            "proximo": n, "proximo_passo": _resumo_passo(passo), "concluida": False,
            "aviso": ("O passo foi executado, mas o resultado não é o que o roteiro espera. A jornada NÃO "
                      "avançou: tente o mesmo passo de novo ou recomece a jornada pelo passo 1. FICTÍCIO."),
        }
    proximo = passos[n] if n < len(passos) else None
    return {
        "jornada": j["id"], "titulo": j["titulo"], "n": n, "total": len(passos), "sandbox": sb,
        "passo": _resumo_passo(passo),
        "rota_chamada": rota,
        "resposta": {"status": status, "corpo": corpo},
        "esperado": esperado,
        "confere": True,
        "avancou": True,
        "divergencias": divergencias,
        "guardado": guardado,
        "nao_guardado": faltando,
        "variaveis": _visiveis(vars_),
        "proximo": n + 1 if proximo else None,
        "proximo_passo": _resumo_passo(proximo),
        "concluida": proximo is None,
        "aviso": ("Demonstração FICTÍCIA: o passo foi executado de verdade, com as mesmas regras de uma "
                  "chamada normal."),
    }


async def executar_passo(request: Request, jornada_id: str, n: int, sb: str | None):
    j = _jornada(jornada_id)
    passos = j["passos"]
    if n < 1 or n > len(passos):
        raise NaoEncontrado(f"A jornada '{jornada_id}' tem passos de 1 a {len(passos)}.")
    passo = passos[n - 1]
    fabrica = request.app.state.fabrica
    app = request.app
    cliente = request.scope.get("client")

    if n == 1:  # cria o sandbox da jornada (mesma rota e mesmo limite por IP de quem abre a demo)
        status, corpo = await _chamar(app, passo["metodo"], passo["rota"], _cabecalhos_de_origem(request),
                                      passo["corpo"], cliente)
        if status != 200 or not isinstance(corpo, dict) or "sandbox" not in corpo:
            return JSONResponse(status_code=status, content=corpo)
        novos, faltando = guardar(passo["guardar"], corpo)
        novo_sb = novos["sandbox"]
        registro = {"n": 1, "status": status, "confere": True, "instante": agora_real().isoformat()}
        await run_in_threadpool(_iniciar, fabrica, novo_sb, jornada_id, novos, registro)
        esperado = {"status": passo["espera"]["status"], "campos": passo["espera"]["campos"]}
        return _resposta(j, 1, novo_sb, passo["rota"], status, corpo, esperado, [], novos, sorted(novos), faltando)

    if not sb:
        raise RegraViolada("Envie o cabeçalho X-Sandbox com o sandbox criado no passo 1 desta jornada.",
                           regra="x_sandbox_obrigatorio")
    chave = (sb, jornada_id)
    if chave in _EM_ANDAMENTO:  # outro clique ainda rodando neste processo: recusa na hora, sem olhar relógio
        raise TransicaoInvalida(f"O passo {_EM_ANDAMENTO[chave]} ainda está em execução. Aguarde a resposta.",
                                em_execucao=_EM_ANDAMENTO[chave])
    _EM_ANDAMENTO[chave] = n
    try:
        vars_ = await run_in_threadpool(_reservar, fabrica, sb, jornada_id, n)
    except BaseException:
        _EM_ANDAMENTO.pop(chave, None)
        raise
    registro = None
    novos: dict = {}
    batimento = asyncio.ensure_future(_bater(fabrica, sb, jornada_id, n))
    try:
        try:
            rota = substituir(passo["rota"], vars_)
            cabecalhos = substituir(passo["cabecalhos"], vars_)
            corpo_req = substituir(passo["corpo"], vars_) if passo["corpo"] is not None else None
        except VariavelAusente as e:
            raise RegraViolada(
                f"O passo {n} precisa de '{e.nome}', que um passo anterior não conseguiu guardar. Recomece a "
                "jornada pelo passo 1.", regra="roteiro_variavel_ausente", variavel=e.nome) from None
        cabecalhos = {**_cabecalhos_de_origem(request), **cabecalhos, "X-Sandbox": sb}
        if passo["persona"]:
            cabecalhos["X-Persona"] = passo["persona"]
        status, corpo = await _chamar(app, passo["metodo"], rota, cabecalhos, corpo_req, cliente)
        divergencias = conferir(passo["espera"], status, corpo, vars_)
        novos, faltando = guardar(passo["guardar"], corpo) if status < 400 else ({}, list(passo["guardar"]))
        registro = {"n": n, "status": status, "confere": not divergencias, "instante": agora_real().isoformat()}
        if divergencias:
            registro["divergencias"] = divergencias
    finally:
        batimento.cancel()
        try:
            await run_in_threadpool(_concluir, fabrica, sb, jornada_id, n, novos, registro)
        finally:
            _EM_ANDAMENTO.pop(chave, None)
    todas = {**vars_, **novos} if registro and registro["confere"] else vars_
    esperado = {"status": passo["espera"]["status"],
                "campos": {k: _tentar(substituir, v, todas) for k, v in (passo["espera"]["campos"] or {}).items()}}
    return _resposta(j, n, sb, rota, status, corpo, esperado, divergencias, todas, sorted(novos), faltando)


def _tentar(fn, valor, vars_):
    try:
        return fn(valor, vars_)
    except VariavelAusente:
        return valor


async def progresso(request: Request, jornada_id: str, sb: str) -> dict:
    j = _jornada(jornada_id)
    p = await run_in_threadpool(_ler_progresso, request.app.state.fabrica, sb, jornada_id)
    passos = j["passos"]
    proximo = 1 if p is None else p["proximo"]
    prox = passos[proximo - 1] if proximo <= len(passos) else None
    return {
        "jornada": j["id"], "titulo": j["titulo"], "sandbox": sb, "total": len(passos),
        "iniciada": p is not None,
        "proximo": proximo if prox else None,
        "proximo_passo": _resumo_passo(prox),
        "concluida": p is not None and prox is None,
        "em_execucao": None if p is None else p["em_execucao"],
        "historico": [] if p is None else p["historico"],
        # o último passo tentado não conferiu? A jornada está parada nele (veja `divergencias`).
        "parada_em": (p["historico"][-1] if p and p["historico"] and not p["historico"][-1]["confere"] else None),
        "variaveis": {} if p is None else _visiveis(p["variaveis"]),
        "telas_validas": sorted(rotulos.TELAS),
    }
