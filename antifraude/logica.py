LIMITE_SUSPEITA = 800


class Antifraude:
    def __init__(self, processo):
        self.processo = processo

    def tratar(self, env):
        if env["tipo"] != "TransferenciaSolicitada":
            return
        d = env["dados"]
        tid = env["transferencia_id"]
        suspeita = d["valor"] > LIMITE_SUSPEITA or d["origem"] == d["destino"]
        resultado = "Suspeita" if suspeita else "Aprovada"
        self.processo.interno(f"analisa o risco → {resultado}", tid)
        self.processo.enviar("AnaliseConcluida", ["transferencias"], tid, {"resultado": resultado})
