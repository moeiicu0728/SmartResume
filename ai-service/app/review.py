"""编辑器和助手共用的可解释诊断与逐段核对规则。"""

import re

from . import matching


def diagnosis(r):
    metrics = []
    issues = []

    def measure(label, checks):
        metrics.append(
            {"label": label, "score": round(100 * sum(bool(x) for x in checks) / len(checks))}
        )

    def suggest(field, title, advice, location, quote="", level="建议优化"):
        issues.append(
            {
                "field": field,
                "title": title,
                "advice": advice,
                "level": level,
                "location": location,
                "quote": quote.strip()[:140],
            }
        )

    basics = r.get("basics", {})
    edu = r.get("education", {})
    basic_checks = []
    for group, row, key, label in (
        ("basics", basics, "name", "姓名"),
        ("basics", basics, "role", "求职意向"),
        ("basics", basics, "email", "邮箱"),
        ("education", edu, "school", "学校"),
        ("education", edu, "major", "专业"),
        ("education", edu, "degree", "学历"),
    ):
        basic_checks.append(row.get(key, "").strip())
        if not basic_checks[-1]:
            suggest(
                group,
                "缺少" + label,
                "请核对并填写" + label + "。",
                "基本信息" if group == "basics" else "教育背景",
                level="优先处理",
            )
    measure("信息完整度", basic_checks)
    entries = [(group, e) for group in ("projects", "experiences") for e in r.get(group, [])]
    desc = [e.get("description", "").strip() for _, e in entries]
    if not entries:
        suggest(
            "projects",
            "缺少实践经历",
            "选择一段真实的课程项目、实习或实践，说明自己承担的工作。",
            "项目经历",
            level="优先处理",
        )
    seen = set()
    good = 0
    measured = 0
    for (group, entry), text in zip(entries, desc, strict=True):
        title = entry.get("title", "") or "经历"
        if not text or text in seen:
            suggest(
                group,
                "内容缺失或重复",
                "说明该经历独有的职责、方法和交付物，避免重复粘贴。",
                title,
                text,
            )
        else:
            good += 1
        seen.add(text)
        if re.search(r"\d+(?:\.\d+)?\s*(?:%|％|次|人|秒|条|项|ms|个|份|页|万)", text):
            measured += 1
        elif text:
            suggest(
                group,
                "可补充结果依据",
                "有真实记录时再补充规模、结果或评测口径，也可描述交付物和验证方法。",
                title,
                text,
                "可选改进",
            )
    metrics.append({"label": "经历描述", "score": round(100 * good / max(1, len(entries)))})
    metrics.append({"label": "成果依据", "score": round(100 * measured / max(1, len(entries)))})
    skills = list({matching.norm(k): k for k in r.get("skills", []) if matching.norm(k)}.values())
    evidence = " ".join(desc)
    backed = matching.skills({"text": evidence}, {s: [] for s in skills}) if skills else {}
    measure("技能佐证", [s in backed for s in skills] or [False])
    if not skills:
        suggest(
            "skills", "补充技能清单", "只填写实际使用并能说明应用场景的工具和技术。", "专业技能"
        )
    elif len(backed) < len(skills):
        suggest(
            "skills",
            "部分技能未在经历中体现",
            "对有真实使用经历的技能，补充具体使用场景和自己的贡献。",
            "专业技能",
            "、".join(s for s in skills if s not in backed),
        )
    return {
        "metrics": metrics,
        "issues": issues,
        "score": round(sum(m["score"] for m in metrics) / len(metrics)),
    }


# 改写仅允许逐项等价变换或原句重排；禁用自由增写事实。
def variants(text):
    brief = re.sub(r"我主要负责了|本人负责了|我负责了", "负责", text)
    brief = (
        brief.replace("参与了", "参与")
        .replace("负责了", "负责")
        .replace("使用了", "使用")
        .replace("进行了", "进行")
    )
    brief = re.sub(r"[ \t]+", " ", brief).strip()
    return [text, brief]


def parts(text):
    return [v.strip() for v in re.split(r"[。；\n]+", text) if v.strip()]


def check_sentences(source, text, dictionary):
    old = parts(source)
    lines = parts(text)
    issues = []
    if len(lines) != len(set(lines)):
        issues.append("存在重复表达")
    if set(re.findall(r"\d+(?:\.\d+)?%?", text)) - set(re.findall(r"\d+(?:\.\d+)?%?", source)):
        issues.append("新增未经确认的数字")
    if set(matching.skills({"line": text}, dictionary)) - set(
        matching.skills({"line": source}, dictionary)
    ):
        issues.append("新增技术栈")
    allowed = {v for t in old for v in variants(t)}
    rendered = set(lines)
    if (
        not lines
        or not rendered.issubset(allowed)
        or any(not rendered.intersection(variants(t)) for t in old)
    ):
        issues.append("经历、职责或事实缺乏逐句依据")
    return issues


def polish(content, style, scope, matched, dictionary, targeted):

    changes = []
    skipped = []
    lex = matching.Lexicon(dictionary, matched)

    def affected(text):
        return set(lex.extract({"text": text})[0]) & set(matched)

    def propose(key, section, label, source):
        if scope not in {"全部内容", section} or not source.strip():
            return
        if targeted and not affected(source):
            skipped.append(label + "未找到已核实的岗位技能，已保留原文。")
            return
        lines = parts(source)
        if not lines or len(lines) > 100:
            skipped.append(label + "无法安全分句，已保留原文。")
            return

        def rank(line):
            return (
                -len(affected(line)),
                -int(style == "突出成果" and bool(re.search(r"\d", line))),
            )

        # 只允许精简、调整顺序和等义去重，数字、职责和技能均再次逐句复查。
        lines.sort(key=rank)
        result = list(
            dict.fromkeys(variants(line)[0 if style == "自然表达" else -1] for line in lines)
        )
        after = ("。\n" if style == "突出成果" else "。" if style == "自然表达" else "；").join(
            result
        ) + "。"
        if after == source:
            return
        if len(after) > (5000 if key == "summary" else 10000) or check_sentences(
            source, after, dictionary
        ):
            skipped.append(label + "未通过完整性核验，已保留原文。")
            return
        reason = "优先呈现与目标岗位一致的技能。 " if targeted else ""
        reason += {
            "专业简洁": "精简冗词，合并重复句并统一标点。",
            "自然表达": "保留原始措辞，梳理语句顺序与标点。",
            "突出成果": "优先呈现已有量化证据，分行列出贡献。",
        }[style]
        changes.append(
            {
                "id": key,
                "section": section,
                "kind": "修改",
                "label": label,
                "before": source,
                "after": after,
                "reason": reason,
                "verified": True,
            }
        )

    propose("summary", "个人简介", "个人简介", content["basics"]["summary"])
    for group, label in (("experiences", "工作与实习"), ("projects", "项目经历")):
        for item in content[group]:
            propose(group + "/" + item["id"], label, item["title"], item["description"])
    skills = content["skills"]
    if scope in {"全部内容", "专业技能"} and matched and skills:
        ordered = sorted(skills, key=lambda s: not affected(s))
        if ordered != skills:
            changes.append(
                {
                    "id": "skills",
                    "section": "专业技能",
                    "kind": "修改",
                    "label": "专业技能",
                    "before": "、".join(skills),
                    "after": "、".join(ordered),
                    "values": ordered,
                    "reason": "按岗位相关性重排已有技能，没有新增技能。",
                    "verified": True,
                }
            )
    return {
        "changes": changes,
        "style": style,
        "scope": scope,
        "warnings": skipped,
        "verified": all(c["verified"] for c in changes),
    }
