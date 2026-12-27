"""仅向本机开发服务追加示例，通过正常登录和管理接口发布。"""
from contextlib import closing
import httpx
from dev import ROOT, settings

NOTE = "智历原创 · 仅限本地教学与演示"


def local_client(role="admin"):
    config = settings()
    env = dict(line.split("=", 1) for line in (ROOT / ".local/demo.env").read_text().splitlines() if "=" in line)
    client = httpx.Client(base_url="http://127.0.0.1:" + config["SERVER_PORT"] + "/api/v1/",
                          timeout=50, trust_env=False)
    login = client.post("auth/login", json={"email": role + "@demo.invalid",
                        "password": env["DEMO_" + role.upper() + "_PASSWORD"]})
    client.headers["Authorization"] = "Bearer " + login.raise_for_status().json()["data"]["accessToken"]
    return client


def seed(client):
    path = "admin/knowledge"
    listing = client.get(path).raise_for_status().json()["data"]
    for category in listing["categories"]:
        file = ROOT / "knowledge/examples" / (category + ".md")
        if any(r["title"] == file.name and r["licenseNote"] == NOTE for r in listing["items"]):
            print("跳过", file.name)
            continue
        response = client.post(path, data={"licenseNote": NOTE, "category": category, "approved": "true"},
                               files={"file": (file.name, file.read_bytes(), "text/markdown")})
        response.raise_for_status()
        print("已发布", file.name, response.json()["data"]["revision"], flush=True)


if __name__ == "__main__":
    with closing(local_client()) as session:
        seed(session)
