"""使用独立演示账号和可删除的原创合成文档走 Nginx、Spring、FastAPI、BGE、Chroma 全链路。"""

import argparse
from io import BytesIO
from uuid import uuid4

import pymupdf
from acceptance import request
from compose_demo import Demo
from docx import Document

BASE = "admin/knowledge"
CATEGORY = "面试准备知识"


def source(ext, text):
    if ext == "pdf":
        with pymupdf.open() as doc:
            doc.new_page().insert_text((42, 48), text, fontname="china-s", fontsize=10)
            return doc.tobytes(), "application/pdf"
    if ext == "docx":
        doc = Document()
        doc.add_paragraph(text)
        buf = BytesIO()
        doc.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    return text.encode(), "text/plain" if ext == "txt" else "text/markdown"


def check(admin, user):
    count = len(request(admin, "GET", BASE)["items"])
    assert user.get(BASE).status_code == 403

    def search(threshold=0):
        result = request(
            admin,
            "POST",
            BASE + "/search",
            json={
                "query": "面试如何解释多语言排版校验",
                "category": CATEGORY,
                "topK": 10,
                "threshold": threshold,
            },
        )
        assert result["mode"] in {"extractive", "empty"}
        return result["citations"]

    for ext in ["md", "txt", "pdf", "docx"]:
        key = uuid4().hex[:8]
        name = f"合成验收-{key}." + ext
        phrase = "面试如何解释多语言排版校验。先说明字体覆盖范围和断行规则。"

        def upload(content, *, name=name, ext=ext, key=key, **changes):
            data = {
                "approved": "true",
                "licenseNote": "原创自动化验收，测试后删除",
                "category": CATEGORY,
                "chunkSize": 100,
                "chunkOverlap": 16,
                **changes,
            }
            return request(
                admin,
                "POST",
                BASE,
                data=data,
                files={"file": (name, *source(ext, content + " " + key))},
            )

        doc = upload(phrase)
        path = BASE + "/" + doc["id"]
        try:
            match = next(r for r in search() if r["sourceId"] == doc["sourceId"])
            assert (
                "字体" in match["text"]
                and match["title"] == name
                and match["score"] > 0
                and match["locator"]
            )
            assert not search(1)
            old = doc
            doc = upload(phrase + "补充复核手段。", replaceId=old["id"], revision=1)
            assert doc["revision"] == 2 and doc["id"] == old["id"]
            hits = search()
            assert not any(r["sourceId"] == old["sourceId"] for r in hits)
            assert any(r["sourceId"] == doc["sourceId"] and "复核" in r["text"] for r in hits)
            assert admin.post(path + "/reindex", json={"revision": 1}).status_code == 409
            doc = request(admin, "POST", path + "/reindex", json={"revision": 2})
            assert doc["revision"] == 3 and any(r["sourceId"] == doc["sourceId"] for r in search())
            assert user.delete(path + "?revision=3").status_code == 403
        finally:
            request(admin, "DELETE", path + "?revision=" + str(doc["revision"]))
        assert not any(r["title"] == name for r in search())
        print("PASS", ext, "向量检索、来源、空命中、替换、重建、版本冲突、越权、删除", flush=True)
    assert len(request(admin, "GET", BASE)["items"]) == count


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("验收需要开启断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="demo-stack")
    demo = Demo(parser.parse_args().name)
    with demo.client("admin") as admin, demo.client("user") as user:
        check(admin, user)
