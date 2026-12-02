#!/usr/bin/env python3
"""
api_tester.py (v2) - Cartório Digital
=====================================
Testa a API de ponta a ponta. Só usa a biblioteca padrão (Python 3.9+).

Diferença para a versão antiga: em vez de só chamar cada rota com dados inventados
(o que dava 404 em quase todas as rotas de caso/quinhão), este testador conta a
história de verdade, como o front faz: cria um sandbox, comunica o falecimento,
confirma com os guardiões, acessa como beneficiário, escolhe a saída, executa...
Assim cada rota é exercitada com um 2xx real, e depois com os caminhos de erro.

Blocos de teste (use --only para escolher):
  cobertura     lê /openapi.json ao vivo e avisa de qualquer rota que nenhum teste chegou a usar
  jornada       história completa da Sofia (cadastro -> evento -> partilha -> execução -> auditoria)
  concorrencia  várias execuções simultâneas do mesmo quinhão: só pode passar UMA
  contestacao   contestar e decidir (com e sem documento externo)
  titular       publicar/revogar instrução, prova de vida, regras de soma 100%
  regras        jurisdição C ao vivo, motor/simular, permissões do cadastro de regras
  seguranca     permissões por papel, isolamento entre sandboxes, entradas maliciosas, vazamento de stack trace
  validacao     corpo inválido em TODAS as rotas com corpo (esperado 4xx, nunca 5xx)
  auditoria     cadeia de hash íntegra, 11 invariantes, adulteração detectada (precisa --include-destructive)
  assessor      busca ativa (8 dias sem resposta), fila do assessor, contatos e reenvio do código
  recusas       guardião discorda -> ANALISE_HUMANA -> analista arquiva
  demo          relógio (avançar/voltar), âncora Sepolia, limpeza de sandboxes, roteiro
  roteiro       EXECUTA os passos do GET /demo/roteiro (rota, corpo, status e campos esperados)
  mercado       mercado secundário (ponte com o D-9): lista de aprovados, bloqueios com código e motivo,
                venda do quinhão da Sofia, mercado comum, cancelamentos e gestão da lista
  front         o que a API entrega para o front: tour executado pelo servidor (passos e progresso), rótulos,
                personas com papel, meus casos das partes (Chiara), "Estou bem" com caso aberto, condições
                legíveis do executor, ofertas_abertas e código de acesso sem hífen

Uso:
    python api_tester.py                                   # http://localhost:8000
    python api_tester.py --base-url https://minha-api.onrender.com
    python api_tester.py --include-destructive             # também roda a simulação de adulteração
    python api_tester.py --only jornada,seguranca
Saída: report.md, report.json e código de saída 1 se houver FALHA.
"""
import argparse
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

SLOW_MS = 1500
TRACE_PATTERNS = [r"Traceback \(most recent call last\)", r'File "[^"]+\.py"', r"sqlalchemy\.", r"sqlite3\.",
                  r"\bat \w+\.\w+\(.*\.java", r"Internal Server Error"]


# ============================================================ HTTP + registro
class Api:
    def __init__(self, base, timeout, extra_headers):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.extra = extra_headers
        self.log = []                 # todas as chamadas (para cobertura e relatório)
        self.lock = threading.Lock()
        self.templates = []           # (metodo, regex, template) vindos do OpenAPI

    def set_spec(self, paths):
        for tpl, item in paths.items():
            rx = re.compile("^" + re.sub(r"\{[^}]+\}", r"[^/]+", re.escape(tpl).replace(r"\{", "{").replace(r"\}", "}")) + "$")
            for m in item:
                if m in ("get", "post", "put", "patch", "delete"):
                    self.templates.append((m.upper(), rx, tpl))

    def _template(self, method, path):
        p = path.split("?")[0]
        for m, rx, tpl in self.templates:
            if m == method and rx.match(p):
                return tpl
        return None

    def call(self, method, path, headers=None, body=None, raw=None):
        h = {"Accept": "application/json", **self.extra, **(headers or {})}
        data = None
        if raw is not None:
            data = raw if isinstance(raw, bytes) else raw.encode()
            h.setdefault("Content-Type", "application/json")
        elif body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        t0 = time.perf_counter()
        status, text, err = None, "", None
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, text = r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            status, text = e.code, e.read().decode("utf-8", "replace")
        except Exception as e:  # recusada, timeout...
            err = repr(e)
        ms = (time.perf_counter() - t0) * 1000
        try:
            js = json.loads(text) if text.strip() else None
        except ValueError:
            js = None
        res = Res(status, js, text, ms, err, method, path)
        with self.lock:
            self.log.append({"method": method, "path": path, "template": self._template(method, path),
                             "status": status, "ms": round(ms), "error": err})
        return res


class Res:
    def __init__(self, status, js, text, ms, err, method, path):
        self.status, self.json, self.text, self.ms, self.err, self.method, self.path = status, js, text, ms, err, method, path

    def __repr__(self):
        return f"{self.method} {self.path} -> {self.status} {self.text[:160]!r}"


# ============================================================ resultados
class Results:
    def __init__(self):
        self.items = []   # dict(bloco, nome, ok, nivel, detalhe)
        self.bloco = "-"
        self.lock = threading.Lock()

    def check(self, nome, cond, detalhe="", nivel="FALHA"):
        """cond verdadeiro = passou. nivel: FALHA (quebra o exit code), AVISO ou INFO."""
        with self.lock:
            self.items.append({"bloco": self.bloco, "nome": nome, "ok": bool(cond), "nivel": nivel,
                               "detalhe": str(detalhe)[:600] if not cond else ""})
        return bool(cond)

    def expect(self, nome, res, status, **kw):
        stat = status if isinstance(status, (tuple, list, set)) else (status,)
        ok = res.status in stat
        return self.check(nome, ok, f"esperava {'/'.join(map(str, stat))}, veio {res.status}: {res.text[:300]}", **kw)


# ============================================================ helpers de cenário
class SemSandbox(Exception):
    """A API recusou criar mais um sandbox (429: limite de demos por hora)."""


class World:
    """Um sandbox novo + atalhos de chamada."""

    def __init__(self, api, R):
        self.api, self.R = api, R
        r = api.call("POST", "/api/demo/sandbox")
        if r.status == 429:
            raise SemSandbox(r.text[:200])
        R.expect("POST /demo/sandbox cria sandbox", r, 200)
        R.check("POST /demo/sandbox traz expira_em", bool((r.json or {}).get("expira_em")), r, "AVISO")
        self.sb = (r.json or {}).get("sandbox")
        self.personas = {p["chave"]: p for p in (r.json or {}).get("personas", [])}

    def h(self, persona=None, **extra):
        h = {"X-Sandbox": self.sb, **extra}
        if persona:
            h["X-Persona"] = persona
        return h

    def get(self, path, persona=None, **extra):
        return self.api.call("GET", path, self.h(persona, **extra))

    def post(self, path, persona=None, body=None, **extra):
        return self.api.call("POST", path, self.h(persona, **extra), body if body is not None else None)

    def gaveta(self, persona):
        r = self.get("/api/demo/documentos", persona)
        return [{k: v for k, v in d.items() if k != "assinatura_confere"} for d in (r.json or [])], r

    def doc(self, persona, tipo, dados=None):
        docs, _ = self.gaveta(persona)
        for d in docs:
            if d["tipo"] == tipo and (dados is None or d["dados"] == dados):
                return d
        raise KeyError(f"{persona} não tem documento {tipo}")

    def abrir_caso_antonio(self, confirmar=("helena", "rui")):
        """Pedro comunica o falecimento do António; guardiões confirmam. Devolve (caso_id, resposta_evento)."""
        atestado = self.doc("pedro", "atestado_obito", {"local": "Aurora", "ficticio": "sim"})
        ev = self.post("/api/eventos", "pedro", {"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]})
        cid = (ev.json or {}).get("caso_id")
        for g in confirmar:
            self.post(f"/api/casos/{cid}/confirmacoes", g)
        return cid, ev

    def codigo_sofia(self):
        cx = self.get("/api/caixa-de-entrada", "sofia")
        for m in (cx.json or []):
            mt = re.search(r"código (\S+?)[\s.]", m.get("corpo", "") + " ")
            if mt:
                return mt.group(1), cx
        return None, cx

    def quinhao_sofia_ate_pronto(self):
        """Leva o quinhão da Sofia até escolha feita (falta só vencer o prazo). Devolve quinhao_id."""
        cid, _ = self.abrir_caso_antonio()
        codigo, _ = self.codigo_sofia()
        a = self.post("/api/acesso", "sofia", {"codigo": codigo})
        qid = (a.json or {}).get("quinhao_id")
        docs = {d["tipo"]: d for d in self.gaveta("sofia")[0]}
        self.post(f"/api/quinhoes/{qid}/identidade", "sofia",
                  {"documento": docs["identidade"], "placar_facial_simulado": 0.96, "outros_documentos": [docs["vinculo"]]})
        self.post(f"/api/quinhoes/{qid}/documentos", "sofia", {"documento": docs["residencia_fiscal"]})
        self.post(f"/api/quinhoes/{qid}/revisao", "ana", {"decisao": "concluir", "justificativa": "ok (teste)"})
        self.post(f"/api/quinhoes/{qid}/escolha", "sofia", {"saida": "portabilidade_custodiante"})
        return qid, cid


def vazou_stack(texto):
    return next((p for p in TRACE_PATTERNS if re.search(p, texto or "")), None)


# ============================================================ blocos
def bloco_jornada(api, R):
    w = World(api, R)
    if not w.sb:
        return
    R.expect("GET /demo/personas lista as personas", w.get("/api/demo/personas"), 200)
    R.check("sandbox traz 22 personas (20 das famílias e da equipe + Inês e Otto do mercado)", len(w.personas) == 22,
            f"vieram {len(w.personas)}", "AVISO")
    R.expect("GET /demo/relogio", w.get("/api/demo/relogio"), 200)
    R.expect("GET /titular/sucessao (António)", w.get("/api/titular/sucessao", "antonio"), 200)
    R.expect("GET /regras", w.get("/api/regras"), 200)
    docs, r = w.gaveta("pedro")
    R.expect("GET /demo/documentos (Pedro)", r, 200)

    atestado = w.doc("pedro", "atestado_obito", {"local": "Aurora", "ficticio": "sim"})
    ev = w.post("/api/eventos", "pedro", {"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]})
    R.expect("POST /eventos comunica falecimento", ev, 200)
    R.check("evento nasce em AGUARDANDO_CONFIRMACOES", (ev.json or {}).get("estado") == "AGUARDANDO_CONFIRMACOES", ev)
    cid = (ev.json or {}).get("caso_id")
    R.check("evento devolve protocolo", bool((ev.json or {}).get("protocolo")), ev, "AVISO")

    R.expect("GET /casos (analista)", w.get("/api/casos", "ana"), 200)
    c = w.get(f"/api/casos/{cid}", "pedro")
    R.expect("GET /casos/{id}", c, 200)

    r1 = w.post(f"/api/casos/{cid}/confirmacoes", "helena")
    R.expect("1ª confirmação (Helena)", r1, 200)
    R.check("1 de 2 confirmações NÃO libera o caso", (r1.json or {}).get("estado") == "AGUARDANDO_CONFIRMACOES", r1)
    R.expect("confirmação repetida da mesma pessoa é recusada", w.post(f"/api/casos/{cid}/confirmacoes", "helena"), 422)
    R.expect("quem comunicou (Pedro) não pode confirmar", w.post(f"/api/casos/{cid}/confirmacoes", "pedro"), 403)
    r2 = w.post(f"/api/casos/{cid}/confirmacoes", "rui")
    R.expect("2ª confirmação (Rui)", r2, 200)
    R.check("2 de 3 confirmações levam a EM_PARTILHA", (r2.json or {}).get("estado") == "EM_PARTILHA", r2)

    codigo, cx = w.codigo_sofia()
    R.expect("GET /caixa-de-entrada (Sofia)", cx, 200)
    R.check("há código de acesso na mensagem", bool(codigo), cx.text[:200])
    msg = " ".join(m.get("corpo", "") for m in (cx.json or []))
    R.check("mensagem é discreta (sem valores nem 'cotas')", "US$" not in msg and "cotas" not in msg, msg[:200])
    R.expect("GET /meus-quinhoes", w.get("/api/meus-quinhoes", "sofia"), 200)

    R.expect("código errado no /acesso é recusado", w.post("/api/acesso", "sofia", {"codigo": "00-0000"}), (403, 404, 422))
    a = w.post("/api/acesso", "sofia", {"codigo": codigo})
    R.expect("POST /acesso com o código certo", a, 200)
    qid = (a.json or {}).get("quinhao_id")
    R.expect("GET /quinhoes/{id}", w.get(f"/api/quinhoes/{qid}", "sofia"), 200)
    R.expect("simulação antes de verificar identidade é recusada", w.get(f"/api/quinhoes/{qid}/simulacao", "sofia"), (403, 422))

    docs = {d["tipo"]: d for d in w.gaveta("sofia")[0]}
    ident = w.post(f"/api/quinhoes/{qid}/identidade", "sofia",
                   {"documento": docs["identidade"], "placar_facial_simulado": 0.96, "outros_documentos": [docs["vinculo"]]})
    R.expect("POST /quinhoes/{id}/identidade", ident, 200)
    R.check("falta residência fiscal -> PEDE_DOCUMENTOS", (ident.json or {}).get("estado") == "PEDE_DOCUMENTOS", ident)
    q = w.get(f"/api/quinhoes/{qid}", "sofia")
    R.check("parecer explica o que falta", "residência fiscal" in json.dumps(q.json or {}, ensure_ascii=False), q.text[:300])

    d = w.post(f"/api/quinhoes/{qid}/documentos", "sofia", {"documento": docs["residencia_fiscal"]})
    R.expect("POST /quinhoes/{id}/documentos", d, 200)
    fila = w.get("/api/analista/fila", "ana")
    R.expect("GET /analista/fila", fila, 200)
    R.check("fila do analista tem a revisão", bool((fila.json or {}).get("revisoes")), fila.text[:300])
    rev = w.post(f"/api/quinhoes/{qid}/revisao", "ana", {"decisao": "concluir", "justificativa": "ok (teste)"})
    R.expect("POST /quinhoes/{id}/revisao", rev, 200)

    sim = w.get(f"/api/quinhoes/{qid}/simulacao", "sofia")
    R.expect("GET /quinhoes/{id}/simulacao", sim, 200)
    saidas = {s.get("saida"): s for s in (sim.json or []) if isinstance(s, dict)}
    R.check("simulação oferece portabilidade e resgate", {"portabilidade_custodiante", "resgate"} <= set(saidas), sim.text[:300])
    if "resgate" in saidas and "portabilidade_custodiante" in saidas:
        R.check("portabilidade sem penalidade e resgate com penalidade",
                saidas["portabilidade_custodiante"].get("penalidade_usd") == 0 and (saidas["resgate"].get("penalidade_usd") or 0) > 0,
                saidas, "AVISO")
        liq = saidas["resgate"].get("liquido_usd")
        R.check("resgate: líquido = bruto - penalidade - tarifa",
                liq is not None and abs(liq - (saidas["resgate"]["bruto_usd"] - saidas["resgate"]["penalidade_usd"]
                                               - saidas["resgate"]["tarifa_usd"])) < 0.01, saidas["resgate"], "AVISO")

    R.expect("saída inventada é recusada", w.post(f"/api/quinhoes/{qid}/escolha", "sofia", {"saida": "doar_pra_lua"}), (403, 422))
    esc = w.post(f"/api/quinhoes/{qid}/escolha", "sofia", {"saida": "portabilidade_custodiante"})
    R.expect("POST /quinhoes/{id}/escolha", esc, 200)

    R.expect("GET /executor/fila", w.get("/api/executor/fila", "eduardo"), 200)
    chave = "teste-" + str(time.time())
    antes = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": chave}))
    R.expect("executar ANTES do prazo vencer é bloqueado", antes, 422)
    R.check("bloqueio lista 'prazo_vencido' em pendentes", "prazo_vencido" in json.dumps(antes.json or {}), antes.text[:300])
    R.expect("executar sem Idempotency-Key -> 422", w.post(f"/api/quinhoes/{qid}/executar", "eduardo"), 422)

    rel = w.post("/api/demo/relogio/avancar", None, {"dias": 31})
    R.expect("POST /demo/relogio/avancar", rel, 200)
    ok = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": chave + "-b"}))
    R.expect("executar DEPOIS do prazo", ok, 200)
    R.check("execução é portabilidade_custodiante", (ok.json or {}).get("tipo") == "portabilidade_custodiante", ok)
    outra = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": chave + "-c"}))
    R.expect("2ª execução com outra chave é recusada (409)", outra, 409)
    mesma = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": chave + "-b"}))
    R.check("repetir a MESMA chave devolve o mesmo resultado ou 409, nunca 5xx",
            mesma.status in (200, 409) and (mesma.status == 409 or (mesma.json or {}).get("execucao_id") == (ok.json or {}).get("execucao_id")),
            mesma)
    R.expect("GET /casos/{id} após execução", w.get(f"/api/casos/{cid}", "ana"), 200)
    R.expect("GET /auditoria (auditor)", w.get("/api/auditoria", "auditoria"), 200)
    R.expect("GET /auditoria?caso= filtra", w.get(f"/api/auditoria?caso={cid}", "auditoria"), 200)
    v = w.get("/api/auditoria/verificar")
    R.check("cadeia de auditoria íntegra após a jornada", (v.json or {}).get("integra") is True, v)
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes OK após a jornada", (inv.json or {}).get("ok") is True, inv.text[:400])

    # --- evento SEM atestado: o documento chega depois por /casos/{id}/documentos
    w2 = World(api, R)
    ev2 = w2.post("/api/eventos", "pedro", {"titular": "antonio", "jurisdicao_obito": "A", "documentos": []})
    R.expect("evento sem documentos é aceito (fica pendente)", ev2, 200)
    cid2 = (ev2.json or {}).get("caso_id")
    c0 = w2.get(f"/api/casos/{cid2}", "pedro")
    R.check("caso sem atestado lista o documento faltando", bool((c0.json or {}).get("documentos_evento_faltando")), c0.text[:300])
    for g in ("helena", "rui"):
        w2.post(f"/api/casos/{cid2}/confirmacoes", g)
    c1 = w2.get(f"/api/casos/{cid2}", "pedro")
    R.check("sem atestado o caso NÃO avança para EM_PARTILHA", (c1.json or {}).get("estado") != "EM_PARTILHA", c1.text[:300])
    docs_p, _ = w2.gaveta("pedro")
    ruim = next((d for d in docs_p if d["tipo"] == "atestado_obito" and "alterada" in json.dumps(d["dados"])), None)
    if ruim:
        rr = w2.post(f"/api/casos/{cid2}/documentos", "pedro", {"documento": ruim})
        c_ruim = w2.get(f"/api/casos/{cid2}", "pedro")
        R.check("atestado adulterado enviado depois também não vale",
                rr.status in (400, 403, 422) or bool((c_ruim.json or {}).get("documentos_evento_faltando")), rr)
    bom = w2.doc("pedro", "atestado_obito", {"local": "Aurora", "ficticio": "sim"})
    envio = w2.post(f"/api/casos/{cid2}/documentos", "pedro", {"documento": bom})
    R.expect("POST /casos/{id}/documentos (atestado válido)", envio, 200)
    c2 = w2.get(f"/api/casos/{cid2}", "pedro")
    R.check("com o atestado válido nada mais falta", not (c2.json or {}).get("documentos_evento_faltando"), c2.text[:300])


def bloco_concorrencia(api, R):
    w = World(api, R)
    qid, _ = w.quinhao_sofia_ate_pronto()
    w.post("/api/demo/relogio/avancar", None, {"dias": 31})
    N = 10
    barreira = threading.Barrier(N)

    def tentar(i):
        barreira.wait()
        return api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": f"conc-{i}"}))

    with ThreadPoolExecutor(N) as ex:
        rs = list(ex.map(tentar, range(N)))
    cont = defaultdict(int)
    for r in rs:
        cont[r.status] += 1
    R.check(f"{N} execuções simultâneas: exatamente UMA dá 200", cont[200] == 1, dict(cont))
    R.check("nenhuma execução simultânea deu 5xx", not any((r.status or 0) >= 500 or r.status is None for r in rs), dict(cont))
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes continuam OK depois da corrida", (inv.json or {}).get("ok") is True, inv.text[:300])

    # mesma chave de idempotência em paralelo
    w2 = World(api, R)
    qid2, _ = w2.quinhao_sofia_ate_pronto()
    w2.post("/api/demo/relogio/avancar", None, {"dias": 31})
    barreira2 = threading.Barrier(N)

    def mesma(i):
        barreira2.wait()
        return api.call("POST", f"/api/quinhoes/{qid2}/executar", w2.h("eduardo", **{"Idempotency-Key": "chave-unica"}))

    with ThreadPoolExecutor(N) as ex:
        rs2 = list(ex.map(mesma, range(N)))
    c2 = defaultdict(int)
    for r in rs2:
        c2[r.status] += 1
    ids = {(r.json or {}).get("execucao_id") for r in rs2 if r.status == 200}
    R.check("mesma Idempotency-Key em paralelo: nunca 2 execuções diferentes", len(ids) <= 1 and not any((r.status or 0) >= 500 for r in rs2), dict(c2))


def bloco_contestacao(api, R):
    w = World(api, R)
    cid, _ = w.abrir_caso_antonio()
    R.expect("contestação sem motivo -> 422", w.post(f"/api/casos/{cid}/contestacoes", "sofia", {}), 422)
    c = w.post(f"/api/casos/{cid}/contestacoes", "sofia", {"motivo": "Discordo (teste automatizado)"})
    R.expect("POST /casos/{id}/contestacoes", c, 200)
    coid = (c.json or {}).get("contestacao_id")
    R.check("contestação devolve alcance", (c.json or {}).get("alcance") in ("caso", "quinhao"), c)
    fila = w.get("/api/analista/fila", "ana")
    R.check("contestação aparece na fila do analista", bool((fila.json or {}).get("contestacoes")), fila.text[:300])

    R.expect("só analista decide contestação (Sofia -> 403)",
             w.post(f"/api/contestacoes/{coid}/decisao", "sofia",
                    {"decisao": "improcedente", "justificativa": "x", "documento_externo": "DOC-1"}), 403)
    R.expect("decisão sem documento externo -> 422", w.post(f"/api/contestacoes/{coid}/decisao", "ana",
                                                           {"decisao": "improcedente", "justificativa": "x"}), 422)
    R.expect("decisão com valor inválido é recusada",
             w.post(f"/api/contestacoes/{coid}/decisao", "ana",
                    {"decisao": "talvez", "justificativa": "x", "documento_externo": "DOC-1"}), (400, 422))
    d = w.post(f"/api/contestacoes/{coid}/decisao", "ana",
               {"decisao": "improcedente", "justificativa": "Sem fundamento (teste)", "documento_externo": "DOC-EXT-1"})
    R.expect("POST /contestacoes/{id}/decisao", d, 200)
    R.expect("decidir a mesma contestação de novo é recusado", w.post(
        f"/api/contestacoes/{coid}/decisao", "ana",
        {"decisao": "improcedente", "justificativa": "x", "documento_externo": "DOC-EXT-1"}), (409, 422))
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes OK após contestação", (inv.json or {}).get("ok") is True, inv.text[:300])


def bloco_titular(api, R):
    w = World(api, R)
    suc = w.get("/api/titular/sucessao", "antonio")
    R.expect("GET /titular/sucessao", suc, 200)
    vig = next((i for i in (suc.json or {}).get("historico", []) if i.get("estado") == "VIGENTE"), None)
    R.check("António tem instrução VIGENTE", vig is not None, suc.text[:300])
    guardioes = ["helena", "rui", "joana"]
    ok_body = {"indicacoes": [{"beneficiario": "sofia", "percentual": 60}, {"beneficiario": "pedro", "percentual": 40}],
               "guardioes": guardioes, "observacao": "teste automatizado"}
    p = w.post("/api/titular/instrucoes", "antonio", ok_body)
    R.expect("POST /titular/instrucoes (60/40)", p, 200)
    suc2 = w.get("/api/titular/sucessao", "antonio")
    vigentes = [i for i in (suc2.json or {}).get("historico", []) if i.get("estado") == "VIGENTE"]
    R.check("só UMA instrução vigente depois de publicar", len(vigentes) == 1, len(vigentes))
    R.check("versão anterior virou SUBSTITUIDA",
            any(i.get("estado") == "SUBSTITUIDA" for i in (suc2.json or {}).get("historico", [])), suc2.text[:300])

    def tenta(nome, body, esperado=(400, 422), **kw):
        R.expect(nome, w.post("/api/titular/instrucoes", "antonio", body), esperado, **kw)

    tenta("percentuais somando 99% são recusados", {**ok_body, "indicacoes": [{"beneficiario": "sofia", "percentual": 59}, {"beneficiario": "pedro", "percentual": 40}]})
    tenta("percentuais somando 101% são recusados", {**ok_body, "indicacoes": [{"beneficiario": "sofia", "percentual": 61}, {"beneficiario": "pedro", "percentual": 40}]})
    tenta("beneficiário repetido é recusado", {**ok_body, "indicacoes": [{"beneficiario": "sofia", "percentual": 50}, {"beneficiario": "sofia", "percentual": 50}]})
    tenta("percentual negativo é recusado", {**ok_body, "indicacoes": [{"beneficiario": "sofia", "percentual": 150}, {"beneficiario": "pedro", "percentual": -50}]})
    tenta("lista de indicações vazia é recusada", {**ok_body, "indicacoes": []})
    tenta("beneficiário inexistente é recusado", {**ok_body, "indicacoes": [{"beneficiario": "fulano", "percentual": 60}, {"beneficiario": "pedro", "percentual": 40}]}, (400, 404, 422))
    tenta("percentual como texto -> 422", {**ok_body, "indicacoes": [{"beneficiario": "sofia", "percentual": "sessenta"}, {"beneficiario": "pedro", "percentual": 40}]})
    R.expect("só titular publica instrução (Sofia -> 403)", w.post("/api/titular/instrucoes", "sofia", ok_body), 403)
    R.expect("quem não tem instrução (Sofia) não revoga nada", w.post("/api/titular/instrucoes/revogar", "sofia"), (403, 422))
    R.expect("equipe (analista) não revoga instrução de cliente", w.post("/api/titular/instrucoes/revogar", "ana"), (403, 422))
    R.expect("POST /titular/instrucoes/revogar", w.post("/api/titular/instrucoes/revogar", "antonio"), 200)
    R.expect("POST /titular/prova-de-vida", w.post("/api/titular/prova-de-vida", "antonio"), 200)
    R.expect("POST /sistema/verificar-inatividade", w.post("/api/sistema/verificar-inatividade"), 200)

    # prova de vida revoga caso em andamento
    w2 = World(api, R)
    cid, _ = w2.abrir_caso_antonio(confirmar=())
    R.expect("instrução congelada: não pode revogar com caso aberto", w2.post("/api/titular/instrucoes/revogar", "antonio"), 422)
    R.expect("instrução congelada: não pode publicar nova versão com caso aberto", w2.post("/api/titular/instrucoes", "antonio", ok_body), (409, 422), nivel="AVISO")
    pv = w2.post("/api/titular/prova-de-vida", "antonio")
    R.expect("prova de vida com caso aberto", pv, 200)
    c = w2.get(f"/api/casos/{cid}", "ana")
    R.check("prova de vida REVOGA o caso em andamento", "REVOGADO" in json.dumps(c.json or {}).upper() or (c.json or {}).get("estado") in ("REVOGADO", "ENCERRADO"),
            f"estado do caso: {(c.json or {}).get('estado')}")
    pub = api.call("POST", "/api/publico/sou-beneficiario", None, {"nome": "Sofia Almeida", "data_nascimento": "1992-05-20"})
    pub2 = api.call("POST", "/api/publico/sou-beneficiario", None, {"nome": "Ninguém Existe", "data_nascimento": "1900-01-01"})
    R.expect("POST /publico/sou-beneficiario", pub, 200)
    R.check("sou-beneficiario responde IGUAL para quem existe e quem não existe", pub.json == pub2.json, (pub.json, pub2.json))


def bloco_regras(api, R):
    w = World(api, R)
    corpo = {"jurisdicao_obito": "A", "residencia": "C", "valor_usd": 30000}
    R.expect("motor/simular com jurisdição C ausente -> 422", w.post("/api/motor/simular", None, corpo), 422)
    y = api.call("GET", "/api/regras/exemplo-C")
    R.expect("GET /regras/exemplo-C", y, 200)
    yaml_c = (y.json or {}).get("yaml", "")
    R.expect("cadastrar regra como Sofia -> 403", w.post("/api/regras", "sofia", {"yaml": yaml_c}), 403)
    R.expect("cadastrar regra como executor -> 403", w.post("/api/regras", "eduardo", {"yaml": yaml_c}), 403)
    R.expect("YAML inválido -> 422", w.post("/api/regras", "ana", {"yaml": "isso: [não é: regra"}), (400, 422))
    R.expect("YAML vazio -> 422", w.post("/api/regras", "ana", {"yaml": ""}), (400, 422))
    cad = w.post("/api/regras", "ana", {"yaml": yaml_c})
    R.expect("POST /regras (analista cadastra C)", cad, 200)
    s = w.post("/api/motor/simular", None, corpo)
    R.expect("POST /motor/simular com C cadastrada", s, 200)
    j = s.json or {}
    R.check("motor aplica a regra mais exigente (3 confirmações)", (j.get("confirmacoes") or {}).get("necessarias") == 3, s.text[:300])
    R.check("motor devolve saídas permitidas", bool(j.get("saidas_permitidas")), s.text[:300], "AVISO")
    lista = w.get("/api/regras")
    R.check("GET /regras inclui C depois de cadastrada", "C" in [x.get("jurisdicao") for x in (lista.json or [])], lista.text[:200])
    R.expect("motor/simular com idade negativa -> 4xx", w.post("/api/motor/simular", None, {**corpo, "idade": -5}), (400, 422), nivel="AVISO")
    R.expect("motor/simular com valor negativo -> 4xx", w.post("/api/motor/simular", None, {**corpo, "valor_usd": -1}), (400, 422), nivel="AVISO")
    m = api.call("GET", "/api/maquinas")
    R.expect("GET /maquinas", m, 200)
    R.check("máquinas: instrucao, caso e quinhao", set((m.json or {})) >= {"instrucao", "caso", "quinhao"}, m.text[:200])
    R.expect("GET /saude", api.call("GET", "/api/saude"), 200)


def bloco_seguranca(api, R):
    w = World(api, R)
    cid, _ = w.abrir_caso_antonio()

    # --- permissões por papel (rota, método, persona proibida, corpo)
    proibidos = [
        ("GET", "/api/titular/sucessao", "sofia", None),
        ("GET", "/api/casos", "sofia", None),
        ("GET", "/api/analista/fila", "sofia", None),
        ("GET", "/api/analista/fila", "eduardo", None),
        ("GET", "/api/executor/fila", "ana", None),
        ("GET", "/api/executor/fila", "sofia", None),
        ("GET", "/api/auditoria", "sofia", None),
        ("POST", "/api/titular/prova-de-vida", "ana", None),
        ("POST", "/api/regras", "carlos", {"yaml": "x: 1"}),
    ]
    for m, p, per, body in proibidos:
        r = w.get(p, per) if m == "GET" else w.post(p, per, body)
        R.expect(f"{per} NÃO acessa {m} {p}", r, 403)

    # --- sandbox isolado
    w2 = World(api, R)
    r = w2.get(f"/api/casos/{cid}", "ana")
    R.check("caso de outro sandbox não é visível (404)", r.status == 404, r)
    r = w2.post(f"/api/casos/{cid}/confirmacoes", "helena")
    R.check("não dá para confirmar caso de outro sandbox", r.status in (403, 404), r)
    r = api.call("GET", "/api/casos", {"X-Sandbox": "00000000-inexistente", "X-Persona": "ana"})
    R.check("sandbox inexistente -> 410 sandbox_expirado (nunca 2xx/5xx)",
            r.status == 410 and (r.json or {}).get("erro") == "sandbox_expirado", r)
    for metodo, rota, corpo in (("POST", "/api/demo/relogio/avancar", {"dias": 1}),
                                ("POST", "/api/demo/simular-adulteracao", None), ("GET", "/api/mercado", None)):
        r = api.call(metodo, rota, {"X-Sandbox": "00000000-inexistente"}, corpo)
        R.check(f"sandbox inexistente em {metodo} {rota} -> 410 (nada executado)", r.status == 410, r)

    # --- cabeçalhos
    r = api.call("GET", "/api/titular/sucessao")
    R.check("sem X-Sandbox/X-Persona -> 422", r.status == 422, r)
    r = api.call("GET", "/api/titular/sucessao", {"X-Sandbox": w.sb})
    R.check("sem X-Persona -> 422", r.status == 422, r)
    r = w.get("/api/titular/sucessao", "zzz")
    R.check("persona inexistente -> 404", r.status == 404, r)

    # --- entradas maliciosas (nenhuma pode dar 5xx nem 2xx suspeito)
    ataques = ["' OR '1'='1", "'; DROP TABLE pessoa; --", "../../etc/passwd", "<script>alert(1)</script>", "%00", "A" * 5000]
    for a in ataques:
        for rota in ("/api/titular/sucessao", "/api/casos"):
            r = api.call("GET", rota, {"X-Sandbox": w.sb, "X-Persona": a})
            R.check(f"X-Persona malicioso {a[:18]!r} em {rota} -> 4xx", r.status is not None and 400 <= r.status < 500, r)
            if vazou_stack(r.text):
                R.check("sem vazamento de stack trace", False, r.text[:300])
        r = api.call("GET", "/api/casos", {"X-Sandbox": a, "X-Persona": "ana"})
        R.check(f"X-Sandbox malicioso {a[:18]!r} -> 4xx", r.status is not None and 400 <= r.status < 500, r)
    for rota in ("/api/casos/abc", "/api/casos/-1", "/api/casos/99999999999999999999", "/api/quinhoes/0", "/api/casos/1.5"):
        r = w.get(rota, "ana")
        R.check(f"id estranho {rota} -> 4xx", r.status is not None and 400 <= r.status < 500, r)
    GRANDE = "99999999999999999999"
    corpo_doc = {"documento": {}}
    for met, rota, per, body in [
            ("GET", f"/api/quinhoes/{GRANDE}", "sofia", None),
            ("GET", f"/api/quinhoes/{GRANDE}/simulacao", "sofia", None),
            ("POST", f"/api/casos/{GRANDE}/confirmacoes", "helena", None),
            ("POST", f"/api/casos/{GRANDE}/documentos", "pedro", corpo_doc),
            ("POST", f"/api/casos/{GRANDE}/contestacoes", "sofia", {"motivo": "x"}),
            ("POST", f"/api/contestacoes/{GRANDE}/decisao", "ana", {"decisao": "procedente", "justificativa": "x", "documento_externo": "x"}),
            ("POST", f"/api/quinhoes/{GRANDE}/escolha", "sofia", {"saida": "resgate"}),
            ("POST", f"/api/quinhoes/{GRANDE}/revisao", "ana", {"decisao": "concluir", "justificativa": "x"}),
            ("GET", f"/api/auditoria?caso={GRANDE}", "auditoria", None)]:
        r = w.get(rota, per) if met == "GET" else w.post(rota, per, body)
        R.check(f"id gigante em {met} {rota.split('?')[0].replace(GRANDE, '{id}')} -> 4xx (nunca 5xx)",
                r.status is not None and 400 <= r.status < 500, f"status {r.status}: {r.text[:150]}")
    r = api.call("POST", "/api/eventos", w.h("pedro"), raw="{isso nao é json")
    R.check("JSON quebrado -> 422 (nunca 5xx)", r.status == 422, r)
    r = api.call("POST", "/api/eventos", w.h("pedro"), raw=b"\xff\xfe\x00\x00")
    R.check("corpo com bytes inválidos -> 4xx", r.status is not None and 400 <= r.status < 500, r)

    # --- documentos: adulterado / de outra pessoa / tipo errado
    docs, _ = w.gaveta("pedro")
    adulterado = next((d for d in docs if d["tipo"] == "atestado_obito" and "alterada" in json.dumps(d["dados"])), None)
    if adulterado:
        w3 = World(api, R)
        r = w3.post("/api/eventos", "pedro", {"titular": "antonio", "jurisdicao_obito": "A", "documentos": [adulterado]})
        if r.status == 200:
            c = w3.get(f"/api/casos/{r.json['caso_id']}", "pedro")
            R.check("atestado ADULTERADO não é aceito como válido (assinatura)",
                    bool((c.json or {}).get("documentos_evento_faltando")), c.text[:300])
        else:
            R.check("atestado ADULTERADO é recusado", r.status in (400, 403, 422), r)
    outro = w.doc("pedro", "identidade")
    codigo, _ = w.codigo_sofia()
    qid = (w.post("/api/acesso", "sofia", {"codigo": codigo}).json or {}).get("quinhao_id")
    r = w.post(f"/api/quinhoes/{qid}/identidade", "sofia", {"documento": outro, "placar_facial_simulado": 0.99})
    R.check("identidade de OUTRA pessoa não vale (Pedro no quinhão da Sofia)",
            r.status in (400, 403, 422) or (r.status == 200 and (r.json or {}).get("estado") not in ("PRONTO", "EM_REVISAO", "APROVADO")), r)
    docs_s = {d["tipo"]: d for d in w.gaveta("sofia")[0]}
    r = w.post(f"/api/quinhoes/{qid}/identidade", "sofia", {"documento": docs_s["identidade"], "placar_facial_simulado": 0.10})
    R.check("placar facial baixo (0.10) respondeu sem 5xx", r.status is not None and r.status < 500, r)
    sim = w.get(f"/api/quinhoes/{qid}/simulacao", "sofia")
    R.check("com placar facial baixo a simulação continua bloqueada", sim.status in (403, 422), sim, "AVISO")
    r = w.post(f"/api/quinhoes/{qid}/identidade", "sofia", {"documento": docs_s["identidade"], "placar_facial_simulado": 1.5})
    R.check("placar facial fora de 0..1 -> 422", r.status == 422, r)
    r = w.get(f"/api/quinhoes/{qid}", "marco")
    R.check("quinhão da Sofia não é visível para um terceiro (Marco)", r.status in (403, 404), r)
    r = w.get(f"/api/quinhoes/{qid}/simulacao", "chiara")
    R.check("simulação do quinhão da Sofia negada a terceiro (Chiara)", r.status in (403, 404), r)
    r = w.post(f"/api/quinhoes/{qid}/escolha", "marco", {"saida": "resgate"})
    R.check("escolha de saída por terceiro é negada", r.status in (403, 404, 422), r)
    r = w.get("/api/caixa-de-entrada", "marco")
    R.check("caixa de entrada do Marco não mostra mensagens da Sofia", "Sofia" not in r.text, r.text[:200])
    r = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("sofia", **{"Idempotency-Key": "x"}))
    R.check("beneficiário NÃO pode executar (só executor)", r.status == 403, r)
    r = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("ana", **{"Idempotency-Key": "x"}))
    R.check("analista NÃO pode executar", r.status == 403, r)



def bloco_validacao(api, R, spec):
    """Corpo inválido em todas as rotas com requestBody. Esperado: 4xx. Nunca 5xx, nunca 2xx."""
    w = World(api, R)
    placeholders = {"caso_id": "1", "quinhao_id": "1", "contestacao_id": "1"}
    n = 0
    for tpl, item in spec["paths"].items():
        for met, op in item.items():
            if met not in ("post", "put", "patch") or "requestBody" not in op:
                continue
            path = re.sub(r"\{(\w+)\}", lambda m: placeholders.get(m.group(1), "1"), tpl)
            h = w.h("antonio", **{"Idempotency-Key": "val"})
            for nome, kw in (("objeto vazio {}", {"body": {}}), ("lista []", {"body": []}), ("string", {"body": "x"}),
                             ("null", {"raw": "null"}), ("campos com tipo errado", {"body": {"a": [1], "b": {"c": 1}}})):
                r = api.call(met.upper(), path, h, **kw)
                n += 1
                R.check(f"{met.upper()} {tpl} com {nome} -> 4xx", r.status is not None and 400 <= r.status < 500,
                        f"status {r.status}: {r.text[:200]}")
                if vazou_stack(r.text):
                    R.check(f"{met.upper()} {tpl} sem stack trace no erro", False, r.text[:300])
    R.check(f"validação rodou em {n} combinações", n > 0, "nenhuma rota com corpo encontrada", "AVISO")


def bloco_auditoria(api, R, destrutivo):
    w = World(api, R)
    w.abrir_caso_antonio()
    v = w.get("/api/auditoria/verificar")
    R.check("cadeia íntegra antes de qualquer ataque", (v.json or {}).get("integra") is True, v)
    inv = w.get("/api/auditoria/invariantes")
    R.check("11 invariantes OK (8 do cartório + 3 do mercado)",
            (inv.json or {}).get("ok") is True and len((inv.json or {}).get("invariantes", {})) == 11, inv.text[:300])
    trilha = w.get("/api/auditoria", "auditoria")
    texto = trilha.text
    R.check("trilha não expõe CPF/e-mail/telefone/valores (sem PII)", not re.search(r"@\w+\.\w+|\d{3}\.\d{3}\.\d{3}-\d{2}", texto), "padrão de PII encontrado", "AVISO")
    # recusas também ficam na trilha
    w.post("/api/titular/instrucoes", "sofia", {"indicacoes": [], "guardioes": []})
    t2 = w.get("/api/auditoria", "auditoria")
    R.check("ação recusada (403) também é registrada na trilha", "recusado:" in t2.text, t2.text[:200], "AVISO")
    if destrutivo:
        s = w.post("/api/demo/simular-adulteracao")
        R.expect("POST /demo/simular-adulteracao", s, 200)
        v2 = w.get("/api/auditoria/verificar")
        R.check("adulteração da trilha é DETECTADA (integra=false)", (v2.json or {}).get("integra") is False, v2)
        w2 = World(api, R)
        v3 = w2.get("/api/auditoria/verificar")
        R.check("adulterar um sandbox não contamina outro", (v3.json or {}).get("integra") is True, v3, "AVISO")
    else:
        R.check("simular-adulteracao pulado (use --include-destructive)", True, "", "INFO")


def bloco_cobertura(api, R, spec):
    ops = {(m.upper(), tpl) for tpl, it in spec["paths"].items() for m in it if m in ("get", "post", "put", "patch", "delete")}
    ok2xx, tocadas = set(), set()
    for c in api.log:
        if c["template"]:
            k = (c["method"], c["template"])
            tocadas.add(k)
            if c["status"] and 200 <= c["status"] < 300:
                ok2xx.add(k)
    for k in sorted(ops - tocadas):
        R.check(f"rota NUNCA chamada: {k[0]} {k[1]}  (rota nova? crie um teste)", False, "nenhum teste usa esta rota", "FALHA")
    for k in sorted((ops & tocadas) - ok2xx):
        R.check(f"rota nunca respondeu 2xx: {k[0]} {k[1]}", False, "só deu erro; o caminho feliz não foi exercitado", "AVISO")
    R.check(f"cobertura: {len(ok2xx)}/{len(ops)} rotas com 2xx real, {len(tocadas)}/{len(ops)} chamadas", True, "", "INFO")
    return len(ops), len(tocadas), len(ok2xx)


def bloco_assessor(api, R):
    """Busca ativa: beneficiário que não responde cai na fila do assessor, que registra contatos."""
    w = World(api, R)
    cid, _ = w.abrir_caso_antonio()
    qid = ((w.get("/api/meus-quinhoes", "sofia").json or [{}])[0]).get("id")
    R.expect("contato antes de existir busca ativa é recusado", w.post(f"/api/quinhoes/{qid}/contatos", "carlos",
             {"canal": "telefone", "resultado": "sem_resposta"}), (409, 422))
    R.expect("fila do assessor começa vazia", w.get("/api/assessor/fila", "carlos"), 200)
    R.check("fila do assessor vazia antes do prazo", (w.get("/api/assessor/fila", "carlos").json or []) == [],
            w.get("/api/assessor/fila", "carlos").text[:200])
    R.expect("fila do assessor: Sofia não vê (403)", w.get("/api/assessor/fila", "sofia"), 403)
    R.expect("fila do assessor: analista não vê (403)", w.get("/api/assessor/fila", "ana"), 403)

    w.post("/api/demo/relogio/avancar", None, {"dias": 8})        # além de localizacao_dias (7)
    ba = w.post("/api/sistema/busca-ativa")
    R.expect("POST /sistema/busca-ativa", ba, 200)
    R.check("busca-ativa devolve contagem inteira", isinstance((ba.json or {}).get("buscas_abertas"), int), ba)
    ba2 = w.post("/api/sistema/busca-ativa")
    R.check("busca-ativa é idempotente (2ª chamada não abre outra)", (ba2.json or {}).get("buscas_abertas") == 0, ba2)
    fila = w.get("/api/assessor/fila", "carlos")
    R.expect("GET /assessor/fila (Carlos)", fila, 200)
    item = next((b for b in (fila.json or []) if b.get("quinhao_id") == qid), None)
    R.check("quinhão da Sofia entrou na fila após 8 dias sem resposta", item is not None, fila.text[:300])

    for nome, corpo in (("canal inventado", {"canal": "pombo-correio", "resultado": "sem_resposta"}),
                        ("resultado inventado", {"canal": "telefone", "resultado": "talvez"}),
                        ("nota gigante (>500)", {"canal": "telefone", "resultado": "sem_resposta", "nota": "x" * 501}),
                        ("sem campos", {})):
        R.expect(f"contato com {nome} -> 422", w.post(f"/api/quinhoes/{qid}/contatos", "carlos", corpo), 422)
    ok_body = {"canal": "telefone", "resultado": "sem_resposta"}
    R.expect("só assessor registra contato (Sofia -> 403)", w.post(f"/api/quinhoes/{qid}/contatos", "sofia", ok_body), 403)
    R.expect("só assessor registra contato (analista -> 403)", w.post(f"/api/quinhoes/{qid}/contatos", "ana", ok_body), 403)

    c1 = w.post(f"/api/quinhoes/{qid}/contatos", "carlos", {**ok_body, "nota": "SEGREDO-NOTA-XYZ"})
    R.expect("POST /quinhoes/{id}/contatos (sem_resposta)", c1, 200)
    R.check("sem_resposta mantém a busca aberta", (c1.json or {}).get("busca_concluida") is False, c1)
    tent = next((b for b in (w.get("/api/assessor/fila", "carlos").json or []) if b.get("quinhao_id") == qid), {})
    R.check("tentativa aparece na fila", len(tent.get("tentativas", [])) == 1, tent)
    R.check("nota livre NÃO vai para a trilha de auditoria", "SEGREDO-NOTA-XYZ" not in w.get("/api/auditoria", "auditoria").text,
            "a nota (pode ter dado pessoal) apareceu na trilha")
    antes = len(w.get("/api/caixa-de-entrada", "sofia").json or [])
    c2 = w.post(f"/api/quinhoes/{qid}/contatos", "carlos", {"canal": "presencial", "resultado": "localizado"})
    R.expect("contato 'localizado'", c2, 200)
    R.check("localizado encerra a busca", (c2.json or {}).get("busca_concluida") is True, c2)
    depois = w.get("/api/caixa-de-entrada", "sofia").json or []
    R.check("localizado reenvia o código de acesso à Sofia", len(depois) > antes and any("código" in m.get("corpo", "") for m in depois[:2]),
            f"{antes} -> {len(depois)} mensagens")
    R.check("quinhão sai da fila depois de localizado",
            not any(b.get("quinhao_id") == qid for b in (w.get("/api/assessor/fila", "carlos").json or [])), "continua na fila")
    R.expect("novo contato após busca concluída é recusado", w.post(f"/api/quinhoes/{qid}/contatos", "carlos", ok_body), (409, 422))
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes OK após busca ativa", (inv.json or {}).get("ok") is True, inv.text[:300])
    v = w.get("/api/auditoria/verificar")
    R.check("cadeia íntegra após busca ativa", (v.json or {}).get("integra") is True, v)


def bloco_recusas(api, R):
    """Guardião discorda do evento; caso vai para ANALISE_HUMANA; analista arquiva."""
    w = World(api, R)
    cid, _ = w.abrir_caso_antonio(confirmar=())
    p = f"/api/casos/{cid}/recusas"
    R.expect("recusa sem motivo -> 422", w.post(p, "helena", {"motivo": ""}), 422)
    R.expect("recusa só com espaços -> 422", w.post(p, "helena", {"motivo": "   "}), 422)
    R.expect("recusa sem corpo -> 422", w.post(p, "helena", {}), 422)
    R.expect("quem comunicou (Pedro) não pode recusar", w.post(p, "pedro", {"motivo": "x"}), 403)
    R.expect("quem não é guardião (Sofia) não pode recusar", w.post(p, "sofia", {"motivo": "x"}), 403)
    R.expect("arquivar caso que não está em ANALISE_HUMANA -> 409/422", w.post(
        f"/api/casos/{cid}/arquivamento", "ana", {"justificativa": "x", "documento_externo": "DOC-1"}), (409, 422))
    r1 = w.post(p, "helena", {"motivo": "Não conheço esse falecimento (teste)"})
    R.expect("POST /casos/{id}/recusas (Helena)", r1, 200)
    R.check("1ª recusa conta 1 e o caso segue aguardando", (r1.json or {}).get("recusas") == 1 and
            (r1.json or {}).get("estado") == "AGUARDANDO_CONFIRMACOES", r1)
    R.expect("Helena não pode recusar duas vezes", w.post(p, "helena", {"motivo": "de novo"}), 422)
    R.expect("quem recusou não pode confirmar depois", w.post(f"/api/casos/{cid}/confirmacoes", "helena"), 422)
    r2 = w.post(p, "rui", {"motivo": "Também discordo (teste)"})
    R.expect("2ª recusa (Rui)", r2, 200)
    R.check("sem como chegar a 2 confirmações -> ANALISE_HUMANA", (r2.json or {}).get("estado") == "ANALISE_HUMANA", r2)
    suc = w.get("/api/titular/sucessao", "antonio")
    vig = next((i for i in (suc.json or {}).get("historico", []) if i.get("estado") == "VIGENTE"), {})
    terceiro = next((g for g in vig.get("guardioes", []) if g not in ("helena", "rui")), None)
    if terceiro:
        R.expect(f"depois de ANALISE_HUMANA o 3º guardião ({terceiro}) não consegue confirmar", w.post(f"/api/casos/{cid}/confirmacoes", terceiro), (409, 422))
        R.expect(f"depois de ANALISE_HUMANA o 3º guardião ({terceiro}) não consegue recusar", w.post(p, terceiro, {"motivo": "x"}), (409, 422))

    a = f"/api/casos/{cid}/arquivamento"
    R.expect("arquivar: Sofia não pode (403)", w.post(a, "sofia", {"justificativa": "x", "documento_externo": "D"}), 403)
    R.expect("arquivar: executor não pode (403)", w.post(a, "eduardo", {"justificativa": "x", "documento_externo": "D"}), 403)
    R.expect("arquivar sem documento externo -> 422", w.post(a, "ana", {"justificativa": "x"}), 422)
    R.expect("arquivar com campos em branco -> 422/403", w.post(a, "ana", {"justificativa": " ", "documento_externo": " "}), (403, 422))
    ok = w.post(a, "ana", {"justificativa": "Impasse entre os guardiões (teste)", "documento_externo": "DOC-EXT-9"})
    if ok.status == 403:                      # analista ligada ao caso: tenta o outro
        ok = w.post(a, "bruno", {"justificativa": "Impasse entre os guardiões (teste)", "documento_externo": "DOC-EXT-9"})
    R.expect("POST /casos/{id}/arquivamento (analista)", ok, 200)
    R.check("caso fica ARQUIVADO", (ok.json or {}).get("estado") == "ARQUIVADO", ok)
    R.expect("arquivar de novo é recusado", w.post(a, "bruno", {"justificativa": "x", "documento_externo": "D"}), (409, 422))
    msgs = " ".join(m.get("corpo", "") for m in (w.get("/api/caixa-de-entrada", "pedro").json or []))
    R.check("quem comunicou é avisado do encerramento sem transferência", "sem nenhuma transferência" in msgs, msgs[:200], "AVISO")
    R.check("trilha não guarda o texto livre da recusa",
            "Não conheço esse falecimento" not in w.get("/api/auditoria", "auditoria").text, "motivo da recusa apareceu na trilha")
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes OK após recusas e arquivamento", (inv.json or {}).get("ok") is True, inv.text[:300])
    v = w.get("/api/auditoria/verificar")
    R.check("cadeia íntegra após recusas e arquivamento", (v.json or {}).get("integra") is True, v)


def bloco_demo_ancora(api, R, destrutivo):
    """Relógio da demo (voltar), âncora na Sepolia e limpeza de sandboxes."""
    w = World(api, R)
    R.expect("relógio: voltar sem ter avançado", w.post("/api/demo/relogio/voltar"), 200)
    rel = w.get("/api/demo/relogio")
    R.check("relógio traz expira_em do sandbox (criação + SANDBOX_TTL_HORAS)",
            bool((rel.json or {}).get("expira_em")) and (rel.json or {}).get("ttl_horas") is not None, rel)
    av = w.post("/api/demo/relogio/avancar", None, {"dias": 5})
    R.expect("relógio: avançar 5 dias", av, 200)
    R.expect("relógio: avançar 0 dias -> 422", w.post("/api/demo/relogio/avancar", None, {"dias": 0}), 422)
    R.expect("relógio: avançar 401 dias -> 422", w.post("/api/demo/relogio/avancar", None, {"dias": 401}), 422)
    vo = w.post("/api/demo/relogio/voltar")
    R.expect("POST /demo/relogio/voltar", vo, 200)
    j = vo.json or {}
    R.check("voltar informa 'zerado' e 'mensagem'", isinstance(j.get("zerado"), bool) and bool(j.get("mensagem")), vo.text[:300])
    atual = w.get("/api/demo/relogio")
    R.expect("GET /demo/relogio após voltar", atual, 200)
    v = w.get("/api/auditoria/verificar")
    R.check("trilha continua íntegra depois de voltar o relógio", (v.json or {}).get("integra") is True, v)
    # com um registro de NEGÓCIO feito no relógio adiantado, voltar não pode zerar (trilha não anda para trás)
    w3 = World(api, R)
    w3.post("/api/demo/relogio/avancar", None, {"dias": 3})
    R.expect("registro de negócio com relógio adiantado (publicar instrução)", w3.post("/api/titular/instrucoes", "antonio", {
        "indicacoes": [{"beneficiario": "sofia", "percentual": 60}, {"beneficiario": "pedro", "percentual": 40}],
        "guardioes": ["helena", "rui", "beatriz"]}), 200)
    vo3 = w3.post("/api/demo/relogio/voltar")
    R.expect("voltar com registro de negócio adiantado", vo3, 200)
    R.check("voltar NÃO zera o relógio quando há registro de negócio adiantado", (vo3.json or {}).get("zerado") is False
            and (vo3.json or {}).get("adiantado_em_dias", 0) > 0, vo3.text[:300])
    trilha = sorted(w3.get("/api/auditoria", "auditoria").json or [], key=lambda t: t["seq"])
    ini = next((t["seq"] for t in trilha if t["acao"] == "criar_sandbox"), 0)
    neg = [t for t in trilha if t["seq"] >= ini and not t["acao"].startswith(("recusado:", "avancar_relogio", "voltar_relogio"))]
    inst = [t["instante"] for t in neg]
    R.check("registros de negócio da trilha nunca andam para trás no tempo", inst == sorted(inst), "instantes fora de ordem: " + str(inst[:6]))

    an = api.call("GET", "/api/auditoria/ancora", w.h())
    R.expect("GET /auditoria/ancora", an, 200)
    ativa = (an.json or {}).get("ativa")
    R.check("âncora informa 'ativa' (bool) e 'ancoragens' (lista)",
            isinstance(ativa, bool) and isinstance((an.json or {}).get("ancoragens"), list), an.text[:300])
    R.expect("ancorar: Sofia não pode (403)", w.post("/api/auditoria/ancorar", "sofia"), 403)
    R.expect("ancorar: executor não pode (403)", w.post("/api/auditoria/ancorar", "eduardo"), 403)
    if ativa and not destrutivo:
        R.check("ancorar pulado: âncora ATIVA publicaria na Sepolia (use --include-destructive)", True, "", "INFO")
    else:
        anc = w.post("/api/auditoria/ancorar", "auditoria")
        R.expect("POST /auditoria/ancorar (auditoria)", anc, (200, 502) if ativa else 200)
        if not ativa:
            R.check("âncora desativada responde ancorado=false (sem erro)", (anc.json or {}).get("ancorado") is False, anc)

    rot = api.call("GET", "/api/demo/roteiro")
    R.expect("GET /demo/roteiro", rot, 200)
    jorn = (rot.json or {}).get("jornadas", [])
    R.check("roteiro tem jornadas com passos", bool(jorn) and all(j.get("passos") for j in jorn), rot.text[:200])

    if destrutivo:
        w2 = World(api, R)
        lim = api.call("POST", "/api/sistema/limpar-sandboxes")
        R.expect("POST /sistema/limpar-sandboxes", lim, 200)
        R.check("limpeza devolve 'removidos' e 'ttl_horas'", "removidos" in (lim.json or {}) and "ttl_horas" in (lim.json or {}), lim)
        R.check("limpeza não apaga sandbox recém-criado", w2.get("/api/demo/relogio").status == 200, "sandbox novo sumiu")
    else:
        R.check("limpar-sandboxes pulado (apaga sandboxes antigos de TODO MUNDO; use --include-destructive)", True, "", "INFO")


def _caminho(obj, caminho):
    """'a.b.0.c' -> obj['a']['b'][0]['c'] (None se não existir)."""
    for parte in str(caminho).split("."):
        if isinstance(obj, list) and parte.isdigit():
            obj = obj[int(parte)] if int(parte) < len(obj) else None
        elif isinstance(obj, dict):
            obj = obj.get(parte)
        else:
            return None
    return obj


def _subst(v, vars_):
    if isinstance(v, str):
        return re.sub(r"\{(\w+)\}", lambda m: str(vars_.get(m.group(1), m.group(0))), v)
    if isinstance(v, list):
        return [_subst(x, vars_) for x in v]
    if isinstance(v, dict):
        return {k: _subst(x, vars_) for k, x in v.items()}
    return v


def bloco_roteiro(api, R, destrutivo):
    """Executa o próprio GET /demo/roteiro: cada passo documentado (rota, corpo, status e campos esperados)."""
    rot = api.call("GET", "/api/demo/roteiro")
    if rot.status != 200:
        R.check("roteiro disponível", False, rot)
        return
    for jornada in (rot.json or {}).get("jornadas", []):
        vars_ = {}
        for passo in jornada["passos"]:
            if not destrutivo and "simular-adulteracao" in passo["rota"]:
                R.check(f"roteiro '{jornada['id']}': parou antes de simular-adulteracao (use --include-destructive)", True, "", "INFO")
                break
            rota = _subst(passo["rota"], vars_)
            h = {k: _subst(v, vars_) for k, v in (passo.get("cabecalhos") or {}).items()}
            if vars_.get("sandbox") and passo["rota"] != "/api/demo/sandbox":
                h["X-Sandbox"] = vars_["sandbox"]
            if passo.get("persona"):
                h["X-Persona"] = passo["persona"]
            corpo = _subst(passo.get("corpo"), vars_) if passo.get("corpo") is not None else None
            r = api.call(passo["metodo"], rota, h, corpo)
            if r.status == 429 and passo["rota"] == "/api/demo/sandbox":
                R.check(f"roteiro '{jornada['id']}' PULADO: limite de demos por hora (429). Use SANDBOX_LIMITE_POR_HORA=1000", False, r.text[:200], "AVISO")
                break
            nome = f"roteiro '{jornada['id']}' passo {passo['n']}: {passo['metodo']} {passo['rota']} ({passo.get('persona') or 'sistema'})"
            esp = passo["espera"]
            if not R.expect(nome + f" -> {esp['status']}", r, esp["status"]):
                continue
            for caminho, valor in (esp.get("campos") or {}).items():
                if isinstance(valor, str) and re.fullmatch(r"\{\w+\}", valor):   # valor esperado é uma variável guardada
                    valor = vars_.get(valor[1:-1], valor)
                R.check(f"{nome}: campo {caminho} == {valor!r}", _caminho(r.json, caminho) == valor,
                        f"veio {_caminho(r.json, caminho)!r}")
            for var, cfg in (passo.get("guardar") or {}).items():
                val = _caminho(r.json, cfg["caminho"])
                if cfg.get("regex") and isinstance(val, str):
                    m = re.search(cfg["regex"], val)
                    val = m.group(1) if m else None
                if val is None:
                    R.check(f"{nome}: guardar '{var}'", False, f"caminho {cfg['caminho']} não achou valor em {r.text[:200]}")
                vars_[var] = val


def bloco_front(api, R):
    """O que a API entrega para o front: tour executado pelo servidor, rótulos, personas com papel, meus casos
    das partes interessadas (Chiara contesta), "Estou bem" com caso aberto, condições legíveis e compatibilidade."""
    def tour(jornada, ate):
        r = api.call("POST", f"/api/demo/roteiro/{jornada}/passos/1")
        if r.status == 429:
            raise SemSandbox(r.text[:200])
        R.expect(f"tour '{jornada}' passo 1 cria um sandbox novo", r, 200)
        sb = (r.json or {}).get("sandbox")
        js = r.json or {}
        for n in range(2, ate + 1):
            r = api.call("POST", f"/api/demo/roteiro/{jornada}/passos/{n}", {"X-Sandbox": sb})
            js = r.json or {}
            if not R.check(f"tour '{jornada}' passo {n} executa e confere com o roteiro",
                           r.status == 200 and js.get("confere"), r):
                break
        return sb, js

    rot = api.call("GET", "/api/demo/rotulos")
    R.expect("GET /demo/rotulos", rot, 200)
    rj = rot.json or {}
    R.check("rótulos: estados do caso e do quinhão com acento", rj.get("estados", {}).get("quinhao", {}).get(
        "PRAZO_CONTESTACAO") == "Prazo de contestação", rot)
    R.check("rótulos: prefixo das ações recusadas", "recusado:" in (rj.get("prefixos_acao") or {}), rot)

    # tour inteiro de uma jornada, ordem garantida e progresso
    sb, js = tour("extras", 11)
    R.check("tour 'extras' termina (concluida=true, sem próximo passo)", js.get("concluida") is True, js)
    prog = api.call("GET", "/api/demo/roteiro/extras/progresso", {"X-Sandbox": sb})
    R.expect("GET /demo/roteiro/{jornada}/progresso", prog, 200)
    R.check("progresso: jornada concluída com histórico de 11 passos",
            (prog.json or {}).get("concluida") and len((prog.json or {}).get("historico", [])) == 11, prog)
    rep = api.call("POST", "/api/demo/roteiro/extras/passos/11", {"X-Sandbox": sb})
    R.expect("tour: repetir um passo -> 409 com o próximo passo", rep, 409)
    sem = api.call("POST", "/api/demo/roteiro/extras/passos/2")
    R.expect("tour: passo 2 sem X-Sandbox -> 422", sem, 422)
    R.expect("tour: jornada inexistente -> 404", api.call("POST", "/api/demo/roteiro/xyz/passos/1"), 404)

    # impasse e "Estou bem" com caso aberto (extras até o passo 6: guardiões discordaram)
    sb, js = tour("extras", 6)
    cid = (js.get("variaveis") or {}).get("caso_id")
    fila = api.call("GET", "/api/analista/fila", {"X-Sandbox": sb, "X-Persona": "ana"})
    imp = ((fila.json or {}).get("impasses") or [{}])[0]
    R.check("fila da analista: impasse traz confirmacoes_feitas", imp.get("confirmacoes_feitas") == 0, fila)
    tit = api.call("GET", "/api/titular/sucessao", {"X-Sandbox": sb, "X-Persona": "antonio"})
    tj = tit.json or {}
    R.check("titular: caso ativo com protocolo e pode_provar_vida=true (alarme falso)",
            (tj.get("caso_ativo") or {}).get("id") == cid and tj.get("pode_provar_vida") is True
            and str((tj.get("caso_ativo") or {}).get("protocolo", "")).startswith("SUC-"), tit)

    # Chiara (versão 1) vê o caso Moretti e pode contestar pelo portal
    sb, js = tour("moretti", 4)
    mc = api.call("GET", "/api/meus-casos", {"X-Sandbox": sb, "X-Persona": "chiara"})
    c = ((mc.json or [{}]) or [{}])[0]
    R.check("meus-casos: Chiara (parte interessada) vê o caso, com pode_contestar=true",
            c.get("pode_contestar") is True and c.get("minha_relacao") == ["parte"], mc)
    pers = api.call("GET", "/api/demo/personas", {"X-Sandbox": sb})
    R.check("personas: todas com papel e tela_inicial",
            all(p.get("papel") and p.get("tela_inicial") for p in (pers.json or [])) and bool(pers.json), pers)

    # condições do executor legíveis, mercado e código sem hífen (Sofia até aceitar a proposta)
    sb, js = tour("sofia", 20)
    ex = api.call("GET", "/api/executor/fila", {"X-Sandbox": sb, "X-Persona": "eduardo"})
    conds = ((ex.json or [{}]) or [{}])[0].get("condicoes", [])
    prazo = next((x for x in conds if x.get("condicao") == "prazo_vencido"), {})
    R.check("executor: toda condição tem nome legível", bool(conds) and all(x.get("nome") for x in conds), ex)
    R.check("executor: prazo em horário de Brasília (dd/mm/aaaa hh:mm)",
            bool(re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2} \(Brasília\)", prazo.get("detalhe", ""))), ex)
    m = api.call("GET", "/api/mercado", {"X-Sandbox": sb})
    oferta = ((m.json or {}).get("ofertas") or [{}])[0]
    R.check("mercado: ofertas_abertas e 'cotas' nas ofertas",
            "ofertas_abertas" in (m.json or {}) and oferta.get("cotas") == oferta.get("quantidade"), m)
    sb2, js2 = tour("sofia", 6)
    codigo = (js2.get("variaveis") or {}).get("codigo", "")
    ac = api.call("POST", "/api/acesso", {"X-Sandbox": sb2, "X-Persona": "sofia"},
                  {"codigo": codigo.replace("-", "").lower()})
    R.expect("acesso: código sem hífen e em minúsculas é aceito", ac, 200)


# ============================================================ relatório

def bloco_mercado(api, R):
    """Mercado secundário (ponte com o D-9). Uma carteira aprovada é um endereço com um sim ou um não;
    toda transferência confere as duas carteiras e as regras; cada bloqueio volta com código e motivo."""
    w = World(api, R)
    if not w.sb:
        return
    cart = {k: (p.get("carteira") or {}) for k, p in w.personas.items()}
    R.check("personas clientes trazem carteira {endereco, aprovada}", bool(cart.get("ines", {}).get("endereco")),
            cart.get("ines"))
    R.check("Inês começa aprovada; Otto e Sofia não", cart["ines"].get("aprovada") is True
            and cart["otto"].get("aprovada") is False and cart["sofia"].get("aprovada") is False, cart)
    end = {k: c.get("endereco") for k, c in cart.items()}

    def bloqueio(nome, r, codigo):
        js = r.json or {}
        ok = R.check(f"{nome} -> 422 com codigo_bloqueio {codigo}", r.status == 422 and js.get("codigo_bloqueio") == codigo,
                     f"veio {r.status}: {r.text[:300]}")
        if ok:
            R.check(f"{nome}: motivo em português com o próximo passo", "Próximo passo" in js.get("mensagem", ""),
                    js.get("mensagem"), "AVISO")
        if vazou_stack(r.text):
            R.check(f"{nome}: sem stack trace", False, r.text[:300])
        return ok

    # ---- consultas
    painel = w.get("/api/mercado")
    R.expect("GET /mercado (parâmetros, regra de preço, ofertas)", painel, 200)
    R.check("mercado: spread de 1% e 100.000 cotas emitidas",
            (painel.json or {}).get("parametros", {}).get("spread_percentual") == 1.0
            and (painel.json or {}).get("total_cotas") == 100_000, painel.text[:300])
    lista = w.get("/api/mercado/carteiras")
    R.expect("GET /mercado/carteiras (lista como a rede veria)", lista, 200)
    R.check("lista pública só tem endereço e sim/não (nada de nome ou país)",
            all(set(x) == {"endereco", "aprovada"} for x in (lista.json or [{}]))
            and not re.search(r"Sofia|Otto|Inês|Ines|Almeida|Bruma|Aurora", lista.text), lista.text[:300])
    cod = api.call("GET", "/api/mercado/codigos")
    R.expect("GET /mercado/codigos", cod, 200)
    R.check("20 códigos de bloqueio, todos com o próximo passo",
            len(cod.json or []) == 20 and all("Próximo passo" in c["motivo"] for c in (cod.json or [])), cod.text[:300])
    sim = w.get(f"/api/mercado/simulacao?vendedor={end['antonio']}&cotas=3000")
    R.expect("GET /mercado/simulacao (regra econômica com números)", sim, 200)
    sj = sim.json or {}
    R.check("simulação: US$ 9,75, Sofia líquida US$ 28.947,50 x resgate US$ 28.490,00",
            sj.get("preco_por_cota_usd") == 9.75 and sj.get("liquido_venda_usd") == 28947.5
            and sj.get("resgate_hoje_usd") == 28490.0, sim.text[:300])
    fora = w.get(f"/api/mercado/simulacao?vendedor={end['antonio']}&cotas=3000&preco_por_cota_usd=9.49")
    R.check("simulação marca preço abaixo do piso", (fora.json or {}).get("dentro_da_faixa") is False, fora.text[:200])
    v1 = w.post("/api/mercado/verificar", None, {"de": end["ines"], "para": end["otto"], "cotas": 10})
    R.expect("POST /mercado/verificar", v1, 200)
    R.check("verificar Inês -> Otto: não passa, código 2", (v1.json or {}).get("permitida") is False
            and (v1.json or {}).get("codigo") == 2, v1.text[:200])
    v2 = w.post("/api/mercado/verificar", None, {"de": end["ines"], "para": end["antonio"], "cotas": 10})
    R.check("verificar Inês -> António: passa", (v2.json or {}).get("permitida") is True, v2.text[:200])
    R.expect("verificar com endereço inexistente -> 404",
             w.post("/api/mercado/verificar", None, {"de": "0x" + "0" * 40, "para": end["ines"], "cotas": 1}), 404)

    # ---- a venda do quinhão da Sofia (ponte com a sucessão)
    qid, _ = w.quinhao_sofia_ate_pronto()
    lista2 = w.get("/api/mercado/carteiras").json or []
    R.check("identidade verificada põe a carteira da Sofia na lista",
            any(x["endereco"] == end["sofia"] and x["aprovada"] for x in lista2), lista2)
    bloqueio("António (titular em sucessão) transfere por fora",
             w.post("/api/mercado/transferencias", "antonio", {"para": end["ines"], "cotas": 10}), 4)
    esc = w.post(f"/api/quinhoes/{qid}/escolha", "sofia", {"saida": "venda_secundario"})
    R.expect("Sofia escolhe vender no secundário", esc, 200)
    q = w.get(f"/api/quinhoes/{qid}", "sofia").json or {}
    oferta = (q.get("oferta_no_mercado") or {})
    oid = oferta.get("id")
    R.check("o cartório oferta o quinhão (3.000 cotas, faixa US$ 9,50 a US$ 10,00)",
            oferta.get("sucessao") is True and oferta.get("quantidade") == 3000
            and oferta.get("faixa", {}).get("piso_usd") == 9.5, oferta)
    R.expect("GET /mercado/ofertas/{id}", w.get(f"/api/mercado/ofertas/{oid}"), 200)
    bloqueio("Otto (sem cadastro) propõe", w.post(f"/api/mercado/ofertas/{oid}/propostas", "otto",
                                                  {"preco_por_cota_usd": 9.75}), 2)
    bloqueio("Inês propõe abaixo do piso", w.post(f"/api/mercado/ofertas/{oid}/propostas", "ines",
                                                  {"preco_por_cota_usd": 9.49}), 20)
    bloqueio("Inês propõe acima da tela", w.post(f"/api/mercado/ofertas/{oid}/propostas", "ines",
                                                 {"preco_por_cota_usd": 10.01}), 21)
    bloqueio("Sofia compra a própria oferta", w.post(f"/api/mercado/ofertas/{oid}/propostas", "sofia",
                                                     {"preco_por_cota_usd": 9.75}), 25)
    p = w.post(f"/api/mercado/ofertas/{oid}/propostas", "ines", {"preco_por_cota_usd": 9.75})
    R.expect("Inês propõe US$ 9,75", p, 200)
    pid = (p.json or {}).get("proposta_id")
    bloqueio("Pedro aceita no lugar da Sofia", w.post(f"/api/mercado/propostas/{pid}/aceite", "pedro"), 28)
    R.expect("Sofia aceita", w.post(f"/api/mercado/propostas/{pid}/aceite", "sofia"), 200)
    bloqueio("Inês liquida por fora da execução", w.post(f"/api/mercado/propostas/{pid}/liquidacao", "ines"), 28)
    bloqueio("Sofia tenta cancelar a oferta do cartório", w.post(f"/api/mercado/ofertas/{oid}/cancelamento", "sofia"), 28)
    w.post("/api/demo/relogio/avancar", None, {"dias": 31})
    # chave fixa de propósito: a idempotência vale por sandbox, então rodar o testador de novo não colide
    ex = api.call("POST", f"/api/quinhoes/{qid}/executar", w.h("eduardo", **{"Idempotency-Key": "mercado-1"}))
    R.expect("executar o quinhão = liquidar a venda", ex, 200)
    d = (ex.json or {}).get("detalhes", {})
    R.check("liquidação: US$ 9,75, spread US$ 292,50, Sofia recebe US$ 28.947,50",
            (ex.json or {}).get("tipo") == "venda_secundario" and d.get("preco_por_cota_usd") == 9.75
            and d.get("spread_usd") == 292.5 and d.get("liquido_usd") == 28947.5, ex.text[:300])
    minha = w.get("/api/mercado/minha-carteira", "sofia")
    R.expect("GET /mercado/minha-carteira", minha, 200)
    R.check("carteira da Sofia: US$ 28.947,50 de teste e nenhuma cota", (minha.json or {}).get("dolares_usd") == 28947.5
            and (minha.json or {}).get("cotas") == 0, minha.text[:200])
    R.check("Inês herdou a carência do António (14 meses)",
            (w.get("/api/mercado/minha-carteira", "ines").json or {}).get("carencia", {})
            .get("meses_de_carencia_restantes") == 14, "")
    bloqueio("liquidar de novo", w.post(f"/api/mercado/propostas/{pid}/aceite", "sofia"), 24)
    R.expect("staff sem carteira -> 403", w.get("/api/mercado/minha-carteira", "eduardo"), 403)

    # ---- gestão da lista e transferência direta
    bloqueio("Inês transfere ao António (carteira dele segue em sucessão: falta o quinhão do Pedro)",
             w.post("/api/mercado/transferencias", "ines", {"para": end["antonio"], "cotas": 10}), 4)
    r_perm = w.post("/api/mercado/ofertas", "ines", {"cotas": 10})
    bloqueio("Inês oferta logo depois de comprar (permanência mínima)", r_perm, 5)
    w.post("/api/demo/relogio/avancar", None, {"dias": 31})  # passa a permanência da Inês
    bloqueio("Inês transfere ao Otto (fora da lista)",
             w.post("/api/mercado/transferencias", "ines", {"para": end["otto"], "cotas": 10}), 2)
    R.expect("executor não mexe na lista -> 403", w.post(f"/api/mercado/carteiras/{end['otto']}/aprovacao", "eduardo",
                                                         {"aprovada": True, "motivo": "cadastro_concluido"}), 403)
    R.expect("motivo com texto livre (dado pessoal) -> 422",
             w.post(f"/api/mercado/carteiras/{end['otto']}/aprovacao", "ana",
                    {"aprovada": True, "motivo": "Otto Brandt passaporte 123"}), 422)
    ap = w.post(f"/api/mercado/carteiras/{end['otto']}/aprovacao", "ana", {"aprovada": True, "motivo": "cadastro_concluido"})
    R.expect("gestora (analista) aprova o Otto", ap, 200)
    t = w.post("/api/mercado/transferencias", "ines", {"para": end["otto"], "cotas": 10})
    R.expect("Inês -> Otto depois da aprovação", t, 200)
    r5 = w.post("/api/mercado/transferencias", "otto", {"para": end["ines"], "cotas": 10})
    if bloqueio("Otto revende antes da permanência mínima", r5, 5):
        R.check("motivo diz quantos dias faltam", (r5.json or {}).get("mensagem", "").startswith("Faltam 30 dias"),
                r5.text[:200])
    bloqueio("transferir 0 cota", w.post("/api/mercado/transferencias", "ines", {"para": end["otto"], "cotas": 0}), 8)
    bloqueio("Otto propõe sem dólares", w.post(f"/api/mercado/ofertas/{oid}/propostas", "otto",
                                               {"preco_por_cota_usd": 9.75}), 23)  # oferta já liquidada

    # ---- mercado comum entre clientes (a Sofia, agora com dólares, compra da Inês)
    o2 = w.post("/api/mercado/ofertas", "ines", {"cotas": 500})
    R.expect("POST /mercado/ofertas (Inês põe 500 cotas à venda)", o2, 200)
    oid2 = (o2.json or {}).get("id")
    bloqueio("Otto propõe sem dólares", w.post(f"/api/mercado/ofertas/{oid2}/propostas", "otto",
                                               {"preco_por_cota_usd": 10.0}), 26)
    pa = w.post(f"/api/mercado/ofertas/{oid2}/propostas", "sofia", {"preco_por_cota_usd": 10.0})
    pb = w.post(f"/api/mercado/ofertas/{oid2}/propostas", "sofia", {"preco_por_cota_usd": 10.0})
    R.expect("Sofia propõe na oferta da Inês", pa, 200)
    pa_id, pb_id = (pa.json or {}).get("proposta_id"), (pb.json or {}).get("proposta_id")
    R.expect("POST /mercado/propostas/{id}/cancelamento (quem propôs desiste)",
             w.post(f"/api/mercado/propostas/{pa_id}/cancelamento", "sofia"), 200)
    bloqueio("Inês cancela proposta que não é dela", w.post(f"/api/mercado/propostas/{pb_id}/cancelamento", "ines"), 28)
    R.expect("Inês aceita", w.post(f"/api/mercado/propostas/{pb_id}/aceite", "ines"), 200)
    liq = w.post(f"/api/mercado/propostas/{pb_id}/liquidacao", "sofia")
    R.expect("POST /mercado/propostas/{id}/liquidacao (oferta comum)", liq, 200)
    R.check("Inês recebe US$ 4.940,00 (500 × US$ 10 − 1% − US$ 10)", (liq.json or {}).get("liquido_usd") == 4940.0,
            liq.text[:200])
    hist = (w.get(f"/api/mercado/ofertas/{oid2}").json or {}).get("historico", [])
    R.check("histórico da oferta: uma cancelada e uma liquidada",
            [h["estado"] for h in hist] == ["CANCELADA", "LIQUIDADA"], hist)
    o3 = w.post("/api/mercado/ofertas", "ines", {"cotas": 100})
    oid3 = (o3.json or {}).get("id")
    bloqueio("Otto cancela oferta da Inês", w.post(f"/api/mercado/ofertas/{oid3}/cancelamento", "otto"), 28)
    R.expect("POST /mercado/ofertas/{id}/cancelamento (vendedor)", w.post(f"/api/mercado/ofertas/{oid3}/cancelamento", "ines"), 200)
    bloqueio("Inês oferta mais do que o saldo livre", w.post("/api/mercado/ofertas", "ines", {"cotas": 999_999}), 6)
    inv = w.get("/api/auditoria/invariantes")
    R.check("invariantes OK depois do mercado (inclusive 9 a 11)", (inv.json or {}).get("ok") is True, inv.text[:300])


def relatorio(R, api, outdir, base, cov):
    falhas = [i for i in R.items if not i["ok"] and i["nivel"] == "FALHA"]
    avisos = [i for i in R.items if not i["ok"] and i["nivel"] == "AVISO"]
    infos = [i for i in R.items if i["nivel"] == "INFO" or (not i["ok"] and i["nivel"] == "INFO")]
    passou = [i for i in R.items if i["ok"] and i["nivel"] != "INFO"]
    lentas = sorted([c for c in api.log if c["ms"] > SLOW_MS], key=lambda c: -c["ms"])[:10]
    cinco = [c for c in api.log if (c["status"] or 0) >= 500 or c["status"] is None]
    L = [f"# Relatório do API Tester v2", "",
         f"Alvo: `{base}` | {len(api.log)} chamadas | {len(R.items)} verificações", "",
         f"**{len(passou)} passaram | {len(falhas)} FALHAS | {len(avisos)} avisos**"]
    if cov:
        L.append(f"Cobertura: {cov[2]}/{cov[0]} rotas com 2xx real; {cov[1]}/{cov[0]} rotas chamadas")
    L.append("")
    if cinco:
        L += ["## Respostas 5xx / sem resposta", ""] + [f"- `{c['method']} {c['path']}` -> {c['status']} {c['error'] or ''}" for c in cinco[:20]] + [""]
    for titulo, lst in (("FALHAS", falhas), ("AVISOS", avisos)):
        if lst:
            L += [f"## {titulo} ({len(lst)})", ""]
            for i in lst:
                L.append(f"- **[{i['bloco']}]** {i['nome']}")
                if i["detalhe"]:
                    L.append(f"  - {i['detalhe']}")
            L.append("")
    if lentas:
        L += [f"## Chamadas lentas (> {SLOW_MS} ms)", ""] + [f"- {c['ms']} ms `{c['method']} {c['path']}`" for c in lentas] + [""]
    L += ["## Resumo por bloco", "", "| bloco | passou | falhou | avisos |", "|---|---|---|---|"]
    for b in dict.fromkeys(i["bloco"] for i in R.items):
        its = [i for i in R.items if i["bloco"] == b]
        L.append(f"| {b} | {sum(1 for i in its if i['ok'])} | {sum(1 for i in its if not i['ok'] and i['nivel']=='FALHA')} | "
                 f"{sum(1 for i in its if not i['ok'] and i['nivel']=='AVISO')} |")
    L += ["", "## Tudo que passou", ""] + [f"- [{i['bloco']}] {i['nome']}" for i in passou]
    (outdir / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (outdir / "report.json").write_text(json.dumps(
        {"alvo": base, "chamadas": len(api.log), "resumo": {"passaram": len(passou), "falhas": len(falhas), "avisos": len(avisos)},
         "cobertura": {"rotas": cov[0], "chamadas": cov[1], "com_2xx": cov[2]} if cov else None,
         "itens": R.items, "log": api.log}, ensure_ascii=False, indent=1), encoding="utf-8")
    return falhas, avisos, passou


# ============================================================ main
def main():
    from pathlib import Path
    ap = argparse.ArgumentParser(description="Testador de API do Cartório Digital")
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--only", default="", help="blocos separados por vírgula")
    ap.add_argument("--include-destructive", action="store_true")
    ap.add_argument("--header", action="append", default=[], help='"Nome: valor" em toda chamada')
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()
    extra = dict(h.split(":", 1) for h in a.header)
    extra = {k.strip(): v.strip() for k, v in extra.items()}
    api = Api(a.base_url, a.timeout, extra)
    R = Results()

    r = api.call("GET", "/openapi.json")
    if r.status != 200 or not isinstance(r.json, dict):
        print(f"Não consegui ler {a.base_url}/openapi.json ({r.status} {r.err}). A API está no ar?", file=sys.stderr)
        return 2
    spec = r.json
    api.set_spec(spec["paths"])
    sel = {s.strip() for s in a.only.split(",") if s.strip()}
    blocos = [("jornada", lambda: bloco_jornada(api, R)), ("titular", lambda: bloco_titular(api, R)),
              ("contestacao", lambda: bloco_contestacao(api, R)), ("regras", lambda: bloco_regras(api, R)),
              ("concorrencia", lambda: bloco_concorrencia(api, R)), ("seguranca", lambda: bloco_seguranca(api, R)),
              ("validacao", lambda: bloco_validacao(api, R, spec)),
              ("auditoria", lambda: bloco_auditoria(api, R, a.include_destructive)),
              ("assessor", lambda: bloco_assessor(api, R)),
              ("recusas", lambda: bloco_recusas(api, R)),
              ("demo", lambda: bloco_demo_ancora(api, R, a.include_destructive)),
              ("roteiro", lambda: bloco_roteiro(api, R, a.include_destructive)),
              ("mercado", lambda: bloco_mercado(api, R)),
              ("front", lambda: bloco_front(api, R))]
    for nome, fn in blocos:
        if sel and nome not in sel:
            continue
        R.bloco = nome
        t0 = time.time()
        try:
            fn()
        except SemSandbox as e:
            R.check(f"bloco '{nome}' PULADO: a API recusou criar sandbox (429). Suba a API com SANDBOX_LIMITE_POR_HORA=1000 "
                    "ou espere 1 hora", False, e, "AVISO")
        except Exception as e:  # um bloco quebrado não derruba os outros
            R.check(f"bloco '{nome}' terminou sem exceção do próprio teste", False, f"{type(e).__name__}: {e}")
        print(f"  bloco {nome:<13} {time.time()-t0:5.1f}s", flush=True)
    cov = None
    if not sel or "cobertura" in sel:
        R.bloco = "cobertura"
        cov = bloco_cobertura(api, R, spec)
    outdir = Path(a.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    falhas, avisos, passou = relatorio(R, api, outdir, a.base_url, cov)
    print(f"\n{len(passou)} passaram | {len(falhas)} FALHAS | {len(avisos)} avisos  ->  {outdir/'report.md'}")
    for i in falhas[:15]:
        print(f"  FALHA [{i['bloco']}] {i['nome']}\n        {i['detalhe'][:200]}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
