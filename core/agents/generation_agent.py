from __future__ import annotations

import json
from pathlib import Path

from core.agents.prompt_design_agent import PromptDesignAgent
from core.models.generation_schema import (
    GenerationRequest,
    GenerationResult,
    GenerationStatus,
    ProviderHealth,
)
from core.models.prompt_design_schema import PromptDesignResult, PromptDesignStatus
from core.providers.comfyui_provider import new_generation_id
from core.providers.provider_registry import ProviderRegistry


class GenerationAgent:
    """
    Generation Agent.

    只负责把已确认的 PromptDesignResult 交给图像生成 Provider。
    不负责提示词优化、质量评分、自动重试或图库管理。
    """

    def __init__(
        self,
        provider_registry: ProviderRegistry | None = None,
        history_path: str | Path | None = None,
    ) -> None:
        self.name = "generation_agent"
        self.provider_registry = provider_registry or ProviderRegistry()
        self._history_path = Path(history_path) if history_path else None
        self._history: dict[str, GenerationResult] = self._load_history()

    async def run(
        self,
        request: GenerationRequest,
        prompt_agent: PromptDesignAgent,
    ) -> GenerationResult:
        generation_id = new_generation_id()
        prompt = self._find_prompt(prompt_agent, request)
        if not prompt:
            result = self._rejected_result(
                request=request,
                generation_id=generation_id,
                message=f"Prompt version not found: {request.prompt_version_id}",
            )
            self._store_result(result)
            return result

        if prompt.status != PromptDesignStatus.READY_FOR_GENERATION:
            result = self._rejected_result(
                request=request,
                generation_id=generation_id,
                message=(
                    "Prompt must be READY_FOR_GENERATION before generation. "
                    f"Current status: {prompt.status.value}"
                ),
                prompt=prompt,
            )
            self._store_result(result)
            return result

        try:
            provider = self.provider_registry.get(request.provider)
            result = await provider.generate(request, prompt, generation_id)
        except Exception as exc:
            result = self._rejected_result(
                request=request,
                generation_id=generation_id,
                message=f"{type(exc).__name__}: {exc}",
                prompt=prompt,
            )

        self._store_result(result)
        return result

    def get_result(self, generation_id: str) -> GenerationResult | None:
        return self._history.get(generation_id)

    async def refresh_result(self, generation_id: str) -> GenerationResult | None:
        result = self.get_result(generation_id)
        if not result:
            return None
        provider = self.provider_registry.get(result.provider)
        refreshed = await provider.refresh(result)
        if refreshed != result:
            self._store_result(refreshed)
        return refreshed

    def list_results(self, session_id: str | None = None) -> list[GenerationResult]:
        results = list(self._history.values())
        if session_id:
            results = [result for result in results if result.session_id == session_id]
        return sorted(results, key=lambda item: item.created_at)

    async def provider_health(self) -> list[ProviderHealth]:
        return await self.provider_registry.health()

    def _store_result(self, result: GenerationResult) -> None:
        self._history[result.generation_id] = result
        self._save_history()

    def _load_history(self) -> dict[str, GenerationResult]:
        if not self._history_path or not self._history_path.exists():
            return {}
        try:
            data = json.loads(self._history_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}

        history: dict[str, GenerationResult] = {}
        for generation_id, item in data.items():
            if not isinstance(item, dict):
                continue
            try:
                result = GenerationResult.model_validate(item)
            except Exception:
                continue
            history[str(generation_id)] = result
        return history

    def _save_history(self) -> None:
        if not self._history_path:
            return
        payload = {
            generation_id: result.model_dump(mode="json")
            for generation_id, result in self._history.items()
        }
        self._history_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _find_prompt(
        self,
        prompt_agent: PromptDesignAgent,
        request: GenerationRequest,
    ) -> PromptDesignResult | None:
        for prompt in prompt_agent.get_history(request.session_id):
            if prompt.prompt_version_id == request.prompt_version_id:
                return prompt
        for session_id in list(getattr(prompt_agent, "_history", {}).keys()):
            for prompt in prompt_agent.get_history(session_id):
                if prompt.prompt_version_id == request.prompt_version_id:
                    return prompt
        return None

    def _rejected_result(
        self,
        request: GenerationRequest,
        generation_id: str,
        message: str,
        prompt: PromptDesignResult | None = None,
    ) -> GenerationResult:
        params = prompt.generation_params if prompt else None
        return GenerationResult(
            generation_id=generation_id,
            status=GenerationStatus.REJECTED,
            provider=request.provider,
            session_id=request.session_id,
            prompt_version_id=request.prompt_version_id,
            error=message,
            prompt=prompt.optimized_prompt if prompt else "",
            negative_prompt=prompt.negative_prompt if prompt else "",
            width=params.width if params else 0,
            height=params.height if params else 0,
            count=params.count if params else 0,
            metadata={"rejected": True},
        )
