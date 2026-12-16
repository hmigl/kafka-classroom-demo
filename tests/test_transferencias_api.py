from fastapi.testclient import TestClient

from transferencias import app as transferencias_app


class _FakeServico:
    def __init__(self):
        self.chamadas = []

    def solicitar(self, tid, origem, destino, valor):
        self.chamadas.append((tid, origem, destino, valor))


def test_post_transferencias_dispara_servico(monkeypatch):
    fake = _FakeServico()
    monkeypatch.setattr(transferencias_app, "servico", fake)
    c = TestClient(transferencias_app.app)
    r = c.post(
        "/transferencias",
        json={"origem": "A", "destino": "B", "valor": 100},
    )
    assert r.status_code == 202
    tid = r.json()["transferencia_id"]
    assert tid.startswith("t-")
    assert fake.chamadas == [(tid, "A", "B", 100.0)]


def test_post_transferencias_rejeita_valor_invalido_com_422():
    c = TestClient(transferencias_app.app)
    r = c.post(
        "/transferencias",
        json={"origem": "A", "destino": "B", "valor": 0},
    )
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)
