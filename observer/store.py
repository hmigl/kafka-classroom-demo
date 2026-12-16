"""Event store append-only em JSONL, com assinatura dos novos eventos (para o SSE)."""
import json
import queue
import threading
from pathlib import Path


class EventStore:
    def __init__(self, caminho):
        self._caminho = Path(caminho)
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        self._caminho.touch(exist_ok=True)
        # RLock: o gerador de uma conexão SSE abandonada pode ser finalizado pelo GC dentro de
        # adicionar()/limpar(), e o `finally` dele chama cancelar() na mesma thread que já segura a trava
        self._trava = threading.RLock()
        self._assinantes: list[queue.Queue] = []

    def adicionar(self, registro: dict):
        with self._trava:
            with self._caminho.open("a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
            self._notificar(("evento", registro))

    def historico(self) -> list[dict]:
        with self._trava:
            with self._caminho.open(encoding="utf-8") as f:
                return [json.loads(linha) for linha in f if linha.strip()]

    def limpar(self):
        with self._trava:
            self._caminho.write_text("", encoding="utf-8")
            self._notificar(("limpar", None))

    def assinar(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self._trava:
            self._assinantes.append(q)
        return q

    def cancelar(self, q: queue.Queue):
        with self._trava:
            if q in self._assinantes:
                self._assinantes.remove(q)

    def _notificar(self, mensagem):
        for q in list(self._assinantes):  # cópia: cancelar() pode remover assinantes no meio
            q.put(mensagem)
