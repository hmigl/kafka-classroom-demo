import logging
import math
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from common.kafka_io import consumir, criar_processo
from common.messaging import parse_faixa
from transferencias.gerador import Gerador
from transferencias.logica import Transferencias, novo_id

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("transferencias")

servico: Transferencias | None = None
gerador: Gerador | None = None
disparos: ThreadPoolExecutor | None = None

GERADOR_DURACAO_MAX_PADRAO = 300.0
GERADOR_INTERVALO_MIN = 0.1
GERADOR_WORKERS = 16


def ler_duracao_max(texto):
    try:
        valor = float(texto)
    except (TypeError, ValueError):
        valor = math.nan
    if math.isfinite(valor) and valor > 0:
        return valor
    logger.warning("GERADOR_DURACAO_MAX inválido (%r); usando %g s", texto, GERADOR_DURACAO_MAX_PADRAO)
    return GERADOR_DURACAO_MAX_PADRAO


GERADOR_DURACAO_MAX = ler_duracao_max(os.getenv("GERADOR_DURACAO_MAX", str(GERADOR_DURACAO_MAX_PADRAO)))


def _disparar_em_segundo_plano(tid, origem, destino, valor):
    disparos.submit(servico.solicitar, tid, origem, destino, valor)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global servico, gerador, disparos
    parar = threading.Event()
    servico = Transferencias(criar_processo("transferencias"))
    disparos = ThreadPoolExecutor(max_workers=GERADOR_WORKERS, thread_name_prefix="gerador")
    gerador = Gerador(_disparar_em_segundo_plano)
    fio = threading.Thread(target=consumir, args=(servico.processo, servico.tratar, parar), daemon=True)
    fio.start()
    try:
        yield
    finally:
        gerador.desligar()
        disparos.shutdown(wait=True, cancel_futures=True)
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
    tid = novo_id()
    # responde já; os eventos (e os delays) acontecem em segundo plano
    tarefas.add_task(servico.solicitar, tid, body.origem, body.destino, body.valor)
    return {"transferencia_id": tid}


class GeradorIn(BaseModel):
    ligado: bool
    intervalo: str = Field("1-3", examples=["1-3"], description="faixa em segundos entre disparos")
    duracao: float | None = Field(None, examples=[60], description="obrigatória ao ligar, em segundos")

    @model_validator(mode="after")
    def _parametros_ao_ligar(self):
        # desligar nunca é recusado: intervalo e duracao só importam ao ligar
        if not self.ligado:
            return self
        try:
            minimo, maximo = parse_faixa(self.intervalo)
        except ValueError:
            raise ValueError("use o formato 'min-max', ex.: '1-3'") from None
        if not GERADOR_INTERVALO_MIN <= minimo <= maximo:
            raise ValueError(f"a faixa precisa ter {GERADOR_INTERVALO_MIN:g} <= min <= max")
        if self.duracao is None:
            raise ValueError("'duracao' é obrigatória para ligar o gerador")
        if not 0 < self.duracao <= GERADOR_DURACAO_MAX:
            raise ValueError(f"'duracao' precisa estar entre 0 e {GERADOR_DURACAO_MAX:g} s")
        return self


@app.post("/gerador")
def configurar_gerador(body: GeradorIn):
    if body.ligado:
        if not gerador.ligar(parse_faixa(body.intervalo), body.duracao, substituir=False):
            raise HTTPException(409, "o gerador já está ligado; desligue antes de ligar de novo")
    else:
        gerador.desligar()
    return gerador.estado()


@app.get("/gerador")
def estado_gerador():
    return gerador.estado()
