"""离线排序实验。显式选择数据来源，所有方法使用相同候选、词典、标签与截断位置。"""

import argparse
import hashlib
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from pydantic import Field, StrictInt, ValidationError, model_validator

from app.match_api import Resume, scorer
from app.matching import VERSION, WEIGHTS, digest
from app.schema import Data, Halt, Job, ModelSettings

METHODS = ("keyword", "semantic", "fusion")


class Dataset(Data):
    kind: Literal["synthetic", "human"]
    dataset_id: str = Field(min_length=1, max_length=100)
    annotation_protocol: str = Field(min_length=1)
    as_of: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    dictionary: dict[str, list[str]]
    resumes: dict[str, Resume] = Field(min_length=1)
    jobs: list[Job] = Field(min_length=1)
    labels: dict[str, dict[str, StrictInt]]

    @model_validator(mode="after")
    def complete(self):
        ids = {j.id for j in self.jobs}
        if len(ids) != len(self.jobs) or set(self.labels) != set(self.resumes):
            raise ValueError("编号重复或查询集合不一致")
        for labels in self.labels.values():
            if set(labels) != ids or not all(0 <= v <= 3 for v in labels.values()):
                raise ValueError("每个候选必须有 0 至 3 的标签")
        return self


def metrics(ranking, labels, k, threshold=1):
    if (
        not 1 <= k <= len(labels)
        or set(ranking) != set(labels)
        or len(ranking) != len(labels)
        or not 1 <= threshold <= 3
    ):
        raise ValueError("候选范围、阈值或 K 不合法")
    top = [labels[i] for i in ranking[:k]]
    hits = sum(r >= threshold for r in top)
    relevant = sum(r >= threshold for r in labels.values())

    def dcg(values):
        return math.fsum((2**v - 1) / math.log2(i + 2) for i, v in enumerate(values))

    ideal = dcg(sorted(labels.values(), reverse=True)[:k])
    return {
        "precision": hits / k,
        "recall": hits / relevant if relevant else None,
        "ndcg": dcg(top) / ideal if ideal else None,
    }


def evaluate(data, engine, k, threshold):
    if k < 1 or k > len(data.jobs):
        raise ValueError("K 必须介于 1 与候选岗位数之间")
    records = []
    for query, resume in sorted(data.resumes.items()):
        scores = {method: {} for method in METHODS}
        for job in data.jobs:
            out = engine.evaluate(resume.model_dump(by_alias=True), job, data.dictionary, "all")
            for method in METHODS:
                scores[method][job.id] = (
                    out["total_score"] if method == "fusion" else out["baseline_scores"][method]
                )
        for method, values in scores.items():
            ranking = sorted(
                values, key=lambda i: (-values[i] if values[i] is not None else 1, int(i))
            )
            records.append(
                {
                    "query": query,
                    "method": method,
                    "scores": values,
                    "ranking": ranking,
                    "metrics": metrics(ranking, data.labels[query], k, threshold),
                }
            )
    summary = {}
    for method in METHODS:
        summary[method] = {}
        for name in ("precision", "recall", "ndcg"):
            values = [
                r["metrics"][name]
                for r in records
                if r["method"] == method and r["metrics"][name] is not None
            ]
            summary[method][name + "@" + str(k)] = {
                "mean": math.fsum(values) / len(values) if values else None,
                "queries": len(values),
            }
    return {
        "kind": data.kind,
        "dataset_id": data.dataset_id,
        "notice": "模拟数据，仅验证程序，禁止作为真实研究结论"
        if data.kind == "synthetic"
        else "人工标注数据，真实性与使用授权由提供者确认",
        "as_of": data.as_of,
        "algorithm_version": VERSION,
        "model": engine.model,
        "weights": engine.weights,
        "dictionary_hash": digest(data.dictionary),
        "k": k,
        "relevance_threshold": threshold,
        "summary": summary,
        "queries": records,
    }


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("JSON 键重复")
        result[k] = v
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("--kind", choices=["synthetic", "human"], required=True)
    p.add_argument("--k", type=int, required=True)
    p.add_argument("--threshold", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    try:
        raw = args.dataset.read_bytes()
        data = Dataset.model_validate(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique))
        if data.kind != args.kind:
            p.error("文件中的数据来源与命令行声明不一致")
        if args.output and not args.output.name.startswith(args.kind + "-"):
            p.error("输出文件名须以对应的 synthetic- 或 human- 开头")
        cfg = ModelSettings()
        out = evaluate(data, scorer(cfg, data.as_of, WEIGHTS), args.k, args.threshold)
        out["dataset_sha256"] = hashlib.sha256(raw).hexdigest()
        out["runtime"] = {
            "python": platform.python_version(),
            **{s: version(s) for s in ("onnxruntime", "numpy", "tokenizers")},
        }
        out["model_sha256"] = {
            name: hashlib.sha256((Path(cfg.rag_model_dir) / name).read_bytes()).hexdigest()
            for name in ("model_quantized.onnx", "tokenizer.json")
        }
        payload = json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(payload + "\n")
            print(out["notice"], json.dumps(out["summary"], ensure_ascii=False))
        else:
            print(payload)
    except (ValidationError, ValueError, OSError, Halt) as exc:
        p.error(
            "评估失败，请检查数据结构、标注覆盖、K、模型文件及输出路径是否已存在。"
            + type(exc).__name__
        )


if __name__ == "__main__":
    main()
