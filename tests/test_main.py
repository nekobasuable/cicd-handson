import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version_comes_from_environment(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "1.2.3")
    monkeypatch.setenv("APP_ENV", "staging")
    assert client.get("/version").json() == {
        "version": "1.2.3",
        "environment": "staging",
    }


@pytest.mark.parametrize(
    ("amount", "expected"),
    [(1, 220), (29_999, 220), (30_000, 440)],
)
def test_fee(amount, expected):
    assert client.get("/fee", params={"amount": amount}).json()["fee"] == expected


def test_fee_rejects_zero():
    assert client.get("/fee", params={"amount": 0}).status_code == 422
