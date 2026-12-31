"""只复制运行必需文件，不遍历开发数据目录。"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / ".local/desk"
DEST = BUILD / "image"
MYSQL = Path(sys.argv[1]).resolve()
PY = Path(subprocess.check_output(["uv","python","find","3.11"],text=True).strip()).parent


def copy(src, dst=None):
    src = Path(src)
    target = DEST / (dst or src.name)
    target.parent.mkdir(exist_ok=True, parents=True)
    if src.is_dir():
        shutil.copytree(src,target,ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "*.pyo", ".env", "*.log", ".git", "site-packages",
            "idlelib", "ensurepip", "tkinter", "turtledemo", "test", "tests",
            "pytest", "_pytest", "ruff", "*.pth", "*.pdb", "direct_url.json"))
    else:
        shutil.copyfile(src,target)


if DEST.exists():
    sys.exit("请使用干净的 .local/desk/image 构建目录")
if hashlib.sha256((BUILD/"wv.zip").read_bytes()).hexdigest() != "ef128016dd1e51c59178c827ed5b8aa3322c57afa8675d930f8109505542ad74":
    sys.exit("WebView2 SDK 校验失败")
for name in ("Lib","DLLs","python.exe","python3.dll","python311.dll","LICENSE.txt",
             "vcruntime140.dll","vcruntime140_1.dll"):
    copy(PY/name, "python/"+name)
copy(ROOT/"ai-service/.venv/Lib/site-packages","python/Lib/site-packages")
copy(BUILD/"jre","java")
for name in ("LICENSE","README","share","lib/private","lib/plugin/component_reference_cache.dll","bin/mysql.exe","bin/mysqld.exe"):
    copy(MYSQL/name,"mysql/"+name)
for dll in (MYSQL/"bin").glob("*.dll"):
    if "debug" not in dll.name and not dll.name.startswith("mysqlrouter"):
        copy(dll,"mysql/bin/"+dll.name)
for entry in (BUILD/"jre/bin").glob("*140*.dll"):
    copy(entry,"mysql/bin/"+entry.name)
    copy(entry,"python/"+entry.name)
for file in ("model_quantized.onnx","tokenizer.json"):
    copy(ROOT/".local/bge-small-zh"/file,"model/"+file)
for dll in ("Core","WinForms"):
    copy(BUILD/f"wv/lib/net462/Microsoft.Web.WebView2.{dll}.dll")
copy(BUILD/"wv/runtimes/win-x64/native/WebView2Loader.dll")
for item in ("LICENSE.txt","NOTICE.txt"):
    copy(BUILD/"wv"/item,"licenses/webview2/"+item)
copy(ROOT/"docs/第三方组件.md","licenses/components.md")
copy(BUILD/"backend/target/smart-resume.jar")
copy(BUILD/"frontend/dist","web")
copy(ROOT/"knowledge/examples","knowledge/examples")
copy(ROOT/"ai-service/app")
for sql in ("005_core.sql","upgrade/004_to_005.sql"):
    copy(ROOT/"database"/sql,"database/"+sql)
for script in ("local_mysql","dev","seed_knowledge","upgrade_core"):
    copy(ROOT/f"deploy/scripts/{script}.py",f"deploy/scripts/{script}.py")
copy(ROOT/"deploy/desktop/desktop.py")
copy(ROOT/"deploy/desktop/boss_follow.py")
copy(ROOT/"deploy/desktop/boss_search.py")
print("桌面运行目录已就绪",flush=True)
