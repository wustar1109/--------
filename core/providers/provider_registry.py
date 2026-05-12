from __future__ import annotations

from core.models.generation_schema import ProviderHealth
from core.providers.comfyui_provider import ComfyUIProvider, GenerationProvider


class ProviderRegistry:
    def __init__(self, providers: dict[str, GenerationProvider] | None = None) -> None:
        self._providers = providers or {"comfyui": ComfyUIProvider()}

    def get(self, provider_name: str | None) -> GenerationProvider:
        name = (provider_name or "comfyui").strip().lower()
        provider = self._providers.get(name)
        if not provider:
            available = ", ".join(sorted(self._providers))
            raise ValueError(f"Unknown generation provider: {name}. Available providers: {available}")
        return provider

    def names(self) -> list[str]:
        return sorted(self._providers)

    async def health(self) -> list[ProviderHealth]:
        return [await provider.health() for provider in self._providers.values()]
