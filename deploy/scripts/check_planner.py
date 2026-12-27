"""可选真实模型验收。仅向本机独立演示栈提交程序合成资料。运行会消耗模型额度。"""

import argparse
from time import monotonic, sleep
from uuid import uuid4

from acceptance import ask, frame_stream, generate, request, signup, upload
from compose_demo import Demo


def cancel(user, other, chat):
    payload = {"message": "请帮我查看简历", "requestKey": str(uuid4())}
    with user.stream("POST", f"conversations/{chat}/stream", json=payload) as response:
        stream = frame_stream(response)
        event, start = next(stream)
        assert event == "task_started" and start["mode"] == "real"
        path = "runs/" + start["runId"] + "/cancel"
        assert other.post(path).status_code == 404
        request(user, "POST", path)
        event, end = list(stream)[-1]
        assert event == "error" and end["status"] == "CANCELLED"
    print("PASS 正在执行的任务拒绝跨用户停止，所有者取消后收到 CANCELLED", flush=True)


def disconnect(user, other, chat):
    payload = {"message": "查找 Java 岗位", "requestKey": str(uuid4())}
    target = f"conversations/{chat}/stream"
    with user.stream("POST", target, json=payload) as resp:
        event, start = next(frame_stream(resp))
        assert event == "task_started"
    run = "runs/" + start["runId"]
    lookup = "runs/by-key/" + payload["requestKey"]
    assert other.get(lookup).status_code == 404 and other.get(run).status_code == 404
    assert user.post(target, json=payload).status_code == 409
    until = monotonic() + 140
    cursor = start["seq"]
    events = []
    while monotonic() < until:
        row = request(user, "GET", lookup, headers={"Last-Event-ID": str(cursor)})
        assert row["runId"] == start["runId"] and row["conversationId"] == chat
        for item in row["events"]:
            assert item["seq"] > cursor and item["event"] not in {"usage", "artifact", "checkpoint"}
            cursor = item["seq"]
            events.append(item["event"])
        if row["status"] != "RUNNING":
            break
        sleep(0.5)
    assert row["status"] == "SUCCEEDED" and row["text"] and "tool_completed" in events
    assert not request(user, "GET", run, headers={"Last-Event-ID": str(cursor)})["events"]
    print("PASS 主动断流后按请求键和游标恢复，重复提交被拒绝", flush=True)


def test(demo, advice_only=False):
    with demo.client() as user, demo.client("user") as other:
        signup(user)
        _, snapshot = upload(user, other)
        jobs = request(user, "GET", "jobs?size=50")["items"]
        job = next(j for j in jobs if j["title"].startswith("Java"))
        chat = request(user, "POST", "conversations")["id"]
        ask(user, chat, "帮我诊断简历", mode="real", expect="FAILED", **snapshot)
        preferences = request(user, "GET", "me/preferences")
        assert preferences["externalAiEnabled"] is False
        preferences.update(externalAiEnabled=True, memoryEnabled=True, roles=["Java 后端"])
        request(user, "PUT", "me/preferences", json=preferences)
        try:
            report = request(
                user,
                "POST",
                "matches",
                json={**snapshot, "jobId": job["id"], "revision": job["revision"]},
            )
            data = request(
                user,
                "POST",
                "advice",
                json={"type": "MATCH", "reportId": report["id"], "generate": True},
            )["result"]
            assert data["mode"] == "generated" and data["answer"] and data["references"], data[
                "mode"
            ]
            assert all(0 < n <= len(data["citations"]) for n in data["references"])
            assert "usage" not in data
            assert request(user, "GET", "matches")["items"][0]["details"] == report["result"]
            print("PASS 真实模型根据报告薄弱项和公开知识生成建议，引用有效且未修改分数", flush=True)
            if advice_only:
                return
            cancel(user, other, chat)
            disconnect(user, other, chat)
            paths = [
                ("帮我看看简历有哪些问题", {}, {"parse_resume", "diagnose_resume"}),
                (
                    "帮我找几个适合我的Java岗位",
                    {},
                    {"parse_resume", "extract_skills", "search_jobs", "match_job"},
                ),
                (
                    "针对这个岗位优化我的简历",
                    {"jobId": job["id"]},
                    {"match_job", "retrieve_knowledge", "polish_resume", "verify_resume"},
                ),
                ("比较一下修改前后的简历", {}, {"compare_resume"}),
                ("请查知识库告诉我 STAR 法则怎么用", {}, {"retrieve_knowledge"}),
            ]
            failures = []
            for i, (question, params, required) in enumerate(paths):
                try:
                    tools, text, _ = ask(user, chat, question, mode="real", **params)
                    assert required.issubset(tools) and "export_resume" not in tools, "工具集合"
                    if i == 0:
                        assert not {"search_jobs", "match_job"}.intersection(tools), "无关岗位工具"
                    if i == 2:
                        assert "事实核验" in text, "未通过核验"
                    if i == 4:
                        assert "《" in text and "生成不可用" not in text, "缺少可复核引用或仅检索"
                except AssertionError as exc:
                    failures.append((i + 1, str(exc)))
                    print("FAIL 场景", i + 1, exc, flush=True)
            assert not failures, failures
            print("PASS 无 goal 的真实自动规划、取消后继续、五类工具路径、RAG 引用及审核")
        finally:
            request(user, "DELETE", "me/preferences")
            request(user, "POST", "auth/logout")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("验收需要开启断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="demo-stack")
    parser.add_argument("--real", action="store_true", required=True, help="已知悉模型调用费用")
    parser.add_argument(
        "--advice-only", action="store_true", help="只验证匹配报告知识生成，降低回归模型开销"
    )
    args = parser.parse_args()
    generate()
    test(Demo(args.name), args.advice_only)
