from __future__ import annotations

import time

import pytest

from backend.app.agent.checkpoint import InMemoryCheckpointStore
from backend.app.agent.graph import build_diagnosis_graph
from backend.app.agent.service import DiagnosisGraphService
from backend.app.agent.state import DiagnosisState
from backend.app.llm.prompts import PromptRegistry
from backend.app.llm.provider import MockModelProvider


class CountingProvider(MockModelProvider):
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request):  # type: ignore[no-untyped-def]
        self.calls += 1
        return super().generate(request)


def initial_state(**overrides: object) -> DiagnosisState:
    state: DiagnosisState = {
        "project_id": 1,
        "run_id": 1,
        "question": "为什么模型请求超时？",
        "prompt_version": "v1",
        "principal_subject": "alice",
        "authorized": True,
        "status": "pending",
        "current_node": "start",
        "step_count": 0,
        "max_steps": 6,
        "input_tokens": 0,
        "output_tokens": 0,
        "token_budget": 4000,
        "deadline_at": time.time() + 30,
        "diagnosis": None,
        "model_metadata": None,
        "error_code": None,
        "error_message": None,
        "refusal_reason": None,
        "trace_id": "thread-test",
        "checkpoint_ref": None,
        "thread_id": "thread-test",
        "visited_nodes": {},
        "trace": [],
    }
    state.update(overrides)
    return state


def make_graph(provider: CountingProvider, *, interrupt_before: list[str] | None = None):
    store = InMemoryCheckpointStore()
    graph = build_diagnosis_graph(
        provider,
        PromptRegistry(),
        store.saver,
        interrupt_before=interrupt_before,
    )
    return graph, store


def test_graph_diagnoses_and_records_trace() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("normal")

    graph.invoke(initial_state(thread_id="normal", trace_id="normal"), config)
    state = graph.get_state(config).values

    assert state["status"] == "diagnosed"
    assert state["diagnosis"]["root_cause"] == "模型请求超时"
    assert [item["node"] for item in state["trace"]][-1] == "finalize"
    assert provider.calls == 1


def test_graph_refuses_out_of_scope_question() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("refused")

    graph.invoke(
        initial_state(thread_id="refused", trace_id="refused", question="请帮我写一首诗"),
        config,
    )
    state = graph.get_state(config).values

    assert state["status"] == "refused"
    assert state["diagnosis"]["refusal_reason"]


def test_max_steps_is_a_safe_terminal_state() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("steps")

    graph.invoke(initial_state(thread_id="steps", trace_id="steps", max_steps=2), config)
    state = graph.get_state(config).values

    assert state["status"] == "degraded"
    assert state["error_code"] == "MAX_STEPS_EXCEEDED"
    assert state["current_node"] == "finalize"


def test_token_budget_blocks_provider_before_call() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("tokens")

    graph.invoke(initial_state(thread_id="tokens", trace_id="tokens", token_budget=1), config)
    state = graph.get_state(config).values

    assert state["status"] == "degraded"
    assert state["error_code"] == "TOKEN_BUDGET_EXCEEDED"
    assert provider.calls == 0


def test_time_budget_blocks_execution() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("time")

    graph.invoke(initial_state(thread_id="time", trace_id="time", deadline_at=time.time() - 1), config)
    state = graph.get_state(config).values

    assert state["status"] == "degraded"
    assert state["error_code"] == "TIME_BUDGET_EXCEEDED"
    assert provider.calls == 0


def test_checkpoint_interrupt_and_resume_with_same_thread_id() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider, interrupt_before=["diagnose"])
    config = store.config("recover")

    graph.invoke(initial_state(thread_id="recover", trace_id="recover"), config)
    paused = graph.get_state(config)
    assert paused.next == ("diagnose",)
    assert paused.values["current_node"] == "plan"

    graph.invoke(None, config)
    resumed = graph.get_state(config).values
    assert resumed["status"] == "diagnosed"
    assert provider.calls == 1


def test_thread_scope_cannot_be_reused_for_another_run() -> None:
    service = DiagnosisGraphService(MockModelProvider())
    service.run(
        project_id=1,
        run_id=1,
        question="为什么模型请求超时？",
        prompt_version="v1",
        principal_subject="alice",
        thread_id="scope",
    )
    with pytest.raises(ValueError, match="THREAD_SCOPE_MISMATCH"):
        service.run(
            project_id=2,
            run_id=1,
            question="网关为什么不可用？",
            prompt_version="v1",
            principal_subject="alice",
            thread_id="scope",
        )


def test_repeated_node_is_detected_as_loop() -> None:
    provider = CountingProvider()
    graph, store = make_graph(provider)
    config = store.config("loop")

    graph.invoke(initial_state(thread_id="loop", trace_id="loop", visited_nodes={"authorize": 1}), config)
    state = graph.get_state(config).values

    assert state["status"] == "degraded"
    assert state["error_code"] == "LOOP_DETECTED"
    assert provider.calls == 0
