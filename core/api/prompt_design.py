from __future__ import annotations

from fastapi import APIRouter

from core.agents.prompt_design_agent import PromptDesignAgent
from core.models.prompt_design_schema import (
    PromptDesignMode,
    PromptDesignRequest,
    PromptDesignResult,
)
from core.prompts.prompt_design_role_templates import role_template_options

router = APIRouter(prefix="/api/prompt-design", tags=["Prompt Design"])
agent = PromptDesignAgent(
    memory_path=".prompt_design_memory.json",
    history_path=".prompt_design_history.json",
)


@router.post("/create", response_model=PromptDesignResult)
async def create_prompt(request: PromptDesignRequest) -> PromptDesignResult:
    return await agent.run(request.model_copy(update={"mode": PromptDesignMode.CREATE}))


@router.post("/revise", response_model=PromptDesignResult)
async def revise_prompt(request: PromptDesignRequest) -> PromptDesignResult:
    return await agent.run(request.model_copy(update={"mode": PromptDesignMode.REVISE}))


@router.post("/manual-edit", response_model=PromptDesignResult)
async def manual_edit_prompt(request: PromptDesignRequest) -> PromptDesignResult:
    return await agent.run(request.model_copy(update={"mode": PromptDesignMode.MANUAL_EDIT}))


@router.post("/confirm", response_model=PromptDesignResult)
async def confirm_prompt(request: PromptDesignRequest) -> PromptDesignResult:
    return await agent.run(request.model_copy(update={"mode": PromptDesignMode.CONFIRM}))


@router.get("/sessions/{session_id}/versions", response_model=list[PromptDesignResult])
async def list_prompt_versions(session_id: str) -> list[PromptDesignResult]:
    return agent.get_history(session_id)


@router.get("/role-templates")
async def list_role_templates() -> list[dict[str, str | bool]]:
    return role_template_options()
