from __future__ import annotations

from typing import Literal

from langgraph.graph import END, START, StateGraph

from backend.app.agent.budget import (
    check_budget,
    estimated_request_tokens,
    token_budget_allows,
)
from backend.app.agent.state import DiagnosisState
from backend.app.llm.prompts import PromptRegistry
from backend.app.llm.provider import ModelProvider, ModelProviderError, ModelRequest
from backend.app.llm.schemas import StructuredOutputError, parse_diagnosis
from backend.app.tools.errors import ToolExecutionError
from backend.app.tools.gateway import ToolGateway

Route = Literal["continue", "degrade", "fail", "finalize"]


def _append_trace(state: DiagnosisState, node: str, status: str, **details: object) -> list[dict[str, object]]:
    trace = list(state.get("trace", []))
    trace.append({"node": node, "status": status, "step": state.get("step_count", 0), **details})
    return trace


def _enter_node(state: DiagnosisState, node: str) -> tuple[bool, dict[str, object]]:
    decision = check_budget(state, node)
    if not decision.allowed:
        return False, {
            "status": "degraded",
            "current_node": node,
            "error_code": decision.code,
            "error_message": decision.message,
            "trace": _append_trace(state, node, "budget_exceeded", code=decision.code or "UNKNOWN"),
        }
    visits = dict(state.get("visited_nodes", {}))
    visits[node] = visits.get(node, 0) + 1
    return True, {
        "status": "running",
        "current_node": node,
        "step_count": state.get("step_count", 0) + 1,
        "visited_nodes": visits,
        "trace": _append_trace(state, node, "started"),
    }


def _route_after_state(state: DiagnosisState) -> Route:
    status = state.get("status")
    if status == "degraded":
        return "degrade"
    if status == "failed":
        return "fail"
    return "continue"


def _route_after_select(state: DiagnosisState) -> str:
    if state.get("status") == "degraded":
        return "degrade"
    if state.get("status") == "failed":
        return "fail"
    return "tool_call" if state.get("pending_tools") else "diagnose"


def _route_after_tool(state: DiagnosisState) -> str:
    if state.get("status") == "degraded":
        return "degrade"
    if state.get("status") == "failed":
        return "fail"
    return "tool_call" if state.get("pending_tools") else "diagnose"


def _tool_plan(question: str, run_id: int) -> list[dict[str, object]]:
    scenario = _scenario_from_question(question)
    if scenario in {"timeout", "gateway"}:
        return [
            {"name": "get_run", "arguments": {"run_id": run_id}},
            {"name": "get_logs", "arguments": {"run_id": run_id, "limit": 20}},
        ]
    if scenario == "evaluator":
        return [
            {"name": "get_run", "arguments": {"run_id": run_id}},
            {"name": "get_trial", "arguments": {"run_id": run_id, "trial_id": 1}},
            {"name": "get_logs", "arguments": {"run_id": run_id, "limit": 20}},
        ]
    return []


def _evidence_summary(state: DiagnosisState) -> str:
    results = state.get("tool_results", [])
    if not results:
        return f"project_id={state['project_id']}; run_id={state['run_id']}; source=local-run-record"
    parts: list[str] = []
    for result in results:
        evidence = result.get("evidence", [])
        source = evidence[0].get("source", "unknown") if evidence else result.get("provider", "unknown")
        parts.append(f"tool={result.get('tool')}; status={result.get('status')}; source={source}; data_keys={sorted(result.get('data', {}).keys())}")
    return " | ".join(parts)


def build_diagnosis_graph(
    provider: ModelProvider,
    prompt_registry: PromptRegistry,
    checkpointer: object,
    *,
    interrupt_before: list[str] | None = None,
    tool_gateway: ToolGateway | None = None,
):
    """Build a checkpointed diagnosis graph with a bounded, read-only tool phase."""

    def authorize(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "authorize")
        if not ok:
            return update
        if not state.get("authorized", False):
            update.update(status="failed", error_code="AUTHORIZATION_REQUIRED", error_message="诊断任务未通过项目授权")
        update["trace"] = _append_trace({**state, **update}, "authorize", "completed", authorized=state.get("authorized", False))
        return update

    def plan(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "plan")
        if not ok:
            return update
        update["trace"] = _append_trace({**state, **update}, "plan", "completed", plan="diagnosis.v1")
        return update

    def select_tools(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "select_tools")
        if not ok:
            return update
        pending = _tool_plan(state["question"], state["run_id"]) if tool_gateway else []
        allowed = [str(item["name"]) for item in pending]
        update.update(allowed_tools=allowed, pending_tools=pending, current_tool=None)
        update["trace"] = _append_trace({**state, **update}, "select_tools", "completed", tools=allowed)
        return update

    def tool_call(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "tool_call")
        if not ok:
            return update
        pending = list(state.get("pending_tools", []))
        if not pending or tool_gateway is None:
            update["trace"] = _append_trace({**state, **update}, "tool_call", "skipped")
            return update
        item = pending.pop(0)
        name = str(item["name"])
        arguments = dict(item.get("arguments", {}))
        update["current_tool"] = name
        try:
            result = tool_gateway.execute(
                name,
                arguments,
                principal_subject=state["principal_subject"],
                project_id=state["project_id"],
                run_id=state["run_id"],
                allowed_project_id=state["project_id"],
                allowed_run_id=state["run_id"],
                granted_scopes={"run:read", "trial:read", "logs:read"},
                trace_id=f"{state['trace_id']}:{name}:{len(state.get('tool_results', [])) + 1}",
            )
        except ToolExecutionError as exc:
            update.update(status="failed", error_code=exc.code, error_message=exc.message, pending_tools=pending)
            update["trace"] = _append_trace({**state, **update}, "tool_call", "failed", tool=name, code=exc.code)
            return update
        tool_results = list(state.get("tool_results", []))
        tool_results.append(result.model_dump())
        update.update(pending_tools=pending, current_tool=name, tool_results=tool_results)
        update["tool_calls"] = list(state.get("tool_calls", [])) + [
            {"tool": name, "trace_id": result.trace_id, "status": result.status, "provider": result.provider}
        ]
        update["trace"] = _append_trace({**state, **update}, "tool_call", "completed", tool=name, provider=result.provider, trace_id=result.trace_id)
        return update

    def diagnose(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "diagnose")
        if not ok:
            return update
        prompt = prompt_registry.get("run_diagnosis", state.get("prompt_version", "v1"))
        system_prompt, user_prompt = prompt.render(
            run_id=str(state["run_id"]),
            question=state["question"],
            evidence_summary=_evidence_summary(state),
        )
        estimate = estimated_request_tokens(system_prompt, user_prompt)
        token_decision = token_budget_allows(state, estimate)
        if not token_decision.allowed:
            update.update(status="degraded", error_code=token_decision.code, error_message=token_decision.message)
            update["trace"] = _append_trace({**state, **update}, "diagnose", "budget_exceeded", code=token_decision.code or "UNKNOWN")
            return update
        try:
            response = provider.generate(ModelRequest(system_prompt=system_prompt, user_prompt=user_prompt, metadata={"project_id": str(state["project_id"]), "run_id": str(state["run_id"]), "scenario": _scenario_from_question(state["question"])}))
            result = parse_diagnosis(response.raw_text)
        except ModelProviderError:
            update.update(status="failed", error_code="MODEL_PROVIDER_ERROR", error_message="模型 Provider 暂时不可用")
            update["trace"] = _append_trace({**state, **update}, "diagnose", "failed", code="MODEL_PROVIDER_ERROR")
            return update
        except StructuredOutputError:
            update.update(status="failed", error_code="MODEL_OUTPUT_INVALID", error_message="模型输出无法通过结构化校验")
            update["trace"] = _append_trace({**state, **update}, "diagnose", "failed", code="MODEL_OUTPUT_INVALID")
            return update
        input_tokens = response.input_tokens or estimate
        output_tokens = response.output_tokens or 0
        update.update(
            diagnosis=result.model_dump(),
            model_metadata={"provider": response.provider, "model": response.model, "prompt_version": prompt.version, "input_tokens": response.input_tokens, "output_tokens": response.output_tokens, "finish_reason": response.finish_reason, "tool_count": len(state.get("tool_results", []))},
            input_tokens=state.get("input_tokens", 0) + input_tokens,
            output_tokens=state.get("output_tokens", 0) + output_tokens,
        )
        update["trace"] = _append_trace({**state, **update}, "diagnose", "completed", provider=response.provider, model=response.model)
        return update

    def validate(state: DiagnosisState) -> dict[str, object]:
        ok, update = _enter_node(state, "validate")
        if not ok:
            return update
        diagnosis = state.get("diagnosis")
        if not diagnosis:
            update.update(status="failed", error_code="DIAGNOSIS_MISSING", error_message="没有可交付的结构化诊断结果")
            update["trace"] = _append_trace({**state, **update}, "validate", "failed", code="DIAGNOSIS_MISSING")
            return update
        update.update(status=str(diagnosis.get("status", "failed")))
        update["refusal_reason"] = diagnosis.get("refusal_reason") if diagnosis.get("status") == "refused" else None
        update["trace"] = _append_trace({**state, **update}, "validate", "completed", diagnosis_status=update["status"])
        return update

    def degrade(state: DiagnosisState) -> dict[str, object]:
        if state.get("status") == "degraded":
            return {"current_node": "degrade", "trace": _append_trace(state, "degrade", "completed", code=state.get("error_code"))}
        ok, update = _enter_node(state, "degrade")
        if not ok:
            return {**update, "status": "degraded"}
        update.update(status="degraded")
        update["trace"] = _append_trace({**state, **update}, "degrade", "completed", code=state.get("error_code"))
        return update

    def fail(state: DiagnosisState) -> dict[str, object]:
        if state.get("status") == "failed":
            return {"current_node": "fail", "trace": _append_trace(state, "fail", "completed", code=state.get("error_code"))}
        ok, update = _enter_node(state, "fail")
        if not ok:
            return {**update, "status": "failed"}
        update.update(status="failed")
        update["trace"] = _append_trace({**state, **update}, "fail", "completed", code=state.get("error_code"))
        return update

    def finalize(state: DiagnosisState) -> dict[str, object]:
        update = {"current_node": "finalize", "checkpoint_ref": state.get("thread_id"), "trace": _append_trace(state, "finalize", "completed")}
        if state.get("status") in {"pending", "running"}:
            update.update(status="failed", error_code="UNFINALIZED_STATE", error_message="状态图未产生终态")
        return update

    graph = StateGraph(DiagnosisState)
    for name, node in (("authorize", authorize), ("plan", plan), ("select_tools", select_tools), ("tool_call", tool_call), ("diagnose", diagnose), ("validate", validate), ("degrade", degrade), ("fail", fail), ("finalize", finalize)):
        graph.add_node(name, node)
    graph.add_edge(START, "authorize")
    graph.add_conditional_edges("authorize", _route_after_state, {"continue": "plan", "degrade": "degrade", "fail": "fail", "finalize": "finalize"})
    def route_after_plan(state: DiagnosisState) -> str:
        route = _route_after_state(state)
        if route != "continue":
            return route
        return "diagnose" if tool_gateway is None else "select_tools"

    graph.add_conditional_edges("plan", route_after_plan, {"continue": "select_tools", "select_tools": "select_tools", "diagnose": "diagnose", "degrade": "degrade", "fail": "fail", "finalize": "finalize"})
    graph.add_conditional_edges("select_tools", _route_after_select, {"tool_call": "tool_call", "diagnose": "diagnose", "degrade": "degrade", "fail": "fail"})
    graph.add_conditional_edges("tool_call", _route_after_tool, {"tool_call": "tool_call", "diagnose": "diagnose", "degrade": "degrade", "fail": "fail"})
    graph.add_conditional_edges("diagnose", _route_after_state, {"continue": "validate", "degrade": "degrade", "fail": "fail", "finalize": "finalize"})
    graph.add_conditional_edges("validate", _route_after_state, {"continue": "finalize", "degrade": "degrade", "fail": "fail", "finalize": "finalize"})
    graph.add_edge("degrade", "finalize")
    graph.add_edge("fail", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer, interrupt_before=interrupt_before)


def _scenario_from_question(question: str) -> str:
    normalized = question.lower()
    if any(word in normalized for word in ("超时", "timeout", "timed out")):
        return "timeout"
    if any(word in normalized for word in ("网关", "gateway", "503", "不可用")):
        return "gateway"
    if any(word in normalized for word in ("评测器", "evaluator", "judge", "评分")):
        return "evaluator"
    return "unsupported"
