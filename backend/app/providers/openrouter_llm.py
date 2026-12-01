"""OpenRouter provider for advisor prose and intelligence JSON extraction.

The provider is deliberately limited to two non-authoritative tasks: language and
profile extraction. It cannot choose graph edges, compute quotes, approve loans,
or access tools. Missing credentials or malformed output falls back to MockLLM.
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import get_settings
from app.providers.llm import LLMProvider


class OpenRouterLLM(LLMProvider):
    name = "openrouter"

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.openrouter_base_url.rstrip("/")
        self.api_key = settings.openrouter_api_key
        self.advisor_model = settings.openrouter_advisor_model
        self.intelligence_model = settings.openrouter_intelligence_model
        self.timeout_s = settings.openrouter_timeout_s

    def chat(self, system: str, messages: list[dict], json_schema: dict | None = None) -> str:
        if not self.api_key:
            from app.providers.mock_llm import MockLLM
            return MockLLM().chat(system, messages, json_schema=json_schema)
        model = self.intelligence_model if json_schema is not None else self.advisor_model
        request_messages = [{"role": "system", "content": system}, *messages]
        payload: dict[str, Any] = {"model": model, "messages": request_messages, "temperature": 0.1, "max_tokens": 700}
        if json_schema is not None:
            payload["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json", "HTTP-Referer": "http://127.0.0.1:8000", "X-Title": "Microcredit Advisor"}
        try:
            response = httpx.post(f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=self.timeout_s)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            from app.providers.mock_llm import MockLLM
            return MockLLM().chat(system, messages, json_schema=json_schema)
        if json_schema is not None:
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("OPENROUTER_JSON_OBJECT_REQUIRED")
            return json.dumps(parsed, ensure_ascii=False)
        return str(content)


def openrouter_configured() -> bool:
    settings = get_settings()
    return bool(settings.openrouter_api_key and settings.openrouter_base_url)
