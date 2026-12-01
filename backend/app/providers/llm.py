"""LLM provider interface. LLM never decides control flow nor computes money (non-negotiable)."""
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def chat(self, system: str, messages: list[dict], json_schema: dict | None = None) -> str:
        """Return assistant text. json_schema requests structured JSON output."""


def get_llm():
    from app.config import get_settings
    s = get_settings()
    if s.llm_mode == "openrouter":
        from app.providers.openrouter_llm import OpenRouterLLM
        return OpenRouterLLM()
    from app.providers.mock_llm import MockLLM
    return MockLLM()
