"""
Unit tests for FastAPI REST API endpoints and authentication middleware.
"""
import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.config import INTERNAL_API_KEY

client = TestClient(app)


def test_previous_clipboard_record_projects_only_metadata(monkeypatch):
    from src.api import routes
    row = {"id": "demo", "event_uuid": "fixture", "event_type": "CLIPBOARD_CHANGED", "category": "CLIPBOARD",
           "severity": "INFO", "occurred_at": "2025-01-01T00:00:00", "details_json": {"formatCategory": "TEXT", "rawText": "fixture"}}
    monkeypatch.setattr(routes.repository, "get_anomaly_events", lambda *args, **kwargs: [row])
    assert routes.get_anomaly_source_events("demo", 1)[0]["details"] == {"formatCategory": "TEXT"}


def test_health_check_endpoint_public():
    """Health check must be publicly accessible without authentication header."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "UP"
    assert "version" in data


def test_auth_middleware_rejects_missing_key():
    """Endpoints under /api/v1/ai/ must reject requests missing X-Internal-Service-Key."""
    response = client.get("/api/v1/ai/status")
    assert response.status_code == 401
    assert "message" in response.json()
    assert "Invalid or missing" in response.json()["message"]


def test_auth_middleware_rejects_invalid_key():
    """Endpoints must reject requests with wrong service key."""
    response = client.get(
        "/api/v1/ai/status",
        headers={"X-Internal-Service-Key": "completely-invalid-key-xyz"}
    )
    assert response.status_code == 401


def test_status_endpoint_with_valid_key():
    """Status endpoint must succeed with valid internal key."""
    response = client.get(
        "/api/v1/ai/status",
        headers={"X-Internal-Service-Key": INTERNAL_API_KEY}
    )
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "activeModelVersion" in data
    assert "totalAnalyzedWindows" in data
    assert "devicesSufficientHistory" in data


def test_get_models_endpoint_with_valid_key():
    """Models endpoint returns list of trained models."""
    response = client.get(
        "/api/v1/ai/models",
        headers={"X-Internal-Service-Key": INTERNAL_API_KEY}
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_get_anomalies_endpoint_with_valid_key():
    """Anomalies endpoint returns paginated anomaly list."""
    response = client.get(
        "/api/v1/ai/anomalies?limit=10",
        headers={"X-Internal-Service-Key": INTERNAL_API_KEY}
    )
    assert response.status_code == 200
    data = response.json()
    assert "content" in data
    assert "totalElements" in data
    assert data["totalElements"] >= 0
