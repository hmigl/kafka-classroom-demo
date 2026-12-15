"""Fluxo de transferência dos três processos sobre um barramento em memória (sem Kafka/Docker)."""
import pytest

from antifraude.logica import Antifraude
from common.clocks import compare
from common.messaging import Processo, caixa
from contas.logica import Contas
from transferencias.logica import Transferencias


class Mundo:
    def __init__(self):
        self.filas = {caixa(n): [] for n in ("transferencias", "antifraude", "contas")}
        self.registros = []

        def publicar(topico, msg):
            if topico == "clock-events":
                self.registros.append(msg)
            else:
                self.filas[topico].append(msg)

        def novo(nome):
            return Processo(nome, publicar, esperar=lambda s: None, saida=lambda linha: None)

        self.t = Transferencias(novo("transferencias"))
        self.a = Antifraude(novo("antifraude"))
        self.c = Contas(novo("contas"))
        self.servicos = {"transferencias": self.t, "antifraude": self.a, "contas": self.c}

    def entregar(self, nome, tipo=None):
        """Entrega a primeira mensagem da caixa (ou a primeira do tipo pedido)."""
        fila = self.filas[caixa(nome)]
        i = next(i for i, m in enumerate(fila) if tipo is None or m["tipo"] == tipo)
        env = fila.pop(i)
        svc = self.servicos[nome]
        svc.processo.entregar(env, svc.tratar)

    def drenar(self):
        while any(self.filas.values()):
            for nome in ("antifraude", "contas", "transferencias"):
                if self.filas[caixa(nome)]:
                    self.entregar(nome)

    def ev(self, evento_id):
        return next(r for r in self.registros if r["evento_id"] == evento_id)

    def tabela(self):
        return {r["evento_id"]: (r["lamport_depois"], r["vetor_depois"]) for r in self.registros}


REFERENCIA_COMUM = {
    "transferencias:1": (1, [1, 0, 0]),
    "transferencias:2": (2, [2, 0, 0]),
    "antifraude:1": (3, [2, 1, 0]),
    "antifraude:2": (4, [2, 2, 0]),
    "antifraude:3": (5, [2, 3, 0]),
    "contas:1": (3, [2, 0, 1]),
    "contas:2": (4, [2, 0, 2]),
    "contas:3": (5, [2, 0, 3]),
    "transferencias:4": (7, [4, 3, 3]),
    "transferencias:5": (8, [5, 3, 3]),
    "transferencias:6": (9, [6, 3, 3]),
    "contas:4": (10, [6, 3, 4]),
    "contas:5": (11, [6, 3, 5]),
}


@pytest.mark.parametrize("antifraude_primeiro", [True, False])
def test_sucesso_reproduz_a_execucao_de_referencia_e_efetiva(antifraude_primeiro):
    m = Mundo()
    m.t.solicitar("t-1", "A", "B", 100)
    m.entregar("antifraude")
    m.entregar("contas")
    m.entregar("transferencias", "AnaliseConcluida" if antifraude_primeiro else "ReservaConcluida")
    m.entregar("transferencias")
    m.drenar()

    esperado = dict(REFERENCIA_COMUM)
    esperado["transferencias:3"] = (6, [3, 3, 0] if antifraude_primeiro else [3, 0, 3])
    assert m.tabela() == esperado
    assert m.t.resultados["t-1"] == "concluida"
    assert m.c.saldos == {"A": 900, "B": 600, "C": 0}
    assert compare(m.ev("transferencias:2")["vetor_depois"], m.ev("antifraude:1")["vetor_depois"]) == "→"
    assert compare(m.ev("antifraude:2")["vetor_depois"], m.ev("contas:2")["vetor_depois"]) == "∥"


def test_fraude_cancela_e_libera_a_reserva():
    m = Mundo()
    m.t.solicitar("t-1", "A", "B", 900)
    m.drenar()
    assert m.t.resultados["t-1"] == "cancelada"
    assert m.c.saldos == {"A": 1000, "B": 500, "C": 0}
    assert m.c.reservas == {}
    assert "Liberar" in [r["msg_tipo"] for r in m.registros if r["tipo"] == "envio"]
    # a reserva liberada permite nova transferência do mesmo valor total
    m.t.solicitar("t-2", "A", "B", 800)
    m.drenar()
    assert m.t.resultados["t-2"] == "concluida"


def test_origem_igual_ao_destino_e_suspeita():
    m = Mundo()
    m.t.solicitar("t-1", "A", "A", 10)
    m.drenar()
    assert m.t.resultados["t-1"] == "cancelada"


def test_sem_saldo_cancela_sem_enviar_nada():
    m = Mundo()
    m.t.solicitar("t-1", "C", "A", 50)
    m.drenar()
    assert m.t.resultados["t-1"] == "cancelada"
    assert m.c.saldos == {"A": 1000, "B": 500, "C": 0}
    envios_de_t = [r for r in m.registros if r["processo"] == "transferencias" and r["tipo"] == "envio"]
    assert len(envios_de_t) == 1  # só o multicast inicial
    assert m.ev("transferencias:5")["tipo"] == "interno"
    assert not any(r["evento_id"] == "transferencias:6" for r in m.registros)


def test_conta_origem_inexistente_conta_como_saldo_insuficiente():
    m = Mundo()
    m.t.solicitar("t-1", "Z", "A", 1)
    m.drenar()
    assert m.t.resultados["t-1"] == "cancelada"


def test_reservas_pendentes_reduzem_o_saldo_disponivel():
    m = Mundo()
    m.t.solicitar("t-1", "A", "B", 700)
    m.t.solicitar("t-2", "A", "B", 700)  # 700 + 700 > 1000
    m.drenar()
    assert sorted(m.t.resultados.values()) == ["cancelada", "concluida"]
    assert m.c.saldos["A"] == 300


def test_concorrencia_entre_fluxos_gera_eventos_concorrentes():
    m = Mundo()
    m.t.solicitar("t-1", "A", "B", 100)  # sucesso
    m.t.solicitar("t-2", "C", "A", 50)   # sem saldo
    m.drenar()
    assert m.t.resultados == {"t-1": "concluida", "t-2": "cancelada"}
    por_t = lambda tid, proc, tipo: [r for r in m.registros
                                     if r["transferencia_id"] == tid and r["processo"] == proc and r["tipo"] == tipo]
    # analisa(t-2) em antifraude não conhece o bloqueio de t-1 em contas
    a2 = por_t("t-2", "antifraude", "interno")[0]["vetor_depois"]
    c1 = por_t("t-1", "contas", "interno")[0]["vetor_depois"]
    assert compare(a2, c1) == "∥"


def test_resposta_de_transferencia_ja_decidida_e_ignorada_sem_derrubar_o_consumo():
    m = Mundo()
    m.t.solicitar("t-1", "A", "B", 100)
    m.drenar()
    assert m.t.resultados["t-1"] == "concluida"
    repetida = {"tipo": "AnaliseConcluida", "transferencia_id": "t-1", "dados": {"resultado": "Aprovada"}}
    m.t.tratar(repetida)
    assert m.t.resultados["t-1"] == "concluida"
