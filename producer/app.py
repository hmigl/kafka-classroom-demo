import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [PRODUCER] %(message)s",
)
logger = logging.getLogger("producer")

BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPIC = os.getenv("KAFKA_TOPIC", "demo-events")

producer: KafkaProducer | None = None


def create_producer() -> KafkaProducer:
    for attempt in range(1, 16):
        try:
            client = KafkaProducer(
                bootstrap_servers=BOOTSTRAP_SERVERS,
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
            )
            logger.info("Conectado ao Kafka em %s (tópico: %s)", BOOTSTRAP_SERVERS, TOPIC)
            return client
        except NoBrokersAvailable:
            logger.warning("Kafka indisponível (tentativa %d/15). Aguardando...", attempt)
            time.sleep(2)
    raise RuntimeError("Não foi possível conectar ao Kafka.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global producer
    producer = create_producer()
    try:
        yield
    finally:
        if producer is not None:
            producer.flush()
            producer.close()
            logger.info("Produtor encerrado.")


app = FastAPI(title="Kafka Pub/Sub Demo Producer", lifespan=lifespan)


class MessageIn(BaseModel):
    message: str


@app.get("/health")
def health():
    return {"status": "ok", "topic": TOPIC}


@app.post("/publish")
def publish(body: MessageIn):
    if producer is None:
        raise HTTPException(status_code=503, detail="Produtor Kafka não inicializado.")

    payload = {
        "message": body.message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    future = producer.send(TOPIC, value=payload)
    metadata = future.get(timeout=5)
    logger.info(
        "Publicado | topic=%s partition=%s offset=%s | payload=%s",
        metadata.topic,
        metadata.partition,
        metadata.offset,
        payload,
    )
    return {
        "status": "published",
        "topic": metadata.topic,
        "partition": metadata.partition,
        "offset": metadata.offset,
        "payload": payload,
    }
