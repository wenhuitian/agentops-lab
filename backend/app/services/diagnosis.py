from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.auth import Principal
from backend.app.errors import AppError
from backend.app.llm.prompts import PromptRegistry
from backend.app.llm.provider import (
    ModelProvider,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
)
from backend.app.llm.schemas import (
    DiagnosisResult,
    StructuredOutputError,
    parse_diagnosis,
)
from backend.app.repositories.project import ProjectRepository


class DiagnosisService:
    def __init__(
        self,
        provider: ModelProvider,
        prompt_registry: PromptRegistry | None = None,
        repository: ProjectRepository | None = None,
    ) -> None:
        self.provider = provider
        self.prompt_registry = prompt_registry or PromptRegistry()
        self.repository = repository or ProjectRepository()

    def ensure_run_access(self, session: Session, project_id: int, run_id: int, principal: Principal) -> None:
        project = self.repository.get_project(session, project_id)
        if project is None:
            raise AppError("PROJECT_NOT_FOUND", "项目不存在", status_code=404)
        if self.repository.role_for_subject(session, project_id, principal.subject) is None:
            raise AppError("PROJECT_FORBIDDEN", "无权访问该项目", status_code=403)
        run = self.repository.get_run(session, project_id, run_id)
        if run is None:
            raise AppError("RUN_NOT_FOUND", "Run 不存在或不属于该项目", status_code=404)

    def diagnose(
        self,
        session: Session,
        project_id: int,
        run_id: int,
        principal: Principal,
        question: str,
        prompt_version: str = "v1",
    ) -> tuple[DiagnosisResult, ModelResponse, str]:
        self.ensure_run_access(session, project_id, run_id, principal)
        prompt = self.prompt_registry.get("run_diagnosis", prompt_version)
        system_prompt, user_prompt = prompt.render(
            run_id=str(run_id),
            question=question,
            evidence_summary=f"project_id={project_id}; run_id={run_id}; source=local-run-record",
        )
        try:
            model_response = self.provider.generate(
                ModelRequest(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    metadata={
                        "project_id": str(project_id),
                        "run_id": str(run_id),
                        "scenario": self._scenario_from_question(question),
                    },
                )
            )
        except ModelProviderError as exc:
            raise AppError(
                "MODEL_PROVIDER_ERROR",
                "模型 Provider 暂时不可用",
                status_code=502,
            ) from exc
        try:
            result = parse_diagnosis(model_response.raw_text)
        except StructuredOutputError as exc:
            raise AppError(
                "MODEL_OUTPUT_INVALID",
                "模型输出无法通过结构化校验",
                status_code=502,
            ) from exc
        return result, model_response, prompt.version


    @staticmethod
    def _scenario_from_question(question: str) -> str:
        normalized = question.lower()
        if any(word in normalized for word in ("超时", "timeout", "timed out")):
            return "timeout"
        if any(word in normalized for word in ("网关", "gateway", "503", "不可用")):
            return "gateway"
        if any(word in normalized for word in ("评测器", "evaluator", "judge", "评分")):
            return "evaluator"
        return "unsupported"

    @staticmethod
    def response_metadata(model_response: ModelResponse, prompt_version: str) -> dict[str, object]:
        return {
            "provider": model_response.provider,
            "model": model_response.model,
            "prompt_version": prompt_version,
            "input_tokens": model_response.input_tokens,
            "output_tokens": model_response.output_tokens,
            "finish_reason": model_response.finish_reason,
        }
