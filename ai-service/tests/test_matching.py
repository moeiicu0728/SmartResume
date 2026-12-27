"""确定性测试向量、手算样本和评估边界，不依赖外部模型。"""

import math
from pathlib import Path
from secrets import token_hex

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import Settings, create_app
from app.matching import WEIGHTS, Scorer, cosine, skills, weighted
from app.schema import Halt, Job
from evaluate import Dataset, evaluate, metrics

LEX = {
    "Java": ["JDK"],
    "Python": ["python3"],
    "JavaScript": ["JS"],
    "SQL": [],
    "C++": [],
    "C#": [],
    ".NET": [],
}


def fake(text):
    return [1.0, 0.0] if "订单" in text else [0.0, 1.0]


def job(**kw):
    return Job(id="1", title="工程师", **kw)


def match(resume, **kw):
    return Scorer(fake, "fixture", "2025-01").evaluate(resume, job(**kw), LEX)


def test_alias_and_contradictions():
    out = match(
        {"skills": ["JDK", "java", "JS", "计划学习 SQL", "不会 Python"]},
        skills=["JDK", "Java", "Python"],
        bonus=["JAVA", "SQL", "JavaScript"],
    )
    assert out["required_skills"] == ["Java", "Python"]
    assert out["matched_skills"] == ["Java", "JavaScript"]
    assert out["missing_evidence"] == ["SQL"] and out["explicitly_lacking"] == ["Python"]
    assert out["total_score"] == 50 and out["weights"]["技能"] == 1
    assert out["score_details"]["技能"]["paths"]["Java"] == "skills[0]"
    assert set(skills({"text": "JavaScript C++ C# .NET"}, LEX)) == {
        "JavaScript",
        "C++",
        "C#",
        ".NET",
    }
    assert not skills({"text": "不具备Java，计划学习 Python"}, LEX)
    assert not skills({"skills": ["Java"], "basics": {"summary": "不会Java"}}, LEX)


def test_private_jd():
    out = match({"skills": ["JDK"]}, description="熟悉 Java、JDK，SQL 优先。")
    assert out["total_score"] == 66.67 and out["preferred_skills"] == ["SQL"]
    assert out["dimension_scores"]["项目"] is None


def test_all_five():
    resume = {
        "skills": ["Java", "SQL"],
        "projects": [{"description": "订单开发"}] * 2,
        "experiences": [{"from": "2024-07", "to": "2025-01", "type": "formal"}],
        "education": {"degree": "专科", "major": "软件工程"},
    }
    out = match(
        resume,
        skills=["Java", "SQL"],
        bonus=["Python"],
        responsibilities=["订单接口", "清洗数据"],
        experienceMonths=12,
        degree="本科",
        majors=["计算机科学与技术"],
    )
    assert out["dimension_scores"] == {"技能": 80, "项目": 50, "经验": 50, "学历": 50, "专业": 60}
    assert out["total_score"] == 63
    assert out["weights"] == {k: v / 100 for k, v in WEIGHTS.items()}
    assert out["score_details"]["项目"]["pairs"][0]["project"] == 1


def test_missing_versus_not_required():
    out = match({}, description="学历不限，经验不限，专业不限")
    assert out["total_score"] is None and out["status"] == "INSUFFICIENT_REQUIREMENTS"
    assert all(not w for w in out["weights"].values())
    out = match({"skills": ["Java"]}, degree="本科", skills=["Java"])
    assert out["total_score"] == 80 and out["weights"]["学历"] == 0.2
    assert out["score_details"]["学历"]["status"] == "INSUFFICIENT_EVIDENCE"
    assert out["score_details"]["项目"]["status"] == "NOT_APPLICABLE"
    assert match({}, description="负责维护系统")["total_score"] == 0


def test_employment_ranges():
    rows = [
        {"from": "2024-01", "to": "2024-04", "type": "intern"},
        {"from": "2024-03", "to": "2024-08", "type": "formal"},
        {"from": "2024-06", "to": "", "type": "formal"},
    ]
    assert match({"experiences": rows}, experienceMonths=12)["total_score"] == 83.33
    assert (
        match({"experiences": rows}, experienceMonths=12, acceptsInternship=True)["total_score"]
        == 100
    )
    assert match({"experiences": rows[:1]}, experienceMonths=4)["total_score"] == 0
    assert (
        match({"freshGraduate": True}, experienceMonths=6, description="应届生可投")["total_score"]
        is None
    )
    bad = match({"experiences": [{"from": "2025-02", "to": "2025-04"}]}, experienceMonths=3)
    assert bad["score_details"]["经验"]["status"] == "INSUFFICIENT_EVIDENCE"


@pytest.mark.parametrize(
    "actual,target,score",
    [("大专", "本科", 50), ("本科", "博士", 0), ("硕士", "本科", 100), ("", "本科", 0)],
)
def test_degree(actual, target, score):
    assert match({"education": {"degree": actual}}, degree=target)["total_score"] == score


def test_major():
    cv = {"education": {"major": "软件工程"}}
    for majors, score in [
        (["软件工程"], 100),
        (["计算机类"], 100),
        (["网络工程"], 60),
        (["会计学"], 0),
    ]:
        assert match(cv, majors=majors)["total_score"] == score


def test_numerics():
    assert cosine([1, 0], [1, 0]) == 1
    assert cosine([1, 0], [0, 1]) == cosine([1, 0], [-1, 0]) == 0
    for bad in [[0, 0], [1], [math.inf, 0], [math.nan, 1]]:
        with pytest.raises(Halt):
            cosine([1, 0], bad)
    with pytest.raises(Halt):
        weighted({"技能": 2}, {**WEIGHTS, "技能": 20})
    assert weighted({"技能": 1.005}) == 1.01


def test_methods_independent():
    s = Scorer(fake, "fixture")
    cv = {"skills": ["JDK"], "projects": [{"description": "订单"}]}
    j = job(skills=["Java"], description="负责订单系统")
    assert s.evaluate(cv, j, LEX, "keyword")["total_score"] == 0
    assert s.evaluate(cv, j, LEX, "semantic")["total_score"] == 100
    assert s.evaluate(cv, j, LEX)["total_score"] == 100

    def never(text):
        raise AssertionError

    assert Scorer(never, "none").evaluate(cv, j, LEX, "keyword")["total_score"] == 0


def test_metrics():
    out = metrics(["1", "2", "3"], {"1": 0, "2": 3, "3": 1}, 2)
    assert out["precision"] == out["recall"] == 0.5
    assert out["ndcg"] == pytest.approx((7 / math.log2(3)) / (7 + 1 / math.log2(3)))
    assert metrics(["1"], {"1": 0}, 1) == {"precision": 0, "recall": None, "ndcg": None}
    with pytest.raises(ValueError):
        metrics(["1"], {"1": 1}, 2)


def test_dataset_and_replay():
    data = Dataset.model_validate_json(Path("experiments/synthetic-example.json").read_bytes())
    a = evaluate(data, Scorer(fake, "fixture", data.as_of), 2, 1)
    assert a == evaluate(data, Scorer(fake, "fixture", data.as_of), 2, 1)
    assert len(a["queries"]) == 9 and a["kind"] == "synthetic"
    data.labels["R01"].pop("1")
    with pytest.raises(ValidationError):
        Dataset.model_validate(data.model_dump())


def test_windows_and_unrestricted():
    encoder = Scorer(fake, "fixture")
    assert 0 < encoder.sim("甲" * 2400 + "订单", "订单") < 1
    assert match({}, description="无项目经验要求。学历不限。工作经验不限。")["total_score"] is None
    assert skills({"text": "不会Java\nSQL"}, LEX) == {"SQL": "text"}
    assert (
        match({"experiences": [{"from": "2024-01", "to": "2025-01"}]}, description="1-3年工作经验")[
            "total_score"
        ]
        == 100
    )


def test_changed_weights_and_failure():
    weights = {**WEIGHTS, "技能": 50, "学历": 0}
    assert weighted({"技能": 80, "学历": 0}, weights) == 80
    with pytest.raises(Halt):
        Scorer(lambda text: [0.0], "bad").evaluate(
            {"projects": [{"description": "测试"}]}, job(description="负责项目"), LEX
        )


def test_api():
    token = token_hex(32)
    with TestClient(create_app(Settings(ai_internal_token=token))) as api:
        path = "/internal/v1/match"
        body = {
            "resume": {},
            "job": job(skills=["Java"]).model_dump(),
            "dictionary": LEX,
            "as_of": "2026-07",
            "weights": WEIGHTS,
        }
        assert api.post(path, json=body).status_code == 401
        headers = {"X-Internal-Token": token}
        assert api.post(path, json=body, headers=headers).json()["data"]["total_score"] == 0
        assert api.post(path, json={**body, "total_score": 100}, headers=headers).status_code == 400
