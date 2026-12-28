import logging
from secrets import compare_digest
from typing import Annotated, Generic, TypeVar
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, SecretStr, field_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from .events import register
from .knowledge import register as register_knowledge
from .match_api import register as register_matching
from .review_api import register as register_reviews
from .schema import ModelSettings, PersonalChat

logger = logging.getLogger(__name__)
T = TypeVar("T")


class Settings(ModelSettings):
    model_config = ConfigDict(hide_input_in_errors=True)
    ai_internal_token: SecretStr

    @field_validator("ai_internal_token")
    @classmethod
    def valid_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if not 43 <= len(token) <= 128 or not all(
            c.isascii() and (c.isalnum() or c in "-_") for c in token
        ):
            raise ValueError("服务凭据必须为 43 到 128 个 URL 安全字符")
        return value


class Envelope(BaseModel, Generic[T]):
    code: str
    message: str
    data: T | None
    traceId: str


class Health(BaseModel):
    status: str


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    app = FastAPI(
        title="SmartResume AI",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    @app.middleware("http")
    async def set_trace(request: Request, call_next):
        try:
            trace = UUID(request.headers.get("X-Trace-Id", ""))
        except ValueError:
            trace = uuid4()
        request.state.trace = str(trace)
        response = await call_next(request)
        response.headers["X-Trace-Id"] = request.state.trace
        response.headers["Cache-Control"] = "no-store"
        return response

    def error(request: Request, status: int, code: str, message: str) -> JSONResponse:
        body = Envelope(code=code, message=message, data=None, traceId=request.state.trace)
        return JSONResponse(
            body.model_dump(),
            status_code=status,
            headers={"X-Trace-Id": request.state.trace, "Cache-Control": "no-store"},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code, message = {
            401: ("UNAUTHORIZED", "内部认证失败"),
            404: ("NOT_FOUND", "资源不存在"),
            405: ("METHOD_NOT_ALLOWED", "请求方法无效"),
        }.get(exc.status_code, ("INVALID_REQUEST", "请求无效"))
        return error(request, exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return error(request, 400, "INVALID_REQUEST", "请求参数不合法")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logger.error("内部错误 traceId=%s type=%s", request.state.trace, type(exc).__name__)
        return error(request, 500, "INTERNAL_ERROR", "内部服务异常")

    async def authorize(x_internal_token: Annotated[str | None, Header()] = None):
        token = config.ai_internal_token.get_secret_value()
        if not compare_digest((x_internal_token or "").encode(), token.encode()):
            raise HTTPException(status_code=401)

    @app.get("/internal/v1/health", dependencies=[Depends(authorize)])
    async def health(request: Request) -> Envelope[Health]:
        return Envelope[Health](
            code="OK", message="成功", data=Health(status="UP"), traceId=request.state.trace
        )

    @app.get("/internal/v1/runtime", dependencies=[Depends(authorize)])
    def runtime(request: Request):
        from pathlib import Path

        from .embedding import LOCAL
        from .telemetry import public_name

        root = Path(config.rag_model_dir)
        return Envelope(
            code="OK",
            message="成功",
            traceId=request.state.trace,
            data={
                "mode": config.agent_mode,
                "chat": public_name(config, config.llm_model),
                "configured": bool(
                    config.llm_model
                    and config.llm_api_key.get_secret_value()
                    and config.llm_base_url
                ),
                "embedding": public_name(config, config.embedding_model),
                "local": LOCAL,
                "localInstalled": all(
                    (root / p).is_file() for p in ("model_quantized.onnx", "tokenizer.json")
                ),
            },
        )

    @app.post("/internal/v1/chat/test", dependencies=[Depends(authorize)])
    async def test_chat(body: PersonalChat, request: Request):
        import asyncio
        import httpx

        settings = body.settings(config)
        data = {
            "model": body.model,
            "messages": [{"role": "user", "content": "Reply OK"}],
            "max_tokens": 16,
        }
        if body.provider == "DEEPSEEK":
            data["thinking"] = {"type": "disabled"}
        connected = False
        try:
            async with (
                asyncio.timeout(12),
                httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client,
            ):
                result = await client.post(
                    settings.llm_base_url + "/chat/completions",
                    headers={"Authorization": "Bearer " + body.apiKey.get_secret_value()},
                    json=data,
                )
                result.raise_for_status()
                message = result.json()["choices"][0]["message"]
                connected = message["role"] == "assistant" and isinstance(message["content"], str)
        except (httpx.HTTPError, TimeoutError, KeyError, IndexError, TypeError, ValueError):
            pass
        return Envelope(
            code="OK", message="成功", data={"connected": connected}, traceId=request.state.trace
        )

    register(app, [Depends(authorize)], config)
    register_knowledge(app, [Depends(authorize)], config)
    register_matching(app, [Depends(authorize)], config)
    register_reviews(app, [Depends(authorize)], config)
    return app
