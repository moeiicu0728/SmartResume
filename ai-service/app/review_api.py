"""显式业务操作，只接受 Java 已授权的快照，不使用外部聊天模型。"""

from typing import Annotated, Literal

from fastapi import HTTPException, Request
from pydantic import Field

from . import documents, knowledge, match_api, review
from .schema import Data, Halt, Job


class Source(Data):
    file: str = Field(min_length=1, max_length=13981016, repr=False)
    format: Literal["PDF", "DOCX"]


class Analysis(Data):
    resume: dict = Field(repr=False)
    dictionary: dict[str, list[str]] = Field(max_length=2000)
    weights: dict[str, float]
    as_of: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class ReviewInput(Analysis):
    type: Literal["DIAGNOSIS", "POLISH"]
    scope: Literal["全部内容", "个人简介", "工作与实习", "项目经历", "专业技能"] = "全部内容"
    style: Literal["专业简洁", "突出成果", "自然表达"] = "专业简洁"
    job: Job | None = None
    knowledge: list[Annotated[str, Field(pattern=r"^[0-9a-f-]{36}$")]] = Field(
        default_factory=list, max_length=5000
    )


class Ranking(Analysis):
    jobs: list[Job] = Field(max_length=50)


class Export(Data):
    resume: dict = Field(repr=False)
    template: Literal["classic", "minimal", "modern"]


def register(app, auth, cfg):
    def success(req, data):
        return {"code": "OK", "message": "成功", "traceId": req.state.trace, "data": data}

    @app.post("/internal/v1/resume/parse", dependencies=auth)
    def parse(body: Source, request: Request):
        try:
            parsed = documents.parse(body.file, body.format)
        except Exception as exc:
            raise HTTPException(422) from exc
        sections = parsed.pop("sections")
        parsed.pop("text")
        return success(
            request, {"evidence": parsed.pop("evidence"), "content": parsed, "sections": sections}
        )

    @app.post("/internal/v1/resume/export", dependencies=auth)
    def export(body: Export, request: Request):
        try:
            return success(request, {"pdf": documents.export(body.resume, body.template)})
        except (Halt, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(422) from exc

    @app.post("/internal/v1/resume/review", dependencies=auth)
    def analyze(body: ReviewInput, request: Request):
        try:
            if body.type == "DIAGNOSIS":
                result = review.diagnosis(body.resume)
                query = "简历常见问题 完整性 技能证据 项目经历"
            else:
                matched = []
                if body.job:
                    engine = match_api.scorer(cfg, body.as_of, body.weights)
                    matched = engine.evaluate(body.resume, body.job, body.dictionary)[
                        "matched_skills"
                    ]
                result = review.polish(
                    body.resume,
                    body.style,
                    body.scope,
                    matched,
                    body.dictionary,
                    body.job is not None,
                )
                result["matched"] = matched
                query = "STAR 法则 项目经历写作技巧 职责与成果"
            result["type"] = body.type
            result["citations"] = []
            if body.knowledge:
                result["citations"] = knowledge.search(
                    cfg, body.knowledge, query, 2, cfg.similarity_threshold, False
                )
            return success(request, result)
        except (Halt, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(422) from exc

    @app.post("/internal/v1/resume/rank", dependencies=auth)
    def rank(body: Ranking, request: Request):
        try:
            engine = match_api.scorer(cfg, body.as_of, body.weights)
            results = [engine.evaluate(body.resume, job, body.dictionary) for job in body.jobs]
            ranked = [r for r in results if r["total_score"] is not None]
            ranked.sort(key=lambda r: (-r["total_score"], -len(r["matched_skills"]), int(r["job"])))
            return success(
                request,
                [
                    {
                        k: r[k]
                        for k in (
                            "job",
                            "revision",
                            "total_score",
                            "matched_skills",
                            "missing_evidence",
                            "improvement_suggestions",
                        )
                    }
                    for r in ranked
                ],
            )
        except (Halt, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(422) from exc
