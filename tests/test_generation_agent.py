from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from core.agents.generation_agent import GenerationAgent
from core.agents.prompt_design_agent import PromptDesignAgent
from core.config import ComfyUISettings
from core.models.generation_schema import (
    GeneratedImage,
    GenerationRequest,
    GenerationResult,
    GenerationStatus,
    ProviderHealth,
)
from core.models.prompt_design_schema import PromptDesignMode, PromptDesignRequest, PromptDesignStatus
from core.providers.comfyui_provider import ComfyUIProvider
from core.providers.provider_registry import ProviderRegistry
from main import app


class DisabledLLMClient:
    provider = "test"
    model = "disabled"
    enabled = False

    async def generate(self, request, previous=None):
        raise AssertionError("disabled LLM should not be called")


class RefreshingProvider:
    name = "comfyui"

    async def generate(self, request, prompt, generation_id):
        return GenerationResult(
            generation_id=generation_id,
            status=GenerationStatus.GENERATING,
            provider=self.name,
            session_id=request.session_id,
            prompt_version_id=prompt.prompt_version_id,
            provider_job_id="provider_job_001",
            prompt=prompt.optimized_prompt,
            negative_prompt=prompt.negative_prompt,
            width=prompt.generation_params.width,
            height=prompt.generation_params.height,
            count=prompt.generation_params.count,
        )

    async def refresh(self, result):
        return result.model_copy(
            update={
                "status": GenerationStatus.COMPLETED,
                "images": [
                    GeneratedImage(
                        image_id=f"{result.generation_id}_9_001",
                        url="http://comfyui.example/view?filename=result.png&type=output",
                    )
                ],
            }
        )

    async def health(self):
        return ProviderHealth(
            provider=self.name,
            status="connected",
            enabled=True,
            mock=False,
        )


def run(coro):
    return asyncio.run(coro)


def test_generation_rejects_unconfirmed_prompt() -> None:
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_reject",
                user_input="生成一张灰度鲸影局部特写，9:16",
            )
        )
    )

    result = run(
        GenerationAgent().run(
            GenerationRequest(
                session_id="generation_reject",
                prompt_version_id=created.prompt_version_id,
            ),
            prompt_agent,
        )
    )

    assert created.status == PromptDesignStatus.WAITING_USER_CONFIRMATION
    assert result.status == GenerationStatus.REJECTED
    assert "READY_FOR_GENERATION" in (result.error or "")


def test_generation_uses_mock_comfyui_for_confirmed_prompt(monkeypatch) -> None:
    monkeypatch.setenv("COMFYUI_MOCK", "true")
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_confirmed",
                user_input="生成两张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_confirmed",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )

    result = run(
        GenerationAgent().run(
            GenerationRequest(
                session_id="generation_confirmed",
                prompt_version_id=confirmed.prompt_version_id,
            ),
            prompt_agent,
        )
    )

    assert confirmed.status == PromptDesignStatus.READY_FOR_GENERATION
    assert result.status == GenerationStatus.COMPLETED
    assert result.provider == "comfyui"
    assert result.prompt_version_id == confirmed.prompt_version_id
    assert len(result.images) == confirmed.generation_params.count
    assert result.images[0].path and result.images[0].path.startswith("mock://comfyui/")


def test_generation_api_create_from_confirmed_prompt(monkeypatch) -> None:
    from core.api import generation, prompt_design

    monkeypatch.setenv("COMFYUI_MOCK", "true")
    prompt_design.agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    generation.generation_agent = GenerationAgent()
    client = TestClient(app)

    created_response = client.post(
        "/api/prompt-design/create",
        json={
            "session_id": "generation_api",
            "user_input": "生成一张灰度鲸影局部特写，9:16",
        },
    )
    created = created_response.json()

    confirmed_response = client.post(
        "/api/prompt-design/confirm",
        json={
            "session_id": "generation_api",
            "user_input": "确认",
            "previous_prompt_version_id": created["prompt_version_id"],
        },
    )
    confirmed = confirmed_response.json()

    generation_response = client.post(
        "/api/generation/create",
        json={
            "session_id": "generation_api",
            "prompt_version_id": confirmed["prompt_version_id"],
            "provider": "comfyui",
        },
    )

    assert generation_response.status_code == 200
    data = generation_response.json()
    assert data["status"] == "COMPLETED"
    assert data["provider"] == "comfyui"
    assert data["prompt_version_id"] == confirmed["prompt_version_id"]
    assert data["images"]


def test_generation_api_can_fetch_result(monkeypatch) -> None:
    from core.api import generation, prompt_design

    monkeypatch.setenv("COMFYUI_MOCK", "true")
    prompt_design.agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    generation.generation_agent = GenerationAgent()
    client = TestClient(app)

    created = client.post(
        "/api/prompt-design/create",
        json={"session_id": "generation_fetch", "user_input": "生成一张灰度纹理图，9:16"},
    ).json()
    confirmed = client.post(
        "/api/prompt-design/confirm",
        json={
            "session_id": "generation_fetch",
            "user_input": "确认",
            "previous_prompt_version_id": created["prompt_version_id"],
        },
    ).json()
    generated = client.post(
        "/api/generation/create",
        json={
            "session_id": "generation_fetch",
            "prompt_version_id": confirmed["prompt_version_id"],
        },
    ).json()

    fetched = client.get(f"/api/generation/{generated['generation_id']}")

    assert fetched.status_code == 200
    assert fetched.json()["generation_id"] == generated["generation_id"]


def test_generation_refreshes_generating_result_to_completed() -> None:
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_refresh",
                user_input="生成一张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_refresh",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )
    agent = GenerationAgent(provider_registry=ProviderRegistry({"comfyui": RefreshingProvider()}))
    generated = run(
        agent.run(
            GenerationRequest(
                session_id="generation_refresh",
                prompt_version_id=confirmed.prompt_version_id,
            ),
            prompt_agent,
        )
    )
    refreshed = run(agent.refresh_result(generated.generation_id))

    assert generated.status == GenerationStatus.GENERATING
    assert refreshed is not None
    assert refreshed.status == GenerationStatus.COMPLETED
    assert refreshed.images[0].url == "http://comfyui.example/view?filename=result.png&type=output"


def test_generation_api_get_refreshes_generating_result(monkeypatch) -> None:
    from core.api import generation, prompt_design

    prompt_design.agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    generation.generation_agent = GenerationAgent(
        provider_registry=ProviderRegistry({"comfyui": RefreshingProvider()})
    )
    client = TestClient(app)

    created = client.post(
        "/api/prompt-design/create",
        json={"session_id": "generation_api_refresh", "user_input": "生成一张灰度纹理图，9:16"},
    ).json()
    confirmed = client.post(
        "/api/prompt-design/confirm",
        json={
            "session_id": "generation_api_refresh",
            "user_input": "确认",
            "previous_prompt_version_id": created["prompt_version_id"],
        },
    ).json()
    generated = client.post(
        "/api/generation/create",
        json={
            "session_id": "generation_api_refresh",
            "prompt_version_id": confirmed["prompt_version_id"],
        },
    ).json()

    fetched = client.get(f"/api/generation/{generated['generation_id']}")

    assert generated["status"] == "GENERATING"
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "COMPLETED"
    assert fetched.json()["images"][0]["url"] == "http://comfyui.example/view?filename=result.png&type=output"


def test_prompt_history_persists_for_generation_after_agent_restart(tmp_path) -> None:
    history_path = tmp_path / "prompt_history.json"
    first_prompt_agent = PromptDesignAgent(
        llm_client=DisabledLLMClient(),
        history_path=history_path,
    )
    created = run(
        first_prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_persisted",
                user_input="生成一张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        first_prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_persisted",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )

    restarted_prompt_agent = PromptDesignAgent(
        llm_client=DisabledLLMClient(),
        history_path=history_path,
    )
    result = run(
        GenerationAgent().run(
            GenerationRequest(
                session_id="generation_persisted",
                prompt_version_id=confirmed.prompt_version_id,
            ),
            restarted_prompt_agent,
        )
    )

    assert result.status == GenerationStatus.COMPLETED
    assert result.prompt_version_id == confirmed.prompt_version_id


def test_comfyui_workflow_template_injects_prompt_values(tmp_path) -> None:
    workflow_path = tmp_path / "workflow.json"
    workflow_path.write_text(
        """
{
  "positive": {"inputs": {"text": "{{prompt}}"}},
  "negative": {"inputs": {"text": "{{negative_prompt}}"}},
  "latent": {"inputs": {"width": "{{width}}", "height": "{{height}}", "batch_size": "{{count}}"}},
  "note": "render {{width}} by {{height}}"
}
""",
        encoding="utf-8",
    )
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="workflow_template",
                user_input="生成两张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="workflow_template",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )
    provider = ComfyUIProvider(
        ComfyUISettings(
            enabled=True,
            mock=False,
            base_url="http://127.0.0.1:8188",
            workflow_path=str(workflow_path),
            timeout_seconds=1,
        )
    )

    workflow = provider._resolve_workflow(
        GenerationRequest(
            session_id="workflow_template",
            prompt_version_id=confirmed.prompt_version_id,
        ),
        confirmed,
    )

    assert workflow is not None
    assert workflow["positive"]["inputs"]["text"] == confirmed.optimized_prompt
    assert workflow["negative"]["inputs"]["text"] == confirmed.negative_prompt
    assert workflow["latent"]["inputs"]["width"] == confirmed.generation_params.width
    assert workflow["latent"]["inputs"]["height"] == confirmed.generation_params.height
    assert workflow["latent"]["inputs"]["batch_size"] == confirmed.generation_params.count
    assert str(confirmed.generation_params.width) in workflow["note"]


def test_z_image_workflow_template_injects_generation_values() -> None:
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="z_image_template",
                user_input="生成两张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="z_image_template",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )
    provider = ComfyUIProvider(
        ComfyUISettings(
            enabled=True,
            mock=False,
            base_url="http://127.0.0.1:8188",
            workflow_path="docs/comfyui_z_image_workflow.json",
            timeout_seconds=1,
        )
    )

    workflow = provider._resolve_workflow(
        GenerationRequest(
            session_id="z_image_template",
            prompt_version_id=confirmed.prompt_version_id,
        ),
        confirmed,
    )

    assert workflow is not None
    assert workflow["67"]["inputs"]["text"] == confirmed.optimized_prompt
    assert workflow["71"]["inputs"]["text"] == confirmed.negative_prompt
    assert workflow["68"]["inputs"]["width"] == confirmed.generation_params.width
    assert workflow["68"]["inputs"]["height"] == confirmed.generation_params.height
    assert workflow["68"]["inputs"]["batch_size"] == confirmed.generation_params.count


def test_generation_provider_status_reports_mock(monkeypatch) -> None:
    from core.api import generation

    monkeypatch.setenv("COMFYUI_MOCK", "true")
    generation.generation_agent = GenerationAgent()
    client = TestClient(app)

    response = client.get("/api/generation/providers/status")

    assert response.status_code == 200
    data = response.json()
    assert data[0]["provider"] == "comfyui"
    assert data[0]["status"] == "mock"
    assert data[0]["mock"] is True


def test_comfyui_provider_status_reports_workflow_model_dependencies() -> None:
    provider = ComfyUIProvider(
        ComfyUISettings(
            enabled=False,
            mock=True,
            base_url="http://127.0.0.1:8188",
            workflow_path="docs/comfyui_z_image_workflow.json",
            timeout_seconds=1,
        )
    )

    health = run(provider.health())

    assert health.workflow_configured is True
    assert health.metadata["workflow_path"] == "docs/comfyui_z_image_workflow.json"
    assert "qwen_3_4b.safetensors" in health.metadata["workflow_models"]
    assert "ae.safetensors" in health.metadata["workflow_models"]
    assert "z_image_turbo_bf16.safetensors" in health.metadata["workflow_models"]
    assert "res_multistep" not in health.metadata["workflow_models"]
    assert "ModelSamplingAuraFlow" in health.metadata["workflow_node_classes"]
    assert "EmptySD3LatentImage" in health.metadata["workflow_node_classes"]


def test_comfyui_history_entry_extracts_image_urls() -> None:
    provider = ComfyUIProvider(
        ComfyUISettings(
            enabled=True,
            mock=False,
            base_url="http://172.16.10.111:8188",
            workflow_path="docs/comfyui_z_image_workflow.json",
            timeout_seconds=1,
        )
    )

    images = provider._images_from_history_entry(
        {
            "outputs": {
                "9": {
                    "images": [
                        {
                            "filename": "z-image_00001_.png",
                            "subfolder": "",
                            "type": "output",
                        }
                    ]
                }
            },
            "status": {"status_str": "success", "completed": True},
        },
        "gen_test",
    )

    assert len(images) == 1
    assert images[0].image_id == "gen_test_9_001"
    assert images[0].url == "http://172.16.10.111:8188/view?filename=z-image_00001_.png&subfolder=&type=output"
    assert images[0].metadata["node_id"] == "9"


def test_generation_history_persists_after_agent_restart(tmp_path) -> None:
    generation_history_path = tmp_path / "generation_history.json"
    prompt_agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_history",
                user_input="生成一张灰度鲸影局部特写，9:16",
            )
        )
    )
    confirmed = run(
        prompt_agent.run(
            PromptDesignRequest(
                session_id="generation_history",
                user_input="确认",
                previous_prompt_version_id=created.prompt_version_id,
                mode=PromptDesignMode.CONFIRM,
            )
        )
    )

    first_agent = GenerationAgent(history_path=generation_history_path)
    generated = run(
        first_agent.run(
            GenerationRequest(
                session_id="generation_history",
                prompt_version_id=confirmed.prompt_version_id,
            ),
            prompt_agent,
        )
    )
    restarted_agent = GenerationAgent(history_path=generation_history_path)

    persisted = restarted_agent.get_result(generated.generation_id)

    assert persisted is not None
    assert persisted.generation_id == generated.generation_id
    assert persisted.images[0].path == generated.images[0].path
    assert restarted_agent.list_results("generation_history")[0].generation_id == generated.generation_id


def test_generation_api_lists_session_results(monkeypatch) -> None:
    from core.api import generation, prompt_design

    monkeypatch.setenv("COMFYUI_MOCK", "true")
    prompt_design.agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    generation.generation_agent = GenerationAgent()
    client = TestClient(app)

    created = client.post(
        "/api/prompt-design/create",
        json={"session_id": "generation_api_list", "user_input": "生成一张灰度纹理图，9:16"},
    ).json()
    confirmed = client.post(
        "/api/prompt-design/confirm",
        json={
            "session_id": "generation_api_list",
            "user_input": "确认",
            "previous_prompt_version_id": created["prompt_version_id"],
        },
    ).json()
    generated = client.post(
        "/api/generation/create",
        json={
            "session_id": "generation_api_list",
            "prompt_version_id": confirmed["prompt_version_id"],
        },
    ).json()

    response = client.get("/api/generation/sessions/generation_api_list/results")

    assert response.status_code == 200
    assert response.json()[0]["generation_id"] == generated["generation_id"]
