from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class GenerationStatus(str, Enum):
    REJECTED = "REJECTED"
    QUEUED = "QUEUED"
    GENERATING = "GENERATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class GeneratedImage(BaseModel):
    image_id: str
    path: str | None = None
    url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GenerationRequest(BaseModel):
    session_id: str = Field(min_length=1)
    prompt_version_id: str = Field(min_length=1)
    provider: str = "comfyui"
    workflow: dict[str, Any] | None = None
    dry_run: bool = False
    context: dict[str, Any] = Field(default_factory=dict)


class ProviderHealth(BaseModel):
    provider: str
    status: str
    enabled: bool
    mock: bool = False
    base_url: str | None = None
    workflow_configured: bool = False
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GenerationResult(BaseModel):
    generation_id: str
    status: GenerationStatus
    provider: str
    session_id: str
    prompt_version_id: str
    provider_job_id: str | None = None
    images: list[GeneratedImage] = Field(default_factory=list)
    error: str | None = None
    prompt: str
    negative_prompt: str
    width: int
    height: int
    count: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)
