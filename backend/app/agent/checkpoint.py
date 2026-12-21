from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver


class InMemoryCheckpointStore:
    """Local checkpoint store for Day 5 experiments.

    MemorySaver is deliberately scoped to the process. It proves the LangGraph
    checkpoint contract and interrupt/resume behavior, but it is not a durable
    production store. A later day can replace this adapter with PostgreSQL.
    """

    def __init__(self) -> None:
        self.saver = MemorySaver()

    @staticmethod
    def config(thread_id: str) -> dict[str, dict[str, str]]:
        return {"configurable": {"thread_id": thread_id}}

    def read(self, graph: Any, thread_id: str) -> Any:
        return graph.get_state(self.config(thread_id))
