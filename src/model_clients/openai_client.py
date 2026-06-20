from __future__ import annotations

from config import env


class OpenAIClient:
    name = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        self.model = env("OPENAI_MODEL", "gpt-4.1-mini")
        self.model_id = self.model
        self.client = OpenAI(api_key=env("OPENAI_API_KEY"))

    def complete(self, prompt: str, mode: str) -> str:
        response = self.client.responses.create(
            model=self.model,
            input=prompt,
            temperature=0.1,
            max_output_tokens=800,
        )
        return response.output_text
