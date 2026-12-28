"""生成源码 ZIP 与包含四个镜像、本地向量模型、示例材料的单机交付 ZIP。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from dev import ROOT, SECRET_KEYS
from fetch_embedding import FILES

RUNTIME = ROOT / "deploy/runtime"
CACHE = ROOT / ".local/release-build"
OUTPUT = ROOT / "output/releases"
SERVICES = ("mysql", "ai-service", "backend", "frontend")
SKIP = {
    ".git",
    ".local",
    ".venv",
    "__pycache__",
    "node_modules",
    "target",
    "dist",
    "dist-mock",
    "output",
    "chroma",
    "uploads",
    "coverage",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
}
FOLDERS = {"frontend", "backend", "ai-service", "docs", "deploy", "knowledge", "database"}
ROOT_FILES = {
    ".env.example",
    ".dockerignore",
    ".gitignore",
    ".gitattributes",
    "AGENTS.md",
    "README.md",
    "TASKS.md",
    "docker-compose.yml",
}
EXTENSIONS = {
    ".vue",
    ".cs",
    ".nsi",
    ".ps1",
    ".ts",
    ".js",
    ".mjs",
    ".py",
    ".java",
    ".md",
    ".txt",
    ".xml",
    ".toml",
    ".lock",
    ".json",
    ".yml",
    ".sql",
    ".css",
    ".html",
    ".png",
    ".webp",
    ".svg",
    ".conf",
    ".inc",
    ".cmd",
    ".sh",
    ".example",
}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(2**20), b""):
            h.update(data)
    return h.hexdigest()


def sources():
    """发布白名单与负面检查并用。禁止把工作目录或缓存直接打包。"""
    files = {name: ROOT / name for name in ROOT_FILES}
    for name in FOLDERS:
        for folder, dirs, names in os.walk(ROOT / name):
            dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
            for file in names:
                path = Path(folder) / file
                if file in ("Dockerfile", ".dockerignore", ".python-version") or (
                    not file.startswith(".") and path.suffix in EXTENSIONS
                ):
                    files[path.relative_to(ROOT).as_posix()] = path
    for rel, path in files.items():
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise SystemExit(f"源文件无效 {rel}")
        if path.suffix not in {".png", ".webp"}:
            raw = path.read_bytes()
            if re.search(
                rb"sk-[A-Za-z0-9_-]{24,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{16,}\.eyJ",
                raw,
            ):
                raise SystemExit(f"发现疑似凭据，停止打包 {rel}")
    return dict(sorted(files.items()))


def fingerprint(files):
    # 与三个镜像 COPY 的源码范围保持同步。文档和 QA 调整不需要重新导出大镜像。
    inputs = {
        k: sha(p)
        for k, p in files.items()
        if k.startswith(
            (
                "frontend/src/",
                "frontend/public/",
                "frontend/package",
                "frontend/index.html",
                "frontend/vite.config",
                "frontend/tsconfig",
                "frontend/Dockerfile",
                "backend/",
                "ai-service/app/",
                "ai-service/Dockerfile",
                "ai-service/pyproject.toml",
                "ai-service/uv.lock",
                "ai-service/.dockerignore",
                "deploy/nginx/default.conf",
                ".dockerignore",
                "docker-compose.yml",
            )
        )
    }
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def docker(*args):
    return subprocess.check_output(["docker", *args], cwd=ROOT, text=True, encoding="utf8").strip()


def image_metadata(ref):
    value = docker("image", "inspect", ref, "--format", "{{.Os}}/{{.Architecture}} {{.Id}}")
    platform, identifier = value.split()
    if platform != "linux/amd64":
        raise SystemExit(f"目标平台不匹配 {platform}")
    return identifier


def prepare(version, files):
    expected_inputs = fingerprint(files)
    cache = CACHE / version
    cache.mkdir(exist_ok=True, parents=True)
    project = "sr-distbuild"
    # 构建不读取开发者 .env，也不将任何服务密钥放入构建参数。
    env = {**os.environ, **{k: secrets.token_hex(32) for k in SECRET_KEYS}}
    subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            project,
            "--env-file",
            ".env.example",
            "-f",
            "docker-compose.yml",
            "--progress",
            "plain",
            "build",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    if not docker("image", "ls", "-q", "mysql:8.0"):
        subprocess.run(["docker", "pull", "mysql:8.0"], cwd=ROOT, check=True)
    refs = {}
    images = {}
    for service in SERVICES:
        source = "mysql:8.0" if service == "mysql" else f"{project}-{service}:latest"
        identifier = image_metadata(source)
        tag = f"smartresume-bundle/{service}:{version}-{identifier.split(':')[1][:12]}"
        docker("image", "tag", source, tag)
        refs[service] = tag
        images[tag] = identifier
    target = cache / "services.tar"
    temp = cache / f"{secrets.token_hex(8)}.tar"
    print("正在导出四个镜像…", flush=True)
    subprocess.run(
        ["docker", "image", "save", "--output", str(temp), *images], cwd=ROOT, check=True
    )
    if fingerprint(sources()) != expected_inputs:
        raise SystemExit("构建过程中源文件发生变化，请重新构建")
    temp.replace(target)
    data = {"inputs": expected_inputs, "services": refs, "images": images, "sha256": sha(target)}
    (cache / "build.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    print("已导出镜像", target.stat().st_size, "bytes")


def compose(refs):
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf8")
    for service, block in {
        "mysql": "image: mysql:8.0",
        "ai-service": "build: ./ai-service",
        "backend": "build: ./backend",
        "frontend": "build:\n      context: .\n      dockerfile: frontend/Dockerfile",
    }.items():
        if text.count(block) != 1:
            raise SystemExit("请同步发行配置 " + service)
        text = text.replace(block, "image: " + refs[service] + "\n    pull_policy: never")
    return text.replace("./.local/bge-small-zh:", "./models/bge-small-zh:")


def verify_files(files, version):
    cache = CACHE / version
    meta = json.loads((cache / "build.json").read_text("utf8"))
    if meta["inputs"] != fingerprint(files) or sha(cache / "services.tar") != meta["sha256"]:
        raise SystemExit("源码或镜像已变化，请先执行 images")
    for fn, expected in FILES.items():
        path = ROOT / ".local/bge-small-zh" / Path(fn).name
        if sha(path) != expected:
            raise SystemExit("本地 BGE 权重不完整，请先运行 fetch_embedding.py")
    return meta


def write_zip(path, folder, entries):
    temp = path.with_suffix(".part-" + secrets.token_hex(6))
    with zipfile.ZipFile(temp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, value in sorted(entries.items()):
            dest = folder + "/" + name
            if isinstance(value, Path):
                encoding = (
                    zipfile.ZIP_STORED
                    if value.suffix in (".tar", ".zip", ".png", ".webp", ".exe")
                    else zipfile.ZIP_DEFLATED
                )
                z.write(value, dest, compress_type=encoding)
            else:
                z.writestr(dest, value)
    with zipfile.ZipFile(temp) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit("压缩校验失败 " + bad)
    temp.replace(path)
    return sha(path)


def config_digests(archive, images):
    # 在经典 Docker 引擎上，image inspect 可能返回配置摘要而非镜像索引摘要。
    result = {}
    with tarfile.open(archive, "r:") as tar:
        for row in json.load(tar.extractfile("manifest.json")):
            body = tar.extractfile(row["Config"]).read()
            data = json.loads(body)
            if (data["os"], data["architecture"]) != ("linux", "amd64"):
                continue
            for ref in row.get("RepoTags") or []:
                if ref in images:
                    result[ref] = "sha256:" + hashlib.sha256(body).hexdigest()
    if result.keys() != images.keys():
        raise SystemExit("镜像归档缺少指定平台的服务")
    return result


def assemble(version, files, with_exe):
    from acceptance import generate

    meta = verify_files(files, version)
    generate()
    OUTPUT.mkdir(exist_ok=True, parents=True)
    title = "SmartResume-" + version
    source = OUTPUT / (title + "-source.zip")
    bundle = OUTPUT / (title + "-linux-amd64.zip")
    source_hash = write_zip(source, "smart-resume", files)
    assets = {
        "images/services.tar": CACHE / version / "services.tar",
        **{"source/smart-resume/" + k: p for k, p in files.items()},
        "docker-compose.yml": compose(meta["services"]).encode(),
        "deploy/compose.offline.yml": ROOT / "deploy/compose.offline.yml",
        "deploy/compose.restore.yml": RUNTIME / "compose.restore.yml",
        "deploy/mysql/004_permissions.sh": ROOT / "deploy/mysql/004_permissions.sh",
        "smartresume.py": RUNTIME / "smartresume.py",
        "README.md": (RUNTIME / "README.md")
        .read_text("utf8")
        .replace("](../../docs/", "](docs/")
        .encode(),
        "start.sh": RUNTIME / "start.sh",
        "samples/synthetic.docx": ROOT / "output/pdf/synthetic.docx",
        "samples/synthetic.pdf": ROOT / "output/pdf/synthetic.pdf",
    }
    for name in ("start.cmd", "stop.cmd"):
        assets[name] = (RUNTIME / name).read_text("utf8").replace("\n", "\r\n").encode()
    for fn in FILES:
        name = Path(fn).name
        assets["models/bge-small-zh/" + name] = ROOT / ".local/bge-small-zh" / name
    for k, p in files.items():
        if k.startswith("docs/") and k.endswith(".md"):
            assets[k] = p.read_text("utf8").replace("](../", "](../source/smart-resume/").encode()
        elif k.startswith(("database/", "knowledge/", "docs/")):
            assets[k] = p
    if with_exe:
        exe = ROOT / ".local/launch/dist/SmartResume.exe"
        if not exe.exists() or exe.stat().st_mtime < (RUNTIME / "smartresume.py").stat().st_mtime:
            raise SystemExit("需要重新构建 Windows 启动器")
        assets["SmartResume.exe"] = exe
        licenses = ROOT / ".local/packaging/Lib/site-packages"
        python = Path(sys.base_prefix) / "LICENSE.txt"
        if not python.exists():
            raise SystemExit("缺少 Python 许可说明")
        assets["licenses/python.txt"] = python
        for name in ("pyinstaller", "pyinstaller_hooks_contrib"):
            found = list(licenses.glob(f"{name}-*.dist-info/**/COPYING*")) + list(
                licenses.glob(f"{name}-*.dist-info/**/LICENSE*")
            )
            for path in found:
                if path.is_file():
                    assets["licenses/" + name + "-" + path.name] = path
    hashes = {
        k: sha(p) if isinstance(p, Path) else hashlib.sha256(p).hexdigest()
        for k, p in assets.items()
    }
    manifest = {
        "version": version,
        "images": meta["images"],
        "configs": config_digests(assets["images/services.tar"], meta["images"]),
        "inputs": meta["inputs"],
        "files": hashes,
    }
    assets["manifest.json"] = json.dumps(
        manifest, indent=2, sort_keys=True, ensure_ascii=False
    ).encode()
    bundle_hash = write_zip(bundle, title, assets)
    checks = OUTPUT / (title + "-SHA256SUMS.txt")
    checks.write_text(
        f"{source_hash}  {source.name}\n{bundle_hash}  {bundle.name}\n", encoding="ascii"
    )
    for p in (source, bundle, checks):
        print(p.name, p.stat().st_size, "bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("images", "package", "all"))
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--windows", action="store_true", help="附带单文件 Windows 启动器")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error("版本请采用 1.0.0 形式")
    files = sources()
    if args.action in {"images", "all"}:
        prepare(args.version, files)
    if args.action in {"package", "all"}:
        assemble(args.version, files, args.windows)


if __name__ == "__main__":
    main()
