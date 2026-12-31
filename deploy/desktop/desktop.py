"""Windows 桌面专用进程管理。由窗口通过匿名管道传入随机凭据，关闭窗口即停止子进程。"""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "deploy/scripts")]
import httpx
import local_mysql
import seed_knowledge

STATE = Path(os.environ["LOCALAPPDATA"]) / "SmartResumeDesktop"
JAVA = ROOT / "java/bin/java.exe"
LOOP = "127.0.0.1"


def ports():
    sockets = [socket.socket() for _ in range(3)]
    try:
        for s in sockets:
            s.bind((LOOP, 0))
        return [str(s.getsockname()[1]) for s in sockets]
    finally:
        for s in sockets:
            s.close()


def show(text):
    print(text, flush=True)


def run():
    STATE.mkdir(parents=True, exist_ok=True)
    keys = sys.stdin.readline().strip().split(",")
    if len(keys) != 6 or not all(len(k) >= 24 for k in keys):
        raise ValueError()
    db, ai, web = ports()
    base = f"http://{LOOP}:{web}"
    cfg = dict(DB_HOST=LOOP, DB_PORT=db, MYSQL_DATABASE="smart_resume_desktop",
               MYSQL_USER="srdesk", MYSQL_PASSWORD=keys[0], MYSQL_ROOT_PASSWORD=keys[1])
    env = dict(os.environ, AI_INTERNAL_TOKEN=keys[2])
    business = dict(env, **{k:v for k,v in cfg.items() if k != "MYSQL_ROOT_PASSWORD"},
                    JWT_SECRET=keys[3], MODEL_VAULT_SECRET=keys[4], AI_BASE_URL=f"http://{LOOP}:{ai}",
                    SERVER_ADDRESS=LOOP, SERVER_PORT=web)
    children = []

    def launch(command, settings):
        child = subprocess.Popen(command, cwd=ROOT, env=settings, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        children.append(child)
        return child

    def mysql(action):
        return local_mysql.main([action, "--bin", str(ROOT / "mysql/bin")], desktop=(STATE, cfg))

    show("正在载入本地 AI 服务…")
    started = False
    try:
        launch([sys.executable, "-I", "-B", "-c",
                "import sys;sys.path.insert(0,sys.argv[1]);import uvicorn;"
                "uvicorn.run('app.main:create_app',factory=True,host='127.0.0.1',"
                "port=int(sys.argv[2]),access_log=False)",str(ROOT),ai],
               dict(env, RAG_MODEL_DIR=str(ROOT/"model"), CHROMA_DIR=str(STATE/"chroma"),
                    AGENT_MODE="real", ANONYMIZED_TELEMETRY="False"))
        show("正在启动本机数据库，首次使用需要初始化…")
        mysql("start")
        started = True
        business["MYSQL_DATABASE"] = mysql("migrate") or cfg["MYSQL_DATABASE"]
        java = [JAVA, "-Dfile.encoding=UTF-8", "-XX:TieredStopAtLevel=1", "-Xmx512m",
                "-jar", ROOT/"smart-resume.jar"]
        flag = STATE / "initialized-v1"
        if not flag.exists():
            show("正在准备岗位索引…")
            import secrets
            proc = launch([*java, "--spring.profiles.active=local-seed", "--server.port=0"],
                          dict(business, DEMO_ADMIN_PASSWORD=keys[5], DEMO_USER_PASSWORD=secrets.token_hex(20)))
            if proc.wait(90) != 0:
                raise RuntimeError("seed")
            children.remove(proc)
        show("正在连接工作台…")
        launch([*java, "--spring.profiles.active=desktop",
                "--spring.web.resources.static-locations=file:./web/"], business)
        with httpx.Client(base_url=base + "/api/v1/", trust_env=False, timeout=50) as client:
            for _ in range(200):
                if any(p.poll() is not None for p in children):
                    raise RuntimeError("service")
                try:
                    if client.get("health/ready",timeout=3).is_success:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.4)
            else:
                raise TimeoutError()
            if 'id="app"' not in client.get(base+"/").raise_for_status().text:
                raise RuntimeError("web")
            if not flag.exists():
                show("正在建立本地知识索引…")
                login = client.post("auth/login", json={"email":"admin@demo.invalid","password":keys[5]})
                client.headers["Authorization"] = "Bearer "+login.raise_for_status().json()["data"]["accessToken"]
                seed_knowledge.seed(client)
                flag.touch()
        show("READY "+web)
        sys.stdin.readline()
    finally:
        for p in reversed(children):
            if p.poll() is None:
                p.terminate()
                p.wait(10)
        if started:
            mysql("stop")


if __name__ == "__main__":
    try:
        run()
    except (Exception,SystemExit) as e:
        show("FAIL "+type(e).__name__)
        sys.exit(1)
