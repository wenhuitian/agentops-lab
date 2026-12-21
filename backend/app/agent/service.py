from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

from backend.app.agent.checkpoint import InMemoryCheckpointStore
from backend.app.agent.graph import build_diagnosis_graph
from backend.app.agent.state import DiagnosisState
from backend.app.llm.prompts import PromptRegistry
from backend.app.llm.provider import ModelProvider
from backend.app.tools.gateway import ToolGateway


class DiagnosisGraphService:
    """Runs the Day 5 graph and exposes checkpoint-aware execution helpers."""

    def __init__(self, provider: ModelProvider, prompt_registry: PromptRegistry | None = None, tool_gateway: ToolGateway | None = None) -> None:
        self.provider = provider
        self.prompt_registry = prompt_registry or PromptRegistry()
        self.tool_gateway = tool_gateway
        self.checkpoints = InMemoryCheckpointStore()
        self.graph = build_diagnosis_graph(provider, self.prompt_registry, self.checkpoints.saver, tool_gateway=tool_gateway)

    def checkpoint(self, thread_id: str) -> Any:
        return self.checkpoints.read(self.graph, thread_id)

    def run(
        self,
        *,
        project_id: int,
        run_id: int,
        question: str,
        prompt_version: str,
        principal_subject: str,
        thread_id: str,
        max_steps: int = 10,
        token_budget: int = 4000,
        timeout_seconds: float = 30.0,
    ) -> DiagnosisState:
        config = self.checkpoints.config(thread_id)
        existing = self.graph.get_state(config)
        if existing.values:
            existing_project = existing.values.get("project_id")
            existing_run = existing.values.get("run_id")
            if (existing_project, existing_run) != (project_id, run_id):
                raise ValueError("THREAD_SCOPE_MISMATCH")
        initial: DiagnosisState = {
            "project_id": project_id,
            "run_id": run_id,
            "question": question,
            "prompt_version": prompt_version,
            "principal_subject": principal_subject,
            "authorized": True,
            "status": "pending",
            "current_node": "start",
            "step_count": 0,
            "max_steps": max_steps,
            "input_tokens": 0,
            "output_tokens": 0,
            "token_budget": token_budget,
            "deadline_at": time.time() + timeout_seconds,
            "diagnosis": None,
            "model_metadata": None,
            "error_code": None,
            "error_message": None,
            "refusal_reason": None,
            "trace_id": thread_id,
            "checkpoint_ref": None,
            "thread_id": thread_id,
            "visited_nodes": {},
            "trace": [],
            "allowed_tools": [],
            "pending_tools": [],
            "current_tool": None,
            "tool_calls": [],
            "tool_results": [],
        }
        self.graph.invoke(initial, config)
        snapshot = self.graph.get_state(config)
        return snapshot.values

    def run_updates(self, **kwargs: object) -> Iterator[dict[str, object]]:
        """Yield LangGraph update envelopes for a diagnostic run."""

        thread_id = str(kwargs["thread_id"])
        config = self.checkpoints.config(thread_id)
        initial = {
            **kwargs,
            "authorized": True,
            "status": "pending",
            "current_node": "start",
            "step_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "diagnosis": None,
            "model_metadata": None,
            "error_code": None,
            "error_message": None,
            "refusal_reason": None,
            "trace_id": thread_id,
            "checkpoint_ref": None,
            "thread_id": thread_id,
            "visited_nodes": {},
            "trace": [],
            "allowed_tools": [],
            "pending_tools": [],
            "current_tool": None,
            "tool_calls": [],
            "tool_results": [],
            "deadline_at": time.time() + float(kwargs.get("timeout_seconds", 30.0)),
        }
        yield from self.graph.stream(initial, config, stream_mode="updates")
