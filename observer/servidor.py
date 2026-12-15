import logging
import os

from observer.app import criar_app
from observer.consumo import consumir
from observer.store import EventStore

logging.basicConfig(level=logging.INFO)

app = criar_app(EventStore(os.getenv("EVENTS_FILE", "/data/events.jsonl")), consumir)
