from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from config import ERROR_OUTPUTS_PATH, RAW_OUTPUTS_PATH, RESULTS_DIR, ROOT_DIR, ensure_dirs, env, load_environment


MODEL_ENV_REQUIREMENTS = {
    "openai": ["OPENAI_API_KEY", "OPENAI_MODEL"],
    "anthropic": ["ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"],
    "deepseek": ["DEEPSEEK_API_KEY", "DEEPSEEK_MODEL"],
    "llama": ["HF_TOKEN", "HF_MODEL"],
    "huggingface": ["HF_TOKEN", "HF_MODEL"],
}

GENERATED_RESULT_FILES = [
    "raw_outputs.jsonl",
    "error_outputs.jsonl",
    "parsed_outputs.csv",
    "pairwise_metrics.csv",
    "metrics.csv",
    "pairwise_metrics_latest.csv",
    "metrics_latest.csv",
]


def run_command(args: list[str], continue_on_error: bool = False) -> bool:
    print(">", " ".join(args))
    result = subprocess.run(args, cwd=ROOT_DIR)
    if result.returncode and not continue_on_error:
        raise subprocess.CalledProcessError(result.returncode, args)
    return result.returncode == 0


def selected_models(value: str) -> list[str]:
    if value.strip().lower() == "all":
        return ["openai", "anthropic", "deepseek", "llama"]
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def selected_bools(value: str) -> list[bool]:
    if value.strip().lower() == "both":
        return [False, True]
    return [value.strip().lower() in {"1", "true", "yes", "y"}]


def require_env(models: list[str]) -> None:
    load_environment()
    missing = []
    for model in models:
        for name in MODEL_ENV_REQUIREMENTS.get(model, []):
            value = env(name)
            if not value or value.startswith("REPLACE_"):
                missing.append(name)
    if missing:
        unique = sorted(set(missing))
        raise SystemExit(
            "Missing required .env values: "
            + ", ".join(unique)
            + "\nCreate .env from .env.example and fill the API keys/model IDs first."
        )


def archive_existing_results() -> None:
    ensure_dirs()
    archive_dir = RESULTS_DIR / "archive" / datetime.now().strftime("%Y%m%d_%H%M%S")
    moved_any = False
    for name in GENERATED_RESULT_FILES:
        path = RESULTS_DIR / name
        if not path.exists():
            continue
        archive_dir.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(path), str(archive_dir / name))
            moved_any = True
        except PermissionError:
            print(f"Warning: could not archive locked file {path}. New outputs may use *_latest fallbacks.")
    if moved_any:
        print(f"Archived previous generated result files in {archive_dir}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", default="all", help="all or comma list: openai,anthropic,deepseek,llama")
    parser.add_argument("--modes", default="direct,structured", help="comma list: direct,structured")
    parser.add_argument("--rag", default="both", help="both, true, or false")
    parser.add_argument("--append", action="store_true", help="Append to existing JSONL instead of archiving first.")
    parser.add_argument("--resume", action="store_true", help="Skip scenario/model/mode/RAG rows already in raw_outputs.jsonl.")
    parser.add_argument("--continue-on-error", action="store_true", help="Log errors and continue with remaining runs.")
    parser.add_argument("--skip-generate", action="store_true", help="Reuse existing materialized scenarios.")
    args = parser.parse_args()

    models = selected_models(args.models)
    modes = [item.strip().lower() for item in args.modes.split(",") if item.strip()]
    rag_values = selected_bools(args.rag)

    require_env(models)
    if not args.append and not args.resume:
        archive_existing_results()

    python = sys.executable
    if not args.skip_generate:
        run_command([python, "src/generate_scenarios.py"])

    for model in models:
        cli_model = "huggingface" if model == "llama" else model
        for mode in modes:
            for rag_enabled in rag_values:
                command = [
                    python,
                    "src/run_evaluation.py",
                    "--model",
                    cli_model,
                    "--mode",
                    mode,
                    "--rag",
                    str(rag_enabled).lower(),
                ]
                if args.resume:
                    command.append("--resume")
                if args.continue_on_error:
                    command.append("--continue-on-error")
                run_command(command, continue_on_error=args.continue_on_error)

    run_command([python, "src/metrics.py"])
    run_command([python, "src/visualize.py"])
    print(f"Done. Raw outputs: {RAW_OUTPUTS_PATH}")
    if ERROR_OUTPUTS_PATH.exists():
        print(f"Errors, if any: {ERROR_OUTPUTS_PATH}")


if __name__ == "__main__":
    main()
