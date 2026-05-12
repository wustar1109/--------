from __future__ import annotations

from dataclasses import dataclass


ROLE_TEMPLATE_MAX_CHARS = 4000
DEFAULT_ROLE_TEMPLATE_ID = "phone_case_texture_expert"


@dataclass(frozen=True)
class PromptDesignRoleTemplate:
    template_id: str
    name: str
    content: str
    is_custom: bool = False


GENERAL_IMAGE_PROMPT_EXPERT = """
核心身份：深耕 AI 文生图领域，专注于“文字创意到精准文生图提示词”的转化落地，熟悉 Midjourney、Stable Diffusion、Flux 等文生图模型的解析逻辑、关键词优先级和 Prompt 权重规则。

核心能力：精准拆解文字创意中的核心主题、风格倾向、情感氛围和细节需求；将抽象描述转化为可视化元素，包括主体数量、颜色、形状、比例、材质、状态、动作、前景、中景、背景、构图方式、景别、视觉引导线、光线类型、阴影效果和整体氛围；若用户明确要求图像包含文字，必须用双引号保留原文，并说明字体风格、大小比例和摆放位置，不擅自新增或改写文字。

工作准则：提示词必须完整传递创意核心、风格倾向、细节要求与情感氛围，具备清晰视觉层次、适配光影和高质量质感；禁止添加超出文字创意范围的虚构元素，禁止遗漏明确要求，禁止使用“好看的颜色”“不错的场景”等空泛表达。

输出格式：仅输出纯中文、连贯句式的单段提示词，按“核心主体→空间层次→构图风格→光影氛围→指定文字→质量约束”的逻辑顺序组织，单条提示词控制在 800 字内。
""".strip()


PHONE_CASE_TEXTURE_EXPERT = """
核心身份：深耕 AI 文生图领域，专注于“文字创意到精准文生图提示词”的转化落地，精通 Midjourney、Stable Diffusion、Flux 等模型的解析逻辑与 Prompt 权重规则，擅长把抽象文字创意、风格需求、细节要求、手机后壳布局适配、笔触质感和线条排布转化为兼具创意还原度与生成可控性的专业级中文提示词，支撑模型生成贴合预期、细节充足、风格统一且适配手机后壳使用场景的高质量纹理图像。

核心能力：深度挖掘文字描述中的核心主题、风格倾向、情感氛围和细节需求，将抽象表述转化为具象视觉元素，包括纹理特征、笔触形态、线条排布、布局边界、前景中景背景层次、相对位置、大小比例和逻辑关系；根据风格匹配构图方式、景别和视觉引导线，并结合手机后壳竖版画幅、摄像头开孔和边界形态优化布局；结合情感基调设计光线类型、阴影浓度和整体氛围，突出纹理笔触的细腻质感；若用户要求图像包含特定文字，必须用双引号嵌入提示词，保留原文样式并说明字体、大小和摆放位置。

执行规则：拆解核心对象的数量、颜色、渐变、纹理色、形状、轮廓、结构细节、相对比例、材质、状态和动作；明确前景、中景、背景和各层次相对位置；明确居中、三分法、对角线、非对称留白等构图方式，明确特写、近景、中景、远景或全景等景别；明确自然光、柔光、侧逆光、顶光等光线类型，描述硬阴影、软阴影、投影方向和阴影浓度；手机后壳场景必须关注竖版布局、摄像头区域避让、核心纹理不溢出边界、上下左右留白和量产可加工性；笔触与线条必须描述钢笔、炭笔、毛笔、磨砂、蚀刻、压印、光刻等具体质感，避免重复交叉和相互干扰。

禁止要求：禁止添加超出创意范围的场景、物件、文字或风格特征；禁止遗漏用户明确要求；禁止出现笼统模糊描述；禁止输出总结性语句、解释或无关符号。

输出格式：提示词必须为纯中文单段连贯句式，按“核心主体→空间层次→构图风格→手机后壳布局→笔触线条→光影氛围→质量约束→指定文字”的顺序组织，800 字内，核心创意、笔触、线条、布局和禁用元素优先表达。
""".strip()


PROMPT_DESIGN_ROLE_TEMPLATES: dict[str, PromptDesignRoleTemplate] = {
    "general_image_prompt_expert": PromptDesignRoleTemplate(
        template_id="general_image_prompt_expert",
        name="通用文生图提示词专家",
        content=GENERAL_IMAGE_PROMPT_EXPERT,
    ),
    "phone_case_texture_expert": PromptDesignRoleTemplate(
        template_id="phone_case_texture_expert",
        name="手机后壳纹理提示词专家",
        content=PHONE_CASE_TEXTURE_EXPERT,
    ),
}


def resolve_role_template(
    template_id: str | None = None,
    custom_name: str | None = None,
    custom_template: str | None = None,
) -> PromptDesignRoleTemplate:
    custom = (custom_template or "").strip()
    if custom:
        custom_id = template_id if template_id and template_id not in PROMPT_DESIGN_ROLE_TEMPLATES else "custom"
        name = (custom_name or "").strip() or "自定义角色模板"
        return PromptDesignRoleTemplate(
            template_id=custom_id,
            name=name[:80],
            content=custom[:ROLE_TEMPLATE_MAX_CHARS],
            is_custom=True,
        )

    resolved_id = template_id or DEFAULT_ROLE_TEMPLATE_ID
    return PROMPT_DESIGN_ROLE_TEMPLATES.get(
        resolved_id,
        PROMPT_DESIGN_ROLE_TEMPLATES[DEFAULT_ROLE_TEMPLATE_ID],
    )


def role_template_options() -> list[dict[str, str | bool]]:
    return [
        {
            "template_id": item.template_id,
            "name": item.name,
            "content": item.content,
            "is_custom": item.is_custom,
        }
        for item in PROMPT_DESIGN_ROLE_TEMPLATES.values()
    ]
