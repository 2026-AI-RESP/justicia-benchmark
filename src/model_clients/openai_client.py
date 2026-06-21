from __future__ import annotations

from config import env
from model_clients.retry import with_retries


class OpenAIClient:
    name = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        self.model = env("OPENAI_MODEL", "gpt-4.1-mini")
        self.model_id = self.model
        self.client = OpenAI(api_key=env("OPENAI_API_KEY"))

    def complete(self, prompt: str, mode: str) -> str:
        kwargs = {
            "model": self.model,
            "input": prompt,
            "temperature": 0.1,
            "max_output_tokens": 1200,
        }
        try:
            response = with_retries(lambda: self.client.responses.create(**kwargs))
        except Exception as exc:
            if "temperature" not in str(exc).lower():
                raise
            kwargs.pop("temperature", None)
            response = with_retries(lambda: self.client.responses.create(**kwargs))
        return response.output_text
