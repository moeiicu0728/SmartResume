"""受限版式的中文简历渲染。仅输出纯文本，使用 PyMuPDF 内置字体子集。"""

import pymupdf

from .schema import Halt

COLORS = {
    "classic": (0.31, 0.27, 0.90),
    "minimal": (0.06, 0.46, 0.43),
    "modern": (0.16, 0.31, 0.57),
}
INK = (0.07, 0.11, 0.19)
GRAY = (0.30, 0.35, 0.44)


def period(row):
    start = row.get("from", "")
    return " — ".join(filter(None, [start, row.get("to") or ("至今" if start else "")]))


def blocks(c):
    b = c.get("basics", {})
    yield "name", b.get("name", "")
    yield "role", b.get("role", "")
    yield "contact", "   |   ".join(b[k] for k in ("city", "phone", "email") if b.get(k))
    if b.get("summary"):
        yield "section", "个人简介"
        yield "body", b["summary"]
    e = c.get("education", {})
    education = "   ·   ".join(
        filter(None, [e.get("school"), e.get("major"), e.get("degree"), period(e)])
    )
    if education:
        yield "section", "教育背景"
        yield "body", education
    for group, label in (("experiences", "工作与实习经历"), ("projects", "项目经历")):
        if c.get(group):
            yield "section", label
            for row in c[group]:
                kind = "实习" if row.get("type") == "intern" else ""
                yield (
                    "entry",
                    "   /   ".join(
                        filter(None, [row.get("title"), row.get("subtitle"), kind, period(row)])
                    ),
                )
                yield "body", row.get("description", "")
    if c.get("skills"):
        yield "section", "专业技能"
        yield "body", "、".join(c["skills"])
    if c.get("text") and not b:
        yield "body", c["text"]


def wrap(text, font, size, width):
    for line in text.expandtabs(2).splitlines():
        row = ""
        used = 0
        for char in line.strip():
            advance = font.glyph_advance(ord(char)) * size
            if used + advance > width and row:
                yield row
                row = ""
                used = 0
            row += char
            used += advance
        if row:
            yield row


def render(content, template):
    rows = [(kind, text) for kind, text in blocks(content) if text.strip()]
    if not rows or sum(len(t) for _, t in rows) > 24000:
        raise Halt("导出内容为空或过长")
    color = COLORS[template]
    font = pymupdf.Font("cjk")
    with pymupdf.open() as doc:

        def page_start():
            if len(doc) >= 40:
                raise Halt("导出页数超限，请精简简历")
            p = doc.new_page(width=595, height=842)
            p.insert_font(fontname="F0", fontbuffer=font.buffer)
            p.draw_line((46, 797), (549, 797), color=(0.85, 0.87, 0.91), width=0.6)
            p.insert_text((524, 815), str(len(doc)), fontname="F0", fontsize=9, color=GRAY)
            if template == "classic":
                p.draw_rect((0, 0, 595, 5), fill=color, color=None)
            return p

        page = page_start()
        y = 45
        for kind, text in rows:
            size = {"name": 22, "role": 13, "contact": 10, "section": 13, "entry": 11}.get(
                kind, 10.5
            )
            leading = size * 1.65
            header = kind in {"name", "role", "contact"}
            ink = color if kind in {"section", "role"} else GRAY if kind == "contact" else INK
            if kind == "section":
                y += 14
            if kind == "entry":
                y += 5
            if y + {"section": 70, "entry": 43}.get(kind, leading) > 785:
                page = page_start()
                y = 45
            if kind == "section" and template != "minimal":
                page.draw_rect((46, y + 2, 49, y + 16), fill=color, color=None)
            x = 57 if kind == "section" and template != "minimal" else 46
            for part in wrap(text, font, size, 549 - x):
                if y + leading > 785:
                    page = page_start()
                    y = 45
                if header and template == "modern":
                    page.draw_rect((32, y - 8, 563, y + leading + 1), fill=color, color=None)
                    ink = (1, 1, 1)
                strong = kind in {"name", "section", "entry"}
                page.insert_text(
                    (x, y + size),
                    part,
                    fontname="F0",
                    fontsize=size,
                    color=ink,
                    fill=ink,
                    render_mode=2 if strong else 0,
                    border_width=0.02,
                )
                y += leading
            if kind == "section":
                page.draw_line((46, y), (549, y), color=(0.86, 0.88, 0.91), width=0.6)
                y += 6
            if kind == "contact":
                y += 6
        doc.subset_fonts()
        return doc.tobytes(garbage=4, deflate=True)
