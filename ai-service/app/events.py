import asyncio
import json

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

from .graph import execute
from .schema import Halt, RequestBody
from .telemetry import sink


def register(app, auth, cfg):
    active = {}

    @app.post("/internal/v1/runs/{run_id}/cancel", dependencies=auth)
    async def cancel(run_id: str, request: Request):
        task = active.get(run_id)
        if not task or task.done():
            raise HTTPException(404)
        task.cancel()
        return {"code": "OK", "message": "已请求停止", "data": None, "traceId": request.state.trace}

    @app.post("/internal/v1/runs/stream", dependencies=auth)
    async def stream(body: RequestBody, request: Request):
        rid = body.runId
        if rid in active:
            raise HTTPException(409)
        queue = asyncio.Queue()
        seq = 0
        c = body.input
        runtime = cfg
        if body.personal:
            if not c.external or not c.policy.enabled or c.goal:
                raise HTTPException(403)
            runtime = body.personal.settings(cfg)
        mode = "local" if c.goal else cfg.agent_mode

        async def emit(event, **fields):
            nonlocal seq
            seq += 1
            data = {"seq": seq, "runId": rid, "mode": mode, **fields}
            error = event == "error"
            envelope = {
                "traceId": request.state.trace,
                "code": "AI_FAILED" if error else "OK",
                "message": "任务未完成" if error else "成功",
                "data": data,
            }
            await queue.put(
                f"id: {seq}\nevent: {event}\ndata: {json.dumps(envelope, ensure_ascii=False)}\n\n"
            )

        async def work():
            previous = sink.set(emit)
            try:
                await emit(
                    "task_started",
                    status="RUNNING",
                    summary={
                        "mock": "Mock 模型测试",
                        "real": "模型自动规划",
                        "local": "本地工具模式",
                    }[mode],
                )
                s = await execute(c, runtime, emit)
                if s.execution_status == "FAILED":
                    raise Halt(s.final_answer)
                answer = ("【Mock 模型测试】" if mode == "mock" else "") + s.final_answer
                if s.execution_status == "SUCCEEDED" and s.result("export_resume"):
                    pdf = s.result("export_resume")["pdf"]
                    for i in range(0, len(pdf), 32000):
                        await emit("artifact", chunk=pdf[i : i + 32000])
                for i in range(0, len(answer), 48):
                    await emit("text_delta", delta=answer[i : i + 48])
                    await asyncio.sleep(0)
                await emit(
                    "task_completed",
                    status=s.execution_status,
                    summary="请补充信息" if s.execution_status == "WAITING_INPUT" else "任务完成",
                    retries=s.retry_count,
                )
            except asyncio.CancelledError:
                await emit("error", status="CANCELLED", summary="任务已停止")
            except Exception as exc:  # noqa: BLE001 - 流式边界统一安全终态
                msg = (
                    str(exc)
                    if isinstance(exc, Halt)
                    else (
                        "任务超时"
                        if isinstance(exc, TimeoutError)
                        else "模型或工具暂不可用，请检查配置与输入"
                    )
                )
                await emit("error", status="FAILED", summary=msg)
            finally:
                sink.reset(previous)
                await queue.put(None)

        task = asyncio.create_task(work())
        active[rid] = task

        async def frames():
            try:
                while True:
                    try:
                        item = await asyncio.wait_for(queue.get(), 10)
                    except TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    if item is None:
                        break
                    yield item
            finally:
                active.pop(rid, None)
                task.cancel()

        return StreamingResponse(
            frames(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
        )
