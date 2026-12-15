"""O observador não participa do algoritmo: não tem relógio nem posição no vetor (ADR 0004)."""
import json
import queue
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

ESTATICO = Path(__file__).parent / "static"


def _sse(evento: str | None, dados) -> str:
    cabecalho = f"event: {evento}\n" if evento else ""
    return f"{cabecalho}data: {json.dumps(dados, ensure_ascii=False)}\n\n"


def criar_app(store, consumir=None) -> FastAPI:
    """`consumir(store, parar)` (opcional) alimenta o store a partir do Kafka em uma thread."""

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

    @app.get("/")
    def dashboard():
        return FileResponse(ESTATICO / "index.html")

    app.mount("/static", StaticFiles(directory=ESTATICO), name="static")
    return app
