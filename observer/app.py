"""O observador não participa do algoritmo: não tem relógio nem posição no vetor (ADR 0004)."""
import json
import os
import queue
import threading
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

ESTATICO = Path(__file__).parent / "static"
TRANSFERENCIAS_URL = os.getenv("TRANSFERENCIAS_URL", "http://transferencias:8000/transferencias")
GERADOR_URL = os.getenv("GERADOR_URL", "http://transferencias:8000/gerador")


def _requisitar(url: str, metodo: str, corpo: bytes | None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=corpo, method=metodo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read()


def encaminhar_http(corpo: bytes) -> tuple[int, bytes]:
    """Repassa o POST ao serviço transferencias e devolve (status, corpo), inclusive em 4xx/5xx."""
    return _requisitar(TRANSFERENCIAS_URL, "POST", corpo)


def encaminhar_gerador_http(metodo: str, corpo: bytes | None) -> tuple[int, bytes]:
    return _requisitar(GERADOR_URL, metodo, corpo)


def _sse(evento: str | None, dados) -> str:
    cabecalho = f"event: {evento}\n" if evento else ""
    return f"{cabecalho}data: {json.dumps(dados, ensure_ascii=False)}\n\n"


def criar_app(store, consumir=None, encaminhar=encaminhar_http,
              encaminhar_gerador=encaminhar_gerador_http) -> FastAPI:
    """`consumir(store, parar)` (opcional) alimenta o store a partir do Kafka em uma thread.

    `encaminhar(corpo)` repassa os disparos do dashboard ao serviço transferencias: assim a
    página só fala com a própria origem e funciona aberta de qualquer máquina, sem CORS.
    """

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        parar = threading.Event()
        fio = None
        if consumir is not None:
            fio = threading.Thread(target=consumir, args=(store, parar), daemon=True)
            fio.start()
        try:
            yield
        finally:
            parar.set()
            if fio is not None:
                fio.join(timeout=5)

    app = FastAPI(title="Observer", lifespan=lifespan)

    @app.get("/events")
    def eventos():
        return store.historico()

    @app.get("/stream")
    def stream():
        q = store.assinar()

        def gerar():
            try:
                yield ": conectado\n\n"
                while True:
                    try:
                        tipo, registro = q.get(timeout=15)
                    except queue.Empty:
                        yield ": keepalive\n\n"
                        continue
                    yield _sse(None, registro) if tipo == "evento" else _sse("limpar", {})
            finally:
                store.cancelar(q)

        return StreamingResponse(gerar(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/limpar")
    def limpar():
        store.limpar()
        return {"status": "limpo"}

    @app.post("/transferencias")
    async def transferencias(request: Request):
        try:
            status, corpo = await run_in_threadpool(encaminhar, await request.body())
        except OSError as erro:
            return JSONResponse({"detail": f"serviço transferencias indisponível ({erro})"}, status_code=502)
        return Response(corpo, status_code=status, media_type="application/json")

    def _repassar_gerador(metodo, corpo=None):
        try:
            status, resposta = encaminhar_gerador(metodo, corpo)
        except OSError as erro:
            return JSONResponse({"detail": f"serviço transferencias indisponível ({erro})"}, status_code=502)
        return Response(resposta, status_code=status, media_type="application/json")

    @app.get("/gerador")
    def estado_gerador():
        return _repassar_gerador("GET")

    @app.post("/gerador")
    async def configurar_gerador(request: Request):
        return await run_in_threadpool(_repassar_gerador, "POST", await request.body())

    @app.get("/")
    def dashboard():
        return FileResponse(ESTATICO / "index.html")

    app.mount("/static", StaticFiles(directory=ESTATICO), name="static")
    return app
