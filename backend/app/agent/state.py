from __future__ import annotations

from typing import TypedDict


class DiagnosisState(TypedDict, total=False):
    """Serializable state carried by the Day 5 diagnosis graph.

    The state intentionally contains only JSON-like values. Database sessions,
    model clients and other process-local objects stay outside the checkpoint.
    """

    project_id: int
    run_id: int
    question: str
    prompt_version: str
    principal_subject: str
    authorized: bool

    status: str
    current_node: str
    step_count: int
    max_steps: int
    input_tokens: int
    output_tokens: int
    token_budget: int
    deadline_at: float | None

    diagnosis: dict[str, object] | None
    model_metadata: dict[str, object] | None
    error_code: str | None
    error_message: str | None
    refusal_reason: str | None
    trace_id: str
    checkpoint_ref: str | None
    thread_id: str

    visited_nodes: dict[str, int]
    trace: list[dict[str, object]]
    allowed_tools: list[str]
    pending_tools: list[dict[str, object]]
    current_tool: str | None
    tool_calls: list[dict[str, object]]
    tool_results: list[dict[str, object]]
