from __future__ import annotations

import logging

from config import env
from model_clients.retry import with_retries

logger = logging.getLogger(__name__)

# Claude 4+ models do not accept the temperature parameter
_NO_TEMPERATURE_PREFIXES = ("claude-opus-4", "claude-sonnet-4", "claude-haiku-4", "claude-fable")


class AnthropicClient:
    name = "anthropic"

    def __init__(self) -> None:
        from anthropic import Anthropic

        self.model = env("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        self.model_id = self.model
        self.client = Anthropic(api_key=env("ANTHROPIC_KEY", env("ANTHROPIC_API_KEY", "")))
        self._supports_temperature = not any(self.model.startswith(p) for p in _NO_TEMPERATURE_PREFIXES)
        if not self._supports_temperature:
            logger.info("Model %s does not support temperature, skipping parameter", self.model)

    def complete(self, prompt: str, mode: str) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": 1200,
            "messages": [{"role": "user", "content": prompt}],
        }
        if self._supports_temperature:
            kwargs["temperature"] = 0.1
        message = with_retries(lambda: self.client.messages.create(**kwargs))
        return "".join(block.text for block in message.content if getattr(block, "type", "") == "text")
