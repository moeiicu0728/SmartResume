import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import Settings, create_app
from app.schema import PersonalChat


def test_credentials_are_request_scoped():
    token = secrets.token_hex(32)
    base = Settings(ai_internal_token=token, llm_model="shared")
    personal = PersonalChat(provider="DEEPSEEK", model="personal", apiKey=token)
    assert personal.settings(base).llm_model == "personal"
    assert base.llm_model == "shared"
    assert token not in repr(personal) + personal.model_dump_json()
    with pytest.raises(ValidationError):
        PersonalChat(provider="http://127.0.0.1", model="test", apiKey=token)


def test_connection(monkeypatch):
    token, key = secrets.token_hex(32), secrets.token_hex(32)
    client = TestClient(create_app(Settings(ai_internal_token=token)))
    path = "/internal/v1/chat/test"
    headers = {"X-Internal-Token": token}
    body = {"provider": "DEEPSEEK", "model": "example", "apiKey": key}
    assert client.post(path, json=body).status_code == 401
    assert (
        client.post(path, json={**body, "url": "http://localhost"}, headers=headers).status_code
        == 400
    )

    async def fake(self, url, headers, json):
        assert headers["Authorization"] == "Bearer " + key
        assert url == "https://api.deepseek.com/chat/completions"
        assert json["messages"] == [{"role": "user", "content": "Reply OK"}]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"role": "assistant", "content": "OK"}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    result = client.post(path, json=body, headers=headers)
    assert result.json()["data"]["connected"] and key not in result.text

    async def fail(*args, **kwargs):
        raise httpx.ReadTimeout(key)

    monkeypatch.setattr(httpx.AsyncClient, "post", fail)
    result = client.post(path, json=body, headers=headers)
    assert not result.json()["data"]["connected"] and key not in result.text
