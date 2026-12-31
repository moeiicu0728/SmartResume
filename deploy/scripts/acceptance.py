"""只在独立 Docker 演示栈执行。所有材料均为程序合成，保留验收账号和报告供核查。"""

import argparse
import json
import secrets
from itertools import pairwise
from uuid import uuid4

import pymupdf
from compose_demo import Demo
from dev import ROOT
from docx import Document

OUT = ROOT / "output/pdf"
SAMPLE = [
    "姓名：合成样本",
    "求职意向：Java 开发",
    "期望城市：杭州",
    "邮箱：sample@example.invalid",
    "个人简介：我主要负责了 Java 接口开发。参与了课程实践。",
    "学校：演示大学",
    "专业：计算机科学与技术",
    "学历：本科",
    "专业技能：SQL、Java、Spring Boot、MySQL",
    "项目经历：选课系统 | 参与了系统联调。我主要负责了 Java 和 Spring Boot 接口开发。",
    "实习经历：开发实习生 | 负责了 MySQL 查询优化。整理了接口文档。",
]


def generate():
    OUT.mkdir(exist_ok=True, parents=True)
    word = Document()
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        for i, line in enumerate(SAMPLE):
            word.add_paragraph(line)
            page.insert_text((42, 48 + 28 * i), line, fontname="china-s", fontsize=10)
        (OUT / "synthetic.pdf").write_bytes(pdf.tobytes())
    word.save(str(OUT / "synthetic.docx"))


def request(client, method, path, **kwargs):
    resp = client.request(method, path, **kwargs)
    data = resp.json()
    assert resp.status_code == 200 and data["code"] == "OK" and data["traceId"], (
        path,
        resp.status_code,
        data.get("code"),
    )
    return data["data"]


def signup(client):
    login = {"email": uuid4().hex + "@example.invalid", "password": secrets.token_urlsafe(24)}
    request(client, "POST", "auth/register", json={**login, "displayName": "流程验收"})
    token = request(client, "POST", "auth/login", json=login)["accessToken"]
    client.headers["Authorization"] = "Bearer " + token
    assert request(client, "GET", "me")["displayName"] == "流程验收"
    assert client.get("admin/users").status_code == 403
    print("PASS 注册、登录、个人信息、拒绝非管理员", flush=True)


def frame_stream(resp):
    resp.raise_for_status()
    assert resp.headers["content-type"].startswith("text/event-stream")
    event = None
    seq = 0
    for line in resp.iter_lines():
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: "):
            frame = json.loads(line[6:])
            assert event and frame["traceId"] and event not in {"artifact", "checkpoint", "usage"}
            data = frame["data"]
            assert data.get("seq", seq + 1) > seq
            seq = data.get("seq", seq + 1)
            yield event, data
            event = None


def ask(client, chat, message, *, goal=None, expect="SUCCEEDED", mode="local", **kwargs):
    payload = dict(message=message, requestKey=str(uuid4()), goal=goal, **kwargs)
    with client.stream("POST", f"conversations/{chat}/stream", json=payload) as resp:
        events = list(frame_stream(resp))
    last = events[-1][1]
    tools = [d["tool"] for e, d in events if e == "tool_started"]
    text = "".join(d["delta"] for e, d in events if e == "text_delta")
    print(mode, goal or "自动", last.get("status"), " → ".join(tools), flush=True)
    assert last.get("status") == expect, (last.get("status"), last.get("summary"))
    assert events[0][0] == "task_started" and events[0][1]["mode"] == mode
    if expect == "SUCCEEDED":
        assert text and "review_started" in {e for e, _ in events}
        assert tools == [d["tool"] for e, d in events if e == "tool_completed"]
    return tools, text, last


def check_pdf(resp, name):
    resp.raise_for_status()
    assert resp.headers["content-type"].startswith("application/pdf")
    assert resp.content.startswith(b"%PDF-")
    with pymupdf.open(stream=resp.content, filetype="pdf") as pdf:
        text = "".join(p.get_text() for p in pdf).replace(" ", "")
        assert all(x in text for x in ("合成样本", "Java", "演示大学", "选课系统", "MySQL"))
        assert pdf.page_count == 1
    (OUT / name).write_bytes(resp.content)


def upload(user, other):
    for ext, mime in [
        ("pdf", "application/pdf"),
        ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ]:
        f = OUT / ("synthetic." + ext)
        r = request(
            user,
            "POST",
            "resumes/upload",
            data={"title": f"合成验收 {ext}"},
            files={"file": (f.name, f.read_bytes(), mime)},
        )
        url = "resumes/" + r["id"]
        assert other.post(url + "/parse").status_code == 404
        assert other.get(url + "/file").status_code == 404
        assert user.get(url + "/file").content == f.read_bytes()
        parsed = request(user, "POST", url + "/parse")
        c = parsed["content"]
        assert c["basics"]["name"] == "合成样本" and "Java" in c["basics"]["role"]
        assert c["skills"] and c["projects"] and c["experiences"] and parsed["evidence"]
        assert not request(user, "GET", url)["current"]["content"]["basics"]["name"]
        print(
            "PASS",
            ext,
            "上传、权限隔离、解析与来源",
            len(parsed["evidence"]),
            "组，未自动写入",
            flush=True,
        )
    c["freshGraduate"] = True
    c["experiences"][0].update({"from": "2025-06", "to": "2025-09"})
    c["basics"]["city"] = "上海"
    saved = request(user, "POST", url + "/versions", json={"content": c, "baseRevision": 1})
    # Spring 规范化可空的经历类型，项目不标注实习或正式工作。
    for entry in c["projects"]:
        entry.setdefault("type", None)
    current = saved["current"]["content"]
    assert saved["revision"] == 2 and current == c, (
        saved["revision"],
        [k for k in current.keys() | c.keys() if current.get(k) != c.get(k)],
        [list(x.keys()) for x in current.get("projects", [])],
    )
    return url, {"resumeId": r["id"], "versionId": saved["current"]["id"]}


def upload_boundaries(user):
    """新测试账号上验证上传失败不落库，图片文档不能假装成功解析。"""
    assert request(user, "GET", "resumes")["total"] == 0
    with pymupdf.open(OUT / "synthetic.pdf") as doc:
        locked = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw=secrets.token_hex(12),
            user_pw=secrets.token_hex(12),
        )
        pixels = doc[0].get_pixmap()
    for filename, payload, status in (
        ("bad.pdf", b"invalid", 415),
        ("locked.pdf", locked, 415),
        ("wrong.pdf", (OUT / "synthetic.docx").read_bytes(), 415),
        ("large.pdf", bytes((10 << 20) + 1), 413),
    ):
        response = user.post(
            "resumes/upload", files={"file": (filename, payload, "application/pdf")}
        )
        assert response.status_code == status, (filename, response.status_code)
        assert response.json()["code"] == (
            "FILE_TOO_LARGE" if status == 413 else "UNSUPPORTED_MEDIA_TYPE"
        )
    assert request(user, "GET", "resumes")["total"] == 0
    with pymupdf.open() as image_only:
        page = image_only.new_page()
        page.insert_image(page.rect, pixmap=pixels)
        r = request(
            user,
            "POST",
            "resumes/upload",
            files={"file": ("scan.pdf", image_only.tobytes(), "application/pdf")},
        )
    path = "resumes/" + r["id"]
    response = user.post(path + "/parse")
    assert response.status_code == 422 and response.json()["code"] == "RESUME_INVALID"
    assert "扫描件" in response.json()["message"]
    assert request(user, "GET", path)["revision"] == 1
    request(user, "DELETE", path + "?baseRevision=1")
    assert request(user, "GET", "resumes")["total"] == 0
    print("PASS 损坏、加密、后缀不符及超限拒绝，纯图片 PDF 明确提示手填且不改写版本", flush=True)


def flow(user, other):
    signup(user)
    upload_boundaries(user)
    url, snapshot = upload(user, other)

    def review(kind, **params):
        body = {"type": kind, **snapshot, **params}
        rid = request(user, "POST", "reviews", json=body)["id"]
        row = request(user, "GET", "reviews")["items"][0]
        assert rid == row["id"] and row["versionNo"] == 2
        assert other.delete("reviews/" + rid).status_code == 404
        result = row["details"]
        assert result["type"] == kind and result["citations"]
        return rid, result

    diagnostic_id, diagnosis = review("DIAGNOSIS")
    assert "issues" in diagnosis
    print("PASS 编辑、诊断与知识引用", len(diagnosis["citations"]), flush=True)
    jobs = request(user, "GET", "jobs?size=50")["items"]
    job = next(j for j in jobs if j["title"].startswith("Java") and j["city"] == "深圳" and j.get("bossKey"))
    target = {"jobId": job["id"], "revision": job["revision"]}
    result = request(user, "POST", "matches", json={**snapshot, **target})
    score = result["result"]
    total = score["total_score"]
    assert 0 < total <= 100 and "Java" in score["matched_skills"]
    assert abs(sum(score["weights"].values()) - 1) < 1e-7
    assert (
        abs(
            sum((v or 0) * score["weights"][k] for k, v in score["dimension_scores"].items())
            - total
        )
        <= 0.02
    )
    report = request(user, "GET", "matches")["items"][0]
    assert report["id"] == result["id"] and report["details"] == score
    assert other.delete("matches/" + result["id"]).status_code == 404
    ranks = request(
        user, "POST", "recommendations", json={**snapshot, "jobIds": [j["id"] for j in jobs]}
    )
    assert next(r["total_score"] for r in ranks if r["job"] == job["id"]) == total
    assert all(a["total_score"] >= b["total_score"] for a, b in pairwise(ranks))
    print(
        "PASS 报告复算和推荐排序",
        len(ranks),
        "岗，合成样本",
        score["algorithm_version"],
        total,
        flush=True,
    )
    rid, polish = review("POLISH", **target, style="专业简洁", scope="全部内容")
    for kind, report_id in (("DIAGNOSIS", diagnostic_id), ("MATCH", result["id"]), ("POLISH", rid)):
        question = {"type": kind, "reportId": report_id}
        assert other.post("advice", json=question).status_code == 404
        assert user.post("advice", json={**question, "generate": True}).status_code == 403
        extra = request(user, "POST", "advice", json=question)
        assert extra["focus"] and extra["result"]["mode"] == "extractive", kind
        assert extra["result"]["citations"] and "usage" not in extra["result"]
    print("PASS 诊断、匹配与润色报告的针对性检索，拒绝越权及未授权生成", flush=True)
    assert polish["verified"] and len(polish["changes"]) >= 2
    assert all(c["verified"] for c in polish["changes"])
    change = next(c for c in polish["changes"] if c["id"] == "summary")
    accept = {"reviewId": rid, "baseRevision": 2, "accepted": ["summary"]}
    assert other.post(url + "/apply", json=accept).status_code == 404
    assert user.post(url + "/apply", json={**accept, "accepted": ["unknown"]}).status_code == 400
    applied = request(user, "POST", url + "/apply", json=accept)
    assert user.post(url + "/apply", json=accept).status_code == 409
    versions = request(user, "GET", url + "/versions")["items"]
    assert [v["no"] for v in versions] == [3, 2, 1]
    assert versions[0]["source"] == "POLISH" and versions[0]["id"] == applied["current"]["id"]
    assert versions[0]["content"]["basics"]["summary"] == change["after"]
    assert versions[1]["content"]["basics"]["summary"] == change["before"]
    assert versions[0]["content"]["projects"] == versions[1]["content"]["projects"]
    print("PASS 针对性润色、逐条事实审核、仅应用选中项、版本对比、拒绝过期写入", flush=True)
    pdf = {"versionId": versions[0]["id"], "confirmed": True}
    assert user.post(url + "/pdf", json={**pdf, "confirmed": False}).status_code == 400
    assert other.post(url + "/pdf", json=pdf).status_code == 404
    check_pdf(user.post(url + "/pdf", json=pdf), "acceptance.pdf")
    print("PASS 确认导出及中文 PDF 回读", flush=True)
    chat = request(user, "POST", "conversations")["id"]
    assert (
        other.post(
            f"conversations/{chat}/stream", json={"message": "test", "requestKey": str(uuid4())}
        ).status_code
        == 404
    )
    t, _, _ = ask(user, chat, "诊断", goal="diagnose", **snapshot)
    assert "diagnose_resume" in t and "search_jobs" not in t
    t, a, _ = ask(user, chat, "Java", goal="recommend")
    assert {"extract_skills", "search_jobs", "match_job"} <= set(t) and "Java" in a
    _, a, _ = ask(user, chat, "匹配", goal="match", jobId=job["id"])
    assert f"{total} 分" in a
    t, a, _ = ask(user, chat, "润色", goal="polish")
    assert {"match_job", "retrieve_knowledge", "polish_resume", "verify_resume"} <= set(
        t
    ) and "事实核验" in a
    t, a, final = ask(
        user,
        chat,
        "对比",
        goal="compare",
        resumeId=snapshot["resumeId"],
        versionId=pdf["versionId"],
    )
    assert t == ["compare_resume"] and "1 处" in a and final["summarized"]
    _, a, _ = ask(user, chat, "STAR 法则", goal="knowledge")
    assert "《" in a
    ask(user, chat, "导出", goal="export", expect="WAITING_INPUT")
    _, _, final = ask(
        user,
        chat,
        "导出",
        goal="export",
        confirmedExport=True,
        resumeId=snapshot["resumeId"],
        versionId=pdf["versionId"],
    )
    artifact = "runs/" + final["resultRef"] + "/pdf"
    check_pdf(user.get(artifact), "assistant-export.pdf")
    assert other.get(artifact).status_code == 404
    assert other.post("runs/" + final["runId"] + "/cancel").status_code == 404
    path = f"conversations/{chat}/memory"
    assert other.delete(path).status_code == 404
    request(user, "DELETE", path)
    cleared = request(user, "GET", "conversations")[0]
    assert (
        len(cleared["messages"]) == 16 and not cleared.get("jobId") and not cleared.get("resumeId")
    )
    request(user, "DELETE", "conversations/" + chat)
    assert request(user, "GET", "conversations") == []
    templates = {t["id"] for t in request(user, "GET", "templates")}
    assert templates == {"classic", "minimal", "modern"}
    images = set()
    for template in sorted(templates):
        changed = (
            request(
                user,
                "POST",
                url + "/versions",
                json={
                    "content": versions[0]["content"],
                    "baseRevision": applied["revision"],
                    "templateId": template,
                },
            )
            if template != applied["templateId"]
            else applied
        )
        assert changed["templateId"] == template
        resp = user.post(
            url + "/pdf", json={"versionId": changed["current"]["id"], "confirmed": True}
        )
        check_pdf(resp, template + ".pdf")
        with pymupdf.open(stream=resp.content, filetype="pdf") as doc:
            images.add(doc[0].get_pixmap().digest)
        applied = changed
    assert len(images) == len(templates)
    assert user.post(url + "/pdf", json=pdf).status_code == 200
    print("PASS 三种模板真实导出、版面不同、旧版本可重新下载", flush=True)
    request(user, "POST", "auth/logout")
    assert user.get("me").status_code == 401
    print("PASS 多轮、检索、摘要、会话隔离、记忆清除、附件鉴权、退出失效", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("验收需要开启断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="demo-stack")
    project = Demo(parser.parse_args().name)
    generate()
    with project.client() as user, project.client("user") as other:
        flow(user, other)
