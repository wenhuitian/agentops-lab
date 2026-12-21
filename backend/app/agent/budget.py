from __future__ import annotations

import time
from dataclasses import dataclass

from backend.app.agent.state import DiagnosisState


@dataclass(frozen=True)
class BudgetDecision:
    allowed: bool
    code: str | None = None
    message: str | None = None


def check_budget(state: DiagnosisState, node: str) -> BudgetDecision:
    """Check hard execution limits before a node performs work."""

    if state.get("status") not in {None, "pending", "running"}:
        return BudgetDecision(False, "TERMINAL_STATE", "任务已经进入终止状态")

    if state.get("step_count", 0) >= state.get("max_steps", 6):
        return BudgetDecision(False, "MAX_STEPS_EXCEEDED", "超过 Agent 最大执行步数")

    deadline_at = state.get("deadline_at")
    if deadline_at is not None and time.time() >= deadline_at:
        return BudgetDecision(False, "TIME_BUDGET_EXCEEDED", "超过 Agent 时间预算")

    visits = state.get("visited_nodes", {})
    if node != "tool_call" and visits.get(node, 0) >= 1:
        return BudgetDecision(False, "LOOP_DETECTED", f"检测到节点重复执行: {node}")

    return BudgetDecision(True)


def estimated_request_tokens(system_prompt: str, user_prompt: str) -> int:
    """Conservative local estimate used before invoking a provider."""

    return max(1, (len(system_prompt) + len(user_prompt) + 3) // 4)


def token_budget_allows(state: DiagnosisState, estimated_tokens: int) -> BudgetDecision:
    used = state.get("input_tokens", 0) + state.get("output_tokens", 0)
    budget = state.get("token_budget", 4000)
    if used + estimated_tokens > budget:
        return BudgetDecision(False, "TOKEN_BUDGET_EXCEEDED", "超过 Agent Token 预算")
    return BudgetDecision(True)
