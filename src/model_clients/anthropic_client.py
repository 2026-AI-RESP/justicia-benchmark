from __future__ import annotations

from config import env


class AnthropicClient:
    name = "anthropic"

    def __init__(self) -> None:
        from anthropic import Anthropic

        self.model = env("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        self.model_id = self.model
        self.client = Anthropic(api_key=env("ANTHROPIC_API_KEY"))

    def complete(self, prompt: str, mode: str) -> str:
        message = self.client.messages.create(
            model=self.model,
            max_tokens=800,
            temperature=0.1,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in message.content if getattr(block, "type", "") == "text")
