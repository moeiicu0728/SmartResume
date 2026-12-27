"""跨轮持久化、隔离、授权及上下文预算回归，不访问外部模型。"""

import asyncio
import json

import pytest
from pydantic import ValidationError
from test_agent import scope

from app.gateway import context_for
from app.graph import execute
from app.memory import SessionSaver
from app.schema import Halt, ModelSettings


def turn(**kw):
    events = []

    async def emit(kind, **data):
        if kind == "checkpoint":
            events.append(data["checkpoint"])

    c = scope(persist_memory=True, **kw)
    s = asyncio.run(execute(c, ModelSettings(), emit))
    prev = c.checkpoint.version if c.checkpoint else 0
    assert [x["version"] for x in events] == list(range(prev + 1, prev + 1 + len(events)))
    assert events[-1]["memory"]["status"] == s.execution_status
    return s, events[-1]


def test_summary_and_session_restore():
    cp = None
    for n in range(8):
        s, cp = turn(
            goal="diagnose",
            job_id="7",
            messages=[f"补充{n} 样例甲 13800138000 希望做后端" + "甲" * 300 + "只看实习"],
            checkpoint=cp,
        )
        assert len(s.memory.turns) == min(4, n)
    assert "补充0" in s.memory.summary and len(s.memory.summary) <= 600
    assert "只看实习" in s.memory.turns[-1].question
    assert s.memory.job_id == "7" and s.memory.version_id == "2"
    assert "diagnose_resume" in s.memory.tools[-1]
    assert s.memory.step > 0 and s.memory.status == "SUCCEEDED"
    serialized = json.dumps(cp, ensure_ascii=False)
    for raw in ["样例甲", "13800138000", "我负责了", "confirmed_export", "preferences", "file"]:
        assert raw not in serialized
    ctx = context_for(s, scope(preferences={"cities": ["杭州"], "expectedSalary": 24000}))
    assert "杭州" in str(ctx) and "24000" not in str(ctx)
    assert "补充6" in str(ctx) and "补充7" not in str(ctx)


def test_owner_and_fresh_access():
    _, cp = turn(goal="diagnose")
    for field in ("user_id", "session_id"):
        with pytest.raises(ValidationError):
            scope(checkpoint=cp, **{field: "999"})
    saver = SessionSaver(scope(checkpoint=cp), None)
    with pytest.raises(Halt):
        asyncio.run(saver.aget_tuple({"configurable": {"thread_id": "1:3"}}))
    s, updated = turn(
        goal="diagnose",
        checkpoint=cp,
        resume=None,
        previous=None,
        resume_id=None,
        version_id=None,
        allowed_tools=["search_jobs"],
    )
    assert s.execution_status == "WAITING_INPUT"
    assert not s.tool_results and not updated["memory"]["resume_id"]
    assert updated["memory"]["turns"][-1]["answer"]


@pytest.mark.parametrize(
    "pref",
    [
        {"roles": ["开发"]},
        {"cities": ["杭州"]},
        {"directions": ["Python"]},
        {"expectedSalary": 12000},
        {"workType": "实习"},
    ],
)
def test_explicit_preferences(pref):
    jobs = [
        {"id": "1", "title": "研发", "description": "全职", "city": "北京", "salary": "6-9K"},
        {
            "id": "2",
            "title": "开发",
            "description": "Python 实习",
            "city": "杭州",
            "salary": "10-15K",
        },
    ]
    for prefs, first in [({}, "1"), (pref, "2")]:
        s, _ = turn(goal="search", jobs=jobs, preferences=prefs, messages=["*"])
        assert s.result("search_jobs")["ids"][0] == first


def test_writing_style():
    s, _ = turn(goal="polish", job_id="7", preferences={"writingStyle": "自然表达"})
    assert s.polish_result["style"] == "自然表达"
