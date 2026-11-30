import json
import logging
import os
import signal
import sys
import time

from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable

CONSUMER_NAME = os.getenv("CONSUMER_NAME", "consumer")
BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPIC = os.getenv("KAFKA_TOPIC", "demo-events")
GROUP_ID = os.getenv("KAFKA_GROUP_ID", f"group-{CONSUMER_NAME}")
AUTO_OFFSET_RESET = os.getenv("AUTO_OFFSET_RESET", "latest")

logging.basicConfig(
    level=logging.INFO,
    format=f"%(asctime)s [{CONSUMER_NAME.upper()}] %(message)s",
)
logger = logging.getLogger(CONSUMER_NAME)

running = True


def handle_shutdown(signum, _frame):
    global running
    logger.info("Sinal %s recebido. Encerrando consumidor...", signum)
    running = False


signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)


def create_consumer() -> KafkaConsumer:
    for attempt in range(1, 16):
        try:
            client = KafkaConsumer(
                TOPIC,
                bootstrap_servers=BOOTSTRAP_SERVERS,
                group_id=GROUP_ID,
                auto_offset_reset=AUTO_OFFSET_RESET,
                enable_auto_commit=True,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
                consumer_timeout_ms=1000,
            )
            logger.info(
                "Inscrito no tópico '%s' | group_id=%s | offset=%s",
                TOPIC,
                GROUP_ID,
                AUTO_OFFSET_RESET,
            )
            return client
        except NoBrokersAvailable:
            logger.warning("Kafka indisponível (tentativa %d/15). Aguardando...", attempt)
            time.sleep(2)
    logger.error("Não foi possível conectar ao Kafka.")
    sys.exit(1)


def main():
    consumer = create_consumer()
    try:
        while running:
            for record in consumer:
                logger.info(
                    "Mensagem recebida | topic=%s partition=%s offset=%s | payload=%s",
                    record.topic,
                    record.partition,
                    record.offset,
                    record.value,
                )
                if not running:
                    break
    finally:
        consumer.close()
        logger.info("Consumidor encerrado.")


if __name__ == "__main__":
    main()
