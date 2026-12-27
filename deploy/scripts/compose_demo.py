"""隔离的 Docker 本地演示栈。与默认栈和宿主开发库分离，绝不自动删卷。"""

import argparse
import os
import re
import secrets
import subprocess
from contextlib import contextmanager

from dev import ROOT, SECRET_KEYS


def read_env(path):
    return dict(
        line.strip().split("=", 1)
        for line in path.read_text("utf-8-sig").splitlines()
        if "=" in line and not line.startswith("#")
    )


def write_new(path, config):
    if not path.exists():
        with path.open("x", encoding="utf-8", newline="\n") as f:
            for key, value in config.items():
                f.write(f"{key}={value}\n")
        path.chmod(0o600)


class Demo:
    def __init__(self, name, port=None):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,24}", name):
            raise SystemExit("演示项目名称无效")
        local = ROOT / ".local"
        self.config = local / f"{name}.env"
        self.accounts = local / f"{name}-seed.env"
        if port is not None:
            if not 1024 <= port <= 65535:
                raise SystemExit("请使用 1024 至 65535 之间的端口")
            local.mkdir(exist_ok=True)
            values = read_env(ROOT / ".env.example")
            values.update({key: secrets.token_hex(32) for key in SECRET_KEYS})
            values.update(MYSQL_DATABASE="smart_resume_demo", WEB_PORT=str(port))
            write_new(self.config, values)
            write_new(
                self.accounts,
                {f"DEMO_{key}_PASSWORD": secrets.token_urlsafe(18) for key in ("USER", "ADMIN")},
            )
        if not self.config.is_file() or not self.accounts.is_file():
            raise SystemExit("请先执行 init")
        cfg = read_env(self.config)
        if cfg.get("MYSQL_DATABASE") != "smart_resume_demo" or not cfg["WEB_PORT"].isdecimal():
            raise SystemExit("仅支持 smart_resume_demo 独立演示库")
        self.url = "http://127.0.0.1:" + cfg["WEB_PORT"]
        self.command = [
            "docker",
            "compose",
            "--env-file",
            str(self.config),
            "-f",
            str(ROOT / "docker-compose.yml"),
            "-p",
            "sr-" + name,
        ]
        self.env = {k: v for k, v in os.environ.items() if k not in cfg}

    def compose(self, *args):
        subprocess.run([*self.command, *args], cwd=ROOT, env=self.env, check=True)

    @contextmanager
    def client(self, role=None):
        import httpx

        with httpx.Client(base_url=f"{self.url}/api/v1/", timeout=135, trust_env=False) as session:
            if role:
                password = read_env(self.accounts)[f"DEMO_{role.upper()}_PASSWORD"]
                login = session.post(
                    "auth/login", json={"email": role + "@demo.invalid", "password": password}
                )
                token = login.raise_for_status().json()["data"]["accessToken"]
                session.headers["Authorization"] = "Bearer " + token
            yield session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["init", "up", "seed", "knowledge", "smoke", "ps", "stop"]
    )
    parser.add_argument("--name", default="demo-stack")
    parser.add_argument("--port", type=int, default=18088, help="仅首次 init 有效")
    parser.add_argument(
        "--models",
        action="store_true",
        help="仅 up 时临时读取根 .env 的三个 LLM 配置，可能产生模型费用",
    )
    args = parser.parse_args()
    if args.models and args.action != "up":
        parser.error("--models 仅用于 up")
    demo = Demo(args.name, args.port if args.action == "init" else None)
    if args.action == "init":
        demo.compose("config", "--quiet")
        print(f"演示栈 {demo.url} ，保留已有配置。账号口令位于 {demo.accounts}")
    elif args.action == "up":
        if args.models:
            from dev import settings

            cfg = settings()
            for key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                if not cfg.get(key, "").strip():
                    parser.error(f"缺少 {key}")
                demo.env[key] = cfg[key]
        demo.compose("up", "-d", "--build", "--wait", "--wait-timeout", "180")
    elif args.action == "seed":
        demo.compose(
            "run",
            "--rm",
            "--no-deps",
            "--env-from-file",
            str(demo.accounts),
            "backend",
            "--spring.profiles.active=docker-demo",
            "--server.port=0",
            "--server.address=127.0.0.1",
        )
    elif args.action == "smoke":
        from dev import smoke

        smoke(read_env(demo.config), web_only=True)
    elif args.action == "knowledge":
        from seed_knowledge import seed

        with demo.client("admin") as client:
            seed(client)
    else:
        demo.compose(args.action)


if __name__ == "__main__":
    main()
