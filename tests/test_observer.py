import json
import queue

import pytest
from fastapi.testclient import TestClient

from observer.app import criar_app
from observer.store import EventStore


def registro(n):
    return {"evento_id": f"contas:{n}", "processo": "contas", "tipo": "interno", "lamport_depois": n}


def test_adicionar_grava_jsonl_e_devolve_o_historico_em_ordem(tmp_path):
    caminho = tmp_path / "events.jsonl"
    s = EventStore(caminho)
    s.adicionar(registro(1))
    s.adicionar(registro(2))
    assert [r["lamport_depois"] for r in s.historico()] == [1, 2]
    linhas = caminho.read_text().splitlines()
    assert [json.loads(l)["evento_id"] for l in linhas] == ["contas:1", "contas:2"]


def test_historico_sobrevive_a_um_novo_store_sobre_o_mesmo_arquivo(tmp_path):
    caminho = tmp_path / "events.jsonl"
    EventStore(caminho).adicionar(registro(1))
    assert EventStore(caminho).historico() == [registro(1)]


def test_store_sem_arquivo_comeca_vazio(tmp_path):
    assert EventStore(tmp_path / "nao-existe.jsonl").historico() == []


def test_limpar_trunca_o_arquivo(tmp_path):
    caminho = tmp_path / "events.jsonl"
    s = EventStore(caminho)
    s.adicionar(registro(1))
    s.limpar()
    assert s.historico() == [] and caminho.read_text() == ""


def test_assinantes_recebem_eventos_novos_e_o_aviso_de_limpeza(tmp_path):
    s = EventStore(tmp_path / "e.jsonl")
    q = s.assinar()
    s.adicionar(registro(1))
    s.limpar()
    assert q.get_nowait() == ("evento", registro(1))
    assert q.get_nowait() == ("limpar", None)
    s.cancelar(q)
    s.adicionar(registro(2))
    with pytest.raises(queue.Empty):
        q.get_nowait()


def test_endpoints_events_e_limpar(tmp_path):
    s = EventStore(tmp_path / "e.jsonl")
    s.adicionar(registro(1))
    with TestClient(criar_app(s)) as c:
        assert c.get("/events").json() == [registro(1)]
        assert c.post("/limpar").status_code == 200
        assert c.get("/events").json() == []


def test_dashboard_e_servido_na_raiz(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        r = c.get("/")
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_arquivos_do_diagrama_sao_servidos(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        for arquivo in ("layout.js", "diagrama.js"):
            assert c.get(f"/static/{arquivo}").status_code == 200
