from __future__ import annotations

import json
import re
from typing import Protocol

from core.config import LLMSettings, get_llm_settings
from core.models.prompt_design_llm_schema import PromptDesignLLMOutput
from core.models.prompt_design_schema import PromptDesignRequest, PromptDesignResult
from core.models.prompt_design_schema import TaskType
from core.prompts.prompt_design_role_templates import resolve_role_template
from core.prompts.prompt_design_system_prompt import PROMPT_DESIGN_SYSTEM_PROMPT


class PromptDesignLLMClient(Protocol):
    provider: str
    model: str

    @property
    def enabled(self) -> bool:
        ...

    async def generate(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None = None,
    ) -> PromptDesignLLMOutput:
        ...


def create_prompt_design_llm_client(settings: LLMSettings | None = None) -> PromptDesignLLMClient:
    resolved_settings = settings or get_llm_settings()
    if resolved_settings.provider == "siliconflow":
        return SiliconFlowPromptDesignLLMClient(resolved_settings)
    if resolved_settings.provider == "kimi":
        return KimiPromptDesignLLMClient(resolved_settings)
    return OpenAIPromptDesignLLMClient(resolved_settings)


class BasePromptDesignLLMClient:
    provider = "openai"

    def __init__(self, settings: LLMSettings | None = None) -> None:
        self.settings = settings or get_llm_settings()
        self.model = self.settings.model
        self._client = None

    @property
    def enabled(self) -> bool:
        return self.settings.enabled and self.settings.provider == self.provider

    def _build_instructions(self, request: PromptDesignRequest | None = None) -> str:
        role_template = resolve_role_template(
            request.role_template_id if request else None,
            request.custom_role_template_name if request else None,
            request.custom_role_template if request else None,
        )
        return (
            f"{PROMPT_DESIGN_SYSTEM_PROMPT}\n\n"
            f"当前角色模板：{role_template.name}\n{role_template.content}\n\n"
            "你必须输出结构化 JSON 对象，并严格遵守字段要求。"
            "不要输出解释性 Markdown，不要调用任何图像生成工具。"
            "status、版本号和是否进入生成流程由外层 Agent 控制，不要自行确认生成。"
            "如果用户输入是修订请求，应结合 previous_prompt_version 中的主题、比例、数量和质量约束继续优化。"
            "采用 Prompt-Expander 式维度扩展：在不偏离用户意图的前提下，补齐主体形态、场景背景、"
            "构图镜头、光影灰度、材质纹理、氛围和质量约束。"
            "optimized_prompt 只能是可直接用于生图的一段画面描述，不得包含偏好吸收、修改说明、等待确认等元信息。"
            "prompt_variants 至少给出 3 个版本，variant_id 使用 v1、v2、v3 这样的稳定短 ID。"
            "每个 prompt_variant 都要是完整可生图 prompt，并且彼此在构图、材质、灰度层次或加工约束上明确不同。"
            "generation_params.suggested_provider 默认为 comfyui，suggested_model 默认为 flux_or_sdxl。"
        )

    def _build_input(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None,
    ) -> str:
        role_template = resolve_role_template(
            request.role_template_id,
            request.custom_role_template_name,
            request.custom_role_template,
        )
        payload = {
            "request": request.model_dump(mode="json"),
            "role_template": {
                "template_id": role_template.template_id,
                "name": role_template.name,
                "is_custom": role_template.is_custom,
            },
            "previous_prompt_version": previous.model_dump(mode="json") if previous else None,
            "output_contract": {
                "task_type": "classify the request",
                "parsed_requirement": "extract and normalize user requirements",
                "optimized_prompt": "high-quality editable image prompt in Chinese",
                "negative_prompt": "comma-separated negative prompt in Chinese",
                "prompt_variants": "at least 3 editable alternatives",
                "generation_params": "safe suggestions only, no provider call",
                "change_summary": "what was improved or preserved",
            },
        }
        return json.dumps(payload, ensure_ascii=False)

    def _build_chat_system_prompt(self, provider_label: str, request: PromptDesignRequest | None = None) -> str:
        return (
            f"{self._build_instructions(request)}\n\n"
            f"你正在通过 {provider_label} Chat Completions JSON 模式输出结果。"
            "最终回复必须是一个可被 JSON.parse 解析的对象，不能包含 Markdown 代码块。"
            "JSON 必须包含这些顶层字段："
            "task_type, parsed_requirement, optimized_prompt, negative_prompt, "
            "prompt_variants, generation_params, change_summary。"
            "task_type 只能是 text_to_image、image_to_image、reference_redesign、"
            "prompt_optimization、batch_generation。"
            "parsed_requirement 必须包含 subject, scene, style, composition, aspect_ratio, "
            "count, background, quality_constraints, forbidden_elements, application_scene。"
            "prompt_variants 是至少 3 个对象，每个包含 variant_id, name, prompt, description。"
            "generation_params 必须包含 count, aspect_ratio, width, height, "
            "suggested_provider, suggested_model, mode, quality。"
            "optimized_prompt 必须是 120 到 280 个中文字符的单段完整生图提示词。"
            "每个 prompt_variants[].prompt 必须是 120 到 280 个中文字符的单段完整生图提示词。"
            "negative_prompt 至少包含 10 个逗号分隔的负面元素。"
            "如果 aspect_ratio 是 9:16，width 必须小于 height；如果是 16:9，width 必须大于 height。"
        )

    async def _chat_json_completion(
        self,
        provider_label: str,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None,
        temperature: float,
        max_tokens: int = 2200,
    ) -> PromptDesignLLMOutput:
        import httpx

        base_url = (self.settings.base_url or "").rstrip("/")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self._build_chat_system_prompt(provider_label, request)},
                {"role": "user", "content": self._build_input(request, previous)},
            ],
            "response_format": {"type": "json_object"},
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=self.settings.timeout_seconds) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.settings.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

        response.raise_for_status()
        data = response.json()
        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content")
        )
        if not content:
            raise RuntimeError(f"{provider_label} response did not include message content")

        return self._parse_prompt_design_output(content)

    def _strip_json_fence(self, content: str) -> str:
        stripped = content.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
            stripped = re.sub(r"\s*```$", "", stripped)
        return stripped

    def _parse_prompt_design_output(self, content: str) -> PromptDesignLLMOutput:
        stripped = self._strip_json_fence(content)
        try:
            return PromptDesignLLMOutput.model_validate_json(stripped)
        except Exception:
            data = json.loads(stripped)
            normalized = self._normalize_prompt_design_payload(data)
            return PromptDesignLLMOutput.model_validate(normalized)

    def _normalize_prompt_design_payload(self, data: dict) -> dict:
        task_type = data.get("task_type")
        valid_task_types = {item.value for item in TaskType}
        if task_type not in valid_task_types:
            task_type = TaskType.TEXT_TO_IMAGE.value
        data["task_type"] = task_type

        parsed = data.setdefault("parsed_requirement", {})
        for field in ["style", "composition", "quality_constraints", "forbidden_elements", "application_scene"]:
            parsed[field] = self._coerce_string_list(parsed.get(field))
        parsed["subject"] = str(parsed.get("subject") or "抽象视觉主题")
        parsed["scene"] = str(parsed.get("scene") or parsed["subject"])
        parsed["aspect_ratio"] = str(parsed.get("aspect_ratio") or "9:16")
        parsed["count"] = self._coerce_int(parsed.get("count"), default=1)
        parsed["background"] = str(parsed.get("background") or "简洁背景")

        data["optimized_prompt"] = str(data.get("optimized_prompt") or "")
        data["negative_prompt"] = str(data.get("negative_prompt") or "")

        variants = data.get("prompt_variants")
        if isinstance(variants, dict):
            variants = list(variants.values())
        if not isinstance(variants, list):
            variants = []
        normalized_variants = []
        for index, variant in enumerate(variants[:5], start=1):
            if isinstance(variant, str):
                variant = {"prompt": variant}
            if not isinstance(variant, dict):
                continue
            normalized_variants.append(
                {
                    "variant_id": str(variant.get("variant_id") or f"v{index}"),
                    "name": str(variant.get("name") or f"版本{index}"),
                    "prompt": str(variant.get("prompt") or data["optimized_prompt"]),
                    "description": str(variant.get("description") or ""),
                }
            )
        data["prompt_variants"] = normalized_variants

        generation = data.setdefault("generation_params", {})
        generation["count"] = self._coerce_int(generation.get("count"), default=parsed["count"])
        generation["aspect_ratio"] = str(generation.get("aspect_ratio") or parsed["aspect_ratio"])
        generation["width"] = self._coerce_int(generation.get("width"), default=1024)
        generation["height"] = self._coerce_int(generation.get("height"), default=1792)
        generation["suggested_provider"] = str(generation.get("suggested_provider") or "comfyui")
        generation["suggested_model"] = str(generation.get("suggested_model") or "flux_or_sdxl")
        if generation.get("mode") not in valid_task_types:
            generation["mode"] = task_type
        generation["quality"] = generation.get("quality")

        summary = data.get("change_summary")
        if isinstance(summary, dict):
            summary = [str(value) for value in summary.values() if value]
        elif isinstance(summary, str):
            summary = [summary]
        elif not isinstance(summary, list):
            summary = []
        data["change_summary"] = [str(item) for item in summary]

        return data

    def _coerce_string_list(self, value) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item) for item in value if str(item).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            parts = re.split(r"[、,，;；/]+", stripped)
            return [part.strip() for part in parts if part.strip()]
        return [str(value)]

    def _coerce_int(self, value, default: int) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default


class OpenAIPromptDesignLLMClient(BasePromptDesignLLMClient):
    provider = "openai"

    async def generate(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None = None,
    ) -> PromptDesignLLMOutput:
        if not self.enabled:
            raise RuntimeError("OpenAI LLM is disabled or OPENAI_API_KEY is not configured")

        from openai import AsyncOpenAI

        if self._client is None:
            kwargs = {"api_key": self.settings.api_key}
            if self.settings.base_url:
                kwargs["base_url"] = self.settings.base_url
            self._client = AsyncOpenAI(**kwargs)

        response = await self._client.responses.parse(
            model=self.model,
            instructions=self._build_instructions(request),
            input=self._build_input(request, previous),
            text_format=PromptDesignLLMOutput,
            temperature=0.3,
            max_output_tokens=3500,
            timeout=self.settings.timeout_seconds,
        )
        output = getattr(response, "output_parsed", None)
        if output is None:
            raise RuntimeError("OpenAI response did not include parsed structured output")
        return output


class SiliconFlowPromptDesignLLMClient(BasePromptDesignLLMClient):
    provider = "siliconflow"

    async def generate(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None = None,
    ) -> PromptDesignLLMOutput:
        if not self.enabled:
            raise RuntimeError("SiliconFlow LLM is disabled or SILICONFLOW_API_KEY is not configured")
        return await self._chat_json_completion(
            provider_label="SiliconFlow",
            request=request,
            previous=previous,
            temperature=0.3,
        )


class KimiPromptDesignLLMClient(BasePromptDesignLLMClient):
    provider = "kimi"

    async def generate(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None = None,
    ) -> PromptDesignLLMOutput:
        if not self.enabled:
            raise RuntimeError("Kimi LLM is disabled or KIMI_API_KEY is not configured")
        temperature = 1.0 if self.model.startswith("kimi-k2") else 0.3
        return await self._chat_json_completion(
            provider_label="Kimi",
            request=request,
            previous=previous,
            temperature=temperature,
        )
