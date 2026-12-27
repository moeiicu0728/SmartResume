"""本机演示环境端到端回归。仅创建与清理本次临时会话，不修改偏好或简历。"""
import json
from contextlib import closing
from uuid import uuid4

from seed_knowledge import local_client


def main():
    if not __debug__:
        raise RuntimeError("请启用 Python 断言运行验收")
    with closing(local_client("user")) as user, closing(local_client("admin")) as other:
        created = []

        def create():
            chat = user.post("conversations").raise_for_status().json()["data"]["id"]
            created.append("conversations/" + chat)
            return created[-1]

        def info(path):
            chats = user.get("conversations").raise_for_status().json()["data"]
            return next(c for c in chats if path == "conversations/" + c["id"])

        def ask(path, **kwargs):
            response = user.post(path + "/stream", json={
                "message": "Java", "goal": "search", "requestKey": str(uuid4()), **kwargs
            }).raise_for_status()
            assert "checkpoint" not in response.text and "thread_id" not in response.text
            frames = [json.loads(line[6:])["data"] for line in response.text.splitlines()
                      if line.startswith("data: ")]
            assert frames[-1]["status"] == "SUCCEEDED" and frames[-1]["step"] > 0
            return frames[-1]["summarized"]

        try:
            jobs = user.get("jobs").raise_for_status().json()["data"]["items"]
            job = jobs[0]["id"]
            a, b = create(), create()
            assert other.delete(a + "/memory").status_code == 404
            assert not ask(a, jobId=job) and not ask(b)
            assert info(a)["jobId"] == job and not info(b).get("jobId")
            for n in range(2, 6):
                assert ask(a) == (n == 5)
            assert info(a)["summarized"] and info(a)["jobId"] == job
            user.delete(a + "/memory").raise_for_status()
            cleared = info(a)
            assert len(cleared["messages"]) == 10 and "jobId" not in cleared
            assert not ask(a) and not info(a).get("summarized")
            assert len(info(b)["messages"]) == 2
            print("PASS 归属隔离、会话选择、五轮摘要、SSE 过滤、清除后独立重建")
        finally:
            for path in created:
                user.delete(path).raise_for_status()


if __name__ == "__main__":
    main()
