"""LangGraph 会话检查点。仅跨轮恢复有界记忆，业务资源始终由 Spring 重新授权。"""

import re

from langgraph.checkpoint.base import BaseCheckpointSaver, CheckpointTuple, empty_checkpoint

from .gateway import redact
from .schema import Halt, Result, SavedCheckpoint, TaskMemory, Turn


def excerpt(value, scope, limit):
    # 摘要只取脱敏后的首尾和关键约束，不保存无法复查的文本。
    try:
        value = redact(value, scope)
    except Halt:
        return "〔敏感内容已省略〕"
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) <= limit:
        return value
    return value[: limit // 2] + "…" + value[-(limit - limit // 2 - 1) :]


def digest(result):
    """按工具白名单提取结论，禁止复制原件、模型输出、全文或 PDF。"""
    d = result.data
    name = result.name
    label = f"{name} · {result.status}"
    if result.status != "ok":
        return label
    if name == "match_job":
        scores = [str(r.get("total_score")) for r in d.get("matches", [])[:3]]
        return label + " · 评分 " + "/".join(scores)
    if name == "extract_skills":
        return label + " · " + "、".join(list(d.get("evidence", {}))[:6])
    if name == "diagnose_resume":
        return label + " · 待核对 " + ",".join(i["field"] for i in d["issues"])[:70]
    if name == "verify_resume":
        return label + (" · 已核验" if d.get("passed") else " · 待修正")
    if name == "analyze_skill_gap":
        return label + f" · 未体现 {len(d['missing'])} 项"
    if name == "polish_resume":
        return label + " · " + str(d.get("style", ""))[:12]
    for key in ("ids", "changes", "citations", "evidence"):
        if key in d:
            return label + f" · {len(d[key])} 项"
    return label


def compact(scope, values):
    old = scope.checkpoint.memory if scope.checkpoint else TaskMemory()
    turns = list(old.turns)
    if not scope.checkpoint:
        turns.extend(Turn(question=excerpt(q, scope, 240)) for q in scope.messages[:-1])
    results = [
        r if isinstance(r, Result) else Result.model_validate(r)
        for r in values.get("tool_results", [])
    ]
    tools = [excerpt(digest(r), scope, 120) for r in results]
    status = values.get("execution_status", "RUNNING")
    intent = values.get("user_intent") or scope.goal
    # 助手端保留任务结论，避免将候选简历、检索原文等作为下一轮指令。
    outcome = " / ".join([intent or "待澄清", status, *tools[-3:]])[:200]
    if status == "WAITING_INPUT":
        outcome = excerpt(values.get("final_answer", ""), scope, 200)
    turns.append(Turn(question=excerpt(scope.messages[-1], scope, 240), answer=outcome))
    summary = old.summary
    for t in turns[:-4]:
        brief = excerpt(t.question, scope, 84) + " → " + t.answer[:48]
        parts = [s for s in summary.split("\n") if s != brief] + [brief]
        while len("\n".join(parts)) > 600:
            parts.pop(0)
        summary = "\n".join(parts)
    return TaskMemory(
        summary=summary,
        turns=turns[-4:],
        intent=intent,
        status=status,
        plan=values.get("task_plan", []),
        step=values.get("current_step", 0),
        tools=tools,
        resume_id=scope.resume_id,
        version_id=scope.version_id,
        job_id=scope.job_id,
    )


class SessionSaver(BaseCheckpointSaver):
    """每个调用一个实例。通过内部事件把已提交的图状态写回 Java 所有者行。"""

    def __init__(self, scope, emit):
        super().__init__()
        self.scope = scope
        self.emit = emit
        self.thread = f"{scope.user_id}:{scope.session_id}"
        self.latest = scope.checkpoint

    def check(self, config):
        if config["configurable"]["thread_id"] != self.thread:
            raise Halt("会话不匹配")

    async def aget_tuple(self, config):
        self.check(config)
        saved = self.latest
        if not saved:
            return None
        cp = empty_checkpoint()
        cp.update(
            id=saved.id,
            ts=saved.ts,
            channel_values={"memory": saved.memory.model_dump()},
            channel_versions={"memory": saved.version},
        )
        return CheckpointTuple(
            config={
                **config,
                "configurable": {**config["configurable"], "checkpoint_id": saved.id},
            },
            checkpoint=cp,
            metadata={"source": "update", "step": 0, "parents": {}},
            pending_writes=[],
        )

    async def aput(self, config, checkpoint, metadata, new_versions):
        self.check(config)
        values = checkpoint["channel_values"]
        if (
            self.scope.persist_memory
            and values.get("user_id") == self.scope.user_id
            and values.get("session_id") == self.scope.session_id
        ):
            memory = compact(self.scope, values)
            if not self.latest or self.latest.memory != memory:
                self.latest = SavedCheckpoint(
                    thread_id=self.thread,
                    id=checkpoint["id"],
                    ts=checkpoint["ts"],
                    version=self.latest.version + 1 if self.latest else 1,
                    memory=memory,
                )
                await self.emit("checkpoint", checkpoint=self.latest.model_dump(mode="json"))
        return {"configurable": {**config["configurable"], "checkpoint_id": checkpoint["id"]}}

    async def aput_writes(self, config, writes, task_id, task_path=""):
        # 不持久化尚未提交的节点写入，尤其不重放导出与外部请求。
        self.check(config)
