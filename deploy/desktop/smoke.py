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

def test(image, state, keys, second, legacy=False):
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
        if not second:
            cv=api("resumes",{"title":"测试简历"},user)
            job=api("jobs/private",{"title":"Java 工程师","description":"负责 Java 服务开发","skills":["Java"]},user)
            req=dict(resumeId=cv["id"],versionId=cv["current"]["id"],jobId=job["id"],revision=job["revision"])
            report=api("matches",req,user)
            assert 0 <= report["result"]["total_score"] <= 100
            assert api("matches",token=user)["items"][0]["id"] == report["id"]
        if not legacy:
            with urlopen(base+"/tracking") as html:
                assert b'id="app"' in html.read()
            saved=api("matches",token=user)["items"][0]
            if not second or "--upgrade-from" in sys.argv:
                api("jobs/"+saved["job"]["id"]+"/tracking",dict(stage="CONTACTED",versionId=saved["versionId"]),user,"PUT")
            assert api("tracking",token=user)[0]["stage"]=="CONTACTED"
            assert not api("tracking",token=admin)
            print("PASS 匹配计算、报告和投递跟进",flush=True)
        if not legacy:
            public=api("jobs?scope=PUBLIC&size=50",token=user)["items"]
            assert len(public)==10 and all(j.get("bossKey") and "模拟企业" not in j["company"] for j in public)
            print("PASS 岗位库只含 10 条带来源的 BOSS 岗位",flush=True)
        if "--job-source" in sys.argv and not legacy and not second:
            from docx import Document
            from io import BytesIO
            import httpx
            doc=Document()
            for line in ("姓名：合成样本","求职意向：Python 开发","期望城市：上海","专业技能：Python、FastAPI、Vue",
                         "学历：本科","项目经历：课程平台 | 使用 Python 与 FastAPI 开发课程接口。"):
                doc.add_paragraph(line)
            file=BytesIO()
            doc.save(file)
            with httpx.Client(base_url=base+"/api/v1/",trust_env=False,headers={"Authorization":"Bearer "+user}) as client:
                rid=client.post("resumes/upload",files={"file":("sample.docx",file.getvalue())}).raise_for_status().json()["data"]["id"]
            parsed=api("resumes/"+rid+"/parse",token=user,verb="POST")["content"]
            assert "Python" in parsed["basics"]["role"] and "FastAPI" in parsed["skills"]
            saved=api("resumes/"+rid+"/versions",dict(content=parsed,baseRevision=1),user)
            job=next(j for j in public if j["company"]=="彗零信息")
            ranking=api("recommendations",dict(resumeId=rid,versionId=saved["current"]["id"],jobIds=[j["id"] for j in public]),user)
            assert any(r["job"]==job["id"] for r in ranking)
            link="https://www.zhipin.com/job_detail/a92dfcafa1176a760nd-3tS0EFc~.html"
            api("jobs/"+job["id"]+"/tracking",dict(stage="SAVED",sourceUrl=link),user,"PUT")
            assert any(x["sourceUrl"]==link for x in api("tracking",token=user))
            report=api("matches",dict(resumeId=rid,versionId=saved["current"]["id"],jobId=job["id"],revision=1),user)
            assert 0<=report["result"]["total_score"]<=100
            print("PASS 合成 DOCX 上传、解析、保存、公开职位摘要匹配及原链接回读",flush=True)
            api("jobs/"+job["id"]+"/tracking",token=user,verb="DELETE")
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
        legacy = not second and "--upgrade-from" in sys.argv
        root = Path(sys.argv[sys.argv.index("--upgrade-from")+1]).resolve() if legacy else image
        test(root,Path(tmp),keys,second,legacy)
