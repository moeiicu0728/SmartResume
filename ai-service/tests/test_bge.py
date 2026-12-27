"""可选的本机真实模型回归。只读项目原创文档，使用全新临时索引。"""

import base64
from pathlib import Path
from uuid import uuid4

import pytest

from app.knowledge import Source, publish, search
from app.schema import ModelSettings


def test_real_chinese_retrieval(tmp_path):
    root = Path(__file__).resolve().parents[2]
    model = root / ".local/bge-small-zh"
    if not (model / "model_quantized.onnx").is_file():
        pytest.skip("未安装可选本地权重，跳过真实 BGE 验证")
    cfg = ModelSettings(
        rag_model_dir=str(model),
        chroma_dir=str(tmp_path),
        embedding_model="",
        similarity_threshold=0.54,
    )
    keys = []
    for p in sorted((root / "knowledge/examples").glob("*.md")):
        key = uuid4()
        publish(
            cfg,
            Source(
                key=key,
                revision=1,
                name=p.name,
                format="MD",
                category=p.stem,
                file=base64.b64encode(p.read_bytes()).decode(),
            ),
        )
        keys.append(key)
    assert len(keys) == 10
    for q, category in [
        ("简历如何排版", "简历写作规范"),
        ("如何用STAR法则描述项目经历？", "STAR法则"),
        ("怎么写项目经历", "项目经历写作技巧"),
        ("Java后端要掌握哪些技术", "Java岗位技能要求"),
        ("Java 研发 岗位技能要求 SQL", "Java岗位技能要求"),
        ("Python后端要掌握哪些技术", "Python岗位技能要求"),
        ("前端开发岗位需要哪些技能", "前端岗位技能要求"),
        ("数据分析岗位的技能要求", "数据分析岗位技能要求"),
        ("应届生没有实习经历怎么求职", "应届毕业生求职建议"),
        ("简历常见问题", "简历常见问题"),
        ("面试前该做什么准备", "面试准备知识"),
    ]:
        hits = search(cfg, keys, q, 1, cfg.similarity_threshold, False)
        assert hits and hits[0]["category"] == category, q
    for q in ("深海珊瑚礁的形成机制", "番茄炒鸡蛋怎么做"):
        assert not search(cfg, keys, q, 4, cfg.similarity_threshold, False)
