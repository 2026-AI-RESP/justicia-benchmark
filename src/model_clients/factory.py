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
        return HuggingFaceClient(
            model_env="HF_MODEL",
            name="llama" if model == "llama" else "huggingface",
            default_model="meta-llama/Llama-3.3-70B-Instruct",
        )
    if model == "qwen":
        return HuggingFaceClient(model_env="QWEN_MODEL", name="qwen")
    if model == "gemma":
        return HuggingFaceClient(
            model_env="GEMMA_MODEL",
            name="gemma",
            default_model="google/gemma-3-27b-it",
        )
    if model == "deepseek":
        return DeepSeekClient()
    raise ValueError(f"Unsupported model: {model}")
