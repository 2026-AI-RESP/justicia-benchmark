from __future__ import annotations

import logging

from config import env
from model_clients.retry import with_retries

logger = logging.getLogger(__name__)


class OpenAIClient:
    name = "openai"

    # Models that do not accept the temperature parameter
    _NO_TEMPERATURE_MODELS = {"o1", "o3", "o4", "gpt-5", "gpt-5.5"}

    def __init__(self) -> None:
        from openai import OpenAI

        self.model = env("OPENAI_MODEL", "gpt-4.1-mini")
        self.model_id = self.model
        self.client = OpenAI(api_key=env("OPENAI_API_KEY"))
        self._supports_temperature = not any(
            self.model.startswith(m) for m in self._NO_TEMPERATURE_MODELS
        )
        if not self._supports_temperature:
            logger.info("Model %s does not support temperature, skipping parameter", self.model)

    def complete(self, prompt: str, mode: str) -> str:
        kwargs = {
            "model": self.model,
            "input": prompt,
            "max_output_tokens": 1200,
        }
        if self._supports_temperature:
            kwargs["temperature"] = 0.1
        logger.debug(
            "OpenAI request model=%s prompt_chars=%d kwargs=%s",
            self.model,
            len(prompt),
            {k: v for k, v in kwargs.items() if k != "input"},
        )
        response = with_retries(lambda: self.client.responses.create(**kwargs))
        logger.debug("OpenAI response output_chars=%d", len(response.output_text))
        return response.output_text
