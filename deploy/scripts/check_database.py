"""在专用演示容器内验证约束、升级和备份还原。只清理本次成功创建的随机库。"""

import argparse
import re
import secrets
import subprocess
from contextlib import contextmanager

from compose_demo import Demo, read_env
from dev import ROOT

DB = ROOT / "database"


def check(project):
    prefix = [*project.command, "exec", "-T", "mysql", "sh", "-ec"]
    schema = "smart_resume_demo"

    def sql(text, db=""):
        if db:
            assert re.fullmatch(r"srcheck[0-9a-f]{12}|smart_resume_demo", db)
        command = (
            'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --default-character-set=utf8mb4 -uroot -Nsr '
            + db
        )
        return (
            subprocess.check_output(
                [*prefix, command],
                cwd=ROOT,
                env=project.env,
                input=text if isinstance(text, bytes) else text.encode(),
            )
            .decode("utf-8")
            .strip()
        )

    @contextmanager
    def isolated():
        name = "srcheck" + secrets.token_hex(6)
        sql(f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;")
        try:
            yield name
        finally:
            sql(f"DROP DATABASE {name};")

    assert sql("SELECT VERSION()").startswith("8.")
    assert (
        sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()", schema)
        == "12"
    )
    with isolated() as name:
        sql((DB / "001_init.sql").read_bytes(), name)
        sql(
            """INSERT INTO knowledge_documents(title,source_uri,license_note,storage_key,content_hash)
            VALUES('合成条目','test:fixed','验收','temporary',REPEAT('a',64));""",
            name,
        )
        sql((DB / "002_business.sql").read_bytes(), name)
        sql((DB / "003_knowledge.sql").read_bytes(), name)
        sql((DB / "004_personal_models.sql").read_bytes(), name)
        assert (
            sql("SELECT GROUP_CONCAT(version ORDER BY version) FROM schema_versions", name)
            == "1,2,3,4"
        )
        assert (
            sql("SELECT title,category FROM knowledge_documents", name) == "合成条目\t简历写作规范"
        )
        sql((DB / "repair/003_charset.sql").read_bytes(), name)
        print("PASS V1→V2→V3→V4，中文默认值", flush=True)
    with isolated() as name:
        sql((DB / "005_core.sql").read_bytes(), name)
        assert sql((DB / "tests/constraints.sql").read_bytes(), name) == "9\tPASS"
        print("PASS V5 空库与 9 项约束", flush=True)
        user = read_env(project.config)["MYSQL_USER"]
        assert re.fullmatch("[a-z][a-z0-9_]{0,31}", user)
        grants = sql(f"SHOW GRANTS FOR '{user}'@'%'")
        assert "GRANT SELECT, INSERT, UPDATE, DELETE" in grants and "ALL PRIVILEGES" not in grants
        sql(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {name}.* TO '{user}'@'%'")
        try:
            args = [
                *project.command,
                "run",
                "--rm",
                "--no-deps",
                "-e",
                "MYSQL_DATABASE=" + name,
                "-e",
                "BOOTSTRAP_ADMIN_EMAIL",
                "-e",
                "BOOTSTRAP_ADMIN_PASSWORD",
                "backend",
                "--spring.profiles.active=bootstrap-admin",
                "--server.port=0",
                "--server.address=127.0.0.1",
            ]
            env = {
                **project.env,
                "BOOTSTRAP_ADMIN_EMAIL": "first@example.invalid",
                "BOOTSTRAP_ADMIN_PASSWORD": secrets.token_urlsafe(25),
            }

            def bootstrap():
                return subprocess.run(
                    args, cwd=ROOT, env=env, capture_output=True, check=False, timeout=120
                )

            first = bootstrap()
            assert (
                first.returncode == 0
                and sql("SELECT COUNT(*) FROM users WHERE role='ADMIN'", name) == "1"
            )
            again = bootstrap()
            assert again.returncode != 0 and "已有管理员".encode() in again.stdout + again.stderr
            assert (
                sql("SELECT COUNT(*) FROM activity_logs WHERE kind='ADMIN' AND operation='BOOTSTRAP'", name) == "1"
            )
            print("PASS 最小化数据库权限、首次管理员引导、拒绝重复引导", flush=True)
        finally:
            sql(f"REVOKE SELECT, INSERT, UPDATE, DELETE ON {name}.* FROM '{user}'@'%'")
    with isolated() as copy:
        dump = subprocess.check_output(
            [
                *prefix,
                (
                    'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot '
                    "--default-character-set=utf8mb4 --single-transaction --hex-blob --no-tablespaces "
                    "--set-gtid-purged=OFF --skip-add-drop-table smart_resume_demo"
                ),
            ],
            cwd=ROOT,
            env=project.env,
        )
        sql(dump, copy)
        tables = sql("SHOW TABLES", schema).splitlines()
        assert all(re.fullmatch("[a-z_]+", t) for t in tables)
        counts = " UNION ALL ".join(f"SELECT '{t}',COUNT(*) FROM {t}" for t in tables)
        assert sql(counts, schema) == sql(counts, copy)
        verify = ("SELECT 'cv' k,id,SHA2(source_file,256) h FROM resumes WHERE source_file IS NOT NULL "
            "UNION ALL SELECT 'avatar',id,SHA2(avatar,256) FROM users WHERE avatar IS NOT NULL "
            "UNION ALL SELECT 'doc',id,SHA2(payload,256) FROM knowledge_documents ORDER BY k,id")
        assert sql(verify, schema) == sql(verify, copy)
        print(f"PASS 逻辑备份恢复到独立库，{len(tables)} 张表计数与私有附件摘要一致", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("验收需要开启断言")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="demo-stack")
    check(Demo(parser.parse_args().name))
