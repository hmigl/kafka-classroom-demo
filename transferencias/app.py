import logging
import threading
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import BackgroundTasks, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from common.kafka_io import consumir, criar_processo
from transferencias.logica import Transferencias

logging.basicConfig(level=logging.INFO)

servico: Transferencias | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global servico
    parar = threading.Event()
    servico = Transferencias(criar_processo("transferencias"))
    fio = threading.Thread(target=consumir, args=(servico.processo, servico.tratar, parar), daemon=True)
    fio.start()
    try:
        yield
    finally:
        parar.set()
        fio.join(timeout=5)


app = FastAPI(title="Transferências", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8081", "http://127.0.0.1:8081"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

Conta = Literal["A", "B", "C"]


class TransferenciaIn(BaseModel):
    origem: Conta
    destino: Conta
    valor: float = Field(gt=0)


@app.post("/transferencias", status_code=202)
def criar(body: TransferenciaIn, tarefas: BackgroundTasks):
    tid = f"t-{uuid.uuid4().hex[:4]}"
    # responde já; os eventos (e os delays) acontecem em segundo plano
    tarefas.add_task(servico.solicitar, tid, body.origem, body.destino, body.valor)
    return {"transferencia_id": tid}
