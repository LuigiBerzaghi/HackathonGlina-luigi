"""Cliente de testes ASGI mínimo, só com a biblioteca padrão.

Substitui o `fastapi.testclient.TestClient`, que exige o `httpx` — e o httpx
depende do `certifi`, licenciado em MPL-2.0 (copyleft fraco, vedado pelo edital).
Chama o app ASGI direto em memória: sem rede, sem servidor, sem dependências.
"""
from __future__ import annotations

import asyncio
import json as _json
from urllib.parse import urlencode, urlsplit


class Resposta:
    def __init__(self, status_code: int, headers: list[tuple[bytes, bytes]], content: bytes):
        self.status_code = status_code
        self.headers = {k.decode().lower(): v.decode() for k, v in headers}
        self.content = content

    @property
    def text(self) -> str:
        return self.content.decode("utf-8")

    def json(self):
        return _json.loads(self.content)


class ClienteTeste:
    __test__ = False  # não é uma classe de testes (o pytest não deve coletá-la)

    def __init__(self, app, raise_server_exceptions: bool = True):
        self.app = app
        self.raise_server_exceptions = raise_server_exceptions

    def request(self, metodo: str, url: str, *, headers: dict | None = None, json=None,
                params: dict | None = None, data: str | bytes | None = None) -> Resposta:
        partes = urlsplit(url)
        query = partes.query + (("&" if partes.query else "") + urlencode(params) if params else "")
        corpo = b"" if json is None else _json.dumps(json).encode()
        if data is not None:  # corpo cru (JSON quebrado, NaN...): o Content-Type vem nos headers
            corpo = data.encode() if isinstance(data, str) else data
        cabecalhos = [(b"host", b"testserver")]
        if data is not None:
            cabecalhos.append((b"content-length", str(len(corpo)).encode()))
        if json is not None:
            cabecalhos += [(b"content-type", b"application/json"), (b"content-length", str(len(corpo)).encode())]
        cabecalhos += [(str(k).lower().encode(), str(v).encode()) for k, v in (headers or {}).items()]
        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": metodo.upper(),
            "scheme": "http", "path": partes.path, "raw_path": partes.path.encode(), "root_path": "",
            "query_string": query.encode(), "headers": cabecalhos,
            "client": ("testclient", 50000), "server": ("testserver", 80),
        }
        estado = {"status": None, "headers": [], "corpo": bytearray()}

        async def rodar():
            fim = asyncio.Event()
            entregue = False

            async def receive():
                nonlocal entregue
                if not entregue:
                    entregue = True
                    return {"type": "http.request", "body": corpo, "more_body": False}
                await fim.wait()
                return {"type": "http.disconnect"}

            async def send(msg):
                if msg["type"] == "http.response.start":
                    estado["status"], estado["headers"] = msg["status"], msg.get("headers", [])
                elif msg["type"] == "http.response.body":
                    estado["corpo"] += msg.get("body", b"")
                    if not msg.get("more_body", False):
                        fim.set()

            await self.app(scope, receive, send)

        try:
            asyncio.run(rodar())
        except Exception:
            if self.raise_server_exceptions or estado["status"] is None:
                raise
        return Resposta(estado["status"], estado["headers"], bytes(estado["corpo"]))

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)

    def delete(self, url, **kw):
        return self.request("DELETE", url, **kw)


TestClient = ClienteTeste  # mesmo nome do FastAPI, para os testes lerem igual
