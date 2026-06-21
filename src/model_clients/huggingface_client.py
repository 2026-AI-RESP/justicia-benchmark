from __future__ import annotations

from config import env
from model_clients.retry import with_retries


class HuggingFaceClient:
    name = "huggingface"

    def __init__(self, model_env: str = "HF_MODEL", name: str = "huggingface", default_model: str = "") -> None:
        from openai import OpenAI

        self.name = name
        self.model = env(model_env, default_model)
        if not self.model:
            raise ValueError(f"Missing Hugging Face model id. Set {model_env} in .env.")
        self.model_id = self.model
        self.client = OpenAI(
            base_url=env("HF_BASE_URL", "https://router.huggingface.co/v1"),
            api_key=env("HF_TOKEN"),
        )

    def complete(self, prompt: str, mode: str) -> str:
        kwargs = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 1200,
        }
        try:
            response = with_retries(lambda: self.client.chat.completions.create(**kwargs))
        except Exception as exc:
            if "temperature" not in str(exc).lower():
                raise
            kwargs.pop("temperature", None)
            response = with_retries(lambda: self.client.chat.completions.create(**kwargs))
        return response.choices[0].message.content or ""
