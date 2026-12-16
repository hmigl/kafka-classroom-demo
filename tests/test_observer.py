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
        for cenario in ("sucesso", "fraude", "sem-saldo", "concorrencia"):
            assert f'data-cenario="{cenario}"' in r.text
        assert 'id="form-transferencia"' in r.text


class _Upstream:
    """Faz o papel do serviço transferencias atrás do observer."""

    def __init__(self, status=202, corpo=b'{"transferencia_id": "t-1"}', erro=None):
        self.status, self.corpo, self.erro = status, corpo, erro
        self.recebidos = []

    def __call__(self, corpo: bytes):
        self.recebidos.append(corpo)
        if self.erro:
            raise self.erro
        return self.status, self.corpo


def test_post_transferencias_e_repassado_ao_servico_na_mesma_origem(tmp_path):
    up = _Upstream()
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar=up)) as c:
        r = c.post("/transferencias", json={"origem": "A", "destino": "B", "valor": 100})
    assert r.status_code == 202
    assert r.json() == {"transferencia_id": "t-1"}
    assert json.loads(up.recebidos[0]) == {"origem": "A", "destino": "B", "valor": 100}


def test_erro_de_validacao_do_servico_chega_igual_ao_dashboard(tmp_path):
    up = _Upstream(status=422, corpo=b'{"detail": [{"loc": ["body", "valor"], "msg": "x"}]}')
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar=up)) as c:
        r = c.post("/transferencias", json={"origem": "A", "destino": "B", "valor": 0})
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "x"


def test_servico_fora_do_ar_vira_502_com_mensagem(tmp_path):
    up = _Upstream(erro=OSError("connection refused"))
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar=up)) as c:
        r = c.post("/transferencias", json={"origem": "A", "destino": "B", "valor": 100})
    assert r.status_code == 502
    assert "transferencias" in r.json()["detail"]


def test_dashboard_dispara_pela_propria_origem(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        html = c.get("/").text
    assert "localhost:8000" not in html


def test_dashboard_tem_regioes_de_feedback_fixas_e_trata_2xx_sem_json(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        html = c.get("/").text
    assert 'id="feedback-ok"' in html and 'role="status"' in html
    assert 'id="feedback-erro"' in html and 'role="alert"' in html
    assert 'setAttribute("role"' not in html
    assert "resp?.transferencia_id" in html


def test_arquivos_do_diagrama_sao_servidos(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        for arquivo in ("layout.js", "diagrama.js"):
            assert c.get(f"/static/{arquivo}").status_code == 200


def test_conexao_sse_abandonada_finalizada_pelo_gc_nao_trava_o_store(tmp_path):
    # Um cliente SSE que fecha a aba deixa o gerador do /stream para o GC. Se o GC o finaliza
    # enquanto a mesma thread segura a trava (ex.: dentro de adicionar), o `finally` chama
    # cancelar(), que pega a trava de novo: com um Lock comum, a thread trava para sempre.
    import gc
    import threading

    s = EventStore(tmp_path / "e.jsonl")

    def sse():
        q = s.assinar()
        try:
            yield ": conectado"
            while True:
                yield q.get()
        finally:
            s.cancelar(q)

    g = sse()
    next(g)
    ciclo = [g]
    ciclo.append(ciclo)
    del g, ciclo

    def consumidor():
        with s._trava:
            gc.collect()
        s.adicionar(registro(1))

    gc.disable()
    try:
        t = threading.Thread(target=consumidor, daemon=True)
        t.start()
        t.join(3)
    finally:
        gc.enable()
    assert not t.is_alive(), "store travou: cancelar() pegou de novo a trava já segura pela thread"
    assert s.historico() == [registro(1)]


def test_assinante_cancelado_durante_a_notificacao_nao_quebra_o_envio(tmp_path):
    s = EventStore(tmp_path / "e.jsonl")
    q1, q2 = s.assinar(), s.assinar()

    class CancelaAoReceber:
        def put(self, msg):
            s.cancelar(self)

    s._assinantes.insert(0, CancelaAoReceber())
    s.adicionar(registro(1))
    assert q1.get_nowait() == ("evento", registro(1))
    assert q2.get_nowait() == ("evento", registro(1))
