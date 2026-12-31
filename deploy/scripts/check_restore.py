"""仅对两个名称为 audit 开头的本机发行版演示实例执行只读比对，无需输出原始数据。"""

import argparse
import re
import subprocess
from pathlib import Path

from compose_demo import read_env


def snapshot(root: Path, name: str):
    if not re.fullmatch("audit[a-z0-9-]{0,24}", name):
        raise SystemExit("限 audit 演示实例")
    state = root / "state" / name
    config = read_env(state / "config.env")
    if not (state / "installed").exists() or config["MYSQL_DATABASE"] != "smart_resume_demo":
        raise SystemExit("请指定已完成安装的独立演示实例")

    def sql(query):
        # 不从宿主命令行传入口令。限制到固定的 MySQL 演示库。
        result = subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                str((state / "config.env").resolve()),
                "-f",
                "docker-compose.yml",
                "-p",
                "srpkg-" + name,
                "exec",
                "-T",
                "mysql",
                "sh",
                "-ec",
                'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" --default-character-set=utf8mb4 -Nsr smart_resume_demo',
            ],
            check=False,
            cwd=root,
            input=query.encode(),
            capture_output=True,
        )
        if result.returncode:
            raise SystemExit("无法核对演示实例数据库，请检查服务就绪与当前 Docker 上下文。")
        return result.stdout.decode().splitlines()

    tables = sorted(sql("SHOW TABLES"))
    assert tables and all(re.fullmatch("[a-z_]+", t) for t in tables)
    counts = sql(" UNION ALL ".join(f"SELECT '{t}', COUNT(*) FROM {t}" for t in tables))
    return {
        "表计数": counts,
        "附件摘要": sql(
            "SELECT 'cv' k,id,SHA2(source_file,256) h FROM resumes WHERE source_file IS NOT NULL "
            "UNION ALL SELECT 'avatar',id,SHA2(avatar,256) FROM users WHERE avatar IS NOT NULL "
            "UNION ALL SELECT 'doc',id,SHA2(payload,256) FROM knowledge_documents ORDER BY k,id"
        ),
        "报告摘要": sql(
            "SELECT report_id,SHA2(CAST(result_json AS CHAR),256) FROM agent_runs WHERE report_id IS NOT NULL ORDER BY report_id"
        ),
        "知识索引": sql("SELECT id,revision,index_key FROM knowledge_documents ORDER BY id"),
    }, config


def verify(root, source, target):
    if source == target:
        raise SystemExit("备份源与恢复目标应为不同实例")
    old, first = snapshot(root, source)
    new, second = snapshot(root, target)
    for key in ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "AI_INTERNAL_TOKEN", "JWT_SECRET"):
        assert first[key] != second[key], "恢复实例不应复用服务凭据"
    for key, items in old.items():
        assert items == new[key], key + " 不一致，请确认备份后没有业务写入"
        print("PASS", key, len(items))
    print("PASS 服务凭据已重新生成")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("请使用启用断言的解释器")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("source")
    parser.add_argument("target")
    args = parser.parse_args()
    verify(args.root.resolve(), args.source, args.target)
