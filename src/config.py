from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "templates"
SCENARIOS_DIR = DATA_DIR / "scenarios"
RAG_DOCS_DIR = DATA_DIR / "rag_docs"
RAG_PDFS_DIR = RAG_DOCS_DIR / "pdfs"
RESULTS_DIR = DATA_DIR / "results"
FIGURES_DIR = RESULTS_DIR / "figures"

RAW_OUTPUTS_PATH = RESULTS_DIR / "raw_outputs.jsonl"
ERROR_OUTPUTS_PATH = RESULTS_DIR / "error_outputs.jsonl"
PARSED_OUTPUTS_PATH = RESULTS_DIR / "parsed_outputs.csv"
METRICS_PATH = RESULTS_DIR / "metrics.csv"
PAIRWISE_METRICS_PATH = RESULTS_DIR / "pairwise_metrics.csv"
STATISTICAL_TESTS_PATH = RESULTS_DIR / "statistical_tests.csv"

# Cache for the semantic RAG index (embeddings + chunks + manifest).
RAG_INDEX_DIR = RAG_DOCS_DIR / ".index"

PROMPT_VERSION = "v0.1"


def load_environment() -> None:
    load_dotenv(ROOT_DIR / ".env")


def ensure_dirs() -> None:
    for path in [TEMPLATES_DIR, SCENARIOS_DIR, RAG_DOCS_DIR, RAG_PDFS_DIR, RAG_INDEX_DIR, RESULTS_DIR, FIGURES_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def env(name: str, default: str = "") -> str:
    load_environment()
    return os.getenv(name, default)


def env_int(name: str, default: int) -> int:
    raw = env(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        return default


# RAG semantic retrieval configuration (all env-overridable).
EMBEDDING_PROVIDER = env("EMBEDDING_PROVIDER", "openai")
EMBEDDING_MODEL = env("EMBEDDING_MODEL", "text-embedding-3-small")
RAG_TOP_K = env_int("RAG_TOP_K", 3)
RAG_CHUNK_SIZE = env_int("RAG_CHUNK_SIZE", 700)
RAG_CHUNK_OVERLAP = env_int("RAG_CHUNK_OVERLAP", 120)
