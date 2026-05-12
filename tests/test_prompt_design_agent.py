from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from core.config import LLMSettings, SILICONFLOW_DEFAULT_BASE_URL, get_llm_settings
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
from core.services.prompt_design_llm import BasePromptDesignLLMClient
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


class CopyingLLMClient(FakeLLMClient):
    async def generate(self, request, previous=None):
        output = await super().generate(request, previous)
        output.parsed_requirement.subject = "抽象纹理"
        output.parsed_requirement.scene = "灰度抽象纹理"
        output.parsed_requirement.style = ["灰度抽象", "极简纹理"]
        output.parsed_requirement.composition = ["竖版构图", "大面积留白", "上下错位纹理"]
        output.parsed_requirement.background = "浅灰色背景"
        output.parsed_requirement.quality_constraints = ["表面细腻顺滑", "无噪点", "无文字水印"]
        output.optimized_prompt = (
            "竖版构图，浅灰背景，大面积留白，右上与右下分布两组弯曲层叠抽象纹理，"
            "内部由密集平行细线组织成流动褶皱结构。"
        )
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
    assert "构图镜头" in result.optimized_prompt
    assert "光影灰度" in result.optimized_prompt
    assert "材质纹理" in result.optimized_prompt
    assert "AI 图像生成模型" not in result.optimized_prompt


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
    assert all(len(variant.prompt) >= 150 for variant in result.prompt_variants)
    assert all(agent._has_expansion_coverage(variant.prompt) for variant in result.prompt_variants)
    assert len(llm.calls) == 1


def test_llm_instruction_includes_prompt_expander_dimensions() -> None:
    client = BasePromptDesignLLMClient(
        LLMSettings(
            enabled=False,
            provider="openai",
            model="test-model",
            api_key=None,
            base_url=None,
            timeout_seconds=20,
        )
    )

    prompt = client._build_chat_system_prompt("test")

    assert "Prompt-Expander" in prompt
    assert "主体形态" in prompt
    assert "构图镜头" in prompt
    assert "材质纹理" in prompt
    assert "不得包含偏好吸收" in prompt
    assert "手机后壳纹理提示词专家" in prompt


def test_custom_role_template_is_passed_to_llm_and_result() -> None:
    llm = FakeLLMClient()
    agent = PromptDesignAgent(llm_client=llm)

    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_custom_role",
            user_input="生成一张灰度抽象纹理图，9:16",
            custom_role_template="自定义角色：专注纸雕层次、柔光和极简留白。",
        ),
    )

    llm_request = llm.calls[0][0]
    assert llm_request.context["role_template"]["name"] == "自定义角色模板"
    assert result.role_template_id == "custom"
    assert result.role_template_name == "自定义角色模板"


def test_named_custom_role_template_is_passed_to_llm_and_result() -> None:
    llm = FakeLLMClient()
    agent = PromptDesignAgent(llm_client=llm)

    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_named_custom_role",
            user_input="生成一张灰度抽象纹理图，9:16",
            role_template_id="custom_role_local_001",
            custom_role_template_name="灰度光刻纹理专家",
            custom_role_template="核心身份：专注灰度光刻纹理。执行规则：强调摄像头开孔避让、线条秩序和纯净留白。",
        ),
    )

    llm_request = llm.calls[0][0]
    assert llm_request.context["role_template"]["template_id"] == "custom_role_local_001"
    assert llm_request.context["role_template"]["name"] == "灰度光刻纹理专家"
    assert result.role_template_id == "custom_role_local_001"
    assert result.role_template_name == "灰度光刻纹理专家"


def test_custom_role_template_hard_constraints_are_appended() -> None:
    llm = FakeLLMClient()
    agent = PromptDesignAgent(llm_client=llm)

    result = run_agent(
        agent,
        PromptDesignRequest(
            session_id="session_custom_role_constraints",
            user_input="生成一张灰度抽象纹理图，9:16",
            custom_role_template="自定义角色：专注手机后壳灰度纹理，必须强调摄像头开孔避让、线条秩序、光刻加工边界和文字元素规范。",
        ),
    )

    assert "摄像头开孔" in result.optimized_prompt
    assert "笔触线条" in result.optimized_prompt
    assert "未要求时画面不出现任何文字" in result.optimized_prompt


def test_llm_instruction_accepts_custom_role_template() -> None:
    client = BasePromptDesignLLMClient(
        LLMSettings(
            enabled=False,
            provider="openai",
            model="test-model",
            api_key=None,
            base_url=None,
            timeout_seconds=20,
        )
    )
    request = PromptDesignRequest(
        session_id="role_prompt",
        user_input="生成一张图",
        custom_role_template="自定义角色：必须优先描述纸雕层次与柔光。",
    )

    prompt = client._build_chat_system_prompt("test", request)

    assert "自定义角色模板" in prompt
    assert "纸雕层次" in prompt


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


def test_compressed_llm_prompt_is_expanded_beyond_user_input() -> None:
    user_input = (
        "竖版构图，浅灰背景大面积留白，右上与右下分布两组弯曲层叠抽象纹理，"
        "内部由密集平行细线组织成流动褶皱结构，灰度由浅灰至中深灰平滑过渡，"
        "局部亮带与暗带交错，表面细腻顺滑，无明暗具象主体，无人物、无文字、无建筑。"
    )
    agent = PromptDesignAgent(llm_client=CopyingLLMClient())

    result = run_agent(
        agent,
        PromptDesignRequest(session_id="session_gain", user_input=user_input),
    )

    assert len(result.optimized_prompt) > int(len(user_input) * 1.35)
    assert "构图镜头" in result.optimized_prompt
    assert "光影灰度" in result.optimized_prompt
    assert "材质纹理" in result.optimized_prompt
    assert "避免明暗具象主体" in result.optimized_prompt
    assert "人物" in result.optimized_prompt
    assert "已吸收用户偏好" not in result.optimized_prompt


def test_phone_case_role_adds_layout_constraints_to_local_expansion() -> None:
    user_input = (
        "竖版构图，浅灰背景大面积留白，右上与右下分布两组弯曲层叠抽象纹理，"
        "内部由密集平行细线组织成流动褶皱结构，灰度由浅灰至中深灰平滑过渡，"
        "表面细腻顺滑，无人物、无文字、无建筑。"
    )
    agent = PromptDesignAgent(llm_client=DisabledLLMClient())

    result = run_agent(
        agent,
        PromptDesignRequest(session_id="session_phone_role", user_input=user_input),
    )

    assert result.role_template_name == "手机后壳纹理提示词专家"
    assert "手机后壳适配" in result.optimized_prompt
    assert "摄像头开孔" in result.optimized_prompt
    assert "笔触线条" in result.optimized_prompt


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
    assert "/api/generation/create" in response.text
    assert "可编辑 Prompt" in response.text
    assert "选择版本：" in response.text
    assert "发送到生成" in response.text
    assert "角色模板" in response.text
    assert "新增角色模板" in response.text
    assert "编辑或预览角色模板" in response.text
    assert "自定义角色模板（可选）" not in response.text
    assert "roleTemplateModal" in response.text


def test_role_templates_endpoint_lists_presets() -> None:
    client = TestClient(app)
    response = client.get("/api/prompt-design/role-templates")

    assert response.status_code == 200
    data = response.json()
    assert any(
        item["template_id"] == "phone_case_texture_expert"
        and item["name"] == "手机后壳纹理提示词专家"
        and "手机后壳" in item["content"]
        for item in data
    )
    assert any(
        item["template_id"] == "general_image_prompt_expert"
        and item["name"] == "通用文生图提示词专家"
        and item["is_custom"] is False
        for item in data
    )
