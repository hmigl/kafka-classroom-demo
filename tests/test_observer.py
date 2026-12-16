import http.client
import json
import queue
import threading
import time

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


class _UpstreamGerador:
    def __init__(self, status=200, corpo=b'{"ligado": false, "restante": 0.0, "disparos": 0}', erro=None):
        self.status, self.corpo, self.erro = status, corpo, erro
        self.recebidos = []

    def __call__(self, metodo, corpo):
        self.recebidos.append((metodo, corpo))
        if self.erro:
            raise self.erro
        return self.status, self.corpo


def test_get_gerador_e_repassado_ao_servico(tmp_path):
    up = _UpstreamGerador()
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar_gerador=up)) as c:
        r = c.get("/gerador")
    assert r.status_code == 200
    assert r.json()["ligado"] is False
    assert up.recebidos == [("GET", None)]


def test_post_gerador_repassa_o_corpo(tmp_path):
    up = _UpstreamGerador(corpo=b'{"ligado": true, "restante": 60.0, "disparos": 0}')
    pedido = {"ligado": True, "intervalo": "1-3", "duracao": 60}
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar_gerador=up)) as c:
        r = c.post("/gerador", json=pedido)
    assert r.status_code == 200
    assert r.json()["ligado"] is True
    metodo, corpo = up.recebidos[0]
    assert metodo == "POST" and json.loads(corpo) == pedido


def test_recusa_do_gerador_chega_igual_ao_dashboard(tmp_path):
    up = _UpstreamGerador(status=422, corpo=b'{"detail": [{"loc": ["body"], "msg": "duracao obrigatoria"}]}')
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar_gerador=up)) as c:
        r = c.post("/gerador", json={"ligado": True})
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "duracao obrigatoria"


@pytest.mark.parametrize("metodo", ["get", "post"])
def test_gerador_fora_do_ar_vira_502(tmp_path, metodo):
    up = _UpstreamGerador(erro=OSError("connection refused"))
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), encaminhar_gerador=up)) as c:
        r = c.get("/gerador") if metodo == "get" else c.post("/gerador", json={"ligado": False})
    assert r.status_code == 502
    assert "transferencias" in r.json()["detail"]


@pytest.mark.parametrize("erro", [http.client.IncompleteRead(b""), http.client.BadStatusLine("x"),
                                  http.client.RemoteDisconnected("fechou"), ValueError("unknown url type")])
@pytest.mark.parametrize("rota,parametro", [("/transferencias", "encaminhar"), ("/gerador", "encaminhar_gerador")])
def test_qualquer_falha_do_servico_vira_502_em_json(tmp_path, erro, rota, parametro):
    def falha(*_):
        raise erro

    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), **{parametro: falha})) as c:
        r = c.post(rota, json={})
    assert r.status_code == 502
    assert "transferencias" in r.json()["detail"]


def test_dashboard_tem_o_toggle_do_gerador(tmp_path):
    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"))) as c:
        html = c.get("/").text
        assert c.get("/static/gerador.js").status_code == 200
    for elemento in ('id="form-gerador"', 'id="gerador-intervalo"', 'id="gerador-duracao"',
                     'id="gerador-botao"', 'id="gerador-estado"', 'id="gerador-contagem" aria-live="off"',
                     'src="/static/gerador.js"'):
        assert elemento in html


@pytest.mark.parametrize("rota,parametro", [("/transferencias", "encaminhar"), ("/gerador", "encaminhar_gerador")])
def test_servico_lento_nao_trava_o_observer(tmp_path, rota, parametro):
    chegou, liberar = threading.Event(), threading.Event()

    def preso(*_):
        chegou.set()
        liberar.wait(5)
        return 200, b"{}"

    with TestClient(criar_app(EventStore(tmp_path / "e.jsonl"), **{parametro: preso})) as c:
        fio = threading.Thread(target=c.post, args=(rota,), kwargs={"json": {}})
        fio.start()
        try:
            assert chegou.wait(2)
            inicio = time.monotonic()
            assert c.get("/events").status_code == 200
            assert time.monotonic() - inicio < 1
        finally:
            liberar.set()
            fio.join(5)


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
