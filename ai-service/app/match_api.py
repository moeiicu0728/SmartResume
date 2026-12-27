"""评分服务仅使用本机权重，不把个人材料发给外部供应商。"""

from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import embedding, matching
from .schema import Data, Halt, Job


class Facts(BaseModel):
    model_config = ConfigDict(extra="ignore", hide_input_in_errors=True)
    summary: str = Field("", max_length=5000)


class Study(Facts):
    degree: str = ""
    major: str = ""


class Entry(BaseModel):
    id: str = ""
    model_config = ConfigDict(extra="ignore", hide_input_in_errors=True)
    title: str = ""
    subtitle: str = ""
    start: str = Field("", alias="from", pattern=r"^(\d{4}-(0[1-9]|1[0-2]))?$")
    to: str = Field("", pattern=r"^(\d{4}-(0[1-9]|1[0-2]))?$")
    description: str = Field("", max_length=10000)
    type: Literal["formal", "intern", ""] | None = None


class Resume(Data):
    basics: Facts = Facts()
    education: Study = Study()
    projects: list[Entry] = Field(default_factory=list, max_length=50)
    experiences: list[Entry] = Field(default_factory=list, max_length=50)
    skills: list[str] = Field(default_factory=list, max_length=100)
    freshGraduate: bool = False


class MatchInput(Data):
    resume: Resume
    job: Job
    dictionary: dict[str, list[str]] = Field(max_length=2000)
    weights: dict[str, float]
    as_of: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


def scorer(cfg, as_of, weights=None):
    def embed(text):
        return embedding.provider(cfg, False)[1].embed_documents([text])[0]

    return matching.Scorer(embed, embedding.LOCAL, as_of, weights)


def register(app, auth, cfg):
    @app.post("/internal/v1/match", dependencies=auth)
    def match(body: MatchInput, request: Request):
        try:
            report = scorer(cfg, body.as_of, body.weights).evaluate(
                body.resume.model_dump(by_alias=True), body.job, body.dictionary, "all"
            )
            return {"code": "OK", "message": "成功", "traceId": request.state.trace, "data": report}
        except Halt as exc:
            raise HTTPException(422) from exc
        except Exception as exc:
            raise HTTPException(503) from exc
