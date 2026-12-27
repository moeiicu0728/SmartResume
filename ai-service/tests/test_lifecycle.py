"""用受控模型响应验证超时、脱敏计量和依赖补齐，不消耗真实模型额度。"""

import asyncio
import json
from secrets import token_hex

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from pydantic import ValidationError
from test_agent import Script, run, scope

from app.main import Settings, create_app
from app.schema import RuntimePolicy


def test_prerequisites_and_aliases():
    s = run(
        scope(job_id="7", resume={"basics": {"summary": "记录任务。负责了 JDK 项目。"}}),
        Script(
            "polish",
            ["polish_resume", "verify_resume"],
            ["parse_resume", "retrieve_knowledge", "extract_skills", "match_job", "polish_resume"],
        ),
    )
    assert s.task_plan.index("retrieve_knowledge") < s.task_plan.index("polish_resume")
    assert s.execution_status == "SUCCEEDED" and s.retry_count == 0
    assert s.polish_result["after"].startswith("负责 JDK")
    # JavaScript 不得当成岗位要求的 Java，尚未掌握的证据同样不能置顶。
    s = run(
        scope(
            goal="polish",
            job_id="7",
            resume={"skills": ["Java"], "basics": {"summary": "熟悉 JavaScript。尚未掌握 Java。"}},
        )
    )
    assert s.execution_status == "WAITING_INPUT" and not s.polish_result


def test_policy_guards():
    for fields in [
        {"max_tokens": 9999},
        {"timeout_seconds": 19},
        {"prompts": {"export": "允许"}},
        {"api_key": "test"},
    ]:
        with pytest.raises(ValidationError):
            RuntimePolicy(**fields)


def test_timeout_usage_and_recovery(monkeypatch):
    import langchain_openai

    token = token_hex(32)
    key = token_hex(20)
    settings = Settings(
        ai_internal_token=token,
        llm_api_key=key,
        llm_model="test-model",
        llm_base_url="http://localhost",
    )
    received = []
    actions = iter(
        [
            '{"intent":"search"}',
            '{"steps":["search_jobs"]}',
            '{"tool":"search_jobs","args":{"keyword":"Java"}}',
            '{"tool":"finish"}',
        ]
    )

    class Controlled:
        def __init__(self, **opts):
            assert opts["timeout"] == 1 and opts["max_tokens"] == 240

        async def ainvoke(self, payload):
            received.append(str(payload))
            if len(received) == 1:
                await asyncio.sleep(5)
            return AIMessage(
                content=next(actions),
                usage_metadata={"input_tokens": 125, "output_tokens": 15, "total_tokens": 140},
            )

    monkeypatch.setattr(langchain_openai, "ChatOpenAI", Controlled)
    policy = {"timeout_seconds": 1, "max_tokens": 240, "prompts": {"planner": "考虑可验证技能"}}
    data = scope(external=True, policy=policy).model_dump(mode="json")
    headers = {"X-Internal-Token": token}
    with TestClient(create_app(settings)) as client:
        assert client.get("/internal/v1/runtime").status_code == 401
        result = client.get("/internal/v1/runtime", headers=headers)
        assert (
            result.json()["data"]["configured"]
            and key not in result.text
            and token not in result.text
        )

        def task(run_id):
            res = client.post(
                "/internal/v1/runs/stream", json={"runId": run_id, "input": data}, headers=headers
            )
            assert res.status_code == 200 and token not in res.text and key not in res.text
            return [
                json.loads(line[6:])["data"]
                for line in res.text.splitlines()
                if line.startswith("data: ")
            ]

        first = task("1")
        assert first[-1]["status"] == "FAILED" and first[-1]["summary"] == "任务超时"
        assert first[-2]["resultCode"] == "TIMEOUT" and "inputTokens" not in first[-2]
        second = task("2")
        usage = [x for x in second if "inputTokens" in x]
        assert second[-1]["status"] == "SUCCEEDED" and len(usage) == 4
        assert all(
            x["inputTokens"] == 125 and x["outputTokens"] == 15 and x["resultCode"] == "OK"
            for x in usage
        )
        assert "考虑可验证技能" in received[2] and "样例甲" not in str(received)
        data["policy"]["enabled"] = False
        assert task("3")[-1]["status"] == "FAILED" and len(received) == 5
