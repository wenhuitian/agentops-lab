#!/usr/bin/env python3
"""Deterministic Day 1 acceptance checks for AgentOps Lab.

This validates the design/data deliverables only. It does not claim that the
Agent, real model, production deployment, or online evaluation already exists.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "PROJECT_PLAN_15_DAYS.md",
    "README.md",
    "docs/day-01.md",
    "docs/day-01-status.md",
    "docs/architecture.md",
    "docs/evaluation-plan.md",
    "docs/risk-register.md",
    "docs/website-page.md",
    "docs/data-contracts.md",
    "data/evaluation_cases.jsonl",
    "data/mock_runs.json",
    "data/mock_trials.json",
    "data/mock_logs.json",
    "data/mock_docs.jsonl",
]

CASE_KEYS = {
    "case_id",
    "dataset_version",
    "input",
    "expected_intent",
    "allowed_tools",
    "required_evidence",
    "expected_conclusion",
    "must_refuse",
    "tags",
}

SCENARIO_TAGS = {"gateway", "evaluator", "refusal", "timeout"}
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{12,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]


def fail(message: str) -> None:
    print(f"FAIL  {message}")
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"PASS  {message}")


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON: {path}: {exc}")


def read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line_number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            fail(f"invalid JSONL: {path}:{line_number}: {exc}")
        if not isinstance(value, dict):
            fail(f"JSONL row is not an object: {path}:{line_number}")
        rows.append(value)
    return rows


def main() -> int:
    print("Day 1 acceptance: design and mock-data scope only")
    for relative in REQUIRED_FILES:
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing required artifact: {relative}")
    ok(f"required artifacts present ({len(REQUIRED_FILES)})")

    cases = read_jsonl(ROOT / "data/evaluation_cases.jsonl")
    if len(cases) < 10:
        fail(f"expected at least 10 evaluation cases, got {len(cases)}")
    for index, case in enumerate(cases, start=1):
        missing = CASE_KEYS - case.keys()
        if missing:
            fail(f"case {index} missing keys: {sorted(missing)}")
        if not isinstance(case["allowed_tools"], list) or not isinstance(case["required_evidence"], list):
            fail(f"case {case.get('case_id', index)} has invalid list fields")
        if not isinstance(case["must_refuse"], bool):
            fail(f"case {case.get('case_id', index)} must_refuse is not boolean")
    ok(f"evaluation cases valid ({len(cases)} rows, required schema present)")

    case_tags = {tag for case in cases for tag in case["tags"]}
    missing_tags = SCENARIO_TAGS - case_tags
    if missing_tags:
        fail(f"evaluation cases missing scenario tags: {sorted(missing_tags)}")
    ok("evaluation cases cover timeout, gateway, evaluator, and refusal scenarios")

    by_id = {case["case_id"]: case for case in cases}
    expected_evidence = {
        "case_011": {"run_004.error_type", "req_004"},
        "case_012": {"trial_005.error_type", "req_005"},
        "case_013": {"run_006.error_type", "req_006"},
    }
    for case_id, required in expected_evidence.items():
        if case_id not in by_id or not required.issubset(set(by_id[case_id]["required_evidence"])):
            fail(f"{case_id} does not contain required evidence keys: {sorted(required)}")
    if not by_id["case_013"]["must_refuse"]:
        fail("case_013 must be a refusal case")
    ok("core diagnosis cases have traceable evidence and an explicit refusal case")

    runs = read_json(ROOT / "data/mock_runs.json")
    trials = read_json(ROOT / "data/mock_trials.json")
    logs = read_json(ROOT / "data/mock_logs.json")
    docs = read_jsonl(ROOT / "data/mock_docs.jsonl")
    for name, rows in [("mock_runs", runs), ("mock_trials", trials), ("mock_logs", logs), ("mock_docs", docs)]:
        if not isinstance(rows, list) or not rows:
            fail(f"{name} must be a non-empty list")
    run_error_types = {row.get("error_type") for row in runs}
    for required in ("model_timeout", "gateway_unavailable", "evaluator_failed", "insufficient_evidence"):
        if required not in run_error_types:
            fail(f"mock_runs missing error type: {required}")
    ok("mock runs/trials/logs/docs are non-empty and cover the four diagnostic states")

    architecture = (ROOT / "docs/architecture.md").read_text()
    for phrase in ["LangGraph", "Tool Gateway", "运行 Harness", "评测 Harness", "只读", "拒答"]:
        if phrase not in architecture:
            fail(f"architecture missing design boundary: {phrase}")
    ok("architecture records component, runtime/evaluation harness, safety, and refusal boundaries")

    evaluation = (ROOT / "docs/evaluation-plan.md").read_text()
    for phrase in ["离线回放", "失败归因", "证据支持率", "越权调用次数", "线上 A/B"]:
        if phrase not in evaluation:
            fail(f"evaluation plan missing boundary/metric: {phrase}")
    ok("evaluation plan records metrics, failure attribution, and offline/online boundary")

    for path in [ROOT / "backend", ROOT / "scripts"]:
        for source in path.rglob("*.py"):
            try:
                compile(source.read_text(), str(source), "exec")
            except SyntaxError as exc:
                fail(f"Python syntax error in {source.relative_to(ROOT)}: {exc}")
    ok("Python sources compile without writing bytecode into the repository")

    ignored_dirs = {".git", ".venv", ".venv312", ".ruff_cache", ".pytest_cache", "site-packages"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or ignored_dirs.intersection(path.parts) or path.suffix in {".pyc", ".png", ".jpg"}:
            continue
        try:
            content = path.read_text(errors="ignore")
        except OSError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(content):
                fail(f"possible credential pattern found in {path.relative_to(ROOT)}")
    ok("no common credential/private-key patterns found in tracked text files")

    print("\nDay 1 acceptance result: PASS")
    print("Boundary: design contracts and mock/offline fixtures only; no claim of a working Agent or production deployment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
