SALDOS_INICIAIS = {"A": 1000, "B": 500, "C": 0}


class Contas:
    def __init__(self, processo):
        self.processo = processo
        self.saldos = dict(SALDOS_INICIAIS)
        self.reservas = {}  # transferencia_id -> (origem, destino, valor)

    def disponivel(self, conta):
        reservado = sum(v for o, _, v in self.reservas.values() if o == conta)
        return self.saldos[conta] - reservado

    def tratar(self, env):
        tid = env["transferencia_id"]
        if env["tipo"] == "TransferenciaSolicitada":
            d = env["dados"]
            origem, destino, valor = d["origem"], d["destino"], d["valor"]
            if origem in self.saldos and destino in self.saldos and self.disponivel(origem) >= valor:
                self.reservas[tid] = (origem, destino, valor)
                resultado = "SaldoReservado"
            else:
                resultado = "SaldoInsuficiente"
            self.processo.interno(f"bloqueia o saldo → {resultado}", tid)
            self.processo.enviar("ReservaConcluida", ["transferencias"], tid, {"resultado": resultado})
        elif env["tipo"] == "Efetivar":
            origem, destino, valor = self.reservas.pop(tid)
            self.saldos[origem] -= valor
            self.saldos[destino] += valor
            self.processo.interno(f"debita {origem} e credita {destino} ({valor})", tid)
        elif env["tipo"] == "Liberar":
            self.reservas.pop(tid, None)
            self.processo.interno("libera a reserva", tid)
