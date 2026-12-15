"""Adaptador fino do Kafka: o único lugar que importa kafka-python."""
import json
import logging
import os
import signal
import sys
import threading
import time

from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import NoBrokersAvailable

from common.messaging import Processo, caixa

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
logger = logging.getLogger("kafka_io")


def _com_retentativa(criar, descricao):
    for tentativa in range(1, 16):
        try:
            return criar()
        except NoBrokersAvailable:
            logger.warning("Kafka indisponível para %s (tentativa %d/15). Aguardando...", descricao, tentativa)
            time.sleep(2)
    logger.error("Não foi possível conectar ao Kafka.")
    sys.exit(1)


def criar_publicador():
    produtor = _com_retentativa(
        lambda: KafkaProducer(
            bootstrap_servers=BOOTSTRAP,
            value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        ),
        "publicar",
    )

    def publicar(topico, mensagem):
        produtor.send(topico, value=mensagem).get(timeout=10)

    return publicar


def criar_processo(nome):
    return Processo.do_ambiente(nome, criar_publicador(), saida=lambda linha: print(linha, flush=True))


def consumir(processo, tratar, parar: threading.Event):
    """Lê da própria caixa; cada mensagem passa por Processo.entregar (receive) antes do handler."""
    consumidor = _com_retentativa(
        lambda: KafkaConsumer(
            caixa(processo.nome),
            bootstrap_servers=BOOTSTRAP,
            group_id=processo.nome,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            consumer_timeout_ms=1000,
        ),
        "consumir",
    )
    logger.info("Inscrito em %s", caixa(processo.nome))
    while not parar.is_set():
        for registro in consumidor:
            processo.entregar(registro.value, tratar)
            if parar.is_set():
                break
    consumidor.close()


def encerrar_com_sinais(parar: threading.Event):
    for sinal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sinal, lambda *_: parar.set())
