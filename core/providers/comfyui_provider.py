from __future__ import annotations

import copy
import json
import uuid
from pathlib import Path
from typing import Protocol
from urllib.parse import urlencode

from core.config import ComfyUISettings, get_comfyui_settings
from core.models.generation_schema import (
    GeneratedImage,
    GenerationRequest,
    GenerationResult,
    GenerationStatus,
    ProviderHealth,
)
from core.models.prompt_design_schema import PromptDesignResult


class GenerationProvider(Protocol):
    name: str

    async def generate(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
    ) -> GenerationResult:
        ...

    async def health(self) -> ProviderHealth:
        ...

    async def refresh(self, result: GenerationResult) -> GenerationResult:
        ...


class ComfyUIProvider:
    name = "comfyui"
    MODEL_REFERENCE_KEYS = {
        "ckpt_name",
        "clip_name",
        "control_net_name",
        "lora_name",
        "model_name",
        "unet_name",
        "vae_name",
    }

    def __init__(self, settings: ComfyUISettings | None = None) -> None:
        self.settings = settings or get_comfyui_settings()

    async def health(self) -> ProviderHealth:
        workflow_configured = bool(self.settings.workflow_path)
        workflow_metadata = self._workflow_health_metadata()
        if self.settings.mock:
            return ProviderHealth(
                provider=self.name,
                status="mock",
                enabled=self.settings.enabled,
                mock=True,
                base_url=self.settings.base_url,
                workflow_configured=workflow_configured,
                metadata={"reason": "COMFYUI_MOCK=true", **workflow_metadata},
            )
        if not self.settings.enabled:
            return ProviderHealth(
                provider=self.name,
                status="disabled",
                enabled=False,
                mock=False,
                base_url=self.settings.base_url,
                workflow_configured=workflow_configured,
                metadata=workflow_metadata,
            )

        try:
            import httpx

            async with httpx.AsyncClient(timeout=self.settings.timeout_seconds) as client:
                response = await client.get(f"{self.settings.base_url}/system_stats")
            response.raise_for_status()
            return ProviderHealth(
                provider=self.name,
                status="connected",
                enabled=True,
                mock=False,
                base_url=self.settings.base_url,
                workflow_configured=workflow_configured,
                metadata={"system_stats": response.json(), **workflow_metadata},
            )
        except Exception as exc:
            return ProviderHealth(
                provider=self.name,
                status="unavailable",
                enabled=True,
                mock=False,
                base_url=self.settings.base_url,
                workflow_configured=workflow_configured,
                error=f"{type(exc).__name__}: {exc}",
                metadata=workflow_metadata,
            )

    async def refresh(self, result: GenerationResult) -> GenerationResult:
        if result.status != GenerationStatus.GENERATING or not result.provider_job_id:
            return result

        try:
            import httpx

            async with httpx.AsyncClient(timeout=self.settings.timeout_seconds) as client:
                response = await client.get(f"{self.settings.base_url}/history/{result.provider_job_id}")
            response.raise_for_status()
            history = response.json()
        except Exception as exc:
            return result.model_copy(
                update={
                    "metadata": {
                        **result.metadata,
                        "history_refresh_error": f"{type(exc).__name__}: {exc}",
                    }
                }
            )

        entry = self._history_entry(history, result.provider_job_id)
        if not entry:
            return result.model_copy(
                update={
                    "metadata": {
                        **result.metadata,
                        "history_checked": True,
                        "history_pending": True,
                    }
                }
            )

        images = self._images_from_history_entry(entry, result.generation_id)
        status_info = entry.get("status") if isinstance(entry, dict) else None
        metadata = {
            **result.metadata,
            "history_checked": True,
            "history_pending": False,
            "history_status": status_info,
        }
        if images:
            return result.model_copy(
                update={
                    "status": GenerationStatus.COMPLETED,
                    "images": images,
                    "metadata": metadata,
                }
            )

        if self._history_reports_failure(status_info):
            return result.model_copy(
                update={
                    "status": GenerationStatus.FAILED,
                    "error": self._history_error_message(status_info),
                    "metadata": metadata,
                }
            )

        if self._history_reports_completed(status_info):
            return result.model_copy(
                update={
                    "status": GenerationStatus.FAILED,
                    "error": "ComfyUI completed the prompt but did not return image outputs.",
                    "metadata": metadata,
                }
            )

        return result.model_copy(update={"metadata": metadata})

    async def generate(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
    ) -> GenerationResult:
        if request.dry_run or self.settings.mock or not self.settings.enabled:
            return self._mock_result(request, prompt, generation_id)

        workflow = self._resolve_workflow(request, prompt)
        if not workflow:
            return self._failed_result(
                request=request,
                prompt=prompt,
                generation_id=generation_id,
                message=(
                    "ComfyUI workflow is not configured. Provide request.workflow "
                    "or set COMFYUI_WORKFLOW_PATH when COMFYUI_MOCK=false."
                ),
            )

        try:
            return await self._submit_workflow(request, prompt, generation_id, workflow)
        except Exception as exc:
            return self._failed_result(
                request=request,
                prompt=prompt,
                generation_id=generation_id,
                message=f"{type(exc).__name__}: {exc}",
            )

    async def _submit_workflow(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
        workflow: dict,
    ) -> GenerationResult:
        import httpx

        payload = {
            "prompt": workflow,
            "client_id": generation_id,
        }
        async with httpx.AsyncClient(timeout=self.settings.timeout_seconds) as client:
            response = await client.post(f"{self.settings.base_url}/prompt", json=payload)
        response.raise_for_status()
        data = response.json()
        provider_job_id = str(data.get("prompt_id") or data.get("number") or "")

        return self._base_result(
            request=request,
            prompt=prompt,
            generation_id=generation_id,
            status=GenerationStatus.GENERATING,
            provider_job_id=provider_job_id or None,
            metadata={
                "base_url": self.settings.base_url,
                "provider_response": data,
                "workflow_submitted": True,
                "workflow_source": "request" if request.workflow else self.settings.workflow_path,
            },
        )

    def _resolve_workflow(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
    ) -> dict | None:
        if request.workflow:
            return self._inject_workflow_values(copy.deepcopy(request.workflow), prompt)
        if not self.settings.workflow_path:
            return None

        path = Path(self.settings.workflow_path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        return self._inject_workflow_values(data, prompt)

    def _load_workflow_template(self) -> dict | None:
        if not self.settings.workflow_path:
            return None
        path = Path(self.settings.workflow_path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _workflow_health_metadata(self) -> dict:
        workflow = self._load_workflow_template()
        if workflow is None:
            return {
                "workflow_path": self.settings.workflow_path,
                "workflow_models": [],
            }
        return {
            "workflow_path": self.settings.workflow_path,
            "workflow_models": self._extract_model_references(workflow),
            "workflow_node_classes": self._extract_node_classes(workflow),
        }

    def _extract_model_references(self, value) -> list[str]:
        references: set[str] = set()

        def visit(item) -> None:
            if isinstance(item, dict):
                for key, nested in item.items():
                    if key in self.MODEL_REFERENCE_KEYS and isinstance(nested, str):
                        references.add(nested)
                    visit(nested)
            elif isinstance(item, list):
                for nested in item:
                    visit(nested)

        visit(value)
        return sorted(references)

    def _extract_node_classes(self, workflow: dict) -> list[str]:
        classes = {
            str(node.get("class_type"))
            for node in workflow.values()
            if isinstance(node, dict) and node.get("class_type")
        }
        return sorted(classes)

    def _inject_workflow_values(self, value, prompt: PromptDesignResult):
        params = prompt.generation_params
        replacements = {
            "prompt": prompt.optimized_prompt,
            "positive_prompt": prompt.optimized_prompt,
            "negative_prompt": prompt.negative_prompt,
            "width": params.width,
            "height": params.height,
            "count": params.count,
            "batch_size": params.count,
        }
        if isinstance(value, dict):
            return {key: self._inject_workflow_values(item, prompt) for key, item in value.items()}
        if isinstance(value, list):
            return [self._inject_workflow_values(item, prompt) for item in value]
        if isinstance(value, str):
            stripped = value.strip()
            for key, replacement in replacements.items():
                placeholder = "{{" + key + "}}"
                if stripped == placeholder:
                    return replacement
                value = value.replace(placeholder, str(replacement))
        return value

    def _history_entry(self, history, provider_job_id: str) -> dict | None:
        if isinstance(history, dict):
            entry = history.get(provider_job_id)
            if isinstance(entry, dict):
                return entry
            if "outputs" in history or "status" in history:
                return history
        return None

    def _images_from_history_entry(
        self,
        entry: dict,
        generation_id: str,
    ) -> list[GeneratedImage]:
        images: list[GeneratedImage] = []
        outputs = entry.get("outputs", {})
        if not isinstance(outputs, dict):
            return images

        for node_id, output in outputs.items():
            if not isinstance(output, dict):
                continue
            for index, image in enumerate(output.get("images", []) or [], start=1):
                if not isinstance(image, dict):
                    continue
                filename = str(image.get("filename") or "").strip()
                if not filename:
                    continue
                subfolder = str(image.get("subfolder") or "")
                image_type = str(image.get("type") or "output")
                query = urlencode(
                    {
                        "filename": filename,
                        "subfolder": subfolder,
                        "type": image_type,
                    }
                )
                images.append(
                    GeneratedImage(
                        image_id=f"{generation_id}_{node_id}_{index:03d}",
                        path=f"{image_type}/{subfolder}/{filename}".replace("//", "/"),
                        url=f"{self.settings.base_url}/view?{query}",
                        metadata={
                            "node_id": str(node_id),
                            "filename": filename,
                            "subfolder": subfolder,
                            "type": image_type,
                        },
                    )
                )
        return images

    def _history_reports_failure(self, status_info) -> bool:
        if not isinstance(status_info, dict):
            return False
        status_text = str(status_info.get("status_str") or status_info.get("status") or "").lower()
        return status_text in {"error", "failed", "failure"}

    def _history_reports_completed(self, status_info) -> bool:
        if not isinstance(status_info, dict):
            return False
        if status_info.get("completed") is True:
            return True
        status_text = str(status_info.get("status_str") or status_info.get("status") or "").lower()
        return status_text in {"success", "completed", "complete"}

    def _history_error_message(self, status_info) -> str:
        if not isinstance(status_info, dict):
            return "ComfyUI generation failed."
        messages = status_info.get("messages")
        if messages:
            return f"ComfyUI generation failed: {messages}"
        status_text = status_info.get("status_str") or status_info.get("status")
        return f"ComfyUI generation failed: {status_text or 'unknown error'}"

    def _mock_result(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
    ) -> GenerationResult:
        image_count = max(1, prompt.generation_params.count)
        images = [
            GeneratedImage(
                image_id=f"{generation_id}_image_{index:03d}",
                path=f"mock://comfyui/{generation_id}/image_{index:03d}.png",
                metadata={"mock": True},
            )
            for index in range(1, image_count + 1)
        ]
        return self._base_result(
            request=request,
            prompt=prompt,
            generation_id=generation_id,
            status=GenerationStatus.COMPLETED,
            images=images,
            metadata={
                "mock": True,
                "reason": "COMFYUI_MOCK=true, COMFYUI_ENABLED=false, or request.dry_run=true",
                "base_url": self.settings.base_url,
            },
        )

    def _failed_result(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
        message: str,
    ) -> GenerationResult:
        return self._base_result(
            request=request,
            prompt=prompt,
            generation_id=generation_id,
            status=GenerationStatus.FAILED,
            error=message,
            metadata={"base_url": self.settings.base_url},
        )

    def _base_result(
        self,
        request: GenerationRequest,
        prompt: PromptDesignResult,
        generation_id: str,
        status: GenerationStatus,
        provider_job_id: str | None = None,
        images: list[GeneratedImage] | None = None,
        error: str | None = None,
        metadata: dict | None = None,
    ) -> GenerationResult:
        params = prompt.generation_params
        return GenerationResult(
            generation_id=generation_id,
            status=status,
            provider=self.name,
            session_id=request.session_id,
            prompt_version_id=prompt.prompt_version_id,
            provider_job_id=provider_job_id,
            images=images or [],
            error=error,
            prompt=prompt.optimized_prompt,
            negative_prompt=prompt.negative_prompt,
            width=params.width,
            height=params.height,
            count=params.count,
            metadata=metadata or {},
        )


def new_generation_id() -> str:
    return f"gen_{uuid.uuid4().hex[:12]}"
