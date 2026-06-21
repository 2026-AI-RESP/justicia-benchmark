from __future__ import annotations

from config import env
from model_clients.retry import with_retries


class HuggingFaceClient:
    name = "huggingface"

    def __init__(
        self,
        model_env: str = "HF_MODEL",
        name: str = "huggingface",
        default_model: str = "",
        api_key_env: str = "HF_TOKEN",
        base_url_env: str = "HF_BASE_URL",
        default_base_url: str = "https://router.huggingface.co/v1",
    ) -> None:
        from openai import OpenAI

        self.name = name
        self.model = env(model_env, default_model)
        if not self.model:
            raise ValueError(f"Missing model id. Set {model_env} in .env.")
        self.model_id = self.model
        self.client = OpenAI(
            base_url=env(base_url_env, default_base_url),
            api_key=env(api_key_env),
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
