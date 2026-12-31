"""离线迁移。只生成 SQL，在新库建表并从只读的 V4 库复制，不原地删改。"""
import argparse
import re
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "database"


def render(source: str, target: str) -> str:
    if source == target or not all(re.fullmatch(r"[a-z][a-z0-9_]{1,30}", n) for n in (source, target)):
        raise ValueError("请使用不同的源库和新库名称")
    schema, seed = (DB / "005_core.sql").read_text("utf8").split("START TRANSACTION;")
    assert "INSERT INTO schema_versions" in seed
    copy = (DB / "upgrade/004_to_005.sql").read_text("utf8")
    return (f"CREATE DATABASE `{target}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
            f"USE `{target}`;\n" + schema + copy.replace("V4_SOURCE.", f"`{source}`."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sql = render(args.source, args.target)
    with args.output.open("x", encoding="utf8") as out:
        out.write(sql)
