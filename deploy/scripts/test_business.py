"""在项目独立 MySQL 实例内临时创建随机库，运行 Maven 集成测试后仅清理本次创建的库。"""
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from dev import ROOT, settings
from upgrade_core import render

def main(build_dir=None):
    cfg = settings()
    if cfg["DB_HOST"] != "127.0.0.1" or cfg["DB_PORT"] != "13306":
        sys.exit("只允许项目本机实例")
    client = Path(sys.argv[1]) / "mysql.exe" if len(sys.argv)>1 else "mysql"
    def sql(statement):
        return subprocess.check_output([client, "--no-defaults","--protocol=TCP","-h127.0.0.1","-P13306","-uroot",
            "--default-character-set=utf8mb4","-Nsr"],input=statement.encode(),
            env={**os.environ,"MYSQL_PWD":cfg["MYSQL_ROOT_PASSWORD"]}).decode().strip()
    if Path(sql("SELECT @@datadir")).resolve() != (ROOT/".local/mysql8/data").resolve():
        sys.exit("实例不匹配")
    name = "sr_it_"+secrets.token_hex(6)
    user = cfg["MYSQL_USER"]
    assert re.fullmatch("[a-z][a-z0-9_]{1,30}",user)
    sql(f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    try:
        sql(f"GRANT SELECT,INSERT,UPDATE,DELETE ON `{name.replace('_',chr(92)+'_')}`.* TO '{user}'@'localhost'")
        for file in ("005_core.sql", "tests/constraints.sql"):
            sql(f"USE {name};\n"+(ROOT/"database"/file).read_text("utf-8"))
        assert sql(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{name}'")=="12"
        print("PASS V5 空库 12 张表、9 项约束",flush=True)
        legacy="sr_old_"+secrets.token_hex(6)
        new="sr_new_"+secrets.token_hex(6)
        sql(f"CREATE DATABASE {legacy} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        try:
            for file in ("001_init.sql","002_business.sql","003_knowledge.sql","004_personal_models.sql","tests/legacy_fixture.sql"):
                sql(f"USE {legacy};\n"+(ROOT/"database"/file).read_text("utf-8"))
            sql(render(legacy,new))
            try:
                assert sql(f"""USE {new};
                    SELECT (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE())=12
                      AND (SELECT HEX(encrypted_key)='01020304' AND memory_enabled FROM users)
                      AND (SELECT primary_flag AND sha256=SHA2(source_file,256) FROM resumes)
                      AND (SELECT JSON_LENGTH(aliases)=2 FROM skills)
                      AND (SELECT JSON_LENGTH(required_ids)=1 FROM jobs)
                      AND (SELECT favorite AND stage IS NULL FROM job_tracker)
                      AND (SELECT question='问题' AND answer='回答' AND JSON_LENGTH(events)=1 FROM agent_runs WHERE id=1)
                      AND (SELECT report_id=1 AND total_score=50 FROM agent_runs WHERE id=2)
                      AND (SELECT COUNT(*) FROM activity_logs)=2
                      AND (SELECT COUNT(*) FROM activity_logs l JOIN config_versions c ON c.id=l.prompt_id WHERE c.kind='PROMPT')=1
                      AND (SELECT content_hash=SHA2(payload,256) AND JSON_LENGTH(chunks)=1 FROM knowledge_documents)
                      AND (SELECT MAX(version) FROM {legacy}.schema_versions)=4;""")=="1"
                print("PASS V4 合成数据复制至独立 V5，源库仍为 V4",flush=True)
            finally:
                sql(f"DROP DATABASE {new}")
        finally:
            sql(f"DROP DATABASE {legacy}")
        if "--schema-only" in sys.argv:
            return
        env = {**os.environ,**{k:cfg[k] for k in ("MYSQL_USER","MYSQL_PASSWORD","DB_HOST","DB_PORT")}}
        env.update(MYSQL_DATABASE=name,SR_TEST_DB=name,JWT_SECRET=secrets.token_urlsafe(48),AI_INTERNAL_TOKEN=secrets.token_urlsafe(48))
        subprocess.run([shutil.which("mvn"),"-B","-ntp","clean","verify"],cwd=build_dir or ROOT/"backend",env=env,check=True)
    finally:
        sql(f"REVOKE SELECT,INSERT,UPDATE,DELETE ON `{name.replace('_',chr(92)+'_')}`.* FROM '{user}'@'localhost'; DROP DATABASE {name};")

if __name__ == "__main__":
    main()
