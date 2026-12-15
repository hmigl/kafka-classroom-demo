import threading
import uuid


def novo_id() -> str:
    # 12 hex dígitos: repetição desprezível mesmo com milhares de disparos do gerador
    return f"t-{uuid.uuid4().hex[:12]}"


class Transferencias:
    def __init__(self, processo):
        self.processo = processo
        self.resultados = {}  # transferencia_id -> "concluida" | "cancelada"
        self._pendentes = {}  # transferencia_id -> {"analise": ..., "reserva": ...}
        self._trava = threading.Lock()

    def solicitar(self, tid, origem, destino, valor):
        with self._trava:
            self._pendentes[tid] = {}
        self.processo.interno("valida a requisição", tid, processamento=False)
        self.processo.enviar(
            "TransferenciaSolicitada", ["antifraude", "contas"], tid,
            {"origem": origem, "destino": destino, "valor": valor},
        )

    def tratar(self, env):
        if env["tipo"] not in ("AnaliseConcluida", "ReservaConcluida"):
            return
        tid = env["transferencia_id"]
        campo = "analise" if env["tipo"] == "AnaliseConcluida" else "reserva"
        with self._trava:
            respostas = self._pendentes.get(tid)
            if respostas is None:  # transferência já decidida ou desconhecida
                return
            respostas[campo] = env["dados"]["resultado"]
            if len(respostas) < 2:
                return
            del self._pendentes[tid]
        aprovada = respostas["analise"] == "Aprovada"
        reservada = respostas["reserva"] == "SaldoReservado"
        resultado = "concluida" if aprovada and reservada else "cancelada"
        self.resultados[tid] = resultado
        self.processo.interno(f"decide → {resultado}", tid)
        if reservada:
            self.processo.enviar("Efetivar" if aprovada else "Liberar", ["contas"], tid, {})
