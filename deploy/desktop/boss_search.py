"""仅按用户确认的职位词搜索。只透传公开职位字段，禁止转发登录态及联系人。"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def select_jobs(raw):
    data = json.loads(raw)
    if isinstance(data, dict) and "ok" in data:
        if data["ok"] is not True or str(data.get("schema_version")) != "1":
            raise ValueError()
        data = data.get("data")
    rows = data.get("jobList") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise ValueError()
    result = []
    for row in rows[:50]:
        if not isinstance(row, dict):
            continue
        def field(key, limit=128):
            val = row.get(key)
            return val.strip()[:limit] if isinstance(val, str) else ""
        key = field("encryptJobId", 256) or field("encryptId", 256)
        if not re.fullmatch(r"[A-Za-z0-9_~-]{1,128}", key) or not field("jobName"):
            continue
        tags = row.get("skills")
        skills = [v[:50] for v in tags if isinstance(v, str)][:20] if isinstance(tags, list) else []
        result.append(dict(key=key, title=field("jobName"), company=field("brandName"),
                           city=field("cityName",64), salary=field("salaryDesc",48),
                           description=field("postDescription",4000) or field("jobDesc",4000),
                           skills=skills))
    if rows and not result:
        raise ValueError()
    return result


def search(exe, query):
    if not re.fullmatch(r"[\w\u4e00-\u9fff][\w .+#/\-]{0,39}", query) or re.search(r"\d{6}", query):
        raise ValueError()
    raw = subprocess.run([str(exe), "search", query, "--json"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=25).stdout
    return select_jobs(raw)


if __name__ == "__main__":
    try:
        exe = Path(os.environ["SMARTRESUME_BOSS_EXE"])
        if not exe.is_absolute() or exe.name.lower() != "boss.exe" or not exe.is_file():
            raise ValueError()
        print(json.dumps({"jobs": search(exe, sys.argv[1])}, ensure_ascii=True))
    except (KeyError, IndexError, OSError, ValueError, subprocess.SubprocessError):
        print('{"failed":true}')
