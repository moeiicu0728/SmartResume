"""从文本提取可核对的候选。只读取显式字段，未识别内容保留页段以便人工补充。"""

import re

LABELS = {
    "姓名": "name",
    "求职意向": "role",
    "意向岗位": "role",
    "应聘岗位": "role",
    "期望城市": "city",
    "意向城市": "city",
    "城市": "city",
    "个人简介": "summary",
    "自我评价": "summary",
    "个人优势": "summary",
    "邮箱": "email",
    "电子邮箱": "email",
    "电话": "phone",
    "手机": "phone",
    "联系电话": "phone",
    "学校": "school",
    "毕业院校": "school",
    "专业": "major",
    "学历": "degree",
    "教育经历": "education",
    "教育背景": "education",
    "专业技能": "skills",
    "技术栈": "skills",
    "技能": "skills",
    "项目经历": "projects",
    "项目经验": "projects",
    "项目名称": "projects",
    "工作经历": "formal",
    "实习经历": "intern",
    "工作经验": "formal",
    "工作与实习": "formal",
}
HEAD = re.compile(r"^(" + "|".join(sorted(LABELS, key=len, reverse=True)) + r")(?:[：:\s]+(.*)|$)")
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[\w-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)")
MONTH = re.compile(r"(?:19|20)\d\d[-./年](?:0?[1-9]|1[0-2])(?!\d)月?")
DEGREE = re.compile(r"博士|硕士|本科|专科|高中|学士|大专")


def parse_fields(sections):
    basics = dict.fromkeys(["name", "role", "city", "phone", "email", "summary"], "")
    education = dict.fromkeys(["school", "major", "degree", "from", "to"], "")
    content = {
        "basics": basics,
        "education": education,
        "skills": [],
        "projects": [],
        "experiences": [],
    }
    evidence = {}
    pending = ""
    active = None
    for section in sections:
        locator = (
            "第 " + str(section["page"]) + " 页"
            if "page" in section
            else "第 " + str(section["paragraph"]) + " 段"
        )
        for line in section["text"].splitlines():
            for value in re.split(
                r"(?:[，；|]|\s+)(?=(?:" + "|".join(LABELS) + r")[：:])", line.strip()
            ):
                value = value.strip()
                if not value:
                    continue
                m = HEAD.fullmatch(value)
                if m:
                    pending = LABELS[m[1]]
                    value = (m[2] or "").strip()
                    active = None
                    if not value:
                        continue
                key = pending
                if key in {"projects", "formal", "intern"}:
                    group = "projects" if key == "projects" else "experiences"
                    rows = content[group]
                    if active is None and len(rows) < 50:
                        parts = re.split(r"\s*[|｜：:]\s*", value, maxsplit=1)
                        if not parts[0] or len(parts[0]) > 200:
                            pending = ""
                            continue
                        active = {
                            "id": f"import-{group}-{len(rows) + 1}",
                            "title": parts[0],
                            "subtitle": "",
                            "from": "",
                            "to": "",
                            "description": "",
                        }
                        if group == "experiences":
                            active["type"] = key
                        rows.append(active)
                        evidence[f"{group}/{active['id']}"] = locator
                        value = parts[1] if len(parts) > 1 else ""
                    if active and value:
                        active["description"] = (active["description"] + "\n" + value).strip()[
                            :10000
                        ]
                elif key == "skills":
                    tokens = [t.strip() for t in re.split(r"[,，、;；|｜]", value)]
                    content["skills"] = list(dict.fromkeys(t for t in tokens if 0 < len(t) <= 80))[
                        :100
                    ]
                    evidence[key] = locator
                    pending = ""
                elif key == "education":
                    degree = DEGREE.search(value)
                    school = re.search(r"[\u4e00-\u9fff]{2,40}(?:大学|学院|学校)", value)
                    if degree:
                        education["degree"] = degree[0]
                    if school:
                        education["school"] = school[0]
                    for label, month in zip(("from", "to"), MONTH.findall(value), strict=False):
                        year, num = re.findall(r"\d+", month)
                        education[label] = f"{year}-{int(num):02}"
                    evidence[key] = locator
                elif key in basics or key in education:
                    fields = basics if key in basics else education
                    if key == "summary":
                        value = (basics["summary"] + "\n" + value).strip()
                    if key == "email":
                        value = email[0] if (email := EMAIL.search(value)) else ""
                    if key == "phone" and not re.fullmatch(r"[+0-9][0-9() -]{5,24}", value):
                        value = ""
                    if value:
                        fields[key] = value[
                            : {
                                "email": 254,
                                "city": 64,
                                "summary": 5000,
                                "school": 128,
                                "degree": 64,
                            }.get(key, 80)
                        ]
                        evidence[key] = locator
                    if key != "summary":
                        pending = ""
                elif not key:
                    for field, rx in (("email", EMAIL), ("phone", PHONE)):
                        if not basics[field] and (found := rx.search(value)):
                            basics[field] = found[0]
                            evidence[field] = locator
    return {**content, "evidence": evidence}
