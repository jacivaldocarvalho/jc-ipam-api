from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api import health
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_readiness_database_available(client, monkeypatch):
    mock_engine = MagicMock()
    monkeypatch.setattr(health, "engine", mock_engine)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}
    mock_engine.connect.return_value.__enter__.return_value.execute.assert_called_once()


def test_readiness_database_failure_is_sanitized(client, monkeypatch):
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = OperationalError(
        "SELECT 1", None, Exception("private connection detail")
    )
    monkeypatch.setattr(health, "engine", mock_engine)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "SERVICE_UNAVAILABLE",
            "message": "Database unavailable",
            "details": [],
        }
    }
    assert "private connection detail" not in response.text


def test_readiness_recovers_after_database_returns(client, monkeypatch):
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = [
        OperationalError("SELECT 1", None, Exception("down")),
        MagicMock(),
    ]
    monkeypatch.setattr(health, "engine", mock_engine)

    assert client.get("/ready").status_code == 503
    assert client.get("/ready").status_code == 200


def test_liveness_is_independent_of_database(client, monkeypatch):
    mock_engine = MagicMock()
    monkeypatch.setattr(health, "engine", mock_engine)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    mock_engine.connect.assert_not_called()


def test_readiness_is_documented_in_openapi(client):
    responses = client.get("/openapi.json").json()["paths"]["/ready"]["get"][
        "responses"
    ]

    assert set(responses) >= {"200", "503"}
    assert responses["503"]["description"] == "Database is unavailable"
