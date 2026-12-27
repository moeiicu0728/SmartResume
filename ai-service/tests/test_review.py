"""正式工作区的解析、真实计算、逐句核对和 PDF 回归。"""

import base64
import io
from secrets import token_hex

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

from app import documents, review
from app.main import Settings, create_app
from app.matching import WEIGHTS
from app.schema import Halt

SAMPLE = [
    "姓名：测试乙  求职意向：Java 开发",
    "学校：示例大学",
    "学历：本科",
    "专业：软件工程",
    "邮箱：test@example.invalid",
    "个人简介：我主要负责了 Java 接口。参与了项目。",
    "专业技能：SQL、JDK",
    "项目经历：选课系统",
    "我负责了 Java 单元测试。",
    "实习经历：实验室",
    "参与了 SQL 集成测试。",
]


def sample():
    doc = Document()
    for line in SAMPLE:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return {"file": base64.b64encode(buf.getvalue()).decode(), "format": "DOCX"}


def test_editor_api():
    secret = token_hex(32)
    with TestClient(create_app(Settings(ai_internal_token=secret))) as client:
        url = "/internal/v1/resume/"
        raw = sample()
        assert client.post(url + "parse", json=raw).status_code == 401
        client.headers.update({"X-Internal-Token": secret})
        assert client.post(url + "parse", json={**raw, "format": "PDF"}).status_code == 422
        parsed = client.post(url + "parse", json=raw).json()["data"]
        content = parsed["content"]
        assert content["basics"]["role"] == "Java 开发"
        assert content["basics"]["name"] == "测试乙"
        assert content["education"]["major"] == "软件工程"
        assert content["experiences"][0]["type"] == "intern"
        assert content["projects"][0]["title"] == "选课系统"
        assert parsed["evidence"]["skills"] == "第 7 段"
        assert "text" not in content
        common = {
            "resume": content,
            "dictionary": {"Java": ["JDK"], "SQL": []},
            "weights": WEIGHTS,
            "as_of": "2026-12",
        }
        diagnostic = client.post(url + "review", json={**common, "type": "DIAGNOSIS"}).json()[
            "data"
        ]
        assert diagnostic["metrics"][0]["score"] == 100 and diagnostic["metrics"][2]["score"] == 0
        job = {"id": "2", "title": "Java", "skills": ["Java"], "responsibilities": []}
        other = {"id": "1", "title": "Vue", "skills": ["Vue"], "responsibilities": []}
        ranked = client.post(url + "rank", json={**common, "jobs": [other, job]}).json()["data"]
        assert [(r["job"], r["total_score"]) for r in ranked] == [("2", 100), ("1", 0)]
        args = {**common, "type": "POLISH", "job": job}
        result = client.post(url + "review", json=args).json()["data"]
        assert result["verified"] and result["matched"] == ["Java"]
        assert [c["id"] for c in result["changes"]] == [
            "summary",
            "projects/import-projects-1",
            "skills",
        ]
        assert result["changes"][-1]["values"] == ["JDK", "SQL"]
        assert result["warnings"] and not result["citations"]
        assert not client.post(url + "review", json={**args, "job": other}).json()["data"][
            "changes"
        ]
        assert client.post(url + "review", json={**args, "style": "随意编造"}).status_code == 400
        assert (
            client.post(url + "export", json={"resume": content, "template": "custom"}).status_code
            == 400
        )
        assert (
            client.post(url + "export", json={"resume": content, "template": "modern"})
            .json()["data"]["pdf"]
            .startswith("JVBER")
        )


@pytest.mark.parametrize("template", ["modern", "minimal", "classic"])
def test_export(template):
    r = documents.parse(sample()["file"], "DOCX")
    r["basics"]["summary"] = "接口跨页测试\n" * 99 + "最后一行"
    pdf = base64.b64decode(documents.export(r, template))
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        assert len(doc) > 1
        text = "".join(p.get_text() for p in doc)
        assert text.count("接口跨页测试") == 99 and "最后一行" in text
        assert "intern" not in text and "测试乙" in text and "选课系统" in text
        for page in doc:
            assert all(
                0 <= x0 < x1 < 595 and 0 <= y0 < y1 < 842
                for x0, y0, x1, y1, *_ in page.get_text("blocks")
            )
    with pytest.raises(Halt):
        documents.export({}, template)


def test_refuse_invention():
    issues = review.check_sentences(
        "参与 Java 接口测试。", "主导 Python 项目，提升 86%。", {"Java": [], "Python": []}
    )
    assert len(issues) == 3
    assert not review.check_sentences("我负责了 Java 测试。", "负责 Java 测试。", {"Java": []})
