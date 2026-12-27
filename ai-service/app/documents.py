"""只处理服务端传入的文件字节，不解析外部链接或文件路径。"""

import base64
import io
from threading import Lock
from zipfile import BadZipFile, ZipFile

import pymupdf
from docx import Document

from .pdf_resume import render
from .resume_fields import parse_fields
from .schema import Halt

_pdf_lock = Lock()


def parse(encoded, fmt):
    data = base64.b64decode(encoded, validate=True)
    if not 0 < len(data) <= 10 * 1024**2:
        raise Halt("文件大小超限")
    if fmt == "PDF" and data.startswith(b"%PDF-"):
        with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or not 0 < len(doc) <= 40:
                raise Halt("PDF 已加密或页数超限")
            sections = []
            for i, page in enumerate(doc):
                text = page.get_text().strip()
                if len(text) > 12000:
                    raise Halt("PDF 单页文本过长，请先拆分")
                sections.append({"page": i + 1, "text": text})
    elif fmt == "DOCX":
        if not data.startswith(b"PK\x03\x04"):
            raise BadZipFile("DOCX 文件头无效")
        with ZipFile(io.BytesIO(data)) as z:
            if (
                len(z.infolist()) > 1024
                or sum(i.file_size for i in z.infolist()) > 32 * 1024**2
                or "word/document.xml" not in z.namelist()
            ):
                raise Halt("DOCX 结构异常或展开过大")
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        lines.extend(" ".join(c.text for c in row.cells) for t in doc.tables for row in t.rows)
        sections = [
            {"paragraph": i + 1, "text": s.strip()} for i, s in enumerate(lines) if s.strip()
        ]
    else:
        raise Halt("文件格式无效")
    text = "\n".join(s["text"] for s in sections)
    if not text.strip() or len(text) > 60000:
        raise Halt("未提取到可用正文或正文超长，请手动录入")
    return {"text": text, "sections": sections, **parse_fields(sections)}


def flatten(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            if key not in {"id", "sections", "evidence"}:
                yield from flatten(item, f"{path}.{key}".strip("."))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from flatten(item, f"{path}[{i}]")
    elif isinstance(value, str) and value.strip():
        yield path, value.strip()


def export(content, template="classic"):
    with _pdf_lock:
        return base64.b64encode(render(content, template)).decode()
