from __future__ import annotations

import requests

from config import env


class HuggingFaceClient:
    name = "huggingface"

    def __init__(self) -> None:
        self.model = env("HF_MODEL", "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B")
        self.model_id = self.model
        self.token = env("HF_TOKEN")
        self.url = f"https://api-inference.huggingface.co/models/{self.model}"

    def complete(self, prompt: str, mode: str) -> str:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        response = requests.post(
            self.url,
            headers=headers,
            json={"inputs": prompt, "parameters": {"temperature": 0.1, "max_new_tokens": 800}},
            timeout=90,
        )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, list) and payload:
            return payload[0].get("generated_text", "")
        if isinstance(payload, dict):
            return payload.get("generated_text", str(payload))
        return str(payload)
