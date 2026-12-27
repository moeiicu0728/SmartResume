import asyncio
import base64
import io
import json
from secrets import token_hex
from uuid import uuid4

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.documents import parse
from app.gateway import redact
from app.graph import execute
from app.main import Settings, create_app
from app.matching import WEIGHTS, cosine, skills, weighted
from app.schema import Halt, ModelSettings, Scope
from app.tools import TOOLS, Tool


def scope(**kw):
    data = {
        "user_id": "1",
        "session_id": "2",
        "messages": ["测试"],
        "resume_id": "1",
        "version_id": "2",
        "resume": {
            "skills": ["Java"],
            "basics": {"name": "样例甲", "summary": "我负责了 Java 接口。参与了项目。"},
        },
        "previous": {"skills": ["SQL"]},
        "dictionary": {"Java": ["JDK"], "SQL": [], "Python": []},
        "jobs": [
            {"id": "7", "title": "Java 研发", "description": "后端接口", "skills": ["Java", "SQL"]}
        ],
        "allowed_tools": list(TOOLS),
    }
    return Scope(**{**data, **kw})


def run(c, model=None):
    events = []

    async def emit(kind, **fields):
        events.append(kind)

    s = asyncio.run(execute(c, ModelSettings(), emit, model))
    print(
        c.goal or "Mock",
        s.user_intent,
        ">".join(r.name + ":" + r.status for r in s.tool_results),
        s.execution_status,
        s.retry_count,
    )
    assert "review_started" in events or s.execution_status != "SUCCEEDED"
    return s


class Script:
    def __init__(self, intent, tools, override=None):
        self.intent = intent
        self.tools = tools
        self.actions = iter(override or tools + ["finish"])

    async def decide(self, node, s, catalog):
        if node == "intent_router":
            return {"intent": self.intent}
        if node == "planner":
            return {"steps": self.tools}
        action = next(self.actions)
        return action if isinstance(action, dict) else {"tool": action}


@pytest.mark.parametrize(
    "question,intent,tools",
    [
        ("帮我看看简历有哪些问题", "diagnose", ["parse_resume", "diagnose_resume"]),
        (
            "帮我找几个适合我的Java岗位",
            "recommend",
            ["parse_resume", "extract_skills", "search_jobs", "match_job"],
        ),
        (
            "针对这个岗位优化我的简历",
            "polish",
            [
                "retrieve_knowledge",
                "parse_resume",
                "extract_skills",
                "match_job",
                "polish_resume",
                "verify_resume",
            ],
        ),
        ("比较一下修改前后的简历", "compare", ["compare_resume"]),
    ],
)
def test_scripted_routes(question, intent, tools):
    s = run(
        scope(messages=[question], job_id="7" if intent == "polish" else None),
        Script(intent, tools),
    )
    assert [r.name for r in s.tool_results] == tools
    assert s.execution_status == "SUCCEEDED"
    if intent == "polish":
        assert s.result("retrieve_knowledge")["citations"] == []
        assert "负责 Java" in s.final_answer


def test_change_plan():
    s = run(
        scope(), Script("diagnose", ["parse_resume"], ["parse_resume", "diagnose_resume", "finish"])
    )
    assert s.execution_status == "SUCCEEDED" and s.task_plan == ["parse_resume"]
    s = run(scope(jobs=[]), Script("search", ["search_jobs"]))
    assert s.execution_status == "WAITING_INPUT" and s.current_step == 1


def test_reflection_bound(monkeypatch):
    original = TOOLS["polish_resume"]

    async def bad(*args):
        return {"after": "主导 Python 项目增长 92%。", "path": "basics.summary"}, "待审核"

    monkeypatch.setitem(TOOLS, "polish_resume", Tool(original.description, original.params, bad))
    s = run(scope(job_id="7", goal="polish"))
    assert s.retry_count == 2 and s.current_step == 10 and s.execution_status == "WAITING_INPUT"
    assert not s.polish_result and "92" not in s.final_answer
    assert {"新增未经确认的数字", "新增技术栈"}.issubset(s.review_result.issues)


def test_retry_and_repeat(monkeypatch):
    t = TOOLS["parse_resume"]

    async def unstable(s, *args):
        if not s.current_step:
            raise ConnectionError()
        return await t.run(s, *args)

    monkeypatch.setitem(TOOLS, "parse_resume", Tool(t.description, t.params, unstable))
    s = run(scope(goal="diagnose"))
    assert s.execution_status == "SUCCEEDED" and s.current_step == 3
    s = run(scope(), Script("parse", ["parse_resume"] * 3))
    assert s.tool_results[-1].status == "denied"
    assert run(scope(goal="diagnose", max_tools=1)).current_step == 1


def test_repair_succeeds(monkeypatch):
    t = TOOLS["polish_resume"]

    async def corrupt_once(s, c, a, cfg):
        if not s.retry_count:
            return {"path": "basics.summary", "after": "新增 100% 指标"}, "待核验"
        return await t.run(s, c, a, cfg)

    monkeypatch.setitem(TOOLS, "polish_resume", Tool(t.description, t.params, corrupt_once))
    s = run(scope(goal="polish", job_id="7"))
    assert s.execution_status == "SUCCEEDED" and s.retry_count == 1
    assert "100%" not in s.final_answer and "负责 Java" in s.final_answer


def test_tool_scope_and_timeout(monkeypatch):
    s = run(scope(), Script("diagnose", ["parse_resume"], ["search_jobs"]))
    assert s.tool_results[-1].status == "denied"
    t = TOOLS["parse_resume"]

    async def timeout(*args):
        raise TimeoutError()

    monkeypatch.setitem(TOOLS, "parse_resume", Tool(t.description, t.params, timeout))
    s = run(scope(goal="diagnose"))
    assert s.execution_status == "WAITING_INPUT" and s.current_step == 1


def test_permissions():
    with pytest.raises(ValidationError):
        scope(job_id="99")
    with pytest.raises(Halt):
        run(scope(allowed_tools=[]), Script("compare", ["compare_resume"]))
    for args in ({"user_id": "3"}, {"session_id": "1"}, {"file": "/etc/password"}):
        s = run(
            scope(), Script("parse", ["parse_resume"], [{"tool": "parse_resume", "args": args}])
        )
        assert s.execution_status == "WAITING_INPUT" and not s.resume_data
    s = run(scope(goal="export"))
    assert not s.result("export_resume")
    s = run(scope(goal="export", confirmed_export=True))
    assert base64.b64decode(s.result("export_resume")["pdf"]).startswith(b"%PDF")
    s = run(scope(goal="compare", previous=None))
    assert s.execution_status == "WAITING_INPUT"


def test_scoring():
    s = run(scope(goal="gap", job_id="7"))
    assert s.result("analyze_skill_gap")["missing"] == ["SQL"]
    assert skills({"text": "JavaScript，计划学习 Python；熟悉 JDK"}, scope().dictionary) == {
        "Java": "text"
    }
    assert weighted(dict(zip(WEIGHTS, [80, 72, 60, 100, 60]))) == 75
    assert weighted(dict(zip(WEIGHTS, [80, 72, None, 100, 60]))) == 77.65
    with pytest.raises(Halt):
        cosine([0], [0])


def test_documents():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((60, 60), "Java project")
        assert "Java" in parse(base64.b64encode(pdf.tobytes()), "PDF")["text"]
    doc = Document()
    doc.add_paragraph("求职意向：Java 研发")
    buf = io.BytesIO()
    doc.save(buf)
    assert parse(base64.b64encode(buf.getvalue()), "DOCX")["basics"]["role"] == "Java 研发"
    with pytest.raises(Halt):
        parse("AAAA", "PDF")


def test_redaction():
    assert all(
        k not in redact("样例甲 13100000000 example@abc.cn", scope())
        for k in ("样例甲", "131", "@")
    )
    with pytest.raises(Halt):
        run(scope(external=False))


def test_internal_sse():
    token = token_hex(32)
    c = scope(goal="diagnose").model_dump(mode="json")
    trace = str(uuid4())
    with TestClient(create_app(Settings(ai_internal_token=token))) as client:
        path = "/internal/v1/runs/stream"
        body = {"runId": "1", "input": c}
        assert client.post(path, json=body).status_code == 401
        headers = {"X-Internal-Token": token, "X-Trace-Id": trace}
        r = client.post(path, json=body, headers=headers)
        assert r.status_code == 200 and "样例甲" not in r.text and token not in r.text
        events = r.text.strip().split("\n\n")
        assert "task_completed" in events[-1]
        for n, event in enumerate(events, 1):
            item = json.loads(event.split("data: ")[1])
            assert item["traceId"] == trace and item["data"]["seq"] == n
        c["goal"] = None
        assert "event: error" in client.post(path, json=body, headers=headers).text
