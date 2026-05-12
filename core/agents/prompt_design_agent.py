from __future__ import annotations

import json
import re
from pathlib import Path

from core.models.prompt_design_llm_schema import PromptDesignLLMOutput
from core.models.prompt_design_schema import (
    GenerationParams,
    ParsedRequirement,
    PromptDesignLLMMetadata,
    PromptDesignMode,
    PromptDesignRequest,
    PromptDesignResult,
    PromptDesignStatus,
    PromptVariant,
    TaskType,
)
from core.prompts.prompt_design_role_templates import resolve_role_template
from core.services.prompt_design_llm import PromptDesignLLMClient, create_prompt_design_llm_client


class PromptDesignAgent:
    """
    Prompt Design Agent.

    create/revise 优先使用 LLM；LLM 未配置或失败时回退到本地规则版。
    confirm 只输出 READY_FOR_GENERATION，不直接调用生图 Provider。
    """

    CONFIRM_WORDS = {"确认", "确认生成", "可以生成", "ok", "yes", "confirm", "确认使用", "就这个"}

    SUBJECT_KEYWORDS = [
        "鲸影局部特写",
        "鲸影",
        "灰度山脉纹理",
        "山脉纹理",
        "山脉",
        "概念花",
        "花卉",
        "花",
        "叶片",
        "蝴蝶",
        "水波",
        "冰纹",
        "丝绸流体",
        "金属机甲",
        "机甲",
        "石纹矿物",
        "石纹",
        "砂岩",
        "云海",
        "水墨烟雾",
        "水墨",
        "矿物",
    ]

    CHINESE_NUMBERS = {
        "一": 1,
        "两": 2,
        "二": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
        "十": 10,
    }

    def __init__(
        self,
        llm_client: PromptDesignLLMClient | None = None,
        memory_path: str | Path | None = None,
        history_path: str | Path | None = None,
    ) -> None:
        self.name = "prompt_design_agent"
        self._history_path = Path(history_path) if history_path else None
        self._history: dict[str, list[PromptDesignResult]] = self._load_history()
        self.llm_client = llm_client or create_prompt_design_llm_client()
        self._memory_path = Path(memory_path) if memory_path else None
        self._memory: dict[str, list[str]] = self._load_memory()

    async def run(self, request: PromptDesignRequest) -> PromptDesignResult:
        if request.mode == PromptDesignMode.CONFIRM:
            return await self._confirm_prompt(request)
        if request.mode == PromptDesignMode.REVISE:
            return await self._revise_prompt(request)
        if request.mode == PromptDesignMode.MANUAL_EDIT:
            return await self._manual_edit_prompt(request)
        return await self._create_prompt(request)

    def get_history(self, session_id: str) -> list[PromptDesignResult]:
        return list(self._history.get(session_id, []))

    async def _create_prompt(self, request: PromptDesignRequest) -> PromptDesignResult:
        llm_output, llm_meta = await self._try_generate_with_llm(request)
        if llm_output:
            return self._build_result_from_llm(
                request=request,
                status=PromptDesignStatus.WAITING_USER_CONFIRMATION,
                llm_output=llm_output,
                llm=llm_meta,
                next_actions=[
                    "confirm_generate",
                    "revise_prompt",
                    "manual_edit_prompt",
                    "generate_more_variants",
                ],
            )

        task_type = self._infer_task_type(request)
        parsed = self._parse_requirement(request)
        optimized_prompt = self._apply_memory_to_prompt(
            request.session_id,
            self._compose_optimized_prompt(parsed),
        )
        optimized_prompt = self._ensure_prompt_has_gain(parsed, optimized_prompt, request)
        return self._build_result(
            request=request,
            status=PromptDesignStatus.WAITING_USER_CONFIRMATION,
            task_type=task_type,
            parsed=parsed,
            optimized_prompt=optimized_prompt,
            negative_prompt=self._compose_negative_prompt(parsed),
            prompt_variants=self._generate_variants(parsed),
            generation_params=self._suggest_generation_params(parsed, task_type),
            change_summary=[
                "已解析用户的图像生成需求",
                "已将自然语言需求转换为更适合生图模型的提示词",
                "已补充构图、灰度层次、材质质感和质量约束",
                "已生成 negative prompt 以减少噪点、水印、文字和低质量结果",
            ],
            next_actions=[
                "confirm_generate",
                "revise_prompt",
                "manual_edit_prompt",
                "generate_more_variants",
            ],
            llm=llm_meta,
        )

    async def _revise_prompt(self, request: PromptDesignRequest) -> PromptDesignResult:
        previous = self._find_previous(request)
        self._remember_feedback(request)
        llm_output, llm_meta = await self._try_generate_with_llm(request, previous)
        if llm_output:
            return self._build_result_from_llm(
                request=request,
                status=PromptDesignStatus.WAITING_USER_CONFIRMATION,
                llm_output=llm_output,
                llm=llm_meta,
                next_actions=[
                    "confirm_generate",
                    "revise_prompt",
                    "manual_edit_prompt",
                    "generate_more_variants",
                ],
            )

        task_type = previous.task_type if previous else self._infer_task_type(request)
        parsed = self._parse_requirement(
            request,
            previous=previous.parsed_requirement if previous else None,
        )
        optimized_prompt = self._compose_optimized_prompt(parsed)
        if previous and request.user_input:
            optimized_prompt = f"{optimized_prompt}\n\n本版修订重点：{request.user_input}。"
        optimized_prompt = self._apply_memory_to_prompt(request.session_id, optimized_prompt)

        return self._build_result(
            request=request,
            status=PromptDesignStatus.WAITING_USER_CONFIRMATION,
            task_type=task_type,
            parsed=parsed,
            optimized_prompt=optimized_prompt,
            negative_prompt=self._compose_negative_prompt(parsed),
            prompt_variants=self._generate_variants(parsed),
            generation_params=self._suggest_generation_params(parsed, task_type),
            change_summary=[
                "已根据用户反馈更新提示词",
                "已保留上一版本中的核心主题、比例和质量约束",
                "已重新生成可选 prompt 版本",
            ],
            next_actions=[
                "confirm_generate",
                "revise_prompt",
                "manual_edit_prompt",
                "generate_more_variants",
            ],
            llm=llm_meta,
        )

    async def _manual_edit_prompt(self, request: PromptDesignRequest) -> PromptDesignResult:
        previous = self._find_previous(request)
        self._remember_feedback(request)
        source_text = request.user_modified_prompt or request.user_input
        parse_request = request.model_copy(update={"user_input": source_text})
        task_type = previous.task_type if previous else self._infer_task_type(parse_request)
        parsed = self._parse_requirement(
            parse_request,
            previous=previous.parsed_requirement if previous else None,
        )
        return self._build_result(
            request=request,
            status=PromptDesignStatus.WAITING_USER_CONFIRMATION,
            task_type=task_type,
            parsed=parsed,
            optimized_prompt=source_text,
            negative_prompt=self._compose_negative_prompt(parsed),
            prompt_variants=[],
            generation_params=self._suggest_generation_params(parsed, task_type),
            change_summary=["已接收用户手动修改后的提示词", "已保留该版本作为当前待确认 prompt"],
            next_actions=["confirm_generate", "revise_prompt", "manual_edit_prompt"],
            llm=self._inactive_llm_metadata(),
        )

    async def _confirm_prompt(self, request: PromptDesignRequest) -> PromptDesignResult:
        previous = self._find_previous(request)
        final_prompt = self._resolve_confirmed_prompt(request, previous)
        parse_request = request.model_copy(update={"user_input": final_prompt})
        task_type = previous.task_type if previous else self._infer_task_type(parse_request)
        parsed = self._parse_requirement(
            parse_request,
            previous=previous.parsed_requirement if previous else None,
        )
        return self._build_result(
            request=request,
            status=PromptDesignStatus.READY_FOR_GENERATION,
            task_type=task_type,
            parsed=parsed,
            optimized_prompt=final_prompt,
            negative_prompt=previous.negative_prompt if previous else self._compose_negative_prompt(parsed),
            prompt_variants=[],
            generation_params=self._suggest_generation_params(parsed, task_type),
            change_summary=["用户已确认当前提示词", "该提示词已准备交给 Generation Agent 执行图像生成"],
            next_actions=["send_to_generation_agent"],
            llm=self._inactive_llm_metadata(),
        )

    async def _try_generate_with_llm(
        self,
        request: PromptDesignRequest,
        previous: PromptDesignResult | None = None,
    ) -> tuple[PromptDesignLLMOutput | None, PromptDesignLLMMetadata]:
        meta = self._inactive_llm_metadata()
        if not self._llm_enabled():
            return None, meta

        try:
            output = await self.llm_client.generate(self._request_with_memory(request), previous)
            return output, PromptDesignLLMMetadata(
                used=True,
                provider=self._llm_provider(),
                model=self._llm_model(),
            )
        except Exception as exc:
            meta.error = f"{type(exc).__name__}: {exc}"
            return None, meta

    def _build_result_from_llm(
        self,
        request: PromptDesignRequest,
        status: PromptDesignStatus,
        llm_output: PromptDesignLLMOutput,
        llm: PromptDesignLLMMetadata,
        next_actions: list[str],
    ) -> PromptDesignResult:
        parsed = ParsedRequirement(**llm_output.parsed_requirement.model_dump())
        parsed.reference_image_count = len(request.reference_images)
        parsed = self._normalize_llm_requirement(parsed, request)
        variants = [PromptVariant(**item.model_dump()) for item in llm_output.prompt_variants]
        variants = self._ensure_rich_variants(parsed, variants)

        task_type = self._resolve_llm_task_type(request, llm_output.task_type)
        llm_generation_params = GenerationParams(**llm_output.generation_params.model_dump())
        generation_params = self._suggest_generation_params(parsed, task_type)
        generation_params.suggested_provider = llm_generation_params.suggested_provider
        generation_params.suggested_model = llm_generation_params.suggested_model
        generation_params.quality = llm_generation_params.quality or generation_params.quality

        optimized_prompt = llm_output.optimized_prompt.strip()
        if len(optimized_prompt) < 80:
            optimized_prompt = self._compose_optimized_prompt(parsed)
        optimized_prompt = self._ensure_prompt_has_gain(parsed, optimized_prompt, request)

        negative_prompt = llm_output.negative_prompt.strip()
        if len(re.split(r"[，,、;；]+", negative_prompt)) < 6:
            negative_prompt = self._compose_negative_prompt(parsed)
        else:
            negative_prompt = self._merge_negative_prompt(
                negative_prompt,
                self._compose_negative_prompt(parsed),
            )

        optimized_prompt = self._apply_memory_to_prompt(request.session_id, optimized_prompt)

        return self._build_result(
            request=request,
            status=status,
            task_type=task_type,
            parsed=parsed,
            optimized_prompt=optimized_prompt,
            negative_prompt=negative_prompt,
            prompt_variants=variants,
            generation_params=generation_params,
            change_summary=llm_output.change_summary,
            next_actions=next_actions,
            llm=llm,
        )

    def _resolve_llm_task_type(
        self,
        request: PromptDesignRequest,
        llm_task_type: TaskType,
    ) -> TaskType:
        if request.mode == PromptDesignMode.REVISE:
            previous = self._find_previous(request)
            if previous:
                return previous.task_type
        return llm_task_type

    def _normalize_llm_requirement(
        self,
        parsed: ParsedRequirement,
        request: PromptDesignRequest,
    ) -> ParsedRequirement:
        source_text = " ".join(
            item
            for item in [request.user_modified_prompt, request.user_input]
            if item
        )
        if not source_text:
            return parsed
        parse_request = request.model_copy(update={"user_input": source_text})
        return self._parse_requirement(parse_request, previous=parsed)

    def _infer_task_type(self, request: PromptDesignRequest) -> TaskType:
        text = request.user_input.lower()
        if request.reference_images:
            return TaskType.REFERENCE_REDESIGN
        if any(keyword in text for keyword in ["图生图", "image to image", "img2img"]):
            return TaskType.IMAGE_TO_IMAGE
        if any(keyword in text for keyword in ["参考", "根据这张图", "重构", "参考图"]):
            return TaskType.REFERENCE_REDESIGN
        if any(keyword in text for keyword in ["优化提示词", "改prompt", "改 prompt", "改提示词"]):
            return TaskType.PROMPT_OPTIMIZATION
        if any(keyword in text for keyword in ["批量", "一组", "系列"]):
            return TaskType.BATCH_GENERATION
        return TaskType.TEXT_TO_IMAGE

    def _parse_requirement(
        self,
        request: PromptDesignRequest,
        previous: ParsedRequirement | None = None,
    ) -> ParsedRequirement:
        text = request.user_input or ""
        parsed = previous.model_copy(deep=True) if previous else ParsedRequirement()
        styles = self._detect_styles(text)
        aspect_ratio = self._extract_aspect_ratio(text)
        subject = self._guess_subject(text, allow_fallback=previous is None)
        count = self._extract_count(text)

        if count is not None:
            parsed.count = count
        elif previous is None:
            parsed.count = 1

        if aspect_ratio:
            parsed.aspect_ratio = aspect_ratio
        elif not parsed.aspect_ratio:
            parsed.aspect_ratio = "9:16"

        if subject:
            parsed.subject = subject
            parsed.scene = self._guess_scene(subject, styles)
        elif previous is None:
            parsed.subject = "抽象视觉主题"
            parsed.scene = "抽象视觉图像"

        parsed.style = self._merge_unique(parsed.style, styles) or ["高质量图像生成"]
        parsed.composition = self._merge_unique(
            parsed.composition,
            self._detect_composition(text, parsed.aspect_ratio, styles),
        ) or ["画面构图清晰", "主体明确"]
        parsed.quality_constraints = self._merge_unique(
            parsed.quality_constraints,
            self._detect_quality_constraints(text, styles),
        ) or ["高清晰度", "画面干净", "细节自然", "无文字水印"]
        parsed.forbidden_elements = self._merge_unique(
            parsed.forbidden_elements,
            self._detect_forbidden_elements(text, styles),
        )
        parsed.application_scene = self._merge_unique(
            parsed.application_scene,
            self._detect_application_scene(text, styles),
        )
        parsed.reference_image_count = len(request.reference_images) or parsed.reference_image_count
        parsed.background = self._detect_background(text) or parsed.background or "根据用户需求保持简洁背景"
        return parsed

    def _compose_optimized_prompt(self, parsed: ParsedRequirement) -> str:
        subject = parsed.subject or "抽象视觉主题"
        scene = parsed.scene or subject
        style_text = "、".join(parsed.style)
        composition_text = "、".join(parsed.composition)
        quality_text = "、".join(parsed.quality_constraints)
        application_text = "、".join(parsed.application_scene) if parsed.application_scene else "高质量图像生成"
        orientation = self._orientation_label(parsed.aspect_ratio)
        shot_text = self._shot_expansion(parsed)
        light_text = self._light_expansion(parsed)
        material_text = self._material_expansion(parsed)
        mood_text = self._mood_expansion(parsed)
        count_text = f"可作为一组{parsed.count}张方向、角度或细节有差异的系列图。" if parsed.count > 1 else ""
        return (
            f"{orientation}{parsed.aspect_ratio}图像，主题为{subject}，画面呈现{scene}。"
            f"整体风格为{style_text}，适用于{application_text}。"
            f"背景要求：{parsed.background}。"
            f"构图镜头：{composition_text}，{shot_text}，主体层次清晰，视觉重心稳定。"
            f"光影灰度：{light_text}。"
            f"材质纹理：{material_text}。"
            f"画面氛围：{mood_text}。"
            f"质量要求：{quality_text}。"
            f"强调自然的明暗过渡、清晰的主体轮廓、干净表面和高级材质质感。"
            f"整体画面克制、纯净、具有设计感。"
            f"{count_text}"
        )

    def _ensure_prompt_has_gain(
        self,
        parsed: ParsedRequirement,
        prompt: str,
        request: PromptDesignRequest,
    ) -> str:
        source = self._clean_source_visual_text(
            request.user_modified_prompt or request.user_input or ""
        )
        prompt = self._sanitize_optimized_prompt(prompt)
        if not source:
            return self._append_role_constraints(prompt, request, parsed)
        if not self._needs_prompt_expansion(source, prompt):
            return self._append_role_constraints(prompt, request, parsed)
        expanded = self._compose_expanded_prompt_from_source(parsed, source, request)
        return self._append_role_constraints(expanded, request, parsed)

    def _needs_prompt_expansion(self, source: str, prompt: str) -> bool:
        if not prompt:
            return True
        source_len = len(source)
        prompt_len = len(prompt)
        if source_len >= 70 and prompt_len < min(780, int(source_len * 1.35)):
            return True
        if source_len >= 40 and not self._has_expansion_coverage(prompt):
            return True
        retained = self._retained_source_detail_ratio(source, prompt)
        return source_len >= 70 and retained < 0.65

    def _compose_expanded_prompt_from_source(
        self,
        parsed: ParsedRequirement,
        source: str,
        request: PromptDesignRequest | None = None,
    ) -> str:
        subject = parsed.subject or "抽象视觉主题"
        orientation = self._orientation_label(parsed.aspect_ratio)
        composition_text = "、".join(parsed.composition)
        quality_text = "、".join(parsed.quality_constraints)
        forbidden_text = self._inline_forbidden_from_source(source)
        negative_clause = f"画面明确避免{forbidden_text}。" if forbidden_text else ""
        role_clause = self._role_specific_prompt_clause(request, parsed)
        return (
            f"{orientation}{parsed.aspect_ratio}{subject}图像，{source.rstrip('。')}。"
            f"构图镜头：强化{composition_text}，画面主次关系清楚，"
            f"留白区域保持干净，纹理组之间形成可读的方向、疏密和节奏差异。"
            f"光影灰度：{self._light_expansion(parsed)}，灰阶从浅到深连续过渡，"
            f"避免突兀亮斑、死黑块和随机脏点。"
            f"材质纹理：{self._material_expansion(parsed)}，细线、褶皱、磨砂或流动结构要有秩序，"
            f"边缘清晰但不过度锐化，表面呈现安静、精密的设计质感。"
            f"{role_clause}"
            f"质量约束：{quality_text}。{negative_clause}"
            f"整体呈现高质量灰度抽象纹理效果，风格克制、纯净、无多余装饰。"
        )

    def _clean_source_visual_text(self, text: str) -> str:
        cleaned = re.sub(r"\s+", "", text or "").strip()
        cleaned = re.sub(r"^(帮我|请|帮忙)?(生成|做|设计|画)(一张|一个|几张|[0-9一二两三四五六七八九十]+张)?", "", cleaned)
        return cleaned.strip("，。；; ")

    def _retained_source_detail_ratio(self, source: str, prompt: str) -> float:
        details = self._source_detail_units(source)
        if not details:
            return 1.0
        retained = sum(1 for item in details if item in prompt)
        return retained / len(details)

    def _source_detail_units(self, source: str) -> list[str]:
        parts = re.split(r"[，。；;、\n]+", source)
        details: list[str] = []
        for part in parts:
            value = part.strip()
            if len(value) >= 4 and value not in details:
                details.append(value)
        return details

    def _inline_forbidden_from_source(self, source: str) -> str:
        forbidden: list[str] = []
        for item in re.findall(r"无[^，。；;、\s]{1,16}", source):
            value = item.removeprefix("无")
            if value and value not in forbidden:
                forbidden.append(value)
        if not forbidden:
            return ""
        return "、".join(forbidden)

    def _append_role_constraints(
        self,
        prompt: str,
        request: PromptDesignRequest,
        parsed: ParsedRequirement,
    ) -> str:
        role_clause = self._role_specific_prompt_clause(request, parsed)
        if not role_clause:
            return prompt
        missing_terms = [
            term
            for term in ["摄像头", "安全边界", "笔触线条", "未要求时画面不出现任何文字"]
            if term in role_clause and term not in prompt
        ]
        if not missing_terms:
            return prompt
        return f"{prompt}{role_clause}"

    def _compose_negative_prompt(self, parsed: ParsedRequirement) -> str:
        negatives = [
            "低清晰度",
            "模糊",
            "噪点",
            "颗粒污染",
            "文字",
            "水印",
            "logo",
            "过曝",
            "死黑细节丢失",
            "杂乱背景",
            "主体居中",
            "边缘破碎",
            "低质感",
            "变形",
            "多余物体",
        ]
        if self._has_any(parsed.style, ["灰度", "光刻", "黑白"]):
            negatives = ["彩色", "彩色污染"] + negatives
        return "，".join(self._merge_unique(negatives, parsed.forbidden_elements))

    def _generate_variants(self, parsed: ParsedRequirement) -> list[PromptVariant]:
        subject = parsed.subject or "抽象视觉主题"
        aspect_ratio = parsed.aspect_ratio
        orientation = self._orientation_label(aspect_ratio)
        background = parsed.background or "简洁纯净背景"
        if "鲸影" in subject:
            names = ["极简剪影版", "流线光刻版", "高对比CMF材质版"]
        elif "山脉" in subject:
            names = ["极简山脉光刻版", "水墨山川渐变版", "CMF材质纹理版"]
        else:
            names = ["极简设计版", "材质纹理版", "光刻高级版"]
        return [
            PromptVariant(
                variant_id="v1",
                name=names[0],
                prompt=(
                    f"{orientation}{aspect_ratio}{subject}图像，极简抽象风格，{background}，"
                    f"主体只保留局部轮廓和关键负形，放在黄金分割区域，四周保留大面积纯净黑场。"
                    f"灰度从深黑到冷灰平滑过渡，边缘柔和但可识别，零噪点、无文字水印，"
                    f"镜头保持局部特写，避免真实摄影细节堆叠，重点突出轮廓、留白和纯净表面。"
                    f"适合做克制的灰度光刻图、手机壁纸和高端CMF纹理参考。"
                ),
                description="强调留白、剪影、负形和克制的视觉张力。",
            ),
            PromptVariant(
                variant_id="v2",
                name=names[1],
                prompt=(
                    f"{orientation}{aspect_ratio}{subject}图像，强调流线结构、方向角度变化和局部特写张力，"
                    f"{background}，主体轮廓像光刻蚀刻出的灰度曲线，前景深灰、中段中灰、边缘浅灰过渡。"
                    f"构图避免正中，形成斜向视觉路径，高对比但不死黑，边界清晰，表面干净，"
                    f"镜头贴近主体局部，保留速度感和方向感，但动态感保持轻微、符合画面逻辑。"
                    f"适合输出一组角度不同但风格统一的灰度光刻系列。"
                ),
                description="强调方向差异、流线轮廓和加工适配性。",
            ),
            PromptVariant(
                variant_id="v3",
                name=names[2],
                prompt=(
                    f"{orientation}{aspect_ratio}{subject}材质纹理图，强调CMF表面设计语言和光刻加工友好的灰度层次。"
                    f"画面以局部纹理、微弱起伏和抽象轮廓构成主体，{background}，"
                    f"灰度过渡细腻、边缘连续、表面无颗粒污染，避免真实摄影感、卡通感和复杂背景。"
                    f"镜头以微距材质视角呈现，突出表面细密纹理、压印感和可加工边界。"
                    f"整体像高端手机背壳上的隐性纹理，低调、精密、可加工。"
                ),
                description="强调材质表面、CMF语言和可加工纹理。",
            ),
        ]

    def _suggest_generation_params(self, parsed: ParsedRequirement, task_type: TaskType) -> GenerationParams:
        high_res = any("4K" in item.upper() for item in parsed.quality_constraints)
        width, height = self._aspect_ratio_to_size(parsed.aspect_ratio, high_res=high_res)
        return GenerationParams(
            count=parsed.count,
            aspect_ratio=parsed.aspect_ratio,
            width=width,
            height=height,
            suggested_provider="comfyui",
            suggested_model="flux_or_sdxl",
            mode=task_type,
            quality="4K" if high_res else None,
        )

    def _build_result(
        self,
        request: PromptDesignRequest,
        status: PromptDesignStatus,
        task_type: TaskType,
        parsed: ParsedRequirement,
        optimized_prompt: str,
        negative_prompt: str,
        prompt_variants: list[PromptVariant],
        generation_params: GenerationParams,
        change_summary: list[str],
        next_actions: list[str],
        llm: PromptDesignLLMMetadata | None = None,
    ) -> PromptDesignResult:
        result = PromptDesignResult(
            status=status,
            task_type=task_type,
            parsed_requirement=parsed,
            optimized_prompt=self._sanitize_optimized_prompt(optimized_prompt),
            negative_prompt=negative_prompt,
            prompt_variants=prompt_variants,
            generation_params=generation_params,
            change_summary=change_summary,
            next_actions=next_actions,
            prompt_version_id=self._next_version_id(request.session_id),
            previous_prompt_version_id=request.previous_prompt_version_id,
            llm=llm or self._inactive_llm_metadata(),
            rethink=self._build_rethink(request, status, task_type, parsed),
            memory=self._session_memory(request.session_id),
            role_template_id=self._role_template(request).template_id,
            role_template_name=self._role_template(request).name,
        )
        self._history.setdefault(request.session_id, []).append(result)
        self._save_history()
        return result

    def _find_previous(self, request: PromptDesignRequest) -> PromptDesignResult | None:
        if request.previous_prompt_version_id:
            for result in self._history.get(request.session_id, []):
                if result.prompt_version_id == request.previous_prompt_version_id:
                    return result
            for versions in self._history.values():
                for result in versions:
                    if result.prompt_version_id == request.previous_prompt_version_id:
                        return result
        history = self._history.get(request.session_id, [])
        return history[-1] if history else None

    def _next_version_id(self, session_id: str) -> str:
        return f"prompt_v{len(self._history.get(session_id, [])) + 1:03d}"

    def _resolve_confirmed_prompt(self, request: PromptDesignRequest, previous: PromptDesignResult | None) -> str:
        if request.user_modified_prompt:
            return request.user_modified_prompt
        normalized = (request.user_input or "").strip().lower()
        if previous and (not normalized or normalized in self.CONFIRM_WORDS):
            return previous.optimized_prompt
        if request.user_input:
            return request.user_input
        return previous.optimized_prompt if previous else ""

    def _extract_count(self, text: str) -> int | None:
        match = re.search(r"(\d{1,3})\s*[张幅个]", text)
        if match:
            return max(1, min(int(match.group(1)), 100))
        for chinese, number in self.CHINESE_NUMBERS.items():
            if f"{chinese}张" in text or f"{chinese}幅" in text or f"{chinese}个" in text:
                return number
        return None

    def _extract_aspect_ratio(self, text: str) -> str | None:
        match = re.search(r"(\d{1,2})\s*[:：]\s*(\d{1,2})", text)
        if not match:
            return None
        width = int(match.group(1))
        height = int(match.group(2))
        return f"{width}:{height}" if width > 0 and height > 0 else None

    def _detect_styles(self, text: str) -> list[str]:
        styles: list[str] = []
        if any(keyword in text for keyword in ["灰度", "黑白", "单色"]):
            styles.append("灰度图像")
        if "光刻" in text:
            styles.append("灰度光刻")
        if "CMF" in text.upper() or "手机背壳" in text:
            styles.append("CMF手机背壳纹理")
        if any(keyword in text for keyword in ["极简", "简洁", "克制"]):
            styles.append("极简抽象")
        if any(keyword in text for keyword in ["水墨", "山川", "云海"]):
            styles.append("水墨山川")
        if any(keyword in text for keyword in ["材质", "纹理", "表面"]):
            styles.append("材质表面设计")
        if "鲸影" in text:
            styles.append("抽象鲸影剪影")
        if "光刻" in text and not any("CMF" in style for style in styles):
            styles.append("CMF纹理设计感")
        return styles

    def _detect_composition(self, text: str, aspect_ratio: str, styles: list[str]) -> list[str]:
        composition: list[str] = []
        if self._orientation_label(aspect_ratio) == "竖版":
            composition.append("竖版纵向构图")
        if any(keyword in text for keyword in ["留白", "极简", "手机", "背壳", "壁纸", "光刻"]):
            composition.append("非对称留白")
        if any(keyword in text for keyword in ["避免居中", "不要居中", "偏离中心"]):
            composition.append("主体偏离中心")
        if any(keyword in text for keyword in ["黄金三角形", "黄金三角"]):
            composition.append("黄金三角形构图")
        if "黄金分割" in text or self._has_any(styles, ["光刻", "CMF"]):
            composition.append("主体位于黄金分割区域")
        if any(keyword in text for keyword in ["不同方向", "不同角度", "方向角度"]):
            composition.append("多方向角度变化")
        return composition

    def _detect_background(self, text: str) -> str | None:
        if "纯黑背景" in text or "黑色背景" in text:
            return "纯黑背景"
        if "纯白背景" in text or "白色背景" in text:
            return "纯白背景"
        if "透明背景" in text:
            return "透明背景"
        if "纯色背景" in text:
            return "纯色背景"
        if "渐变背景" in text:
            return "浅灰至深灰渐变背景"
        return None

    def _detect_quality_constraints(self, text: str, styles: list[str]) -> list[str]:
        quality: list[str] = []
        if any(keyword in text.upper() for keyword in ["4K", "高清", "高分辨率"]):
            quality.append("4K高清细节")
        if "零噪点" in text or self._has_any(styles, ["灰度", "光刻", "CMF"]):
            quality.append("零噪点纯净表面")
        if "边缘清晰" in text or self._has_any(styles, ["光刻", "CMF"]):
            quality.append("主体边缘清晰")
        if "高对比" in text or "纯黑背景" in text or "光刻" in text:
            quality.append("高对比度明暗关系")
        if "灰度平滑渐变" in text or self._has_any(styles, ["灰度", "光刻"]):
            quality.append("灰度平滑渐变")
        if "光刻" in text:
            quality.append("适合光刻加工")
        if "CMF" in text.upper() or "手机背壳" in text:
            quality.append("适合CMF表面纹理设计")
        quality.append("无文字水印")
        return quality

    def _detect_application_scene(self, text: str, styles: list[str]) -> list[str]:
        scenes: list[str] = []
        if "手机背壳" in text or "CMF" in text.upper():
            scenes.append("手机背壳纹理设计")
        if "壁纸" in text:
            scenes.append("手机壁纸")
        if "光刻" in text or self._has_any(styles, ["光刻"]):
            scenes.append("灰度光刻图")
        if "材质" in text or "纹理" in text:
            scenes.append("材质表面设计")
        return scenes

    def _detect_forbidden_elements(self, text: str, styles: list[str]) -> list[str]:
        forbidden = ["文字", "水印", "低清晰度", "噪点污染", "模糊边缘", "复杂背景"]
        if self._has_any(styles, ["灰度", "光刻"]):
            forbidden.extend(["彩色", "彩色污染"])
        if "极简" in text:
            forbidden.extend(["多余物体", "杂乱线条"])
        if "真实摄影感" in text:
            forbidden.append("卡通风格")
        return forbidden

    def _guess_subject(self, text: str, allow_fallback: bool) -> str | None:
        for keyword in self.SUBJECT_KEYWORDS:
            if keyword in text:
                return keyword
        if not allow_fallback:
            return None
        cleaned = re.sub(r"帮我|请|生成|做|设计|一组|系列", "", text)
        cleaned = re.sub(r"\d+\s*[张幅个]|[一二两三四五六七八九十]\s*[张幅个]", "", cleaned)
        cleaned = re.sub(r"\d{1,2}\s*[:：]\s*\d{1,2}", "", cleaned)
        cleaned = cleaned.strip(" ，,。")
        return cleaned[:30] if cleaned else None

    def _guess_scene(self, subject: str, styles: list[str]) -> str:
        if "山脉" in subject:
            return "抽象山脉纹理与山川层叠结构"
        if "鲸影" in subject:
            return "抽象化鲸尾或鲸身流线轮廓的局部特写"
        if "花" in subject:
            return "抽象花卉形态与材质纹理"
        if self._has_any(styles, ["材质", "纹理"]):
            return f"{subject}材质纹理"
        return subject

    def _aspect_ratio_to_size(self, aspect_ratio: str, high_res: bool = False) -> tuple[int, int]:
        normal_sizes = {
            "9:16": (1024, 1792),
            "16:9": (1792, 1024),
            "1:1": (1024, 1024),
            "3:4": (1024, 1365),
            "4:3": (1365, 1024),
            "2:3": (1024, 1536),
            "3:2": (1536, 1024),
        }
        high_res_sizes = {
            "9:16": (2160, 3840),
            "16:9": (3840, 2160),
            "1:1": (2048, 2048),
            "3:4": (2160, 2880),
            "4:3": (2880, 2160),
            "2:3": (2160, 3240),
            "3:2": (3240, 2160),
        }
        return (high_res_sizes if high_res else normal_sizes).get(aspect_ratio, (2160, 3840) if high_res else (1024, 1792))

    def _orientation_label(self, aspect_ratio: str) -> str:
        match = re.match(r"^(\d+):(\d+)$", aspect_ratio or "")
        if not match:
            return "竖版"
        width = int(match.group(1))
        height = int(match.group(2))
        if width < height:
            return "竖版"
        if width > height:
            return "横版"
        return "方形"

    def _shot_expansion(self, parsed: ParsedRequirement) -> str:
        subject_text = " ".join([parsed.subject or "", parsed.scene or ""])
        if any(keyword in subject_text for keyword in ["局部", "特写", "纹理"]):
            return "局部特写视角，保留主体关键轮廓和可读细节"
        if self._orientation_label(parsed.aspect_ratio) == "竖版":
            return "竖向中近景视角，主体沿纵向展开"
        return "稳定中景视角，主体关系清楚"

    def _light_expansion(self, parsed: ParsedRequirement) -> str:
        if self._has_any(parsed.style, ["灰度", "光刻", "黑白"]):
            return "使用纯灰度明暗关系，深灰、中灰、浅灰层次连续，避免彩色干扰"
        return "使用柔和自然光影，明暗关系清楚，避免过曝和死黑"

    def _material_expansion(self, parsed: ParsedRequirement) -> str:
        if self._has_any(parsed.style, ["CMF", "材质", "纹理", "光刻"]):
            return "表面细腻干净，纹理连续，边缘适合光刻或CMF表面加工"
        return "表面细节自然，轮廓清晰，质感干净"

    def _mood_expansion(self, parsed: ParsedRequirement) -> str:
        if self._has_any(parsed.style, ["极简", "光刻", "CMF"]):
            return "克制、安静、精密，具有高端工业设计感"
        if self._has_any(parsed.style, ["水墨", "山川", "云海"]):
            return "空灵、自然、留白充足，具有东方山水层次"
        return "统一、干净、视觉焦点明确"

    def _role_template(self, request: PromptDesignRequest):
        return resolve_role_template(
            request.role_template_id,
            request.custom_role_template_name,
            request.custom_role_template,
        )

    def _role_specific_prompt_clause(
        self,
        request: PromptDesignRequest | None,
        parsed: ParsedRequirement,
    ) -> str:
        if request is None:
            return ""
        role = self._role_template(request)
        role_text = role.content
        clauses: list[str] = []
        if "手机后壳" in role_text or "摄像头" in role_text:
            clauses.append(
                "手机后壳适配：保持竖版后壳安全边界，核心纹理避开左上摄像头开孔区域，"
                "上下左右留出可裁切余量，纹理不溢出边界。"
            )
        if "笔触" in role_text or "线条" in role_text:
            clauses.append(
                "笔触线条：线条排布清晰有序，疏密变化自然，避免重复交叉、粘连和相互干扰。"
            )
        if "指定文字" in role_text or "文字元素" in role_text:
            clauses.append("文字元素：仅在用户明确要求时保留指定文字，未要求时画面不出现任何文字。")
        return "".join(clauses)

    def _merge_unique(self, *lists: list[str]) -> list[str]:
        merged: list[str] = []
        for items in lists:
            for item in items:
                if item and item not in merged:
                    merged.append(item)
        return merged

    def _merge_prompt_variants(
        self,
        primary: list[PromptVariant],
        fallback: list[PromptVariant],
    ) -> list[PromptVariant]:
        merged: list[PromptVariant] = []
        seen: set[str] = set()
        for variant in [*primary, *fallback]:
            if variant.variant_id not in seen:
                merged.append(variant)
                seen.add(variant.variant_id)
            if len(merged) >= 3:
                break
        return merged

    def _ensure_rich_variants(
        self,
        parsed: ParsedRequirement,
        variants: list[PromptVariant],
    ) -> list[PromptVariant]:
        fallback = self._generate_variants(parsed)
        enriched: list[PromptVariant] = []
        for index, fallback_variant in enumerate(fallback):
            candidate = variants[index] if index < len(variants) else fallback_variant
            if len(candidate.prompt) < 150 or not self._has_expansion_coverage(candidate.prompt):
                enriched.append(fallback_variant)
            else:
                enriched.append(candidate)
        return enriched[:3]

    def _has_expansion_coverage(self, prompt: str) -> bool:
        coverage_groups = [
            ["主体", "轮廓", "形态", "局部", "特写"],
            ["背景", "场景", "留白", "黑场"],
            ["构图", "视角", "镜头", "黄金分割", "斜向"],
            ["光影", "灰度", "明暗", "高对比", "渐变"],
            ["材质", "纹理", "表面", "CMF", "光刻"],
            ["清晰", "零噪点", "无文字", "水印", "加工"],
        ]
        matched = 0
        for group in coverage_groups:
            if any(keyword in prompt for keyword in group):
                matched += 1
        return matched >= 4

    def _merge_negative_prompt(self, primary: str, fallback: str) -> str:
        items: list[str] = []
        for source in [primary, fallback]:
            for item in re.split(r"[,，、;；\n]+", source):
                value = item.strip()
                if value and value not in items:
                    items.append(value)
        return "，".join(items)

    def _load_memory(self) -> dict[str, list[str]]:
        if not self._memory_path or not self._memory_path.exists():
            return {}
        try:
            data = json.loads(self._memory_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return {
            str(session_id): [str(item) for item in items[-12:]]
            for session_id, items in data.items()
            if isinstance(items, list)
        }

    def _load_history(self) -> dict[str, list[PromptDesignResult]]:
        if not self._history_path or not self._history_path.exists():
            return {}
        try:
            data = json.loads(self._history_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}

        history: dict[str, list[PromptDesignResult]] = {}
        for session_id, versions in data.items():
            if not isinstance(versions, list):
                continue
            parsed_versions: list[PromptDesignResult] = []
            for item in versions:
                if not isinstance(item, dict):
                    continue
                try:
                    parsed_versions.append(PromptDesignResult.model_validate(item))
                except Exception:
                    continue
            if parsed_versions:
                history[str(session_id)] = parsed_versions
        return history

    def _save_history(self) -> None:
        if not self._history_path:
            return
        payload = {
            session_id: [item.model_dump(mode="json") for item in versions]
            for session_id, versions in self._history.items()
        }
        self._history_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _save_memory(self) -> None:
        if not self._memory_path:
            return
        self._memory_path.write_text(
            json.dumps(self._memory, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _remember_feedback(self, request: PromptDesignRequest) -> None:
        feedback = (request.user_input or "").strip()
        if request.mode == PromptDesignMode.MANUAL_EDIT and request.user_modified_prompt:
            feedback = f"用户手动编辑过 Prompt，后续优先保持这类表达：{request.user_modified_prompt[:180]}"
        if not feedback or feedback in self.CONFIRM_WORDS:
            return
        memory = self._memory.setdefault(request.session_id, [])
        item = self._summarize_feedback(feedback)
        if item not in memory:
            memory.append(item)
        self._memory[request.session_id] = memory[-12:]
        self._save_memory()

    def _summarize_feedback(self, feedback: str) -> str:
        feedback = re.sub(r"\s+", " ", feedback).strip()
        if "版本" in feedback and ("简单" in feedback or "过于简单" in feedback):
            return "可选版本需要更具体：每个版本必须有明确构图、材质、灰度层次、加工约束和差异点。"
        if "抽象" in feedback:
            return "用户偏好更抽象、更少真实摄影感的视觉表达。"
        if "细节" in feedback:
            return "用户偏好补充更明确的细节、质量约束和可执行画面语言。"
        return feedback[:180]

    def _session_memory(self, session_id: str) -> list[str]:
        return list(self._memory.get(session_id, []))

    def _request_with_memory(self, request: PromptDesignRequest) -> PromptDesignRequest:
        memory = self._session_memory(request.session_id)
        role = self._role_template(request)
        if not memory and not role:
            return request
        context = dict(request.context)
        if memory:
            context["memory"] = memory
            context["memory_instruction"] = "优先吸收这些用户反馈来优化 prompt 模板、变体差异和负面提示词。"
        context["role_template"] = {
            "template_id": role.template_id,
            "name": role.name,
            "is_custom": role.is_custom,
        }
        return request.model_copy(update={"context": context})

    def _apply_memory_to_prompt(self, session_id: str, prompt: str) -> str:
        return prompt

    def _sanitize_optimized_prompt(self, prompt: str) -> str:
        cleaned = prompt.strip()
        meta_markers = [
            "已吸收用户偏好",
            "套用记忆偏好",
            "本版修订重点",
            "根据用户反馈进一步优化",
        ]
        for marker in meta_markers:
            if marker in cleaned:
                cleaned = re.split(rf"\s*{re.escape(marker)}[:：]?", cleaned, maxsplit=1)[0]
        return cleaned.strip()

    def _build_rethink(
        self,
        request: PromptDesignRequest,
        status: PromptDesignStatus,
        task_type: TaskType,
        parsed: ParsedRequirement,
    ) -> list[str]:
        memory = self._session_memory(request.session_id)
        role = self._role_template(request)
        return [
            f"重新检查任务类型：{task_type.value}，当前状态：{status.value}。",
            f"保留核心意图：主题={parsed.subject or '未指定'}，比例={parsed.aspect_ratio}，数量={parsed.count}。",
            f"当前扩展角色模板：{role.name}。",
            "确认输出仍是可编辑 Prompt，必须由用户确认后才进入 READY_FOR_GENERATION。",
            f"套用记忆偏好：{memory[-1] if memory else '暂无历史反馈，按当前需求生成。'}",
        ]

    def _has_any(self, values: list[str], needles: list[str]) -> bool:
        return any(any(needle in value for needle in needles) for value in values)

    def _llm_provider(self) -> str | None:
        return getattr(self.llm_client, "provider", None)

    def _llm_model(self) -> str | None:
        return getattr(self.llm_client, "model", None)

    def _llm_enabled(self) -> bool:
        return bool(getattr(self.llm_client, "enabled", True))

    def _inactive_llm_metadata(self) -> PromptDesignLLMMetadata:
        return PromptDesignLLMMetadata(
            used=False,
            provider=self._llm_provider(),
            model=self._llm_model(),
        )
