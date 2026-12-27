"""每个请求独立构图，控制面只接受 Pydantic 决策，不接受模型提交的状态。"""

import asyncio
import json
import time

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .gateway import OpenAIModel
from .memory import SessionSaver
from .schema import Action, AgentState, Classification, Halt, Plan, Result, Review
from .tools import TOOLS, verify

GOALS = {
    "diagnose": "diagnose_resume",
    "skills": "extract_skills",
    "recommend": "match_job",
    "match": "match_job",
    "gap": "analyze_skill_gap",
    "compare": "compare_resume",
    "search": "search_jobs",
    "parse": "parse_resume",
    "knowledge": "retrieve_knowledge",
    "polish": "verify_resume",
    "export": "export_resume",
}


def dependencies(s):
    deps = {
        "diagnose_resume": ["parse_resume"],
        "extract_skills": ["parse_resume"],
        "match_job": ["extract_skills"],
        "analyze_skill_gap": ["match_job"],
        "polish_resume": ["parse_resume", "retrieve_knowledge"],
        "verify_resume": ["polish_resume"],
    }
    if s.job_id:
        deps["polish_resume"].insert(0, "match_job")
    if s.user_intent == "recommend" or not s.job_id:
        deps["match_job"].append("search_jobs")
    if s.user_intent == "recommend":
        deps["search_jobs"] = ["extract_skills"]
    return deps


def expand_plan(s, requested):
    """补齐模型所选工具的前置依赖，保留顺序和可选工具，不代替下一步决策。"""
    steps = []

    def visit(tool):
        if s.result(tool) is not None or tool in steps:
            return
        for requirement in dependencies(s).get(tool, []):
            visit(requirement)
        steps.append(tool)

    for name in requested:
        visit(name)
    return steps


def local_plan(s):
    return expand_plan(s, [GOALS[s.user_intent]] if s.user_intent in GOALS else [])


def catalog(s, c, ready=False):
    available = {}
    # 目标限定最小权限；仅提供依赖的闭包，不规定模型调用顺序。
    relevant = set()

    def grant(tool):
        if tool in relevant:
            return
        relevant.add(tool)
        for dep in dependencies(s).get(tool, []):
            grant(dep)

    if s.user_intent in GOALS:
        grant(GOALS[s.user_intent])
        if s.user_intent in {"match", "recommend", "polish"}:
            grant("analyze_skill_gap")
        if s.user_intent in {"diagnose", "gap"}:
            grant("retrieve_knowledge")
        if s.user_intent == "diagnose":
            grant("extract_skills")
    for name, t in TOOLS.items():
        if relevant and name not in relevant:
            continue
        if name not in c.allowed_tools or (
            name == "export_resume" and not (c.confirmed_export and c.goal == "export")
        ):
            continue
        if ready and any(s.result(d) is None for d in dependencies(s).get(name, [])):
            continue
        available[name] = [t.description, list(t.params.model_fields)]
        if not ready and s.user_intent:
            available[name].append(dependencies(s).get(name, []))
    return available


def wait(reason):
    return {"execution_status": "WAITING_INPUT", "final_answer": reason}


def build(c, cfg, model, emit):
    async def decide(node, s):
        return await asyncio.wait_for(model.decide(node, s, catalog(s, c, node == "agent")), 18)

    async def intent_router(s: AgentState):
        intent = c.goal or Classification.model_validate(await decide("intent_router", s)).intent
        if intent == "clarify":
            return wait("请说明需要诊断、推荐、润色、比较还是其他求职帮助。")
        if intent not in {"search", "knowledge"} and not c.resume_id:
            return wait("请点击添加简历，并选择本次使用的版本。")
        if intent == "export" and not c.confirmed_export:
            return wait("请在工具菜单中选择导出并确认简历版本。")
        if intent in {"match", "gap", "polish"} and not c.job_id:
            return wait("请选择一个目标岗位，再继续处理。")
        return {"user_intent": intent}

    async def planner(s: AgentState):
        requested = Plan.model_validate(await decide("planner", s)).steps if model else []
        plan = expand_plan(s, requested) if model else local_plan(s)
        if not set(plan).issubset(catalog(s, c)):
            raise Halt("规划包含未授权工具")
        await emit("plan_created", summary="计划 · " + " → ".join(plan) if plan else "需要补充信息")
        return {"task_plan": plan}

    async def agent(s: AgentState):
        if (
            s.tool_results
            and s.tool_results[-1].name == "search_jobs"
            and s.result("search_jobs") == {"ids": []}
        ):
            return wait("没有符合条件的岗位，请修改关键词或放宽筛选条件。")
        if s.tool_results and s.tool_results[-1].name == "polish_resume" and s.polish_result:
            action = Action(tool="verify_resume")
        elif s.review_result and not s.review_result.passed:
            action = Action(
                tool="polish_resume", args={"style": "分点" if s.retry_count == 1 else "突出技能"}
            )
        elif model:
            action = Action.model_validate(await decide("agent", s))
        else:
            pending = local_plan(s)
            if (
                c.knowledge
                and s.user_intent in {"diagnose", "gap"}
                and s.result(GOALS[s.user_intent])
                and s.result("retrieve_knowledge") is None
            ):
                pending = ["retrieve_knowledge"]
            name = pending[0] if pending else "finish"
            args = {}
            if name == "search_jobs":
                args = {"keyword": s.messages[-1][:48] if s.messages[-1] != "*" else ""}
            if name == "retrieve_knowledge":
                if s.user_intent == "knowledge":
                    args = {"query": s.messages[-1][:120]}
                elif s.user_intent == "diagnose":
                    args = {"query": "简历常见问题 写作规范 完整性 求职意向"}
                elif s.user_intent == "gap":
                    best = s.match_result[0]
                    args = {
                        "query": (best["title"] + " 岗位技能要求 " + " ".join(best["missing"]))[
                            :120
                        ]
                    }
                else:
                    args = {"query": "STAR 法则 项目经历写作技巧 职责与成果"}
            action = Action(tool=name, args=args)
        if action.tool == "ask":
            return wait("请补充简历附件、目标岗位或更具体的求职目标。")
        if action.tool != "finish" and s.current_step >= c.max_tools:
            return wait("本轮已达到工具上限，请缩小任务范围。")
        return {"action": action}

    async def tool_executor(s: AgentState):
        name = s.action.tool
        tool = TOOLS[name]
        started = time.monotonic()
        await emit("tool_started", tool=name, summary=tool.description)
        update = {"current_step": s.current_step + 1}
        status = "ok"
        data = {}
        try:
            if name not in catalog(s, c, True):
                raise Halt("工具未授权或缺少前置结果")
            args = tool.params.model_validate(s.action.args)
            key = json.dumps(
                [name, args.model_dump(), s.retry_count], ensure_ascii=False, sort_keys=True
            )
            if key in s.seen:
                raise Halt("检测到无进展的重复调用，任务已停止")
            update["seen"] = s.seen + [key]
            data, summary = await asyncio.wait_for(tool.run(s, c, args, cfg), 20)
            if name == "parse_resume":
                update["resume_data"] = data["resume"]
            if name == "match_job":
                update["match_result"] = data["matches"]
            if name == "polish_resume":
                update.update(polish_result=data, review_result=None)
            if name == "verify_resume":
                update["review_result"] = Review.model_validate(data)
        except (ConnectionError, OSError) as e:
            status = "failed"
            summary = "工具暂不可用"
            if isinstance(e, TimeoutError) or any(
                r.name == name and r.status == "failed" for r in s.tool_results
            ):
                update.update(wait(summary + "，请稍后重试"))
            else:
                update["seen"] = s.seen
                await asyncio.sleep(0.1)
        except (ValidationError, Halt) as e:
            status = "denied"
            summary = str(e) if isinstance(e, Halt) else "工具参数不合法"
            update.update(wait(summary))
        except Exception:  # noqa: BLE001 - 第三方工具异常不返回原文
            status = "failed"
            summary = "工具处理失败，请检查输入文件或服务配置"
            update.update(execution_status="FAILED", final_answer=summary)
        record = Result(
            name=name,
            status=status,
            summary=summary,
            data=data,
            duration_ms=int((time.monotonic() - started) * 1000),
        )
        update["tool_results"] = s.tool_results + [record]
        await emit(
            "tool_completed",
            tool=name,
            status=status,
            summary=summary,
            durationMs=record.duration_ms,
        )
        return update

    async def reviewer(s: AgentState):
        await emit("review_started", summary="核验结果与原始证据")
        if s.polish_result:
            review = verify(s, c)
            if not review.passed:
                await emit("review_started", summary="审核未通过 · " + "；".join(review.issues))
                if s.retry_count >= 2:
                    return {
                        **wait(
                            "已停止自动修正。"
                            + "；".join(review.issues)
                            + "。请核对原文，选择保留原版或补充事实后重试。"
                        ),
                        "review_result": review,
                        "polish_result": None,
                    }
                return {
                    "retry_count": s.retry_count + 1,
                    "review_result": review,
                    "polish_result": None,
                }
        if not s.result(GOALS[s.user_intent]):
            return wait("尚未取得所需证据，请检查所选材料并重试。")
        if s.user_intent == "polish" and not s.polish_result:
            return wait("没有可核实的候选。")
        return {"review_result": Review(passed=True), "execution_status": "SUCCEEDED"}

    async def final_response(s: AgentState):
        answer = s.final_answer
        if s.execution_status == "SUCCEEDED":
            lines = [
                r.summary
                for r in s.tool_results
                if r.status == "ok" and r.name not in {"polish_resume", "verify_resume"}
            ]
            if s.polish_result:
                lines.append(
                    "已通过事实核验，以下为候选，未覆盖原简历。\n" + s.polish_result["after"][:2000]
                )
            diff = s.result("compare_resume")
            if diff:
                lines.extend(
                    f"{d['path']}：{d['before'][:80]} → {d['after'][:80]}" for d in diff["changes"]
                )
            if s.match_result:
                first = s.match_result[0]
                lines.append(
                    "首选岗位依据（多维融合）\n"
                    + " · ".join(
                        k
                        + " "
                        + (
                            f"{v:.2f} 分 · 权重 {first['weights'][k]:.1%}"
                            if v is not None
                            else "不计分"
                        )
                        + (
                            "（信息不足）"
                            if first["score_details"][k]["status"] == "INSUFFICIENT_EVIDENCE"
                            else ""
                        )
                        for k, v in first["dimension_scores"].items()
                    )
                    + "\n未体现技能："
                    + ("、".join(first["missing"]) or "无明确缺项")
                    + "\n明确未掌握："
                    + ("、".join(first["explicitly_lacking"]) or "无")
                    + "\n评分版本 "
                    + first["algorithm_version"]
                )
            if s.user_intent == "parse":
                lines.append(
                    "请核对解析正文，未自动保存。\n" + s.resume_data.get("text", "")[:1600]
                )
            answer = "\n\n".join(lines)[:6000]
        return {"final_answer": answer}

    def route(s):
        if s.execution_status != "RUNNING":
            return "final_response"
        if s.action and s.action.tool == "finish":
            return "reviewer"
        return "tool_executor"

    graph = StateGraph(AgentState)
    for fn in (intent_router, planner, agent, tool_executor, reviewer, final_response):
        graph.add_node(fn.__name__, fn)
    graph.add_edge(START, "intent_router")
    graph.add_conditional_edges(
        "intent_router",
        lambda s: "planner" if s.execution_status == "RUNNING" else "final_response",
    )
    graph.add_edge("planner", "agent")
    graph.add_conditional_edges("agent", route)
    graph.add_conditional_edges(
        "tool_executor",
        lambda s: (
            "final_response"
            if s.execution_status != "RUNNING"
            else "reviewer"
            if s.review_result and s.action.tool == "verify_resume"
            else "agent"
        ),
    )
    graph.add_conditional_edges(
        "reviewer", lambda s: "agent" if s.execution_status == "RUNNING" else "final_response"
    )
    graph.add_edge("final_response", END)
    return graph.compile(checkpointer=SessionSaver(c, emit))


async def execute(c, cfg, emit, model=None):
    if model is None and not c.goal:
        if cfg.agent_mode == "mock":
            from .mock_model import MockModel

            model = MockModel()
        else:
            model = OpenAIModel(cfg, c)
    initial = AgentState(
        user_id=c.user_id,
        session_id=c.session_id,
        messages=c.messages,
        resume_id=c.resume_id,
        job_id=c.job_id,
    )
    async with asyncio.timeout(120):
        result = await build(c, cfg, model, emit).ainvoke(
            initial.model_dump(exclude={"memory"}),
            {"recursion_limit": 32, "configurable": {"thread_id": f"{c.user_id}:{c.session_id}"}},
            durability="sync",
        )
    return AgentState.model_validate(result)
