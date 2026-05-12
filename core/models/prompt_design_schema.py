from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class PromptDesignMode(str, Enum):
    CREATE = "create"
    REVISE = "revise"
    CONFIRM = "confirm"
    MANUAL_EDIT = "manual_edit"


class PromptDesignStatus(str, Enum):
    DRAFT = "DRAFT"
    WAITING_USER_CONFIRMATION = "WAITING_USER_CONFIRMATION"
    USER_REVISING = "USER_REVISING"
    CONFIRMED = "CONFIRMED"
    READY_FOR_GENERATION = "READY_FOR_GENERATION"


class TaskType(str, Enum):
    TEXT_TO_IMAGE = "text_to_image"
    IMAGE_TO_IMAGE = "image_to_image"
    REFERENCE_REDESIGN = "reference_redesign"
    PROMPT_OPTIMIZATION = "prompt_optimization"
    BATCH_GENERATION = "batch_generation"


class ParsedRequirement(BaseModel):
    subject: str | None = None
    scene: str | None = None
    style: list[str] = Field(default_factory=list)
    composition: list[str] = Field(default_factory=list)
    aspect_ratio: str = "9:16"
    count: int = Field(default=1, ge=1, le=100)
    background: str | None = None
    quality_constraints: list[str] = Field(default_factory=list)
    forbidden_elements: list[str] = Field(default_factory=list)
    application_scene: list[str] = Field(default_factory=list)
    reference_image_count: int = Field(default=0, ge=0)


class PromptVariant(BaseModel):
    variant_id: str
    name: str
    prompt: str
    description: str | None = None


class GenerationParams(BaseModel):
    count: int = Field(default=1, ge=1, le=100)
    aspect_ratio: str = "9:16"
    width: int = Field(default=1024, ge=64)
    height: int = Field(default=1792, ge=64)
    suggested_provider: str = "comfyui"
    suggested_model: str = "flux_or_sdxl"
    mode: TaskType = TaskType.TEXT_TO_IMAGE
    quality: str | None = None


class PromptDesignLLMMetadata(BaseModel):
    used: bool = False
    provider: str | None = None
    model: str | None = None
    error: str | None = None


class PromptDesignRequest(BaseModel):
    session_id: str = Field(min_length=1)
    user_input: str = ""
    reference_images: list[str] = Field(default_factory=list)
    user_modified_prompt: str | None = None
    previous_prompt_version_id: str | None = None
    mode: PromptDesignMode = PromptDesignMode.CREATE
    role_template_id: str = "phone_case_texture_expert"
    custom_role_template_name: str | None = None
    custom_role_template: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("user_input", "user_modified_prompt", "custom_role_template_name", "custom_role_template")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()


class PromptDesignResult(BaseModel):
    agent: str = "prompt_design_agent"
    status: PromptDesignStatus
    task_type: TaskType
    parsed_requirement: ParsedRequirement
    optimized_prompt: str
    negative_prompt: str
    prompt_variants: list[PromptVariant] = Field(default_factory=list)
    generation_params: GenerationParams
    change_summary: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    prompt_version_id: str
    previous_prompt_version_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    llm: PromptDesignLLMMetadata = Field(default_factory=PromptDesignLLMMetadata)
    rethink: list[str] = Field(default_factory=list)
    memory: list[str] = Field(default_factory=list)
    role_template_id: str = "phone_case_texture_expert"
    role_template_name: str = "手机后壳纹理提示词专家"
