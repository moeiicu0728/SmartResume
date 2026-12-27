"""仅用于独立验收栈。临时停止 AI 并重启整栈，检查业务降级与卷持久性。"""

import argparse
from time import monotonic, sleep
from uuid import uuid4

from acceptance import ask, frame_stream, request
from compose_demo import Demo


def check(demo):
    with demo.client("user") as user, demo.client("admin") as admin:

        def probe():
            return request(
                admin,
                "POST",
                "admin/knowledge/search",
                json={"query": "STAR 法则", "category": "STAR法则", "topK": 2},
            )["citations"]

        def ready(status):
            end = monotonic() + 60
            while monotonic() < end:
                try:
                    reply = user.get("health/ready")
                    if reply.status_code == status and reply.json()["data"]["database"]["up"]:
                        assert reply.json()["data"]["ai"]["up"] == (status == 200)
                        return
                except (ValueError, KeyError):
                    pass
                sleep(0.5)
            raise AssertionError("未达到预期就绪状态")

        ready(200)
        reference = probe()
        assert reference
        assert user.get(demo.url + "/internal/v1/health").status_code == 404
        doc = request(user, "POST", "resumes", json={"title": "故障演练草稿"})
        resume = "resumes/" + doc["id"]
        chat = request(user, "POST", "conversations")["id"]
        path = "conversations/" + chat
        try:
            ask(user, chat, "Java", goal="search")
            demo.compose("stop", "ai-service")
            ready(503)
            assert user.get("health").status_code == 200
            assert (
                request(user, "PATCH", resume, json={"title": "故障期间保存", "baseRevision": 1})[
                    "revision"
                ]
                == 2
            )
            with user.stream(
                "POST",
                path + "/stream",
                json={"goal": "knowledge", "requestKey": str(uuid4()), "message": "STAR 法则"},
            ) as res:
                e, last = list(frame_stream(res))[-1]
                assert e == "error" and last["status"] == "FAILED"
                assert request(user, "GET", "runs/" + last["runId"])["status"] == "FAILED"
            print("PASS AI 离线时 ready 503、存活 200、简历编辑成功、任务失败落库", flush=True)
            demo.compose("up", "-d", "--wait", "--wait-timeout", "180")
            ready(200)
            ask(user, chat, "STAR 法则", goal="knowledge")
            demo.compose("restart")
            demo.compose("up", "-d", "--wait", "--wait-timeout", "180")
            ready(200)
            assert request(user, "GET", resume)["title"] == "故障期间保存"
            assert reference == probe()
            payload = next(r for r in request(user, "GET", "conversations") if r["id"] == chat)
            assert len(payload["messages"]) == 6 and payload["taskStatus"] == "SUCCEEDED"
            ask(user, chat, "Java", goal="search")
            print("PASS AI 恢复、整栈重启、账号及消息、草稿、Chroma 命中片段与分数一致", flush=True)
        finally:
            demo.compose("up", "-d", "--wait", "--wait-timeout", "180")
            request(user, "DELETE", path)
            revision = request(user, "GET", resume)["revision"]
            request(user, "DELETE", resume + "?baseRevision=" + str(revision))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--restart", action="store_true", required=True)
    args = parser.parse_args()
    if not __debug__ or not args.name.startswith(("audit", "bench")):
        raise SystemExit("仅在 audit 或 bench 独立验收栈开启断言执行")
    check(Demo(args.name))
