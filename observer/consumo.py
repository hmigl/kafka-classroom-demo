"""Consumo de `clock-events` (Kafka)."""
import json
import logging
import os
import time

from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
logger = logging.getLogger("observer")


def consumir(store, parar):
    consumidor = None
    for tentativa in range(1, 16):
        try:
            consumidor = KafkaConsumer(
                "clock-events",
                bootstrap_servers=BOOTSTRAP,
                group_id="observer",
                auto_offset_reset="earliest",
                enable_auto_commit=True,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
                consumer_timeout_ms=1000,
            )
            break
        except NoBrokersAvailable:
            logger.warning("Kafka indisponível (tentativa %d/15). Aguardando...", tentativa)
            time.sleep(2)
    if consumidor is None:
        raise RuntimeError("Não foi possível conectar ao Kafka.")
    logger.info("Observando clock-events")
    while not parar.is_set():
        for registro in consumidor:
            store.adicionar(registro.value)
            if parar.is_set():
                break
    consumidor.close()
