"""仅向项目本机 MySQL 演示库写入体验账号与岗位，不覆盖已有账号口令。"""
import secrets
import subprocess
import sys
from pathlib import Path
from dev import ROOT, settings, run

def main():
    cfg = settings()
    if (cfg["DB_HOST"], cfg["DB_PORT"], cfg["MYSQL_DATABASE"]) != ("127.0.0.1", "13306", "smart_resume"):
        sys.exit("仅支持本机独立演示实例")
    subprocess.run([sys.executable, str(Path(__file__).with_name("local_mysql.py")), "migrate", *sys.argv[1:]], check=True)
    credentials = ROOT / ".local/demo.env"
    if not credentials.exists():
        with credentials.open("x", encoding="utf-8") as out:
            for role in ("USER", "ADMIN"):
                out.write(f"DEMO_{role}_PASSWORD={secrets.token_urlsafe(18)}\n")
        credentials.chmod(0o600)
    cfg.update(line.split("=",1) for line in credentials.read_text("utf-8").splitlines())
    print("演示账号 user@demo.invalid、admin@demo.invalid，初始口令保存在 .local/demo.env")
    run("backend", ["java", "-Dfile.encoding=UTF-8", "-jar", "target/smart-resume.jar",
                    "--spring.profiles.active=local-seed", "--server.port=0", "--server.address=127.0.0.1"],
        cfg, ["DB_HOST", "DB_PORT", "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD",
              "AI_INTERNAL_TOKEN", "JWT_SECRET", "DEMO_USER_PASSWORD", "DEMO_ADMIN_PASSWORD"])

if __name__ == "__main__":
    main()
