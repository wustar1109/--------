from __future__ import annotations

from pydantic import BaseModel, Field

from core.models.prompt_design_schema import TaskType


class LLMParsedRequirement(BaseModel):
    subject: str = Field(description="Image subject extracted from user intent.")
    scene: str = Field(description="Concrete scene or visual form to generate.")
    style: list[str] = Field(description="Style, material, rendering, and design language.")
    composition: list[str] = Field(description="Composition, framing, layout, and camera constraints.")
    aspect_ratio: str = Field(description="Aspect ratio such as 9:16, 1:1, or 16:9.")
    count: int = Field(ge=1, le=100, description="Number of images requested.")
    background: str = Field(description="Background requirement.")
    quality_constraints: list[str] = Field(description="Quality and production constraints.")
    forbidden_elements: list[str] = Field(description="Elements that should be avoided.")
    application_scene: list[str] = Field(description="Target use cases such as CMF or wallpaper.")


class LLMPromptVariant(BaseModel):
    variant_id: str
    name: str
    prompt: str
    description: str


class LLMGenerationParams(BaseModel):
    count: int = Field(ge=1, le=100)
    aspect_ratio: str
    width: int = Field(ge=64)
    height: int = Field(ge=64)
    suggested_provider: str
    suggested_model: str
    mode: TaskType
    quality: str | None = None


class PromptDesignLLMOutput(BaseModel):
    task_type: TaskType
    parsed_requirement: LLMParsedRequirement
    optimized_prompt: str
    negative_prompt: str
    prompt_variants: list[LLMPromptVariant]
    generation_params: LLMGenerationParams
    change_summary: list[str]
