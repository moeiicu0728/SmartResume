"""下载固定版本的 BGE 中文 ONNX 权重到忽略目录，校验完整性后启用。"""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import time

BASE = "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781/"
OUT = Path(__file__).resolve().parents[2] / ".local" / "bge-small-zh"
FILES = {
    "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = OUT / Path(name).name
        if path.exists() and sha256(path.read_bytes()).hexdigest() == expected:
            continue
        for attempt in range(3):
            try:
                with urlopen(BASE + name, timeout=90) as r:
                    data = r.read(26_000_000)
                if sha256(data).hexdigest() != expected:
                    raise ValueError("模型校验失败")
                path.write_bytes(data)
                print(name, len(data), "OK", flush=True)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2)


if __name__ == "__main__":
    main()
