"""工具只访问本次只读上下文，所有调度经过统一门禁。"""

import asyncio
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from . import documents, knowledge, match_api, matching
from .review import check_sentences, diagnosis, parts, variants
from .schema import Data, Halt, Review


class Empty(Data):
    """无参工具，拒绝模型附加任何字段。"""


class Search(Data):
    keyword: str = Field(default="", max_length=48)
    city: str = Field(default="", max_length=32)
    limit: int = Field(default=5, ge=1, le=10)


class Query(Data):
    query: str = Field(default="项目经历 岗位技能", min_length=1, max_length=120)
    top_k: int | None = Field(default=None, ge=1, le=10)


class Polish(Data):
    style: Literal["精简", "突出技能", "分点"] = "精简"


class Compare(Data):
    limit: int = Field(default=8, ge=1, le=30)


class Export(Data):
    format: Literal["PDF"] = "PDF"


@dataclass(frozen=True)
class Tool:
    description: str
    params: type[Data]
    run: object


TOOLS = {}


def tool(description, params=Empty):
    def add(fn):
        TOOLS[fn.__name__] = Tool(description, params, fn)
        return fn

    return add


@tool("读取已选版本或解析授权原件")
async def parse_resume(s, c, a, cfg):
    if not c.resume_id:
        raise Halt("请先添加简历")
    if c.file:
        data = await asyncio.to_thread(documents.parse, c.file, c.format)
    else:
        data = c.resume
    if not data or not list(documents.flatten(data)):
        raise Halt("简历为空，请先补充内容")
    return {"resume": data}, f"已读取简历，共 {len(list(documents.flatten(data)))} 个文本字段或段落"


@tool("从已读取的简历提取词典技能与证据")
async def extract_skills(s, c, a, cfg):
    evidence = await asyncio.to_thread(matching.skills, s.resume_data, c.dictionary)
    return {"evidence": evidence}, "简历体现的技能：" + (
        "、".join(evidence)[:420] or "未发现词典中的明确技能"
    )


@tool("检查完整性、重复描述和可核实的贡献")
async def diagnose_resume(s, c, a, cfg):
    report = diagnosis(s.resume_data)
    return report, "诊断建议：" + (
        "；".join(i["advice"] for i in report["issues"])[:520] or "基础项齐全，请核实各项事实"
    )


@tool("在授权岗位中按技术关键词和城市检索", Search)
async def search_jobs(s, c, a, cfg):
    known = (s.result("extract_skills") or {}).get("evidence", {})
    key = matching.norm(a.keyword)
    rows = [
        j
        for j in c.jobs
        if (not a.city or a.city in j.city)
        and (not key or key in matching.norm(" ".join([j.title, j.description, *j.skills])))
    ]
    cities = c.preferences.get("cities", [])
    roles = c.preferences.get("roles", [])

    def preference(j):
        bonus = sum(
            1
            for term in c.preferences.get("directions", [])
            if matching.norm(term)
            in matching.norm(j.title + " " + j.description + " " + " ".join(j.skills))
        )
        work = c.preferences.get("workType")
        if work and work in j.title + " " + j.description:
            bonus += 1
        target = c.preferences.get("expectedSalary") or 0
        salary = re.search(r"(\d+(?:\.\d+)?)\s*([kK千])", j.salary)
        if target and salary and float(salary[1]) * 1000 >= target:
            bonus += 1
        return bonus

    rows.sort(
        key=lambda j: (
            -len(set(j.skills) & known.keys()),
            j.city not in cities,
            not any(matching.norm(role) in matching.norm(j.title) for role in roles),
            -preference(j),
            int(j.id),
        )
    )
    jobs = rows[: a.limit]
    return {"ids": [j.id for j in jobs]}, "候选岗位：" + (
        "、".join(j.title for j in jobs)[:450] or "没有符合条件的岗位，请调整城市或检索词"
    )


@tool("按技能证据匹配指定岗位或已检索候选")
async def match_job(s, c, a, cfg):
    ids = (
        (s.result("search_jobs") or {}).get("ids", [])
        if not c.job_id or s.user_intent == "recommend"
        else [c.job_id]
    )
    if not ids:
        raise Halt("请先指定岗位或调整筛选条件")
    engine = match_api.scorer(cfg, c.as_of, c.weights)
    results = await asyncio.to_thread(
        lambda: [engine.evaluate(s.resume_data, j, c.dictionary) for j in c.jobs if j.id in ids]
    )
    for r in results:
        r.update(
            score=r["total_score"],
            matched=r["matched_skills"],
            missing=r["missing_evidence"],
            advice=r["improvement_suggestions"][0][:130],
        )
    results.sort(
        key=lambda r: (
            -(r["score"] if r["score"] is not None else -1),
            -len(r["matched"]),
            int(r["job"]),
        )
    )
    labels = [
        r["title"] + " · " + (str(r["score"]) + " 分" if r["score"] is not None else "岗位要求不足")
        for r in results
    ]
    return {"matches": results}, "本地多维加权融合评分（按适用要求计算，非录用概率）\n" + "\n".join(
        labels
    )[:460]


@tool("基于匹配证据列出未体现的技能")
async def analyze_skill_gap(s, c, a, cfg):
    r = s.match_result[0]
    return {
        "missing": r["missing"],
        "matched": r["matched"],
        "explicitly_lacking": r["explicitly_lacking"],
    }, (
        "简历未体现："
        + ("、".join(r["missing"])[:200] or "无")
        + "。明确未掌握："
        + ("、".join(r["explicitly_lacking"])[:200] or "无")
        + "。"
        + r["advice"]
    )


@tool("检索公开求职知识并提供出处", Query)
async def retrieve_knowledge(s, c, a, cfg):
    d = await knowledge.retrieve(a.query, a.top_k, cfg, c)
    if not d["citations"]:
        return d, "未检索到符合阈值的知识依据"
    refs = d["references"] or list(range(1, len(d["citations"]) + 1))
    parts = [d["answer"]] if d["answer"] else []
    if d["mode"] == "generation_failed":
        parts.append("生成不可用，以下为检索原文。")
    for n in refs:
        row = d["citations"][n - 1]
        parts.append(
            f"《{row['title']}》v{row['revision']} · {row['locator']} · {row['score']:.3f} · {row['chunkId']}\n{row['text'][:140]}"
        )
    return d, "\n".join(parts)[:590]


def priorities(s, c):
    matched = set(s.match_result[0]["matched"]) if s.match_result else set()
    lex = matching.Lexicon(c.dictionary, matched)

    def score(text):
        found, _ = lex.extract({"line": text})
        return len(found.keys() & matched)

    return score


def facts(s, priority):
    rows = [
        (path, t)
        for path, t in documents.flatten(s.resume_data)
        if path.endswith((".summary", ".description")) or path == "text"
    ]
    if not rows:
        raise Halt("请先填写一段个人简介、项目或工作经历")
    return max(rows, key=lambda pair: priority(pair[1]))


@tool("按已核实事实和岗位技能调整重点，不保存", Polish)
async def polish_resume(s, c, a, cfg):
    priority = priorities(s, c)
    path, original = facts(s, priority)
    lines = parts(original)
    if not lines:
        raise Halt("缺少可润色的句子")
    lines.sort(key=lambda x: -priority(x))
    if len(lines) > 100 or len(original) > 2000:
        raise Halt("原段落过长，请先在编辑器拆分为较短的项目经历")
    style = a.style
    if "style" not in a.model_fields_set:
        style = {"突出成果": "分点", "自然表达": "自然表达"}.get(
            c.preferences.get("writingStyle"), style
        )
    lines = list(
        dict.fromkeys(
            variants(t)[0 if s.retry_count == 2 or style == "自然表达" else -1] for t in lines
        )
    )
    after = ("\n" if style == "分点" else "；").join(lines) + "。"
    sources = [i["chunkId"] for i in (s.result("retrieve_knowledge") or {}).get("citations", [])]
    return {"path": path, "after": after, "style": style, "sources": sources}, "已生成待核验候选"


def verify(s, c):
    candidate = s.polish_result
    priority = priorities(s, c)
    path, source = facts(s, priority)
    lines = parts(candidate["after"])
    issues = check_sentences(source, candidate["after"], c.dictionary)
    if candidate["path"] != path:
        issues.append("候选段落与授权范围不一致")
    if s.match_result:
        matched = s.match_result[0]["matched"]
        if not matched or not lines or not priority(lines[0]):
            issues.append("没有可核实的目标岗位技能证据，请补充真实案例")
    return Review(passed=not issues, issues=issues)


@tool("逐句核对经历、数字、技术栈、重复和岗位证据")
async def verify_resume(s, c, a, cfg):
    review = verify(s, c)
    return review.model_dump(), "事实核对通过" if review.passed else "审核未通过，已隔离候选"


@tool("对比选定版本和它的上一版", Compare)
async def compare_resume(s, c, a, cfg):
    if not c.previous or not c.resume:
        raise Halt("请添加至少有两个版本的简历，选择较新版本")
    before, after = [dict(documents.flatten(v)) for v in (c.previous, c.resume)]
    diff = [
        {"path": k, "before": before.get(k, ""), "after": after.get(k, "")}
        for k in sorted(before.keys() | after.keys())
        if before.get(k) != after.get(k)
    ]
    return {"changes": diff[: a.limit], "count": len(diff)}, f"对比发现 {len(diff)} 处变化"


@tool("确认后导出所选已保存版本的 PDF", Export)
async def export_resume(s, c, a, cfg):
    if (
        not c.confirmed_export
        or c.goal != "export"
        or not c.resume
        or not list(documents.flatten(c.resume))
    ):
        raise Halt("需要先确认导出已保存且非空的简历版本")
    pdf = await asyncio.to_thread(documents.export, c.resume, c.template)
    return {"pdf": pdf}, "已生成所选版本的 PDF，未覆盖简历"
