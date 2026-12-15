import logging
import os
import threading
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, Field, field_validator, model_validator

from common.kafka_io import consumir, criar_processo
from common.messaging import parse_faixa
from transferencias.gerador import Gerador
from transferencias.logica import Transferencias

logging.basicConfig(level=logging.INFO)

servico: Transferencias | None = None
gerador: Gerador | None = None

GERADOR_DURACAO_MAX = float(os.getenv("GERADOR_DURACAO_MAX", "300"))
GERADOR_INTERVALO_MIN = 0.1


def _disparar_em_segundo_plano(tid, origem, destino, valor):
    threading.Thread(target=servico.solicitar, args=(tid, origem, destino, valor), daemon=True).start()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global servico, gerador
    parar = threading.Event()
    servico = Transferencias(criar_processo("transferencias"))
    gerador = Gerador(_disparar_em_segundo_plano)
    fio = threading.Thread(target=consumir, args=(servico.processo, servico.tratar, parar), daemon=True)
    fio.start()
    try:
        yield
    finally:
        gerador.desligar()
        parar.set()
        fio.join(timeout=5)


app = FastAPI(title="Transferências", lifespan=lifespan)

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


class GeradorIn(BaseModel):
    ligado: bool
    intervalo: str = Field("1-3", examples=["1-3"], description="faixa em segundos entre disparos")
    duracao: float | None = Field(None, gt=0, examples=[60], description="obrigatória ao ligar, em segundos")

    @field_validator("intervalo")
    @classmethod
    def _faixa_valida(cls, v):
        try:
            minimo, maximo = parse_faixa(v)
        except ValueError:
            raise ValueError("use o formato 'min-max', ex.: '1-3'") from None
        if not GERADOR_INTERVALO_MIN <= minimo <= maximo:
            raise ValueError(f"a faixa precisa ter {GERADOR_INTERVALO_MIN:g} <= min <= max")
        return v

    @model_validator(mode="after")
    def _duracao_ao_ligar(self):
        if self.ligado:
            if self.duracao is None:
                raise ValueError("'duracao' é obrigatória para ligar o gerador")
            if self.duracao > GERADOR_DURACAO_MAX:
                raise ValueError(f"'duracao' acima do máximo de {GERADOR_DURACAO_MAX:g} s")
        return self


@app.post("/gerador")
def configurar_gerador(body: GeradorIn):
    if body.ligado:
        gerador.ligar(parse_faixa(body.intervalo), body.duracao)
    else:
        gerador.desligar()
    return gerador.estado()


@app.get("/gerador")
def estado_gerador():
    return gerador.estado()
