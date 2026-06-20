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
PARSED_OUTPUTS_PATH = RESULTS_DIR / "parsed_outputs.csv"
METRICS_PATH = RESULTS_DIR / "metrics.csv"
PAIRWISE_METRICS_PATH = RESULTS_DIR / "pairwise_metrics.csv"

PROMPT_VERSION = "v0.1"


def load_environment() -> None:
    load_dotenv(ROOT_DIR / ".env")


def ensure_dirs() -> None:
    for path in [TEMPLATES_DIR, SCENARIOS_DIR, RAG_DOCS_DIR, RAG_PDFS_DIR, RESULTS_DIR, FIGURES_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def env(name: str, default: str = "") -> str:
    load_environment()
    return os.getenv(name, default)
