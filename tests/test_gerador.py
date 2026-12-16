import logging
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from common.messaging import Processo
from transferencias import app as transferencias_app
from transferencias.gerador import CONTAS, VALOR_MAX, VALOR_MIN, Gerador


def esperar_ate(condicao, limite=3.0):
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.01)
    return False


class Coletor:
    def __init__(self):
        self.chamadas = []
        self._trava = threading.Lock()

    def __call__(self, *args):
        with self._trava:
            self.chamadas.append(args)


def test_comeca_desligado():
    g = Gerador(Coletor())
    assert g.estado() == {"ligado": False, "intervalo": None, "duracao": None, "restante": 0.0, "disparos": 0}


def test_dispara_transferencias_comuns_e_desliga_sozinho_ao_expirar():
    coletor = Coletor()
    g = Gerador(coletor, sorteio=random.Random(42))
    g.ligar((0.01, 0.02), duracao=0.3)
    assert g.estado()["ligado"]
    assert esperar_ate(lambda: not g.estado()["ligado"]), "não desligou sozinho"

    assert len(coletor.chamadas) >= 3
    assert g.estado()["disparos"] == len(coletor.chamadas)
    for tid, origem, destino, valor in coletor.chamadas:
        assert tid.startswith("t-")
        assert origem in CONTAS and destino in CONTAS
        assert VALOR_MIN <= valor <= VALOR_MAX
    assert len({c[0] for c in coletor.chamadas}) == len(coletor.chamadas)

    total = len(coletor.chamadas)
    time.sleep(0.1)
    assert len(coletor.chamadas) == total


def test_desligar_interrompe_os_disparos():
    coletor = Coletor()
    g = Gerador(coletor)
    g.ligar((0.01, 0.01), duracao=30)
    assert esperar_ate(lambda: len(coletor.chamadas) >= 2)
    g.desligar()
    assert not g.estado()["ligado"]
    total = len(coletor.chamadas)
    time.sleep(0.1)
    assert len(coletor.chamadas) == total


def test_religar_troca_os_parametros_sem_duplicar_o_gerador():
    coletor = Coletor()
    g = Gerador(coletor)
    g.ligar((0.01, 0.01), duracao=30)
    g.ligar((0.05, 0.05), duracao=30)
    assert g.estado()["intervalo"] == "0.05-0.05"
    time.sleep(0.32)
    g.desligar()

    assert len(coletor.chamadas) <= 8


def test_estado_informa_o_tempo_restante():
    agora = [100.0]
    g = Gerador(Coletor(), agora=lambda: agora[0])
    g.ligar((10, 10), duracao=60)
    assert g.estado() == {"ligado": True, "intervalo": "10-10", "duracao": 60, "restante": 60.0, "disparos": 0}
    agora[0] = 125.0
    assert g.estado()["restante"] == 35.0
    g.desligar()


def test_sorteio_cobre_todas_as_contas_e_os_caminhos_do_fluxo():
    g = Gerador(Coletor(), sorteio=random.Random(7))
    amostra = [g._sortear() for _ in range(500)]
    assert {o for _, o, _, _ in amostra} == set(CONTAS)
    assert {d for _, _, d, _ in amostra} == set(CONTAS)
    assert any(v > 800 for *_, v in amostra)
    assert any(o == d for _, o, d, _ in amostra)
    assert any(o == "C" for _, o, _, _ in amostra)


@pytest.fixture
def api(monkeypatch):
    coletor = Coletor()
    g = Gerador(coletor)
    monkeypatch.setattr(transferencias_app, "gerador", g)
    yield TestClient(transferencias_app.app), g, coletor
    g.desligar()


def test_get_gerador_comeca_desligado(api):
    c, _, _ = api
    r = c.get("/gerador")
    assert r.status_code == 200
    assert r.json()["ligado"] is False


def test_post_liga_e_get_devolve_estado_e_restante(api):
    c, _, _ = api
    r = c.post("/gerador", json={"ligado": True, "intervalo": "1-3", "duracao": 60})
    assert r.status_code == 200
    assert r.json()["ligado"] is True
    estado = c.get("/gerador").json()
    assert estado["ligado"] is True
    assert estado["intervalo"] == "1-3"
    assert 59 <= estado["restante"] <= 60


def test_ligar_de_novo_um_gerador_ligado_e_recusado_sem_reiniciar(api):
    c, g, _ = api
    c.post("/gerador", json={"ligado": True, "intervalo": "1-3", "duracao": 60})
    g.disparos = 5
    r = c.post("/gerador", json={"ligado": True, "intervalo": "2-4", "duracao": 30})
    assert r.status_code == 409
    assert "já está ligado" in r.json()["detail"]
    estado = c.get("/gerador").json()
    assert estado["intervalo"] == "1-3" and estado["duracao"] == 60 and estado["disparos"] == 5


def test_ligar_sem_substituir_so_liga_quando_desligado():
    g = Gerador(Coletor())
    assert g.ligar((10, 10), duracao=60, substituir=False) is True
    assert g.ligar((20, 20), duracao=30, substituir=False) is False
    assert g.estado()["intervalo"] == "10-10"
    g.desligar()
    assert g.ligar((20, 20), duracao=30, substituir=False) is True
    g.desligar()


def test_post_desliga(api):
    c, g, _ = api
    c.post("/gerador", json={"ligado": True, "duracao": 60})
    r = c.post("/gerador", json={"ligado": False})
    assert r.status_code == 200
    assert r.json()["ligado"] is False
    assert not g.estado()["ligado"]


@pytest.mark.parametrize("corpo", [
    {"ligado": True},
    {"ligado": True, "duracao": 301},
    {"ligado": True, "duracao": 0},
    {"ligado": True, "duracao": 60, "intervalo": "3"},
    {"ligado": True, "duracao": 60, "intervalo": "3-1"},
    {"ligado": True, "duracao": 60, "intervalo": "0-1"},
    {"ligado": True, "duracao": 60, "intervalo": "0.01-0.05"},
    {"ligado": True, "duracao": 60, "intervalo": "a-b"},
])
def test_post_recusa_parametros_invalidos(api, corpo):
    c, g, _ = api
    r = c.post("/gerador", json=corpo)
    assert r.status_code == 422
    assert not g.estado()["ligado"]


@pytest.mark.parametrize("corpo", [
    {"ligado": False, "duracao": 0},
    {"ligado": False, "intervalo": ""},
    {"ligado": False, "intervalo": "3-1", "duracao": -5},
])
def test_desligar_ignora_parametros_que_so_servem_para_ligar(api, corpo):
    c, g, _ = api
    c.post("/gerador", json={"ligado": True, "duracao": 60})
    r = c.post("/gerador", json=corpo)
    assert r.status_code == 200
    assert not g.estado()["ligado"]


def test_ids_de_transferencia_nao_se_repetem_numa_rodada_longa():
    from transferencias.logica import novo_id
    ids = [novo_id() for _ in range(200_000)]
    assert len(set(ids)) == len(ids)
    assert all(i.startswith("t-") for i in ids)


def test_teto_da_duracao_e_configuravel(api, monkeypatch):
    c, _, _ = api
    monkeypatch.setattr(transferencias_app, "GERADOR_DURACAO_MAX", 30)
    assert c.post("/gerador", json={"ligado": True, "duracao": 31}).status_code == 422
    assert c.post("/gerador", json={"ligado": True, "duracao": 30}).status_code == 200


def test_disparos_seguem_pelo_mesmo_solicitar_da_api(monkeypatch):
    chamadas = Coletor()

    class FakeServico:
        def solicitar(self, *args):
            chamadas(*args)

    monkeypatch.setattr(transferencias_app, "servico", FakeServico())
    with ThreadPoolExecutor(max_workers=4) as executor:
        monkeypatch.setattr(transferencias_app, "disparos", executor)
        g = Gerador(transferencias_app._disparar_em_segundo_plano)
        g.ligar((0.01, 0.01), duracao=0.2)
        assert esperar_ate(lambda: not g.estado()["ligado"])
    assert len(chamadas.chamadas) == g.estado()["disparos"] > 0


@pytest.mark.parametrize("texto, esperado", [("120", 120.0), ("0.5", 0.5)])
def test_le_duracao_max_valida(texto, esperado, caplog):
    assert transferencias_app.ler_duracao_max(texto) == esperado
    assert not caplog.records


@pytest.mark.parametrize("texto", ["5m", "", "nan", "inf", "0", "-10"])
def test_duracao_max_invalida_usa_o_padrao_e_avisa(texto, caplog):
    with caplog.at_level(logging.WARNING, logger="transferencias"):
        assert transferencias_app.ler_duracao_max(texto) == transferencias_app.GERADOR_DURACAO_MAX_PADRAO
    assert "GERADOR_DURACAO_MAX" in caplog.text


def test_desligamento_espera_as_transferencias_em_andamento(monkeypatch):
    publicadas = Coletor()

    def publicar_devagar(topico, mensagem):
        time.sleep(0.2)
        publicadas(topico, mensagem)

    def criar_processo(nome):
        return Processo(nome, publicar_devagar, esperar=lambda s: None, saida=lambda linha: None)

    def consumir(processo, tratar, parar):
        parar.wait()

    for nome in ("servico", "gerador", "disparos"):
        monkeypatch.setattr(transferencias_app, nome, None)
    monkeypatch.setattr(transferencias_app, "criar_processo", criar_processo)
    monkeypatch.setattr(transferencias_app, "consumir", consumir)
    with TestClient(transferencias_app.app) as c:
        c.post("/gerador", json={"ligado": True, "intervalo": "0.1-0.1", "duracao": 60})
        assert esperar_ate(lambda: transferencias_app.gerador.estado()["disparos"] >= 3)
    total = transferencias_app.gerador.estado()["disparos"]
    solicitadas = [m for t, m in publicadas.chamadas if t == "antifraude.inbox"]
    assert len(solicitadas) == total
