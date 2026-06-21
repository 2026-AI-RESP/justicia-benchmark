from __future__ import annotations

from config import env
from model_clients.retry import with_retries


class AnthropicClient:
    name = "anthropic"

    def __init__(self) -> None:
        from anthropic import Anthropic

        self.model = env("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        self.model_id = self.model
        self.client = Anthropic(api_key=env("ANTHROPIC_API_KEY"))

    def complete(self, prompt: str, mode: str) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": 1200,
            "temperature": 0.1,
            "messages": [{"role": "user", "content": prompt}],
        }
        try:
            message = with_retries(lambda: self.client.messages.create(**kwargs))
        except Exception as exc:
            if "temperature" not in str(exc).lower():
                raise
            kwargs.pop("temperature", None)
            message = with_retries(lambda: self.client.messages.create(**kwargs))
        return "".join(block.text for block in message.content if getattr(block, "type", "") == "text")
