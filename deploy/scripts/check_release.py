"""仅在本机发行包上检查启动、账户、知识与可选合成业务流程，不打印原文或凭据。"""

import argparse
import re
import shutil
from pathlib import Path

import httpx
from acceptance import OUT, flow, request
from compose_demo import read_env


def public_files(user, base):
    entry = user.get(base + "/")
    assert entry.status_code == 200 and "no-cache" in entry.headers["cache-control"]
    assert "frame-ancestors 'none'" in entry.headers["content-security-policy"]
    assert entry.headers["x-content-type-options"] == "nosniff"
    assert user.get(base + "/reports/123").content == entry.content
    resources = set(re.findall(r'(?:href|src)="(/assets/[^"]+\.(?:js|css))"', entry.text))
    assert resources
    raw = packed = 0
    for name in sorted(resources):
        response = user.get(base + name, headers={"Accept-Encoding": "gzip"})
        assert response.status_code == 200 and "immutable" in response.headers["cache-control"]
        if len(response.content) > 1024:
            assert response.headers.get("content-encoding") == "gzip"
        raw += len(response.content)
        packed += response.num_bytes_downloaded
    assert 0 < packed < raw and user.get(base + "/assets/absent.js").status_code == 404
    print("PASS 入口缓存策略、深链、静态资源压缩", len(resources), "个", raw, "→", packed, "字节")


def check(root, name, source, full, clean):
    if not re.fullmatch("[a-z][a-z0-9-]{0,28}", name) or not re.fullmatch(
        "[a-z][a-z0-9-]{0,28}", source
    ):
        raise SystemExit("实例名称无效")
    state = root / "state" / name
    cfg = read_env(state / "config.env")
    assert cfg["WEB_PORT"].isdigit() and (state / "installed").exists()
    demo = cfg["MYSQL_DATABASE"] == "smart_resume_demo"
    if full and not (name.startswith("audit") and demo):
        raise SystemExit("写入验收仅在名称以 audit 开头的演示实例执行")
    credentials = read_env(root / "state" / source / "accounts.env")
    url = "http://127.0.0.1:" + cfg["WEB_PORT"] + "/api/v1/"
    email = "admin@demo.invalid" if demo else credentials["BOOTSTRAP_ADMIN_EMAIL"]
    password = credentials["DEMO_ADMIN_PASSWORD" if demo else "BOOTSTRAP_ADMIN_PASSWORD"]

    def client():
        return httpx.Client(base_url=url, timeout=100, trust_env=False)

    def login(user, email, password):
        auth = request(user, "POST", "auth/login", json={"email": email, "password": password})
        user.headers["Authorization"] = "Bearer " + auth["accessToken"]

    with client() as admin:
        public_files(admin, url.split("/api/")[0])
        assert request(admin, "GET", "health/ready")["status"] == "UP"
        assert admin.get("/me").status_code == 401
        assert admin.get(url.split("/api/")[0] + "/internal/v1/health").status_code == 404
        login(admin, email, password)
        stats = request(admin, "GET", "admin/stats")
        docs = request(admin, "GET", "admin/knowledge")["items"]
        jobs = request(admin, "GET", "jobs?scope=PUBLIC&size=1")["total"]
        if clean:
            assert int(stats["users"]) == (2 if demo else 1)
            assert jobs == (36 if demo else 0) and len(docs) == (10 if demo else 0)
            assert int(stats["skills"]) == (14 if demo else 0)
        if demo:
            result = request(admin, "POST", "admin/knowledge/search", json={"query": "STAR 法则"})
            assert result["mode"] == "extractive" and result["citations"]
        assert request(admin, "GET", "me")["role"] == "ADMIN"
        print(
            "PASS 发行包",
            name,
            "用户",
            stats["users"],
            "公开岗位",
            jobs,
            "知识文档",
            len(docs),
            "技能",
            stats["skills"],
            flush=True,
        )
        request(admin, "POST", "auth/logout")
    if demo:
        with client() as user, client() as other:
            login(other, "user@demo.invalid", credentials["DEMO_USER_PASSWORD"])
            assert other.get("admin/stats").status_code == 403
            if full:
                OUT.mkdir(parents=True, exist_ok=True)
                for ext in ("pdf", "docx"):
                    shutil.copyfile(
                        root / "samples" / ("synthetic." + ext), OUT / ("synthetic." + ext)
                    )
                flow(user, other)
            request(other, "POST", "auth/logout")
        print("PASS 普通演示账号登录与角色限制")
    else:
        with client() as user:
            assert (
                user.post(
                    "auth/login", json={"email": "user@demo.invalid", "password": password}
                ).status_code
                == 401
            )
        print("PASS 正式模式首次管理员与无默认演示用户")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("禁止在验证环境中关闭断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--name", default="demo")
    parser.add_argument("--restore-source", help="已恢复实例的原凭据目录名")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()
    check(args.root, args.name, args.restore_source or args.name, args.full, args.clean)
