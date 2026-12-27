"""LangChain 向量适配器。内网默认 BGE，只有显式配置后才建立额外的远程向量索引。"""

import hashlib
import math
from functools import lru_cache
from pathlib import Path
from threading import Lock

from langchain_core.embeddings import Embeddings

from .gateway import endpoint
from .schema import Halt

LOCAL = "bge-small-zh-v1.5-q8-lower"
_lock = Lock()


class BGE(Embeddings):
    def __init__(self, path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        root = Path(path)
        if not (root / "model_quantized.onnx").is_file():
            raise Halt("请先安装本地中文向量模型")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(root / "model_quantized.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json")).compile()

    def embed_documents(self, texts):
        import numpy as np

        vectors = []
        for start in range(0, len(texts), 12):
            # 中文 BGE 的英文词表为小写。混合大小写的技术名会被分词器统一映射为 [UNK]。
            batch = self.tokenizer.encode_batch(
                [text.lower() for text in texts[start : start + 12]]
            )
            if any(len(i.ids) > 512 for i in batch):
                raise Halt("分块超过模型长度，请减小分块大小")
            width = max(len(i.ids) for i in batch)
            args = {
                key: np.array(
                    [list(getattr(row, field)) + [0] * (width - len(row.ids)) for row in batch],
                    dtype=np.int64,
                )
                for key, field in (
                    ("input_ids", "ids"),
                    ("attention_mask", "attention_mask"),
                    ("token_type_ids", "type_ids"),
                )
            }
            cls = self.session.run(None, args)[0][:, 0, :]
            vectors.extend((cls / np.linalg.norm(cls, axis=1, keepdims=True)).tolist())
        return vectors

    def embed_query(self, text):
        return self.embed_documents(["为这个句子生成表示以用于检索相关文章：" + text])[0]


@lru_cache(maxsize=2)
def local(path):
    return BGE(path)


def provider(cfg, remote):
    if not remote:
        with _lock:
            return LOCAL, local(cfg.rag_model_dir)
    from langchain_openai import OpenAIEmbeddings

    if not cfg.embedding_api_key.get_secret_value():
        raise Halt("未配置独立向量服务凭据")
    url = endpoint(cfg.embedding_base_url)
    name = cfg.embedding_model
    return "api-" + hashlib.sha256((url + "|" + name).encode()).hexdigest()[:16], OpenAIEmbeddings(
        model=name,
        base_url=url,
        api_key=cfg.embedding_api_key,
        request_timeout=20,
        max_retries=0,
        check_embedding_ctx_length=False,
        chunk_size=32,
    )


def checked(vectors, count):
    if len(vectors) != count or not count or not vectors[0]:
        raise Halt("向量数量不正确")
    for row in vectors:
        if len(row) != len(vectors[0]) or not 0 < math.hypot(*row) < math.inf:
            raise Halt("向量数据无效")
    return vectors
