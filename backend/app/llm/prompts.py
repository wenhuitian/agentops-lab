from dataclasses import dataclass


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: str
    system_template: str
    user_template: str

    def render(self, **values: str) -> tuple[str, str]:
        return self.system_template, self.user_template.format(**values)


class PromptRegistry:
    """Versioned prompt registry with explicit lookup instead of string literals in routes."""

    def __init__(self) -> None:
        self._templates = {
            ("run_diagnosis", "v1"): PromptTemplate(
                name="run_diagnosis",
                version="v1",
                system_template=(
                    "你是 AgentOps Lab 的只读评测排障助手。只能根据给定证据回答；证据不足时必须拒答。"
                    "必须输出符合 diagnosis.v1 JSON 契约的对象，不输出 Markdown。"
                ),
                user_template=(
                    "请诊断 Run {run_id}。用户问题：{question}\n"
                    "当前可用证据摘要：{evidence_summary}\n"
                    "请区分模型请求、网关和评测器故障，不要虚构未提供的日志。"
                ),
            )
        }

    def get(self, name: str = "run_diagnosis", version: str = "v1") -> PromptTemplate:
        try:
            return self._templates[(name, version)]
        except KeyError as exc:
            raise KeyError(f"未知 Prompt: {name}@{version}") from exc
