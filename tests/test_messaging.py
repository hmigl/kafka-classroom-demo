import re

from common.messaging import Processo

ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Fixture:
    def __init__(self, nome="transferencias", delay_envio=(0.0, 1.0), delay_processamento=(0.5, 3.0)):
        self.publicados = []  # (topico, mensagem)
        self.esperas = []
        self.linhas = []
        self.ordem = []  # sequência de "espera"/"publicar" para checar ordem

        def publicar(topico, msg):
            self.ordem.append(("publicar", topico))
            self.publicados.append((topico, msg))

        def esperar(s):
            self.ordem.append(("espera", s))
            self.esperas.append(s)

        self.proc = Processo(
            nome,
            publicar=publicar,
            esperar=esperar,
            delay_envio=delay_envio,
            delay_processamento=delay_processamento,
            saida=lambda linha: self.linhas.append(ANSI.sub("", linha)),
        )

    def registros(self):
        return [m for t, m in self.publicados if t == "clock-events"]

    def mensagens(self, topico):
        return [m for t, m in self.publicados if t == topico]


def test_multicast_e_um_unico_envio_com_o_mesmo_carimbo_para_todos():
    f = Fixture()
    f.proc.enviar("TransferenciaSolicitada", ["antifraude", "contas"], "t-1",
                  {"origem": "A", "destino": "B", "valor": 200})

    a = f.mensagens("antifraude.inbox")
    c = f.mensagens("contas.inbox")
    assert len(a) == len(c) == 1
    assert a[0] == c[0]
    assert (a[0]["lamport"], a[0]["vetor"]) == (1, [1, 0, 0])
    assert a[0]["de"] == "transferencias" and a[0]["para"] == ["antifraude", "contas"]
    assert a[0]["tipo"] == "TransferenciaSolicitada" and a[0]["transferencia_id"] == "t-1"
    assert a[0]["dados"] == {"origem": "A", "destino": "B", "valor": 200}
    assert a[0]["msg_id"]
    # um só evento de envio: um só registro, e o relógio avançou uma vez
    regs = f.registros()
    assert len(regs) == 1
    assert regs[0]["tipo"] == "envio" and regs[0]["evento_id"] == "transferencias:1"
    assert (regs[0]["lamport_antes"], regs[0]["lamport_depois"]) == (0, 1)
    assert (regs[0]["vetor_antes"], regs[0]["vetor_depois"]) == ([0, 0, 0], [1, 0, 0])
    assert regs[0]["msg_id"] == a[0]["msg_id"] and regs[0]["msg_tipo"] == "TransferenciaSolicitada"
    assert regs[0]["ts_fisico"].endswith("Z")


def test_entregar_atualiza_o_relogio_e_registra_antes_de_chamar_o_handler():
    f = Fixture("antifraude")
    visto = {}

    def handler(env):
        visto["registros"] = len(f.registros())
        visto["lamport"] = f.proc.clocks.internal()[0]  # L antes = L após o receive

    env = {"msg_id": "m1", "tipo": "TransferenciaSolicitada", "de": "transferencias",
           "para": ["antifraude", "contas"], "transferencia_id": "t-1", "dados": {},
           "lamport": 2, "vetor": [2, 0, 0]}
    f.proc.entregar(env, handler)

    assert visto == {"registros": 1, "lamport": 3}
    r = f.registros()[0]
    assert r["tipo"] == "recebimento" and r["msg_id"] == "m1" and r["de"] == "transferencias"
    assert (r["lamport_antes"], r["lamport_depois"]) == (0, 3)
    assert (r["vetor_antes"], r["vetor_depois"]) == ([0, 0, 0], [2, 1, 0])


def test_interno_registra_e_aplica_o_delay_de_processamento_antes_do_evento():
    f = Fixture("contas", delay_processamento=(0.5, 3.0))
    f.proc.interno("bloqueia o saldo", "t-1")

    assert len(f.esperas) == 1 and 0.5 <= f.esperas[0] <= 3.0
    assert f.ordem[0][0] == "espera"  # o delay vem antes do evento
    r = f.registros()[0]
    assert r["tipo"] == "interno" and r["descricao"] == "bloqueia o saldo"
    assert r["msg_id"] is None and r["para"] == []
    assert (r["vetor_antes"], r["vetor_depois"]) == ([0, 0, 0], [0, 0, 1])


def test_interno_sem_processamento_nao_espera():
    f = Fixture()
    f.proc.interno("valida", "t-1", processamento=False)
    assert f.esperas == []


def test_delay_de_envio_vem_antes_da_publicacao_e_fica_na_faixa():
    f = Fixture(delay_envio=(0.2, 0.4))
    f.proc.enviar("Efetivar", ["contas"], "t-1", {})
    assert len(f.esperas) == 1 and 0.2 <= f.esperas[0] <= 0.4
    assert f.ordem[0][0] == "espera"


def test_log_no_formato_da_spec():
    f = Fixture("contas", delay_envio=(0, 0))
    f.proc.interno("a", "t-1", processamento=False)
    f.proc.interno("b", "t-1", processamento=False)
    f.proc.enviar("ReservaConcluida", ["transferencias"], "t-1", {"resultado": "SaldoReservado"})
    linha = f.linhas[-1]
    msg_id = f.mensagens("transferencias.inbox")[0]["msg_id"]
    assert linha == (f"[contas] ENVIO       msg={msg_id} ReservaConcluida → transferencias"
                     " | L: 2→3 | V: [0,0,2]→[0,0,3]")
    assert f.registros()[-1]["descricao"] == "ReservaConcluida (SaldoReservado)"


def test_ambiente_le_as_faixas_de_delay(monkeypatch):
    monkeypatch.setenv("DELAY_PROCESSAMENTO", "0.1-0.2")
    monkeypatch.setenv("DELAY_ENVIO", "0-0")
    p = Processo.do_ambiente("contas", publicar=lambda t, m: None)
    assert p.delay_processamento == (0.1, 0.2) and p.delay_envio == (0.0, 0.0)
    assert p.indice == 2


def test_emitir_o_registro_nao_altera_os_relogios_nem_derruba_o_algoritmo():
    chamadas = []

    def publicar(topico, msg):
        chamadas.append(topico)
        if topico == "clock-events":
            raise RuntimeError("observer fora do ar")

    p = Processo("contas", publicar, esperar=lambda s: None, saida=lambda l: None)
    p.interno("a", "t-1", processamento=False)
    p.enviar("ReservaConcluida", ["transferencias"], "t-1", {"resultado": "SaldoReservado"})
    # só os dois eventos do algoritmo avançaram os relógios; as emissões falhas não contaram
    assert p.clocks.internal()[1:2] == (3,) and p.clocks.internal()[3] == [0, 0, 4]
    assert "transferencias.inbox" in chamadas
