"""真实 Chroma，固定小向量替身，不读取个人文档或连接外部模型。"""

import asyncio
import base64
import io
from secrets import token_hex
from uuid import uuid4

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from pydantic import SecretStr, ValidationError
from test_agent import Script, scope

from app import embedding
from app import knowledge as kb
from app.graph import execute
from app.main import Settings, create_app


def test_generation_shape_and_citations():
    payload = '{"advice":["核对贡献","确认来源"],"references":[2,1,2]}'
    assert kb.parse_generation("```json\n" + payload + "\n```", 2) == ("核对贡献\n确认来源", [2, 1])
    for broken in [
        "说明" + payload,
        payload + "\n附言",
        payload.replace("[2,1,2]", "[3]"),
        payload.replace("核对贡献", "[1]"),
        payload.replace("确认来源", "https://unknown.invalid"),
        '{"advice":" ","references":[1]}',
    ]:
        with pytest.raises((kb.Halt, ValidationError)):
            kb.parse_generation(broken, 2)


from app.schema import Halt


class FixtureEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text):
        if "珊瑚" in text:
            return [0.0, 1.0, 0.0]
        if "财务" in text:
            return [0.0, 0.0, 1.0]
        return [1.0, 0.0, 0.0]


@pytest.fixture(scope="module")
def cfg(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(embedding, "provider", lambda cfg, remote: ("fixture", FixtureEmbeddings()))
        yield Settings(
            chroma_dir=str(tmp_path_factory.mktemp("kb")),
            ai_internal_token=token_hex(32),
            embedding_model="",
            llm_api_key="",
            agent_mode="real",
            top_k=4,
            similarity_threshold=0.54,
        )


def source(text="行动要明确个人贡献。", fmt="MD", rev=1):
    raw = text.encode() if isinstance(text, str) else text
    return kb.Source(
        name="写作指南." + fmt.lower(),
        category="STAR法则",
        key=uuid4(),
        revision=rev,
        format=fmt,
        file=base64.b64encode(raw).decode(),
    )


def test_split_and_validate():
    doc = source("\ufeff# 测试\r\n[资料](https://example.org)\u200b\n" + "技能" * 90)
    pieces = kb.split(doc, 64, 10)
    assert len(pieces) > 2 and pieces[0].page_content.startswith("测试\n资料\n")
    assert pieces[0].page_content[-10:] == pieces[1].page_content[:10]
    assert all(len(x.page_content) <= 64 for x in pieces)
    with pytest.raises(Halt):
        kb.split(doc, 64, 64)
    with pytest.raises(Halt):
        kb.split(source(b"%PDF-fake", "TXT"), 64, 0)
    with pytest.raises(ValidationError):
        kb.Query(query="a", keys=[], top_k=11)
    with pytest.raises(Halt):
        embedding.checked([[float("nan")]], 1)


def test_files(cfg):
    f = io.BytesIO()
    d = Document()
    d.add_paragraph("描述行动过程")
    d.save(f)
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((12, 32), "STAR evidence")
        p = pdf.tobytes()
    for doc, expected in [
        (source(f.getvalue(), "DOCX"), "描述行动过程"),
        (source(p, "PDF"), "STAR evidence"),
        (source("测试文本", "TXT"), "测试文本"),
    ]:
        kb.publish(cfg, doc)
        row = kb.search(cfg, [doc.key], "STAR", 1, 0.9, False)[0]
        assert row["text"] == expected and row["sourceId"] == str(doc.key)
        if doc.format == "PDF":
            assert "第1页" in row["locator"]
        kb.drop(cfg, doc.key)


def test_index_visibility_replace_delete(cfg):
    a, b = source(), source("核对项目证据。", rev=2)
    for doc in (a, b):
        kb.publish(cfg, doc)
    assert not kb.search(cfg, [], "项目", 2, 0, False)
    assert not kb.search(cfg, [b.key], "珊瑚", 2, 0.5, False)
    assert len(kb.search(cfg, [a.key, b.key], "项目", 1, 0.5, False)) == 1
    kb.drop(cfg, a.key)
    assert not kb.search(cfg, [a.key], "行动", 1, 0, False)
    hit = kb.search(cfg, [b.key], "项目", 2, 0.5, False)[0]
    assert hit["revision"] == 2 and hit["text"] == "核对项目证据。" and hit["score"] == 1
    kb.drop(cfg, b.key)
    assert not kb.search(cfg, [b.key], "项目", 1, 0, False)


def test_internal_routes(cfg):
    with TestClient(create_app(cfg)) as api:
        doc = source()
        url = "/internal/v1/knowledge/"
        headers = {"X-Internal-Token": cfg.ai_internal_token.get_secret_value()}
        body = doc.model_dump(mode="json")
        assert api.post(url + "index", json=body).status_code == 401
        assert (
            api.post(
                url + "index", json={**body, "chunk_size": 64, "chunk_overlap": 64}, headers=headers
            ).status_code
            == 422
        )
        assert api.post(url + "index", json=body, headers=headers).status_code == 200
        r = api.post(
            url + "search", json={"keys": [str(doc.key)], "query": "STAR"}, headers=headers
        )
        assert r.json()["data"]["citations"][0]["chunkId"] == str(doc.key) + "-1"
        assert (
            api.post(url + "delete", json={"key": str(doc.key)}, headers=headers).status_code == 200
        )


@pytest.mark.parametrize("goal", ["diagnose", "polish", "gap", "knowledge"])
def test_agent_uses_sources(cfg, goal):
    doc = source()
    kb.publish(cfg, doc)

    async def emit(*args, **kwargs):
        pass

    request = scope(goal=goal, knowledge=[str(doc.key)], job_id="7", messages=["如何描述项目"])
    state = asyncio.run(execute(request, cfg, emit))
    print("RAG", goal, [r.name for r in state.tool_results], state.execution_status)
    assert state.execution_status == "SUCCEEDED"
    assert doc.name in state.final_answer and "个人贡献" in state.final_answer
    evidence = state.result("retrieve_knowledge")["citations"][0]
    assert evidence["sourceId"] == str(doc.key)
    if goal == "polish":
        assert state.polish_result["sources"] == [evidence["chunkId"]]
        assert "个人贡献" not in state.polish_result["after"]
    kb.drop(cfg, doc.key)


def test_agent_choose_optional_search(cfg):
    async def emit(*a, **kw):
        pass

    doc = source()
    kb.publish(cfg, doc)
    tools = ["parse_resume", "retrieve_knowledge", "diagnose_resume"]
    s = asyncio.run(execute(scope(knowledge=[str(doc.key)]), cfg, emit, Script("diagnose", tools)))
    assert [r.name for r in s.tool_results] == tools and doc.name in s.final_answer
    kb.drop(cfg, doc.key)


def test_grounding_privacy_and_fallback(cfg, monkeypatch):
    import langchain_openai

    doc = source("核对证据。联系：示例甲，user@example.invalid")
    kb.publish(cfg, doc)
    fake = cfg.model_copy(update={"llm_model": "test", "llm_base_url": "http://localhost"})
    fake.llm_api_key = SecretStr(token_hex(12))
    prompts = []

    def generate(prompt):
        prompts.append(prompt.to_string())
        return AIMessage(
            content='{"advice":"检查原始记录","references":[1]}'
            if len(prompts) == 1
            else '{"advice":"不可信","references":[9]}'
        )

    monkeypatch.setattr(langchain_openai, "ChatOpenAI", lambda **kwargs: RunnableLambda(generate))

    def ask(text, enabled=True):
        return asyncio.run(kb.retrieve(text, 2, fake, keys=[doc.key], generate_answer=enabled))

    assert ask("珊瑚")["mode"] == "empty"
    assert ask("项目", False)["mode"] == "extractive"
    assert not prompts
    r = ask("电话 13800000000，项目")
    assert r["answer"] == "检查原始记录" and r["references"] == [1]
    assert (
        "13800000000" not in prompts[0]
        and "example.invalid" not in prompts[0]
        and "示例甲" not in prompts[0]
    )
    bad = ask("项目")
    assert bad["mode"] == "generation_failed" and not bad["answer"] and bad["citations"]
    kb.drop(cfg, doc.key)
