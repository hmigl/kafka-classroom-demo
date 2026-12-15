"""Relógios de Lamport e vetorial de um processo."""
import threading


class LogicalClocks:
    def __init__(self, process_index: int, n: int):
        self._i = process_index
        self._lock = threading.Lock()
        self._L = 0
        self._V = [0] * n

    def internal(self):
        with self._lock:
            L0, V0 = self._L, list(self._V)
            self._L += 1
            self._V[self._i] += 1
            return L0, self._L, V0, list(self._V)

    def send(self):
        # Multicast é um único envio: um só incremento, mesmo carimbo para todos.
        return self.internal()

    def receive(self, Lm: int, Vm: list[int]):
        with self._lock:
            L0, V0 = self._L, list(self._V)
            self._L = max(self._L, Lm) + 1
            self._V = [max(a, b) for a, b in zip(self._V, Vm)]
            self._V[self._i] += 1
            return L0, self._L, V0, list(self._V)


def compare(Va: list[int], Vb: list[int]) -> str:
    """→ se Va precede Vb, ← se Vb precede Va, = se iguais, ∥ se concorrentes."""
    le = all(a <= b for a, b in zip(Va, Vb))
    ge = all(a >= b for a, b in zip(Va, Vb))
    if le and ge:
        return "="
    if le:
        return "→"
    if ge:
        return "←"
    return "∥"
