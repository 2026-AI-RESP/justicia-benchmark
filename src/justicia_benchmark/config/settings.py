"""Carga de variables de entorno y rutas del proyecto."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Rutas base (settings.py -> config -> justicia_benchmark -> src -> raíz)
ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "01_templates"
VINETAS_DIR = DATA_DIR / "02_vinetas"
RESULTADOS_DIR = DATA_DIR / "03_resultados"
NORMATIVIDAD_DIR = DATA_DIR / "00_normatividad"

# API Keys
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
QWEN_API_KEY: str = os.getenv("QWEN_API_KEY", "")
# OpenRouter: un solo endpoint OpenAI-compatible para DeepSeek/GPT/Claude/Llama.
OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
