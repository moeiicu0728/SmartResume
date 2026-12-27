"""岗位评分纯计算层。模型由调用方注入，所有日期均以输入月份为准。"""

import hashlib
import json
import math
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from .documents import flatten
from .schema import Halt

VERSION = "career-match-2.0"
WEIGHTS = {"技能": 40, "项目": 25, "经验": 15, "学历": 10, "专业": 10}
DEGREES = ("高中", "专科", "本科", "硕士", "博士")
MAJORS = {
    "计算机类": (
        "计算机科学与技术",
        "软件工程",
        "网络工程",
        "信息安全",
        "数据科学与大数据技术",
        "计算机",
        "物联网工程",
        "人工智能",
    ),
    "电子信息类": ("电子信息工程", "通信工程", "电子科学与技术", "微电子科学与工程"),
    "数学统计类": ("数学", "数学与应用数学", "统计学", "应用统计学", "信息与计算科学"),
    "经管类": ("经济学", "金融学", "工商管理", "会计学", "市场营销"),
}
NEG = r"尚未掌握|未掌握|不具备|不会|不了解|不熟|没有使用|未使用|未接触|不懂|not familiar|no experience"
PLAN = r"计划学习|准备学|想学|待学习|正在学习|尚在学习|希望学习|打算学"


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s).casefold()).strip()


def digest(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def rounded(value):
    return float(Decimal(str(value)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def cosine(a, b):
    if not len(a) or len(a) != len(b) or not all(math.isfinite(x) for v in (a, b) for x in v):
        raise Halt("向量无效")
    d = math.hypot(*a) * math.hypot(*b)
    if not d or not math.isfinite(d):
        raise Halt("向量范数无效")
    return max(0.0, min(1.0, math.fsum(x * y for x, y in zip(a, b)) / d))


def weighted(scores, weights=WEIGHTS):
    if (
        set(weights) != set(WEIGHTS)
        or any(not math.isfinite(w) or w < 0 for w in weights.values())
        or sum(Decimal(str(w)) for w in weights.values()) != 100
    ):
        raise Halt("权重必须非负且合计为 100")
    used = {k: Decimal(str(weights[k])) for k, v in scores.items() if v is not None}
    denom = sum(used.values())
    if not denom:
        return None
    return rounded(sum(Decimal(str(scores[k])) * w for k, w in used.items()) / denom)


class Lexicon:
    def __init__(self, dictionary, extra=()):
        self.names = {}
        for name, aliases in sorted(dictionary.items()):
            for word in [name, *aliases]:
                key = norm(word)
                if not key:
                    continue
                if self.names.setdefault(key, name) != name:
                    raise Halt("技能别名存在冲突")
        for word in sorted(extra):
            if norm(word):
                self.names.setdefault(norm(word), word.strip())
        words = sorted(self.names, key=lambda k: (-len(k), k))
        self.pattern = (
            re.compile(r"(?<![a-z0-9_])(?:" + "|".join(map(re.escape, words)) + r")(?![a-z0-9_+#])")
            if words
            else None
        )

    def extract(self, content):
        found, denied = {}, {}
        if not self.pattern:
            return found, denied
        for path, line in flatten(content):
            if path.startswith(("basics.", "education.")) and path != "basics.summary":
                continue
            if path.endswith((".from", ".to", ".type")):
                continue
            line = norm(line.replace("\n", "；"))
            for hit in self.pattern.finditer(line):
                key = self.names[hit[0]]
                prefix = re.split(
                    r"[，。；,;！!]|但是|但|而已|已掌握|熟练使用",
                    line[max(0, hit.start() - 40) : hit.start()],
                )[-1][-35:]
                suffix = line[hit.end() : hit.end() + 10]
                if re.search(NEG, prefix) or re.match(
                    r"\s*(?:尚未掌握|不会|不熟悉|不具备)", suffix
                ):
                    denied.setdefault(key, path)
                elif not re.search(PLAN, prefix) and not re.match(r"\s*(?:计划学习|待学)", suffix):
                    found.setdefault(key, path)
        return dict(sorted((k, v) for k, v in found.items() if k not in denied)), denied


def skills(content, dictionary):
    return Lexicon(dictionary).extract(content)[0]


def requirements(job, lex):
    must = {lex.names[norm(x)] for x in job.skills if norm(x)}
    bonus = {lex.names[norm(x)] for x in job.bonus if norm(x)}
    if not (must or bonus):
        for clause in re.split("[。；;，,\\n]", job.description):
            if re.search("不要求|无需|不限|非必需", clause):
                continue
            target = bonus if re.search("优先|加分|更佳|优选", clause) else must
            target.update(lex.extract({"jd": clause})[0])
    return sorted(must), sorted(bonus - must)


def duties(job):
    if job.responsibilities is not None:
        rows = job.responsibilities
    else:
        rows = []
        section = False
        for clause in re.split("[。；;\\n]", job.description):
            if re.search("任职要求|岗位要求|任职资格|岗位福利", clause):
                section = False
            if re.search("工作内容|岗位职责|主要职责|项目要求", clause):
                section = True
            if re.search(
                "项目(?:经验|经历)?不限|无项目(?:经验|经历)?要求|无需项目|不要求项目|不限项目",
                clause,
            ):
                continue
            if section or re.search(
                "负责|参与|承担|主导|维护|设计并|搭建|实现|开发并|项目经验|项目经历", clause
            ):
                rows.append(
                    re.sub(r"^(工作内容|岗位职责|主要职责|项目要求)[：: ]*", "", clause.strip())
                )
    return list(dict.fromkeys(norm(s) for s in rows if norm(s)))[:50]


def month(value):
    if not value or not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", value):
        return None
    return int(value[:4]) * 12 + int(value[5:])


def experience(resume, job, as_of):
    minimum = job.experienceMonths
    if not minimum and not re.search(
        "经验不限|不限经验|无年限要求|不要求.{0,8}经验", job.description
    ):
        match = re.search(
            r"(?<!\d)(\d{1,2})(?:\s*[-~至–]\s*\d{1,2})?\s*(年|个月)(?:以上|及以上)?(?:相关|正式)?(?:工作|研发|开发|实习)?经验",
            job.description,
        )
        if match:
            minimum = int(match[1]) * (12 if match[2] == "年" else 1)
    accepts = job.acceptsInternship
    if accepts is None:
        accepts = bool(
            re.search(
                "实习(?:经历|经验)?(?:可计入|计入|可折算)|含实习|接受实习|实习经验", job.description
            )
        ) and not re.search("不含实习|实习不计|不接受实习", job.description)
    full, intern = set(), set()
    invalid = 0
    for row in resume.get("experiences", []):
        start = month(row.get("from"))
        end = month(row.get("to") or as_of)
        if month(as_of) and end:
            end = min(end, month(as_of))
        if start is None or end is None or not 0 < end - start <= 720:
            invalid += 1
            continue
        kind = row.get("type") or (
            "intern" if row.get("id") else row.get("title", "") + row.get("subtitle", "")
        )
        target = intern if re.search("实习|intern", kind, re.IGNORECASE) else full
        target.update(range(start, end))
    months = len(full | intern) if accepts else len(full)
    graduate = bool(
        resume.get("freshGraduate")
        or re.search(r"(?<!非)应届(?:生|毕业生)", resume.get("basics", {}).get("summary", ""))
    )
    if graduate and re.search("(?<!不)接受应届|应届生可|应届毕业生可", job.description):
        minimum = 0
    status = "应届生" if graduate else "正式工作" if full else "仅实习" if intern else "信息不足"
    enough = bool(full or intern or graduate)
    score = min(100, 100 * months / minimum) if minimum else None
    return score, {
        "required": f"至少 {minimum} 个月" + ("，含实习" if accepts else "，仅正式工作"),
        "evidence": f"{status}，正式 {len(full)} 个月，实习 {len(intern)} 个月，计入 {months} 个月"
        + (f"，{invalid} 段日期待核实" if invalid else ""),
        "months": months,
        "internship": len(intern),
        "formal": len(full),
        "minimum": minimum,
        "as_of": as_of,
        "insufficient": not enough or invalid > 0,
    }


def degree(value):
    text = norm(value)
    if re.search("不限|无要求", text):
        return ""
    for alias, label in [
        ("博士", "博士"),
        ("硕士", "硕士"),
        ("研究生", "硕士"),
        ("本科", "本科"),
        ("学士", "本科"),
        ("专科", "专科"),
        ("大专", "专科"),
        ("高中", "高中"),
        ("中专", "高中"),
    ]:
        if alias in text:
            return label
    return ""


def major_name(value):
    return re.sub("专业$", "", norm(value)).replace("计算机相关", "计算机类")


def group(key):
    return next((name for name, values in MAJORS.items() if key in values or key == name), None)


def education(resume, job):
    edu = resume.get("education", {})
    need = degree(job.degree)
    if (not job.degree or job.degree == "不限") and not re.search(
        "学历不限|不限学历|不要求学历", job.description
    ):
        hit = re.search(
            r"(博士|硕士|研究生|本科|大专|专科|高中)(?:及以上|以上|学历)", job.description
        )
        if hit:
            need = degree(hit[1])
    actual = degree(edu.get("degree", ""))
    d = None
    if need:
        d = (
            max(0, min(100, 100 - 50 * (DEGREES.index(need) - DEGREES.index(actual))))
            if actual
            else 0
        )
    allowed = [major_name(x) for x in job.majors if x.strip() and "不限" not in x]
    if not job.majors and "专业不限" not in job.description:
        allowed = [
            key if n + "相关专业" in job.description else n
            for key, values in MAJORS.items()
            for n in (*values, key)
            if n + "专业" in job.description or n + "相关专业" in job.description
        ]
    own = major_name(edu.get("major", ""))
    m = None
    if allowed:
        m = (
            100
            if own and (own in allowed or group(own) in allowed)
            else 60
            if group(own) and group(own) in map(group, allowed)
            else 0
        )
    return (
        d,
        {"required": need, "evidence": edu.get("degree") or "信息不足", "insufficient": not actual},
    ), (
        m,
        {
            "required": "、".join(allowed),
            "evidence": own or "信息不足",
            "group": group(own),
            "insufficient": not own,
        },
    )


def encode_text(embed, text):
    """短文本原样编码。长文本至多取四个均匀分布的窗口，避免简历尾部永远不可见。"""
    width = 450
    if len(text) <= width:
        return embed(text)
    count = min(4, math.ceil(len(text) / width))
    starts = [i * (len(text) - width) // (count - 1) for i in range(count)]
    rows = [embed(text[start : start + width]) for start in starts]
    if not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise Halt("向量维度无效")
    return [math.fsum(column) / count for column in zip(*rows)]


class Scorer:
    """一次请求或一份实验共用缓存，不跨用户缓存简历向量。"""

    def __init__(self, embed, model, as_of=None, weights=None):
        self.model = model
        self.as_of = as_of
        self.weights = WEIGHTS if weights is None else weights
        self.encode = lru_cache(maxsize=512)(lambda text: encode_text(embed, text))

    def sim(self, a, b):
        return cosine(self.encode(norm(a)), self.encode(norm(b)))

    def evaluate(self, resume, job, dictionary, method="fusion"):
        if method not in ("keyword", "semantic", "fusion", "all"):
            raise Halt("未知匹配方法")
        lex = Lexicon(dictionary, [*job.skills, *job.bonus])
        must, bonus = requirements(job, lex)
        found, denied = lex.extract(resume)
        req = must + bonus
        hit = [x for x in req if x in found]
        missing = [x for x in req if x not in found and x not in denied]
        lack = [x for x in req if x in denied]
        result = {
            "required_skills": must,
            "preferred_skills": bonus,
            "matched_skills": hit,
            "missing_evidence": missing,
            "explicitly_lacking": lack,
            "algorithm_version": VERSION,
            "resume_features_hash": digest(resume),
            "job_snapshot_hash": digest(job.model_dump()),
            "model": self.model if method != "keyword" else None,
            "job": job.id,
            "title": job.title,
            "revision": job.revision,
            "dictionary_hash": digest(dictionary),
            "method": method,
            "as_of": self.as_of,
        }
        baselines = {}
        if method in ("all", "keyword"):
            literal = Lexicon({}, req).extract(resume)[0]
            matched = [x for x in req if x in literal]
            baselines["keyword"] = rounded(100 * len(matched) / len(req)) if req else None
            result["keyword_hits"] = matched
        projects = [
            (i, r["description"])
            for i, r in enumerate(resume.get("projects", []))
            if r.get("description", "").strip()
        ]
        if method in ("all", "semantic"):
            text = " ".join(
                [
                    *resume.get("skills", []),
                    resume.get("basics", {}).get("summary", ""),
                    *[p for _, p in projects],
                    *(e.get("description", "") for e in resume.get("experiences", [])),
                    resume.get("education", {}).get("major", ""),
                    resume.get("text", ""),
                ]
            ).strip()
            target = " ".join([job.title, *req, job.description]).strip()
            baselines["semantic"] = (
                rounded(100 * self.sim(text, target)) if text and target else 0 if target else None
            )
        if method in baselines:
            return {
                **result,
                "matched_skills": matched if method == "keyword" else [],
                "missing_evidence": [x for x in req if x not in matched and x not in lack]
                if method == "keyword"
                else [],
                "total_score": baselines[method],
                "dimension_scores": {method: baselines[method]},
                "weights": {method: 1},
                "score_details": {"baseline": method},
                "improvement_suggestions": [],
            }
        targets = duties(job)
        best = []
        if projects:
            for target in targets:
                sim, i = max((self.sim(p, target), -i) for i, p in projects)
                best.append({"requirement": target[:140], "project": -i + 1, "similarity": sim})
        project = 100 * math.fsum(x["similarity"] for x in best) / len(targets) if targets else None
        skill = (
            100 * sum(2 if x in must else 1 for x in hit) / (2 * len(must) + len(bonus))
            if req
            else None
        )
        degree_result, major_result = education(resume, job)
        raw = {
            "技能": (
                skill,
                {
                    "required": "必备 " + "、".join(must) if must else "",
                    "evidence": ("已体现 " + "、".join(hit)) if hit else "没有正向证据",
                    "paths": {k: found[k] for k in hit},
                    "negative_paths": {k: denied[k] for k in lack},
                    "insufficient": bool(missing) and not hit and not lack,
                },
            ),
            "项目": (
                project,
                {
                    "required": "；".join(targets)[:200],
                    "evidence": "；".join(
                        f"项目 {x['project']} 相似度 {x['similarity']:.3f}" for x in best[:4]
                    )
                    or "未提供项目描述",
                    "pairs": best,
                    "insufficient": not projects,
                },
            ),
            "经验": experience(resume, job, self.as_of),
            "学历": degree_result,
            "专业": major_result,
        }
        if bonus:
            raw["技能"][1]["required"] += " 优先 " + "、".join(bonus)
        scores = {k: v[0] for k, v in raw.items()}
        total = weighted(scores, self.weights)
        denom = sum(self.weights[k] for k, v in scores.items() if v is not None)
        effective = {
            k: self.weights[k] / denom if denom and v is not None else 0 for k, v in scores.items()
        }
        details = {}
        suggestions = []
        for key, (value, detail) in raw.items():
            if value is None:
                detail = {
                    "required": "岗位未明确要求",
                    "evidence": "不参与计算",
                    "status": "NOT_APPLICABLE",
                }
            elif detail.pop("insufficient"):
                detail["status"] = "INSUFFICIENT_EVIDENCE"
                suggestions.append(f"{key}信息不足，请补充可核实的{key}信息。")
            else:
                detail["status"] = "SCORED"
            detail["contribution"] = rounded((value or 0) * effective[key])
            details[key] = detail
        if missing:
            suggestions.append("简历未体现 " + "、".join(missing) + "，仅在有实际使用证据时补充。")
        if lack:
            suggestions.append("明确未掌握 " + "、".join(lack) + "，可安排练习后再评估。")
        if project is not None and projects and project < 80:
            suggestions.append("对照岗位职责，说明相关项目中的个人行动和可验证成果。")
        if total is None:
            suggestions.append("请补充明确的岗位要求后再评分。")
        return {
            **result,
            "method": "fusion",
            "total_score": total,
            "dimension_scores": {
                k: rounded(v) if v is not None else None for k, v in scores.items()
            },
            "weights": effective,
            "configured_weights": self.weights,
            "score_details": details,
            "baseline_scores": baselines,
            "status": "SCORED" if total is not None else "INSUFFICIENT_REQUIREMENTS",
            "improvement_suggestions": suggestions or ["逐项核对岗位要求，保留可验证的事实依据。"],
        }
