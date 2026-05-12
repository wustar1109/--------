from __future__ import annotations

import os
from dataclasses import dataclass


SILICONFLOW_DEFAULT_BASE_URL = "https://api.siliconflow.cn/v1"
SILICONFLOW_DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4-Flash"
KIMI_DEFAULT_BASE_URL = "https://api.moonshot.cn/v1"
KIMI_DEFAULT_MODEL = "moonshot-v1-8k"
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
COMFYUI_DEFAULT_BASE_URL = "http://127.0.0.1:8188"


def _env_bool(name: str, default: bool) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default

    return raw_value.strip().lower() not in {"0", "false", "no", "off"}


@dataclass(frozen=True)
class LLMSettings:
    enabled: bool
    provider: str
    model: str
    api_key: str | None
    base_url: str | None
    timeout_seconds: float


@dataclass(frozen=True)
class ComfyUISettings:
    enabled: bool
    mock: bool
    base_url: str
    workflow_path: str | None
    timeout_seconds: float


def get_llm_settings() -> LLMSettings:
    provider = os.getenv("PROMPT_DESIGN_LLM_PROVIDER", "openai").strip().lower()

    if provider == "siliconflow":
        api_key = os.getenv("SILICONFLOW_API_KEY") or os.getenv("OPENAI_API_KEY")
        model = (
            os.getenv("PROMPT_DESIGN_LLM_MODEL")
            or os.getenv("SILICONFLOW_MODEL")
            or SILICONFLOW_DEFAULT_MODEL
        )
        base_url = (
            os.getenv("SILICONFLOW_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or SILICONFLOW_DEFAULT_BASE_URL
        )
    elif provider in {"kimi", "moonshot"}:
        provider = "kimi"
        api_key = (
            os.getenv("KIMI_API_KEY")
            or os.getenv("MOONSHOT_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
        model = (
            os.getenv("PROMPT_DESIGN_LLM_MODEL")
            or os.getenv("KIMI_MODEL")
            or os.getenv("MOONSHOT_MODEL")
            or KIMI_DEFAULT_MODEL
        )
        base_url = (
            os.getenv("KIMI_BASE_URL")
            or os.getenv("MOONSHOT_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or KIMI_DEFAULT_BASE_URL
        )
    else:
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("PROMPT_DESIGN_LLM_MODEL") or OPENAI_DEFAULT_MODEL
        base_url = os.getenv("OPENAI_BASE_URL")

    return LLMSettings(
        enabled=_env_bool("PROMPT_DESIGN_LLM_ENABLED", True) and bool(api_key),
        provider=provider,
        model=model.strip(),
        api_key=api_key,
        base_url=base_url.strip() if base_url else None,
        timeout_seconds=float(os.getenv("PROMPT_DESIGN_LLM_TIMEOUT_SECONDS", "20")),
    )


def get_comfyui_settings() -> ComfyUISettings:
    return ComfyUISettings(
        enabled=_env_bool("COMFYUI_ENABLED", False),
        mock=_env_bool("COMFYUI_MOCK", True),
        base_url=(os.getenv("COMFYUI_BASE_URL") or COMFYUI_DEFAULT_BASE_URL).strip().rstrip("/"),
        workflow_path=(os.getenv("COMFYUI_WORKFLOW_PATH") or "").strip() or None,
        timeout_seconds=float(os.getenv("COMFYUI_TIMEOUT_SECONDS", "30")),
    )
