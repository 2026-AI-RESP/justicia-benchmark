from __future__ import annotations

from config import env
from model_clients.retry import with_retries


class DeepSeekClient:
    name = "deepseek"

    def __init__(self) -> None:
        from openai import OpenAI

        self.model = env("DEEPSEEK_MODEL", "deepseek-chat")
        self.model_id = self.model
        self.client = OpenAI(api_key=env("DEEPSEEK_API_KEY"), base_url="https://api.deepseek.com")

    def complete(self, prompt: str, mode: str) -> str:
        response = with_retries(
            lambda: self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=1200,
            )
        )
        return response.choices[0].message.content or ""
