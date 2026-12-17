from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.api.routes import health


client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")

    body = response.json()

    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["application"] == "ANIMA"
    assert body["environment"] == settings.app_environment
    assert body["environment"] != ""


def test_readiness_returns_ready(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: True)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_returns_503_when_database_unavailable(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: False)

    response = client.get("/ready")

    assert response.status_code == 503