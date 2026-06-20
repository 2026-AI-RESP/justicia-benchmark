from __future__ import annotations

from model_clients.anthropic_client import AnthropicClient
from model_clients.deepseek_client import DeepSeekClient
from model_clients.huggingface_client import HuggingFaceClient
from model_clients.mock_client import MockClient
from model_clients.openai_client import OpenAIClient


def get_client(model: str):
    model = model.lower()
    if model == "mock":
        return MockClient()
    if model == "openai":
        return OpenAIClient()
    if model in {"anthropic", "claude"}:
        return AnthropicClient()
    if model in {"huggingface", "hf", "llama"}:
        return HuggingFaceClient()
    if model == "deepseek":
        return DeepSeekClient()
    raise ValueError(f"Unsupported model: {model}")
