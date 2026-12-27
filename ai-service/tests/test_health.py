from secrets import token_hex
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import Settings, create_app


@pytest.fixture
def api(monkeypatch):
    token = token_hex(32)
    monkeypatch.setenv("AI_INTERNAL_TOKEN", token)
    with TestClient(create_app()) as client:
        yield client, token


def test_health_propagates_trace(api):
    client, token = api
    trace = str(uuid4())
    res = client.get(
        "/internal/v1/health", headers={"X-Internal-Token": token, "X-Trace-Id": trace}
    )
    assert res.status_code == 200
    assert res.headers["x-trace-id"] == trace
    assert res.json() == {
        "code": "OK",
        "message": "成功",
        "data": {"status": "UP"},
        "traceId": trace,
    }
    assert token not in res.text


@pytest.mark.parametrize("headers", [{}, {"X-Internal-Token": "invalid"}])
def test_denies_invalid_token_and_replaces_bad_trace(api, headers):
    client, token = api
    res = client.get("/internal/v1/health", headers={**headers, "X-Trace-Id": "not-a-uuid"})
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"
    assert res.json()["data"] is None
    assert UUID(res.headers["x-trace-id"]).version == 4
    assert token not in res.text


def test_public_docs_disabled_and_method_restricted(api):
    client, _ = api
    assert client.get("/docs").json()["code"] == "NOT_FOUND"
    assert client.get("/openapi.json").status_code == 404
    assert client.post("/internal/v1/health").json()["code"] == "METHOD_NOT_ALLOWED"


@pytest.mark.parametrize("value", [None, "short", " " * 50])
def test_refuses_invalid_configuration(monkeypatch, value):
    monkeypatch.delenv("AI_INTERNAL_TOKEN", raising=False)
    if value is not None:
        monkeypatch.setenv("AI_INTERNAL_TOKEN", value)
    with pytest.raises(ValidationError):
        Settings()
