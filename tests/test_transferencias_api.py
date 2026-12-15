from fastapi.testclient import TestClient

from transferencias import app as transferencias_app


class _FakeServico:
    def __init__(self):
        self.chamadas = []

    def solicitar(self, tid, origem, destino, valor):
        self.chamadas.append((tid, origem, destino, valor))


def test_cors_preflight_permite_dashboard_8081():
    c = TestClient(transferencias_app.app)
    r = c.options(
        "/transferencias",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://localhost:8081"


def test_cors_rejeita_origem_desconhecida():
    c = TestClient(transferencias_app.app)
    r = c.options(
        "/transferencias",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in r.headers


def test_post_transferencias_com_cors_dispara_servico(monkeypatch):
    fake = _FakeServico()
    monkeypatch.setattr(transferencias_app, "servico", fake)
    c = TestClient(transferencias_app.app)
    r = c.post(
        "/transferencias",
        headers={"Origin": "http://localhost:8081"},
        json={"origem": "A", "destino": "B", "valor": 100},
    )
    assert r.status_code == 202
    assert r.headers.get("access-control-allow-origin") == "http://localhost:8081"
    tid = r.json()["transferencia_id"]
    assert tid.startswith("t-")
    assert fake.chamadas == [(tid, "A", "B", 100.0)]


def test_post_transferencias_rejeita_valor_invalido_com_422():
    c = TestClient(transferencias_app.app)
    r = c.post(
        "/transferencias",
        headers={"Origin": "http://localhost:8081"},
        json={"origem": "A", "destino": "B", "valor": 0},
    )
    assert r.status_code == 422
    assert r.headers.get("access-control-allow-origin") == "http://localhost:8081"
    assert isinstance(r.json()["detail"], list)
