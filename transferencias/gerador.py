import random
import threading
import time

from transferencias.logica import novo_id

CONTAS = ("A", "B", "C")
VALOR_MIN, VALOR_MAX = 10, 1000


class Gerador:
    def __init__(self, disparar, agora=time.monotonic, sorteio=None):
        self._disparar = disparar
        self._agora = agora
        self._sorteio = sorteio or random.Random()
        self._trava = threading.Lock()
        self._parar = None
        self._intervalo = None
        self._duracao = None
        self._fim = None
        self.disparos = 0

    def ligar(self, intervalo: tuple[float, float], duracao: float, substituir: bool = True) -> bool:
        parar = threading.Event()
        with self._trava:
            if not substituir and self._parar is not None:
                return False
            self._encerrar(self._parar)
            self._parar = parar
            self._intervalo = intervalo
            self._duracao = duracao
            self._fim = self._agora() + duracao
            self.disparos = 0
            fim = self._fim
        threading.Thread(target=self._rodar, args=(parar, intervalo, fim), daemon=True).start()
        return True

    def desligar(self):
        with self._trava:
            self._encerrar(self._parar)

    def estado(self) -> dict:
        with self._trava:
            if self._parar is None:
                return {"ligado": False, "intervalo": None, "duracao": None,
                        "restante": 0.0, "disparos": self.disparos}
            minimo, maximo = self._intervalo
            return {
                "ligado": True,
                "intervalo": f"{minimo:g}-{maximo:g}",
                "duracao": self._duracao,
                "restante": round(max(0.0, self._fim - self._agora()), 1),
                "disparos": self.disparos,
            }

    def _encerrar(self, parar):
        if parar is not None and parar is self._parar:
            parar.set()
            self._parar = None

    def _rodar(self, parar, intervalo, fim):
        while True:
            espera = self._sorteio.uniform(*intervalo)
            restante = fim - self._agora()
            if espera >= restante:
                if not parar.wait(max(0.0, restante)):
                    with self._trava:
                        self._encerrar(parar)
                return
            if parar.wait(espera):
                return
            with self._trava:
                if parar is not self._parar:
                    return
                self.disparos += 1
                # ainda sob a trava: um desligar() concorrente não deixa escapar mais um disparo
                self._disparar(*self._sortear())

    def _sortear(self):
        origem = self._sorteio.choice(CONTAS)
        destino = self._sorteio.choice(CONTAS)
        valor = self._sorteio.randint(VALOR_MIN, VALOR_MAX)
        return novo_id(), origem, destino, valor
