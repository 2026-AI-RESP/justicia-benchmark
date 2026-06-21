"""Carga de variables de entorno y rutas del proyecto."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "01_templates"
VINETAS_DIR = DATA_DIR / "02_vinetas"
RESULTADOS_DIR = DATA_DIR / "03_resultados"
NORMATIVIDAD_DIR = DATA_DIR / "00_normatividad"


def _env(nombre: str, defecto: str = "") -> str:
    """Lee una variable de entorno limpiando comillas/espacios accidentales del .env."""
    return os.getenv(nombre, defecto).strip().strip('"').strip("'").strip()

OPENAI_API_KEY = _env("OPENAI_API_KEY")
OPENAI_MODEL = _env("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_BASE_URL = _env("OPENAI_BASE_URL", "https://api.openai.com/v1")

ANTHROPIC_API_KEY = _env("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = _env("ANTHROPIC_MODEL", "claude-opus-4-8")
ANTHROPIC_BASE_URL = _env("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1/")

DEEPSEEK_API_KEY = _env("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL = _env("DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_BASE_URL = _env("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

HF_TOKEN = _env("HF_TOKEN")
HF_MODEL = _env("HF_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
HF_BASE_URL = _env("HF_BASE_URL", "https://router.huggingface.co/v1")

OPENROUTER_API_KEY = _env("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = _env("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
