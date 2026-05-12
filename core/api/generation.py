from __future__ import annotations

from fastapi import APIRouter, HTTPException

from core.agents.generation_agent import GenerationAgent
from core.api import prompt_design
from core.models.generation_schema import GenerationRequest, GenerationResult, ProviderHealth


router = APIRouter(prefix="/api/generation", tags=["Generation"])
generation_agent = GenerationAgent(history_path=".generation_history.json")


@router.post("/create", response_model=GenerationResult)
async def create_generation(request: GenerationRequest) -> GenerationResult:
    return await generation_agent.run(request, prompt_design.agent)


@router.get("/{generation_id}", response_model=GenerationResult)
async def get_generation(generation_id: str) -> GenerationResult:
    result = await generation_agent.refresh_result(generation_id)
    if not result:
        raise HTTPException(status_code=404, detail="Generation result not found")
    return result


@router.get("/sessions/{session_id}/results", response_model=list[GenerationResult])
async def list_session_generations(session_id: str) -> list[GenerationResult]:
    return generation_agent.list_results(session_id)


@router.get("/providers/status", response_model=list[ProviderHealth])
async def provider_status() -> list[ProviderHealth]:
    return await generation_agent.provider_health()
