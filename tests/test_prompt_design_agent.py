from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from core.config import SILICONFLOW_DEFAULT_BASE_URL, get_llm_settings
from core.agents.prompt_design_agent import PromptDesignAgent
from core.models.prompt_design_llm_schema import (
    LLMGenerationParams,
    LLMParsedRequirement,
    LLMPromptVariant,
    PromptDesignLLMOutput,
)
from core.models.prompt_design_schema import (
    PromptDesignMode,
    PromptDesignRequest,
    PromptDesignStatus,
    TaskType,
)
from main import app


class DisabledLLMClient:
    provider = "test"
    model = "disabled"
    enabled = False

    async def generate(self, request, previous=None):
        raise AssertionError("disabled LLM should not be called")


class FakeLLMClient:
    provider = "fake"
    model = "fake-prompt-model"
    enabled = True

    def __init__(self) -> None:
        self.calls = []

    async def generate(self, request, previous=None):
        self.calls.append((request, previous))
        return PromptDesignLLMOutput(
            task_type=TaskType.TEXT_TO_IMAGE,
            parsed_requirement=LLMParsedRequirement(
                subject="LLM鲸影",
                scene="抽象鲸影局部流线",
                style=["灰度光刻", "极简抽象", "CMF纹理设计"],
                composition=["主体位于黄金分割区域", "非对称留白"],
                aspect_ratio="9:16",
                count=5,
                background="纯黑背景",
                quality_constraints=["4K高清细节", "零噪点纯净表面", "主体边缘清晰"],
                forbidden_elements=["彩色", "文字", "水印"],
                application_scene=["灰度光刻图", "手机背壳纹理设计"],
            ),
            optimized_prompt=(
                "LLM优化后的鲸影灰度光刻提示词，画面呈现抽象鲸影局部流线，"
                "纯黑背景，极简构图，高对比灰度层次，主体边缘清晰，"
                "适合光刻加工和CMF手机背壳纹理设计，强调干净表面、"
                "细腻灰度渐变、黄金分割构图和高端材料视觉张力。"
            ),
            negative_prompt="彩色，文字，水印，噪点",
            prompt_variants=[
                LLMPromptVariant(
                    variant_id="v1",
                    name="LLM版本A",
                    prompt="LLM变体A",
                    description="第一版",
                ),
                LLMPromptVariant(
                    variant_id="v2",
                    name="LLM版本B",
                    prompt="LLM变体B",
                    description="第二版",
                ),
                LLMPromptVariant(
                    variant_id="v3",
                    name="LLM版本C",
                    prompt="LLM变体C",
                    description="第三版",
                ),
            ],
            generation_params=LLMGenerationParams(
                count=5,
                aspect_ratio="9:16",
                width=2160,
                height=3840,
                suggested_provider="comfyui",
                suggested_model="flux_or_sdxl",
                mode=TaskType.TEXT_TO_IMAGE,
                quality="4K",
            ),
            change_summary=["LLM已完成结构化提示词优化"],
        )


class PromptOptimizationLLMClient(FakeLLMClient):
    async def generate(self, request, previous=None):
        output = await super().generate(request, previous)
        output.task_type = TaskType.PROMPT_OPTIMIZATION
        output.generation_params.mode = TaskType.PROMPT_OPTIMIZATION
        return output


class SparseLLMClient(FakeLLMClient):
    async def generate(self, request, previous=None):
        output = await super().generate(request, previous)
        output.parsed_requirement.quality_constraints = []
        output.generation_params.width = 1024
        output.generation_params.height = 1792
        output.generation_params.quality = None
        return output


def run_agent(agent: PromptDesignAgent, request: PromptDesignRequest):
    return asyncio.run(agent.run(request))


def test_create_prompt_for_grayscale_cmf_mountain() -> None:
    agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_mountain",
            user_input="帮我生成5张灰度山脉纹理图，9:16，适合手机背壳CMF设计",
            mode=PromptDesignMode.CREATE,
        ),
    )

    assert result.status == PromptDesignStatus.WAITING_USER_CONFIRMATION
    assert result.task_type == TaskType.TEXT_TO_IMAGE
    assert result.parsed_requirement.count == 5
    assert result.parsed_requirement.aspect_ratio == "9:16"
    assert result.parsed_requirement.subject == "灰度山脉纹理"
    assert "CMF手机背壳纹理" in result.parsed_requirement.style
    assert "彩色" in result.negative_prompt
    assert len(result.prompt_variants) == 3
    assert result.generation_params.width == 1024
    assert result.generation_params.height == 1792
    assert result.prompt_version_id == "prompt_v001"
    assert result.llm.used is False


def test_revise_preserves_previous_requirement_and_confirm_uses_previous_prompt() -> None:
    agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_whale",
            user_input="帮我生成五张不同方向角度的鲸影局部特写，符合光刻要求的灰度图，纯黑背景，极简抽象，9:16，4K",
        ),
    )

    revised = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_whale",
            user_input="主体再抽象一点，减少真实摄影感，更像手机背壳纹理",
            previous_prompt_version_id=created.prompt_version_id,
            mode=PromptDesignMode.REVISE,
        ),
    )

    assert revised.status == PromptDesignStatus.WAITING_USER_CONFIRMATION
    assert revised.parsed_requirement.subject == "鲸影局部特写"
    assert revised.parsed_requirement.count == 5
    assert revised.generation_params.width == 2160
    assert revised.generation_params.height == 3840
    assert revised.prompt_version_id == "prompt_v002"
    assert revised.memory
    assert revised.rethink
    assert "已吸收用户偏好" not in revised.optimized_prompt
    assert "本版修订重点" not in revised.optimized_prompt

    confirmed = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_whale",
            user_input="确认",
            previous_prompt_version_id=revised.prompt_version_id,
            mode=PromptDesignMode.CONFIRM,
        ),
    )

    assert confirmed.status == PromptDesignStatus.READY_FOR_GENERATION
    assert confirmed.optimized_prompt == revised.optimized_prompt
    assert confirmed.next_actions == ["send_to_generation_agent"]
    assert confirmed.prompt_version_id == "prompt_v003"
    assert confirmed.llm.used is False


def test_create_prompt_uses_llm_when_available() -> None:
    llm = FakeLLMClient()
    agent = PromptDesignAgent(llm_client=llm)

    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_llm",
            user_input="帮我生成五张鲸影局部特写，灰度光刻，9:16，4K",
        ),
    )

    assert result.llm.used is True
    assert result.llm.provider == "fake"
    assert result.optimized_prompt.startswith("LLM优化后的鲸影灰度光刻提示词")
    assert result.parsed_requirement.subject == "鲸影局部特写"
    assert result.generation_params.width == 2160
    assert len(result.prompt_variants) == 3
    assert len(llm.calls) == 1


def test_llm_revise_preserves_previous_generation_task_type() -> None:
    agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    created = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_llm_revise",
            user_input="甯垜鐢熸垚浜斿紶椴稿奖灞€閮ㄧ壒鍐欙紝鐏板害鍏夊埢锛?:16锛?K",
        ),
    )

    llm = PromptOptimizationLLMClient()
    agent.llm_client = llm
    revised = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_llm_revise",
            user_input="可选版本太简单，每个版本都要写成完整 Prompt",
            previous_prompt_version_id=created.prompt_version_id,
            mode=PromptDesignMode.REVISE,
        ),
    )

    assert revised.task_type == TaskType.TEXT_TO_IMAGE
    assert revised.generation_params.mode == TaskType.TEXT_TO_IMAGE
    assert len(llm.calls) == 1


def test_llm_output_is_normalized_with_hard_user_constraints() -> None:
    agent = PromptDesignAgent(llm_client=SparseLLMClient())

    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_llm_normalize",
            user_input="帮我生成5张鲸影局部特写，灰度光刻，9:16，4K",
        ),
    )

    assert result.generation_params.width == 2160
    assert result.generation_params.height == 3840
    assert result.generation_params.quality == "4K"
    assert "4K" in "".join(result.parsed_requirement.quality_constraints).upper()


def test_siliconflow_settings_use_provider_specific_env(monkeypatch) -> None:
    monkeypatch.setenv("PROMPT_DESIGN_LLM_PROVIDER", "siliconflow")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sf-test-key")
    monkeypatch.delenv("PROMPT_DESIGN_LLM_MODEL", raising=False)
    monkeypatch.delenv("SILICONFLOW_MODEL", raising=False)
    monkeypatch.delenv("SILICONFLOW_BASE_URL", raising=False)

    settings = get_llm_settings()

    assert settings.enabled is True
    assert settings.provider == "siliconflow"
    assert settings.api_key == "sf-test-key"
    assert settings.base_url == SILICONFLOW_DEFAULT_BASE_URL
    assert settings.model == "deepseek-ai/DeepSeek-V4-Flash"


def test_kimi_settings_use_provider_specific_env(monkeypatch) -> None:
    monkeypatch.setenv("PROMPT_DESIGN_LLM_PROVIDER", "moonshot")
    monkeypatch.setenv("KIMI_API_KEY", "kimi-test-key")
    monkeypatch.delenv("PROMPT_DESIGN_LLM_MODEL", raising=False)
    monkeypatch.delenv("KIMI_MODEL", raising=False)
    monkeypatch.delenv("KIMI_BASE_URL", raising=False)

    settings = get_llm_settings()

    assert settings.enabled is True
    assert settings.provider == "kimi"
    assert settings.api_key == "kimi-test-key"
    assert settings.base_url == "https://api.moonshot.cn/v1"
    assert settings.model == "moonshot-v1-8k"


def test_fastapi_create_endpoint_returns_structured_prompt() -> None:
    from core.api import prompt_design

    prompt_design.agent = PromptDesignAgent(llm_client=DisabledLLMClient())
    client = TestClient(app)
    response = client.post(
        "/api/prompt-design/create",
        json={
            "session_id": "api_session",
            "user_input": "生成3张灰度水波冰纹纹理图，1:1，极简，零噪点",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "WAITING_USER_CONFIRMATION"
    assert data["parsed_requirement"]["count"] == 3
    assert data["parsed_requirement"]["aspect_ratio"] == "1:1"
    assert data["generation_params"]["width"] == 1024
    assert data["generation_params"]["height"] == 1024
    assert len(data["prompt_variants"]) == 3


def test_root_page_renders_prompt_design_ui() -> None:
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert "Prompt Design Agent" in response.text
    assert "/api/prompt-design/create" in response.text
    assert "/api/prompt-design/revise" in response.text
    assert "可编辑 Prompt" in response.text
    assert "选择版本：" in response.text
