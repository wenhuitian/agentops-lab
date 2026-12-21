from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelProviderError(RuntimeError):
    """Provider-level failure that must not be presented as a diagnosis."""


@dataclass(frozen=True)
class ModelRequest:
    system_prompt: str
    user_prompt: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ModelResponse:
    raw_text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None


class ModelProvider(Protocol):
    name: str
    model_name: str

    def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate one response. The caller owns parsing and safety validation."""


def _scenario_from_request(request: ModelRequest) -> str:
    explicit_scenario = request.metadata.get("scenario")
    if explicit_scenario:
        return explicit_scenario
    question = request.user_prompt.lower()
    if any(word in question for word in ("超时", "timeout", "timed out")):
        return "timeout"
    if any(word in question for word in ("网关", "gateway", "503", "不可用")):
        return "gateway"
    if any(word in question for word in ("评测器", "evaluator", "judge", "评分")):
        return "evaluator"
    return "unsupported"


class MockModelProvider:
    """Deterministic provider for local contract tests; it is not model evidence."""

    name = "mock"
    model_name = "mock-diagnosis-v1"

    def generate(self, request: ModelRequest) -> ModelResponse:
        scenario = _scenario_from_request(request)
        outputs: dict[str, dict[str, Any]] = {
            "timeout": {
                "schema_version": "diagnosis.v1",
                "status": "diagnosed",
                "summary": "评测运行中的模型请求超过超时阈值。",
                "root_cause": "模型请求超时",
                "confidence": 0.86,
                "evidence": [
                    {
                        "source": "mock.run.status",
                        "quote": "run status=completed; diagnostic fixture=scenario_timeout",
                        "relevance": "仅用于演示结构化输出契约，非真实模型日志。",
                    }
                ],
                "next_actions": ["检查模型上游延迟和超时配置", "回放同一 Run 以确认是否稳定复现"],
                "refusal_reason": None,
            },
            "gateway": {
                "schema_version": "diagnosis.v1",
                "status": "diagnosed",
                "summary": "评测运行访问模型网关时出现不可用信号。",
                "root_cause": "模型网关不可用",
                "confidence": 0.82,
                "evidence": [
                    {
                        "source": "mock.run.status",
                        "quote": "run status=completed; diagnostic fixture=scenario_gateway",
                        "relevance": "仅用于演示结构化输出契约，非真实网关日志。",
                    }
                ],
                "next_actions": ["检查网关健康状态和上游路由", "确认是否触发重试或降级策略"],
                "refusal_reason": None,
            },
            "evaluator": {
                "schema_version": "diagnosis.v1",
                "status": "diagnosed",
                "summary": "评测器阶段失败，需要将模型请求与评测器执行分开排查。",
                "root_cause": "评测器失败",
                "confidence": 0.78,
                "evidence": [
                    {
                        "source": "mock.run.status",
                        "quote": "run status=completed; diagnostic fixture=scenario_evaluator",
                        "relevance": "仅用于演示结构化输出契约，非真实评测器日志。",
                    }
                ],
                "next_actions": ["检查评测器输入契约和版本", "对比 primary model 与 judge/verifier 的错误日志"],
                "refusal_reason": None,
            },
            "unsupported": {
                "schema_version": "diagnosis.v1",
                "status": "refused",
                "summary": "当前证据范围不足以回答该问题。",
                "root_cause": None,
                "confidence": 0.0,
                "evidence": [],
                "next_actions": ["提供模型请求、网关或评测器相关的 Run 证据"],
                "refusal_reason": "问题不属于当前只读诊断范围，不能用常识补齐业务事实。",
            },
        }
        raw_text = json.dumps(outputs[scenario], ensure_ascii=False)
        return ModelResponse(
            raw_text=raw_text,
            provider=self.name,
            model=self.model_name,
            input_tokens=max(1, (len(request.system_prompt) + len(request.user_prompt)) // 4),
            output_tokens=max(1, len(raw_text) // 4),
            finish_reason="stop",
        )


class OpenAICompatibleProvider:
    """Small HTTP adapter for OpenAI-compatible chat-completions APIs.

    This adapter is contract code only in Day 4. It is not called unless all HTTP
    provider settings are explicitly configured, and no live provider is claimed.
    """

    name = "openai-compatible"

    def __init__(self, base_url: str, api_key: str, model_name: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def generate(self, request: ModelRequest) -> ModelResponse:
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        body = json.dumps(payload).encode("utf-8")
        http_request = urllib.request.Request(
            self._endpoint(),
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(http_request, timeout=self.timeout_seconds) as response:
                response_body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ModelProviderError("模型 Provider 请求失败") from exc

        try:
            choice = response_body["choices"][0]
            raw_text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelProviderError("模型 Provider 响应契约无效") from exc
        usage = response_body.get("usage", {})
        return ModelResponse(
            raw_text=raw_text,
            provider=self.name,
            model=response_body.get("model", self.model_name),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            finish_reason=choice.get("finish_reason"),
        )


def create_model_provider(settings: Any) -> ModelProvider:
    if (
        settings.model_provider == "openai-compatible"
        and settings.model_base_url
        and settings.model_api_key
        and settings.model_name
    ):
        return OpenAICompatibleProvider(
            base_url=settings.model_base_url,
            api_key=settings.model_api_key,
            model_name=settings.model_name,
            timeout_seconds=settings.model_timeout_seconds,
        )
    return MockModelProvider()
