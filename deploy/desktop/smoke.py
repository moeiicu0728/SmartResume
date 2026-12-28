"""验证已解包的桌面运行目录，使用独立临时状态，不读取用户的配置或模型密钥。"""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

image = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import dev

def test(image, state, keys, second):
    env = {key: os.environ[key] for key in ("SystemRoot","TEMP","TMP","USERPROFILE","APPDATA")}
    env.update(LOCALAPPDATA=str(state),PATH=str(Path(env["SystemRoot"])/"System32"))
    p = subprocess.Popen([image/"python/python.exe","-I","-B","-X","utf8","desktop.py"],
        cwd=image, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
    try:
        print(",".join(keys), file=p.stdin, flush=True)
        for line in p.stdout:
            print(line.strip(),flush=True)
            if line.startswith("READY "):
                port = line.split()[1]
                break
        else:
            raise RuntimeError("桌面服务未启动")
        dev.smoke({"WEB_PORT":port}, True)
        base = "http://127.0.0.1:"+port
        def api(path, body=None, token="", verb=None, status=200):
            req = Request(base+"/api/v1/"+path, json.dumps(body).encode() if body else None,
                {"Content-Type":"application/json","Authorization":"Bearer "+token} if token else {"Content-Type":"application/json"},method=verb)
            try:
                result = urlopen(req,timeout=40)
            except HTTPError as e:
                result = e
            assert result.status == status, (path, result.status)
            return json.load(result)["data"]
        with urlopen(base+"/dashboard") as html:
            assert b'id="app"' in html.read()
        who = {"email":"desktop-test@example.invalid","password":keys[1]}
        if not second:
            api("auth/register",{**who,"displayName":"桌面验收"})
        user = api("auth/login",who)["accessToken"]
        admin = api("auth/login",{"email":"admin@demo.invalid","password":keys[5]})["accessToken"]
        assert len(api("admin/knowledge",token=admin)["items"])>=10
        path="me/chat-model"
        if not second:
            reply = api(path,dict(model="sample",provider="DEEPSEEK",apiKey=keys[0],authorized=True),user,"PUT")
            assert reply["configured"] and keys[0] not in str(reply)
        assert api(path,token=user)["model"]=="sample"
        assert not api(path,token=admin)["configured"]
        if second:
            assert not api(path,token=user,verb="DELETE")["configured"]
        print("PASS 账号隔离、API 配置、路由与知识库", flush=True)
        if "--hold" in sys.argv and not second:
            while not (state/"continue").exists():
                time.sleep(1)
    finally:
        if p.poll() is None:
            p.stdin.close()
        assert p.wait(100)==0
        print("PASS 桌面服务已退出", flush=True)

with tempfile.TemporaryDirectory(prefix="智历 验收 ") as tmp:
    keys = [secrets.token_hex(24) for _ in range(6)]
    print("临时目录",tmp,flush=True)
    for second in (False,True):
        test(image,Path(tmp),keys,second)
