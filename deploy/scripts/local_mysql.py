"""Windows 本机专用 MySQL 8.0 开发实例。只操作仓库 .local/mysql8 下的数据。"""

import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from dev import ROOT, settings



def fail(message):
    sys.exit(message)


def main(argv=None, *, desktop=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status", "test", "migrate"])
    parser.add_argument(
        "--bin", type=Path, help="MySQL 8.0 的 bin 目录，已加入 PATH 可省略"
    )
    args = parser.parse_args(argv)
    if os.name != "nt":
        fail("该辅助脚本适用于 Windows，其他平台请使用开发 Compose 配置。")
    if desktop:
        root, cfg = desktop
        if cfg["MYSQL_DATABASE"] != "smart_resume_desktop":
            fail("仅允许桌面专用实例")
    else:
        root, cfg = ROOT, settings()
    HOME = root / ".local" / "mysql8"
    DATA = HOME / "data"
    PID = HOME / (f"mysql-{os.getpid()}.pid" if desktop else "mysql.pid")
    port = int(cfg["DB_PORT"])
    if cfg.get("DB_HOST") != "127.0.0.1" or port == 3306:
        fail("独立实例仅允许 127.0.0.1 且不得使用 3306。")
    database, user = cfg.get("MYSQL_DATABASE", ""), cfg.get("MYSQL_USER", "")
    root_pwd, app_pwd = (
        cfg.get("MYSQL_ROOT_PASSWORD", ""),
        cfg.get("MYSQL_PASSWORD", ""),
    )
    if (
        not all(re.fullmatch(r"[a-z][a-z0-9_]{1,30}", v) for v in (database, user))
        or user == "root"
    ):
        fail("数据库和普通账号请使用 .env.example 中的格式。")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{43,128}", v) for v in (root_pwd, app_pwd)):
        fail("本地独立实例要求使用 dev.py init 生成的强凭据格式。")
    if root_pwd == app_pwd:
        fail("管理员和业务账号必须使用不同凭据。")
    for path in (HOME, DATA, PID):
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            fail("数据目录或 PID 文件位置不安全。")
    path = args.bin or Path(shutil.which("mysqld.exe") or ".").parent
    server, client = (path / "mysqld.exe").resolve(), (path / "mysql.exe").resolve()
    if not server.is_file() or not client.is_file():
        fail("请用 --bin 指定 MySQL 8.0 的 bin 目录。")
    version = subprocess.check_output([server, "--no-defaults", "--version"])
    if b"8.0." not in version:
        fail("仅支持 MySQL 8.0。")
    cli = [
        client,
        "--no-defaults",
        "--protocol=TCP",
        "--host=127.0.0.1",
        f"--port={port}",
        "--connect-timeout=2",
        "--default-character-set=utf8mb4",
        "--user=root",
        "-Ns",
    ]

    def query(sql, db=False):
        command = cli + ([database] if db else [])
        result = subprocess.run(
            command,
            check=False,
            input=sql.encode(),
            capture_output=True,
            env={**os.environ, "MYSQL_PWD": root_pwd},
            timeout=180 if desktop else 25,
        )
        if result.returncode:
            raise RuntimeError("数据库请求失败，请检查实例日志和 .env。")
        return result.stdout.decode("utf-8").strip()

    def verify():
        # 先核对服务器返回的实际数据路径，再进行任何建表或关闭操作。
        raw = bytes.fromhex(query("SELECT HEX(@@datadir);"))
        for codec in ("utf-8", "mbcs"):
            try:
                if Path(raw.decode(codec)).resolve() == DATA.resolve():
                    return
            except (UnicodeDecodeError, OSError, ValueError):
                continue
        fail("目标数据目录与独立实例不符，停止操作。")

    def status():
        verify()
        if query("SELECT 1 FROM schema_versions WHERE version IN (1,5) LIMIT 1;", True) != "1":
            fail("缺少 schema_versions 基线记录。")
        tables = query(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE();",
            True,
        )
        print(f"MySQL 8.0 可用，127.0.0.1:{port}，{database}，表数量 {tables}")

    if args.action != "start":
        if not PID.is_file():
            fail("未发现本项目独立实例的 PID 文件。")
        if args.action == "migrate":
            status()
            version = query("SELECT MAX(version) FROM schema_versions", True)
            if version == "4" and desktop:
                # 桌面版保留原库，另建副本。重复启动只读取已完成迁移的副本。
                from upgrade_core import render
                target = "smart_resume_desktop_v5"
                exists = query(f"SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='{target}'")
                if exists == "0":
                    query(render(database,target))
                if query(f"SELECT MAX(version) FROM {target}.schema_versions") != "5":
                    fail("桌面升级未完成，旧库已保留。请检查新库。")
                escaped = target.replace("_", r"\_")
                query(f"GRANT SELECT,INSERT,UPDATE,DELETE ON `{escaped}`.* TO '{user}'@'localhost'")
                return target
            if version != "5":
                fail("当前为旧版数据库，请先按 docs/数据库设计.md 将旧库复制至新的 V5 库。未改动旧库。")
            status()
            return
        if args.action == "status":
            status()
            return
        if args.action == "test":
            status()
            if query("SELECT COUNT(*) FROM users;", True) != "0":
                fail("约束测试只用于无业务用户的独立测试库。")
            sql = (ROOT / "database/tests/constraints.sql").read_text("utf-8")
            result = query(sql, True)
            if result.split() != ["9", "PASS"]:
                fail("约束检查未通过。")
            if query("SELECT COUNT(*) FROM users;", True) != "0":
                fail("约束测试数据未正确回滚。")
            print("PASS 已拒绝 9 次非法写入，测试用户已回滚。")
            return
        verify()
        query("SHUTDOWN;")
        for _ in range(100):
            if not PID.exists():
                print("本项目独立 MySQL 实例已关闭，数据保留。")
                return
            time.sleep(0.2)
        fail("关闭指令已发送，请检查实例日志。")

    if PID.is_file():
        fail("已存在本项目实例的 PID 文件，请先检查 status 和实例日志。")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            fail("端口已被占用，未启动或修改任何实例。")
    HOME.mkdir(parents=True, exist_ok=True)
    first = not DATA.exists()
    common = [
        server,
        "--no-defaults",
        "--console",
        f"--datadir={DATA.as_posix()}",
        f"--basedir={server.parent.parent.as_posix()}",
        "--mysqlx=0",
        "--no-monitor",
    ]
    options = [
        f"--port={port}",
        "--bind-address=127.0.0.1",
        "--secure-file-priv=NULL",
        "--default-time-zone=+00:00",
        f"--pid-file={PID.as_posix()}",
    ]
    init = None
    process = None
    try:
        with (HOME / "mysql.log").open("ab") as log:
            if first:
                subprocess.run(
                    [*common, "--initialize-insecure"],
                    stdout=log,
                    stderr=log,
                    check=True,
                )
                # 凭据只写入第一次启动读取的临时文件，不放进命令行和 SQL 仓库。
                with tempfile.NamedTemporaryFile(
                    dir=HOME, mode="w", delete=False, encoding="ascii"
                ) as f:
                    init = Path(f.name)
                    f.write(
                        f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{root_pwd}';\n"
                    )
                    f.write(
                        f"CREATE DATABASE {database} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
                    )
                    f.write(
                        f"CREATE USER '{user}'@'localhost' IDENTIFIED BY '{app_pwd}';\n"
                    )
                    f.write(
                        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {database}.* TO '{user}'@'localhost';\n"
                    )
                options.append(f"--init-file={init.as_posix()}")
            elif not (DATA / "mysql").is_dir():
                fail(
                    "检测到未完成的数据目录，请检查 .local/mysql8/mysql.log，未覆盖原数据。"
                )
            process = subprocess.Popen(
                [*common, *options],
                stdout=log,
                stderr=log,
                stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        for _ in range(100):
            if process.poll() is not None:
                fail("MySQL 启动失败，请查看 .local/mysql8/mysql.log。")
            # Windows 的 mysqld 可能派生工作进程，PID 只表示启动进度。
            # 实例身份依靠 root 认证以及 @@datadir 的精确比对。
            if PID.is_file():
                try:
                    verify()
                    break
                except RuntimeError:
                    pass
            time.sleep(0.2)
        else:
            fail("未能确认独立实例启动，请查看 .local/mysql8/mysql.log。")
        if first:
            query((ROOT / "database/005_core.sql").read_text("utf-8"), True)
        status()
    except BaseException:
        if process and process.poll() is None:
            process.terminate()
            process.wait(10)
        raise
    finally:
        if init:
            init.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        fail(str(exc))
