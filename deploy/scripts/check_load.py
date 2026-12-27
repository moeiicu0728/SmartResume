"""隔离演示栈的小规模验收。仅向名称以 bench 开头的专用本地实例追加标明用途的模拟岗位。"""

import argparse
import math
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from uuid import uuid4

from acceptance import frame_stream, request
from compose_demo import Demo


def main(name):
    if not name.startswith("bench") or not __debug__:
        raise SystemExit("仅在专用 bench 演示栈启用断言执行")
    demo = Demo(name)
    with demo.client("admin") as admin, demo.client("user") as user:
        seeds = request(user, "GET", "jobs?size=100&scope=PUBLIC")
        assert seeds["total"] >= 36

        def add(n):
            base = seeds["items"][n % 36]
            job = {
                k: base[k]
                for k in (
                    "company",
                    "description",
                    "city",
                    "skills",
                    "experienceMonths",
                    "salary",
                    "degree",
                )
            }
            job.update(title=f"合成压测 {n} · {base['title']}", status="PUBLISHED")
            request(admin, "POST", "admin/jobs", json=job)

        with ThreadPoolExecutor(4) as worker:
            list(worker.map(add, range(seeds["total"], 1000)))
        assert request(user, "GET", "jobs?size=1&scope=PUBLIC")["total"] == 1000

        def page(n):
            start = perf_counter()
            data = request(user, "GET", f"jobs?scope=PUBLIC&page={1 + n % 50}&size=20")
            assert len(data["items"]) == 20 and data["total"] == 1000
            return (perf_counter() - start) * 1000

        with ThreadPoolExecutor(10) as worker:
            list(worker.map(page, range(10)))
            times = sorted(worker.map(page, range(200)))
        p95 = times[math.ceil(0.95 * len(times)) - 1]
        print(
            f"模拟岗位 1000，预热 10，10 线程 200 次分页，P50 {times[99]:.2f}ms，P95 {p95:.2f}ms，最大 {max(times):.2f}ms",
            flush=True,
        )
        first = []
        chats = []
        try:
            for _ in range(5):
                path = "conversations/" + request(user, "POST", "conversations")["id"]
                chats.append(path)
                start = perf_counter()
                with user.stream(
                    "POST",
                    path + "/stream",
                    json={"message": "Java", "requestKey": str(uuid4()), "goal": "search"},
                ) as res:
                    events = frame_stream(res)
                    event, _ = next(events)
                    first.append((perf_counter() - start) * 1000)
                    assert event == "task_started"
                    assert list(events)[-1][1]["status"] == "SUCCEEDED"
            print(f"5 次本地搜索 SSE 首事件，最大 {max(first):.2f}ms", flush=True)
        finally:
            for path in chats:
                request(user, "DELETE", path)
        assert p95 <= 800 and max(first) <= 2000


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="bench")
    main(parser.parse_args().name)
