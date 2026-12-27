"""智历离线发行包入口，仅需要 Python 3.10+ 标准库和 Docker Compose。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
STATE = ROOT / "state"
IMAGES = "images/services.tar"
DB_KEYS = ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "AI_INTERNAL_TOKEN", "JWT_SECRET")
MODEL_KEYS = (
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "EMBEDDING_BASE_URL",
    "EMBEDDING_API_KEY",
    "EMBEDDING_MODEL",
)
BACKUP_FILES = ("database.sql", "chroma.tar.gz")
NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fail(message):
    raise SystemExit("未完成 · " + message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def verify(full=True):
    if not (ROOT / "manifest.json").is_file():
        fail("请完整解压发行包，在发行目录运行。")
    manifest = json.loads((ROOT / "manifest.json").read_text("utf8"))
    for name, sha in manifest["files"].items():
        if name == IMAGES and not full:
            continue
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT) or not path.is_file() or digest(path) != sha:
            fail(f"缺失或校验失败的发行文件 {name}，请重新解压。")
    if full:
        print("发行文件 SHA-256 校验通过，版本", manifest["version"], flush=True)
    return manifest


def docker(*args, env=None, show=False, stdin=None, stdout=None):
    result = subprocess.run(
        ["docker", *args],
        cwd=ROOT,
        env=env,
        stdin=stdin,
        stdout=stdout if stdout is not None else (None if show else subprocess.PIPE),
        stderr=None if show else subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        # 不打印 Compose 展开后的配置、初始化日志或含认证头的异常。
        fail("Docker 命令未成功。请核对引擎状态、Compose 版本、端口、磁盘空间和容器健康状态。")
    return (result.stdout or b"").decode("utf8", errors="replace").strip()


def image_ids(manifest):
    ids = {}
    for ref in manifest["images"]:
        result = subprocess.run(
            ["docker", "image", "inspect", ref, "--format", "{{.Id}}"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            identifier = result.stdout.decode().strip()
            # 不同 Docker 存储后端可能显示 OCI 索引摘要或所选平台的镜像配置摘要。
            if identifier == manifest.get("configs", {}).get(ref):
                identifier = manifest["images"][ref]
            ids[ref] = identifier
    return ids


def load_images(manifest, force=False):
    expected = manifest["images"]
    current = image_ids(manifest)
    if any(current[ref] != expected[ref] for ref in current):
        fail("同名镜像与发行版本不一致，请核对本机镜像，未覆盖。")
    if current == expected and not force:
        return
    print("正在校验和导入四个 Linux 容器镜像…", flush=True)
    verify()
    docker("image", "load", "--input", IMAGES, show=True)
    if image_ids(manifest) != expected:
        fail("镜像标识和清单不一致，请核对 Docker 镜像存储后端与平台。")


def private(path, data):
    with path.open("x", encoding="utf8", newline="\n") as f:
        path.chmod(0o600)
        f.write(data)


def settings(path):
    out = {}
    for line in path.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, sep, v = line.partition("=")
        if not sep or not k.isidentifier() or k in out:
            fail(f"{path.name} 中存在无效或重复字段")
        out[k] = v
    return out


def env_file(path, values):
    private(path, "".join(f"{key}={value}\n" for key, value in values.items()))


def local(url, path, payload=None, auth=None, media="application/json", timeout=45):
    headers = {"Content-Type": media}
    if auth:
        headers["Authorization"] = "Bearer " + auth
    if payload is not None and not isinstance(payload, bytes):
        payload = json.dumps(payload).encode()
    req = urllib.request.Request(url + "/api/v1/" + path, headers=headers, data=payload)
    with NO_PROXY.open(req, timeout=timeout) as response:
        data = json.load(response)
        if data.get("code") != "OK":
            fail("本地业务接口未成功，请检查服务状态。")
        return data["data"]


def seed_knowledge(url, password):
    auth = local(url, "auth/login", {"email": "admin@demo.invalid", "password": password})[
        "accessToken"
    ]
    try:
        endpoint = "admin/knowledge"
        info = local(url, endpoint, auth=auth)
        note = "智历原创 · 仅限本地教学与演示"
        installed = {
            d["title"] for d in info["items"] if d["licenseNote"] == note and d["status"] == "READY"
        }
        for category in info["categories"]:
            name = category + ".md"
            if name in installed:
                continue
            file = ROOT / "knowledge/examples" / name
            if (
                file.parent.resolve() != (ROOT / "knowledge/examples").resolve()
                or not file.is_file()
            ):
                fail("缺失示例知识文档")
            boundary = secrets.token_hex(16)
            fields = {"category": category, "licenseNote": note, "approved": "true"}
            body = "".join(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                for k, v in fields.items()
            )
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: text/markdown\r\n\r\n'
            payload = body.encode() + file.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
            local(url, endpoint, payload, auth, "multipart/form-data; boundary=" + boundary)
        if len(info["categories"]) != 10:
            fail("示例分类数量不符")
        hits = local(url, endpoint + "/search", {"query": "STAR 法则"}, auth)
        if not hits["citations"]:
            fail("已导入但未检索到示例文档，请检查本地向量模型。")
        print("演示资料已就绪，已通过实际知识检索。")
    finally:
        local(url, "auth/logout", {}, auth)


def new_install(folder, mode, port, email, restore):
    if not 1024 <= port <= 65535:
        fail("请选择 1024 至 65535 之间的端口。")
    if (
        mode == "server"
        and not restore
        and (
            not re.fullmatch(
                r"[A-Za-z0-9_+-][A-Za-z0-9_.+-]{0,63}@[A-Za-z0-9.-]{1,180}\.[A-Za-z]{2,}", email
            )
            or ".." in email
            or ".@" in email
            or "@." in email
            or email.lower().endswith("@demo.invalid")
        )
    ):
        fail("正式实例首次安装请提供 --admin-email，不能使用演示账号。")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            fail(f"端口 {port} 已占用，请停止占用它的实例或换用 --port。")
    folder.mkdir(parents=True, mode=0o700)
    env_file(
        folder / "config.env",
        {
            "MYSQL_DATABASE": "smart_resume_demo" if mode == "demo" else "smart_resume",
            "MYSQL_USER": "smart_app",
            "WEB_PORT": str(port),
            "AGENT_MODE": "real",
            **{k: secrets.token_hex(32) for k in DB_KEYS},
            **{k: "" for k in MODEL_KEYS},
        },
    )
    if restore:
        private(folder / "restore.pending", "未完成恢复，禁止启动业务")
    else:
        accounts = (
            {
                "DEMO_USER_PASSWORD": secrets.token_urlsafe(18),
                "DEMO_ADMIN_PASSWORD": secrets.token_urlsafe(20),
            }
            if mode == "demo"
            else {
                "BOOTSTRAP_ADMIN_EMAIL": email,
                "BOOTSTRAP_ADMIN_PASSWORD": secrets.token_urlsafe(24),
            }
        )
        env_file(folder / "accounts.env", accounts)


def validate_config(cfg):
    # 发行目录的配置同时交给 Compose 解析，拒绝插值及多余字段，避免读取宿主机同名密钥。
    allowed = {
        *DB_KEYS,
        *MODEL_KEYS,
        "MYSQL_DATABASE",
        "MYSQL_USER",
        "AGENT_MODE",
        "WEB_PORT",
        "TOP_K",
        "CHUNK_SIZE",
        "CHUNK_OVERLAP",
        "SIMILARITY_THRESHOLD",
    }
    if (
        set(cfg) - allowed
        or cfg.get("MYSQL_USER") != "smart_app"
        or any(not re.fullmatch(r"[a-zA-Z0-9_-]{43,128}", cfg.get(key, "")) for key in DB_KEYS)
        or len({cfg[key] for key in DB_KEYS}) != len(DB_KEYS)
    ):
        fail("请核对本机配置字段与首次安装生成的独立服务凭据。")
    if any(re.search(r"""[\s$'"#\\]""", value) for value in cfg.values()):
        fail("配置值含空白、引号或不支持的插值字符。")
    for prefix in ("LLM", "EMBEDDING"):
        values = [cfg.get(k) for k in MODEL_KEYS if k.startswith(prefix)]
        if not any(values):
            continue
        if not all(values):
            fail("请完整填写同一模型的地址、密钥与模型名，或将三项全部留空。")
        parsed = urllib.parse.urlsplit(cfg[prefix + "_BASE_URL"])
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            fail("发行版请使用不含内嵌凭据和查询参数的可信 HTTPS 模型接口。")


class Instance:
    def __init__(self, args, manifest, restore_meta=None):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,28}", args.name):
            fail("实例名使用小写英文、数字和短横线，以字母开头。")
        self.project = "srpkg-" + args.name
        self.folder = STATE / args.name
        self.config = self.folder / "config.env"
        self.account = self.folder / "accounts.env"
        self.done = self.folder / "installed"
        self.manifest = manifest
        self.mode = "server" if args.server else "demo"
        if restore_meta and self.mode != restore_meta["mode"]:
            fail("备份和目标实例模式不符。")
        volumes = docker(
            "volume", "ls", "-q", "--filter", "label=com.docker.compose.project=" + self.project
        )
        if not self.folder.exists():
            if args.command not in {"up", "restore"}:
                fail("当前目录未安装此实例。")
            if volumes:
                fail("已有同名实例的数据卷，请使用原先的 state 配置或指定新的 --name。")
            new_install(
                self.folder,
                self.mode,
                args.port if args.port is not None else (18088 if self.mode == "demo" else 8088),
                args.admin_email,
                restore_meta is not None,
            )
        elif restore_meta:
            fail("只可恢复到新的实例名，不允许覆盖已有目录。")
        if not self.config.is_file() or (
            (self.folder / "restore.pending").exists() and not restore_meta
        ):
            fail("安装或恢复未完成，请检查 state 及备份。")
        cfg = settings(self.config)
        validate_config(cfg)
        if self.mode != ("demo" if cfg.get("MYSQL_DATABASE") == "smart_resume_demo" else "server"):
            fail("请使用与首次安装相同的 --server 或演示模式。")
        if (
            cfg.get("MYSQL_DATABASE") not in ("smart_resume", "smart_resume_demo")
            or cfg.get("AGENT_MODE") != "real"
        ):
            fail("实例配置与发行版不匹配。")
        if not cfg.get("WEB_PORT", "").isdigit() or not 1024 <= int(cfg["WEB_PORT"]) <= 65535:
            fail("WEB_PORT 端口无效。")
        if args.port is not None and int(cfg["WEB_PORT"]) != args.port:
            fail("已安装实例不会覆盖端口，请在停机后调整对应 state 目录中的 WEB_PORT。")
        if self.done.is_file() and not all(
            self.project + "_" + v in volumes.splitlines() for v in ("mysql_data", "chroma_data")
        ):
            fail("已安装实例的数据卷不完整，禁止自动新建空库。请核对 Docker 上下文或恢复备份。")
        self.url = "http://127.0.0.1:" + cfg["WEB_PORT"]
        self.prefix = [
            "compose",
            "-p",
            self.project,
            "--env-file",
            str(self.config),
            "-f",
            "docker-compose.yml",
        ]
        if not any(cfg.get(k) for k in MODEL_KEYS):
            self.prefix += ["-f", "deploy/compose.offline.yml"]
            self.network = "离线模式"
        else:
            self.network = "允许模型联网"
        # 不继承宿主机同名凭据，禁止展开为命令行参数。
        protected = (
            set(cfg)
            | set(MODEL_KEYS)
            | {"CHUNK_SIZE", "CHUNK_OVERLAP", "TOP_K", "SIMILARITY_THRESHOLD"}
        )
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in protected and not k.startswith("COMPOSE_")
        }
        self.compose("config", "--quiet")

    def compose(self, *args, **kwargs):
        return docker(*self.prefix, *args, env=self.env, **kwargs)

    def wait(self, attempts=22):
        for attempt in range(attempts):
            try:
                if local(self.url, "health/ready", timeout=7)["status"] == "UP":
                    return
            except (OSError, ValueError, KeyError):
                pass
            if attempt + 1 < attempts:
                time.sleep(1)
        fail("Web 未就绪，请检查容器状态和 /status。")

    def start_services(self, *services):
        self.compose(
            "up",
            "-d",
            "--no-build",
            "--pull",
            "never",
            "--wait",
            "--wait-timeout",
            "200",
            *services,
            show=True,
        )

    def up(self):
        print("启动", self.project, self.network, flush=True)
        if not self.done.exists():
            if not self.account.is_file():
                fail("缺少初始化配置，未创建账号。")
            # 先建库并创建账号，避免在管理员引导完成前开放注册。
            self.start_services("mysql", "ai-service")
            profile = "docker-demo" if self.mode == "demo" else "bootstrap-admin"
            self.compose(
                "run",
                "--no-deps",
                "--rm",
                "-T",
                "--pull",
                "never",
                "--env-from-file",
                str(self.account),
                "backend",
                "--spring.profiles.active=" + profile,
                "--server.address=127.0.0.1",
                "--server.port=0",
            )
            if self.mode == "server":
                private(self.done, self.manifest["version"])
        self.start_services()
        self.wait()
        if not self.done.exists():
            seed_knowledge(self.url, settings(self.account)["DEMO_ADMIN_PASSWORD"])
            private(self.done, self.manifest["version"])
        self.summary()

    def summary(self):
        print("智历 SmartResume", self.manifest["version"], self.url)
        if self.mode == "demo":
            print(
                "仅限演示，账号 user@demo.invalid 及 admin@demo.invalid，示例岗位不代表真实招聘。"
            )
        if self.account.is_file():
            print("初始凭据仅在本机保存，改密后以新密码为准", self.account)
        else:
            print("使用已有账号及密码登录。")

    def backup(self):
        self.wait()
        target = self.folder / "backups" / time.strftime("%Y%m%d-%H%M%S")
        if target.exists():
            fail("同名备份已存在。")
        target.mkdir(mode=0o700, parents=True)
        print("进入维护窗口，暂时停止写入服务…", flush=True)
        try:
            self.compose("stop", "-t", "145", "frontend", "backend", "ai-service", show=True)
            with (target / "database.sql").open("xb") as sql:
                self.compose(
                    "exec",
                    "-T",
                    "mysql",
                    "sh",
                    "-ec",
                    'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --default-character-set=utf8mb4 '
                    "--single-transaction --hex-blob --no-tablespaces --set-gtid-purged=OFF "
                    '--skip-add-drop-table "$MYSQL_DATABASE"',
                    stdout=sql,
                )
            with (target / "chroma.tar.gz").open("xb") as vectors:
                self.compose(
                    "run",
                    "--rm",
                    "-T",
                    "--no-deps",
                    "--pull",
                    "never",
                    "--entrypoint",
                    "tar",
                    "ai-service",
                    "-czf",
                    "-",
                    "-C",
                    "/app/chroma",
                    ".",
                    stdout=vectors,
                )
            meta = {
                "version": self.manifest["version"],
                "mode": self.mode,
                "files": {n: digest(target / n) for n in BACKUP_FILES},
            }
            private(target / "backup.json", json.dumps(meta, indent=2))
        finally:
            self.compose(
                "up",
                "-d",
                "--pull",
                "never",
                "--no-build",
                "--wait",
                "--wait-timeout",
                "200",
                show=True,
            )
            self.wait()
        print("服务已恢复。备份含敏感数据，请加密保管", target)

    def restore(self, source):
        # 只创建新命名空间。MySQL 首次建库加载导出文件，避免覆盖用户现有表。
        self.env["SR_BACKUP_SQL"] = (source / "database.sql").resolve().as_posix()
        self.compose(
            "-f",
            "deploy/compose.restore.yml",
            "up",
            "-d",
            "--no-build",
            "--pull",
            "never",
            "--wait",
            "--wait-timeout",
            "300",
            "mysql",
            show=True,
        )
        with (source / "chroma.tar.gz").open("rb") as vectors:
            self.compose(
                "run",
                "--rm",
                "-T",
                "--no-deps",
                "--pull",
                "never",
                "--entrypoint",
                "tar",
                "ai-service",
                "--no-same-owner",
                "-xzf",
                "-",
                "-C",
                "/app/chroma",
                stdin=vectors,
            )
        private(self.done, self.manifest["version"])
        (self.folder / "restore.pending").unlink()
        self.up()
        print("恢复完成。服务凭据已重新生成，模型配置未随备份迁移。")


def check_backup(source, manifest):
    if not source or not (source / "backup.json").is_file():
        fail("请用 --backup-dir 指定可信的完整备份目录。")
    meta = json.loads((source / "backup.json").read_text("utf8"))
    if meta.get("version") != manifest["version"] or meta.get("mode") not in {"demo", "server"}:
        fail("备份版本或模式不匹配，请使用对应发行包。")
    for name in BACKUP_FILES:
        file = source / name
        if (
            not file.is_file()
            or file.is_symlink()
            or not file.stat().st_size
            or digest(file) != meta["files"].get(name)
        ):
            fail("备份不完整或摘要不匹配。")
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="up",
        choices=("up", "stop", "status", "verify", "load", "backup", "restore"),
    )
    parser.add_argument("--name", help="独立实例名称，各实例使用独立配置、卷和网络")
    parser.add_argument("--port", type=int, help="首次启动的本机 Web 端口")
    parser.add_argument("--server", action="store_true", help="正式模式，无演示账号及样例")
    parser.add_argument("--admin-email", default="", help="正式模式首次安装管理员邮箱")
    parser.add_argument("--backup-dir", type=Path, help="只接受可信且版本一致的备份")
    parser.add_argument("--open", action="store_true", help="就绪后打开本机浏览器")
    parser.add_argument(
        "--release-networks",
        action="store_true",
        help="仅用于 stop，同时回收此实例的容器和网络，保留命名卷",
    )
    args = parser.parse_args()
    if args.release_networks and args.command != "stop":
        parser.error("--release-networks 仅可用于 stop")
    if args.command == "restore" and (not args.name or not args.port):
        parser.error("恢复需要显式指定 --name 和 --port")
    if not args.name:
        args.name = "server" if args.server else "demo"
    if args.command == "verify":
        verify()
        return
    if not shutil.which("docker"):
        fail("未找到 Docker，请先安装 Docker Desktop 或 Docker Engine 和 Compose 插件。")
    endpoint = os.environ.get("DOCKER_HOST") or docker(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    if not endpoint.startswith(("unix://", "npipe://", "tcp://127.0.0.1:", "tcp://localhost:")):
        fail("单机发行版需要本机 Docker 上下文，请核对当前引擎。")
    if docker("info", "--format", "{{.OSType}}/{{.Architecture}}") not in (
        "linux/x86_64",
        "linux/amd64",
    ):
        fail("本发行包需要 Linux x86-64 容器引擎。其他平台请使用源码构建。")
    if "--env-from-file" not in docker("compose", "run", "--help"):
        fail("当前 Compose 不支持 run --env-from-file，请更新 Docker Compose 插件。")
    manifest = verify(full=False)
    if args.command in ("load", "up", "restore", "backup"):
        load_images(manifest, force=args.command == "load")
    if args.command == "load":
        return
    meta = check_backup(args.backup_dir, manifest) if args.command == "restore" else None
    instance = Instance(args, manifest, meta)
    if args.command == "up":
        instance.up()
        if args.open or len(sys.argv) == 1:
            webbrowser.open(instance.url)
    elif args.command == "stop":
        if args.release_networks:
            instance.compose("down", "-t", "145", show=True)
            print("已回收此实例的容器和网络，命名数据卷已保留。")
        else:
            instance.compose("stop", "-t", "145", show=True)
            print("实例已停止，数据卷已保留。")
    elif args.command == "status":
        instance.compose("ps", "-a", show=True)
        instance.wait(attempts=1)
        instance.summary()
    elif args.command == "backup":
        instance.backup()
    elif args.command == "restore":
        instance.restore(args.backup_dir)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if stream and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        if os.name != "nt":
            os.umask(0o077)
        main()
    except urllib.error.HTTPError as e:
        fail(f"本机接口返回 HTTP {e.code}，请核对服务状态及初始凭据是否已变更。")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        fail(f"无法完成操作（{type(e).__name__}），请检查安装目录、文件权限、磁盘和容器状态。")
