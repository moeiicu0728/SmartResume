"""仅上报本次模型调用计量。无全局用户信息，无问题、回答、堆栈或鉴权头。"""

import asyncio
import re
from contextvars import ContextVar
from time import monotonic

from .schema import Halt

sink = ContextVar("model_usage_sink", default=None)


def public_name(cfg, value):
    if not re.fullmatch(r"[A-Za-z0-9_./:-]{1,128}", value) or value.lower().startswith("sk-"):
        return ""
    if value in {cfg.llm_api_key.get_secret_value(), cfg.embedding_api_key.get_secret_value()}:
        return ""
    return value


async def invoke(operation, task, timeout, cfg):
    started = monotonic()
    code, usage = "FAILED", {}
    try:
        reply = await asyncio.wait_for(task, timeout)
        usage = getattr(reply, "usage_metadata", None) or {}
        code = "OK"
        return reply
    except asyncio.CancelledError:
        code = "CANCELLED"
        raise
    except Exception as exc:
        if isinstance(exc, TimeoutError) or type(exc).__name__ in {
            "APITimeoutError",
            "ReadTimeout",
            "ConnectTimeout",
        }:
            code = "TIMEOUT"
            raise TimeoutError from exc
        raise Halt("模型服务暂时不可用，请稍后重试或选择本地工具") from exc
    finally:
        observer = sink.get()
        if observer:
            counts = {
                dest: usage[src]
                for src, dest in (
                    ("input_tokens", "inputTokens"),
                    ("output_tokens", "outputTokens"),
                )
                if isinstance(usage.get(src), int) and 0 <= usage[src] <= 2**31 - 1
            }
            await observer(
                "usage",
                operation=operation,
                resultCode=code,
                modelName=public_name(cfg, cfg.llm_model),
                durationMs=int((monotonic() - started) * 1000),
                **counts,
            )
