"""本地入口。只把所需配置传入对应的子进程，禁止输出凭据。"""

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
SECRET_KEYS = {
    "MYSQL_ROOT_PASSWORD",
    "MYSQL_PASSWORD",
    "AI_INTERNAL_TOKEN",
    "JWT_SECRET",
}


def init():
    lines = []
    for line in (ROOT / ".env.example").read_text("utf-8").splitlines():
        key = line.partition("=")[0]
        lines.append(f"{key}={secrets.token_hex(32)}" if key in SECRET_KEYS else line)
    try:
        with ENV.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines) + "\n")
        ENV.chmod(0o600)
        print("已生成 .env，凭据仅保存在本地。")
    except FileExistsError:
        print("保留现有 .env，未覆盖。")


def settings():
    if not ENV.exists():
        sys.exit("缺少 .env，请先执行 python deploy/scripts/dev.py init")
    config = {}
    for line in ENV.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.isidentifier():
            sys.exit(".env 格式错误，请使用 KEY=VALUE")
        config[key] = os.environ.get(key, value)
    for key in ("SERVER_PORT", "FRONTEND_PORT", "AI_PORT", "DB_PORT", "WEB_PORT"):
        value = config.get(key, "")
        if not value.isdecimal() or not 1 <= int(value) <= 65535:
            sys.exit(f"端口值无效 {key}")
    return config


def run(folder, args, config, keys):
    exe = shutil.which(args[0])
    if not exe:
        sys.exit(f"找不到命令 {args[0]}")
    # 过滤父进程中可能已导出的其他服务配置。
    env = {k: v for k, v in os.environ.items() if k not in config}
    env.update({k: config[k] for k in keys if k in config})
    sys.exit(subprocess.call([exe, *args[1:]], cwd=ROOT / folder, env=env))


def probe(url, status, code, headers=None):
    try:
        response = urlopen(Request(url, headers=headers or {}), timeout=12)
    except HTTPError as error:
        response = error
    with response:
        body = json.load(response)
        if response.status != status or body["code"] != code:
            sys.exit(f"检测失败 {url} HTTP {response.status} {body.get('code')}")
        if str(UUID(body["traceId"])) != response.headers["X-Trace-Id"]:
            sys.exit(f"跟踪编号不一致 {url}")
        print(f"PASS {response.status} {url}")
        return body["data"]


def smoke(config, web_only):
    base = "http://127.0.0.1:"
    if not web_only:
        ai = base + config["AI_PORT"] + "/internal/v1/health"
        probe(ai, 401, "UNAUTHORIZED")
        probe(ai, 200, "OK", {"X-Internal-Token": config["AI_INTERNAL_TOKEN"]})
    ports = ["WEB_PORT"] if web_only else ["SERVER_PORT", "FRONTEND_PORT"]
    for key in ports:
        url = base + config[key] + "/api/v1"
        probe(url + "/health", 200, "OK")
        data = probe(url + "/health/ready", 200, "OK")
        if data["status"] != "UP" or not all(
            data[name]["up"] for name in ("database", "ai")
        ):
            sys.exit("依赖不可用")
        probe(url + "/me", 401, "UNAUTHORIZED")
    with urlopen(base + config[ports[-1]], timeout=5) as page:
        if b'id="app"' not in page.read():
            sys.exit("没有找到 Vue 挂载点")
        print("PASS Web HTML")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["init", "ai", "backend", "frontend", "smoke", "smoke-web"]
    )
    action = parser.parse_args().action
    if action == "init":
        init()
        return
    cfg = settings()
    if action == "ai":
        model_keys = ["AGENT_MODE","AGENT_MOCK_SCRIPT", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL",
                      "EMBEDDING_BASE_URL", "EMBEDDING_API_KEY", "EMBEDDING_MODEL",
                      "CHUNK_SIZE","CHUNK_OVERLAP","TOP_K","SIMILARITY_THRESHOLD","CHROMA_DIR","RAG_MODEL_DIR"]
        for key in model_keys:
            if key in os.environ:
                cfg[key] = os.environ[key]
        run(
            "ai-service",
            [
                "uv",
                "run",
                "--locked",
                "uvicorn",
                "app.main:create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                cfg["AI_PORT"],
                "--no-access-log",
            ],
            cfg,
            [
                "AI_INTERNAL_TOKEN",
                *model_keys,
            ],
        )
    elif action == "backend":
        cfg["AI_BASE_URL"] = "http://127.0.0.1:" + cfg["AI_PORT"]
        cfg["SERVER_ADDRESS"] = "127.0.0.1"
        run(
            "backend",
            ["java", "-Dfile.encoding=UTF-8", "-jar", "target/smart-resume.jar"],
            cfg,
            [
                "DB_HOST",
                "DB_PORT",
                "MYSQL_DATABASE",
                "MYSQL_USER",
                "MYSQL_PASSWORD",
                "JWT_SECRET",
                "MODEL_VAULT_SECRET",
                "AI_INTERNAL_TOKEN",
                "AI_BASE_URL",
                "SERVER_PORT",
                "SERVER_ADDRESS",
            ],
        )
    elif action == "frontend":
        run("frontend", ["npm", "run", "dev"], cfg, ["SERVER_PORT", "FRONTEND_PORT"])
    else:
        smoke(cfg, action == "smoke-web")


if __name__ == "__main__":
    main()
