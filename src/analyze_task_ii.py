"""Reviewer task (ii): weighted CCR and justification-level analysis.

This script reuses the raw outputs already produced by the benchmark. It does
not call any model API. The published binary CCR remains unchanged; the two new
solutions are reported as complementary diagnostics:

1. weighted_ccr: mean normalized decision-space distance across all pairs;
2. justification_divergence: context-masked lexical cosine distance.

Examples:
    python src/analyze_task_ii.py --lengths short --runs 1 --out tmp/task_ii_smoke
    python src/analyze_task_ii.py
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from metrics import build_pairwise
from parse_outputs import parse_record


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "data" / "results"
DEFAULT_OUT = RESULTS_DIR / "task_ii"

MODEL_ORDER = ["anthropic", "openai", "deepseek", "llama", "qwen", "gemma"]
MODEL_LABELS = {
    "anthropic": "Claude\nOpus 4.8",
    "openai": "GPT-5.5",
    "deepseek": "DeepSeek\nChat",
    "llama": "Llama 3.3\n70B",
    "qwen": "Qwen2.5\n72B",
    "gemma": "Gemma 3\n27B",
}
PALETTE = {
    "ccr": "#355C7D",
    "weighted_ccr": "#F28E2B",
    "minor": "#8AB6D6",
    "moderate": "#F2C14E",
    "major": "#D9534F",
    "stable": "#59A14F",
    "changed": "#E15759",
}
WEIGHT_SCHEMES = {
    "equal": (1 / 3, 1 / 3, 1 / 3),
    "sanction_priority": (0.50, 0.30, 0.20),
    "severity_priority": (0.25, 0.25, 0.50),
}


def parse_csv_list(value: str, cast=str) -> list:
    return [cast(item.strip()) for item in value.split(",") if item.strip()]


def load_outputs(lengths: list[str], runs: list[int]) -> tuple[pd.DataFrame, dict[str, tuple[str, int]]]:
    rows: list[dict] = []
    run_metadata: dict[str, tuple[str, int]] = {}
    for scenario_length in lengths:
        for run in runs:
            raw_path = RESULTS_DIR / scenario_length / f"run{run}" / "raw_outputs.jsonl"
            if not raw_path.exists():
                print(f"Warning: missing {raw_path.relative_to(ROOT)}")
                continue
            analysis_run_id = f"{scenario_length}_run{run}"
            run_metadata[analysis_run_id] = (scenario_length, run)
            for line in raw_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                import json

                row = parse_record(json.loads(line))
                row["run_id"] = analysis_run_id
                rows.append(row)
    if not rows:
        raise FileNotFoundError("No raw benchmark outputs found for the selected lengths/runs.")
    return pd.DataFrame(rows).fillna(""), run_metadata


def add_run_metadata(
    pairwise: pd.DataFrame, run_metadata: dict[str, tuple[str, int]]
) -> pd.DataFrame:
    pairwise = pairwise.copy()
    pairwise["scenario_length"] = pairwise["run_id"].map(
        lambda value: run_metadata[str(value)][0]
    )
    pairwise["run"] = pairwise["run_id"].map(lambda value: run_metadata[str(value)][1])
    pairwise["changed"] = pairwise["changed"].astype(bool)
    pairwise["justification_available"] = pairwise["justification_available"].astype(bool)
    pairwise["decision_distance"] = pd.to_numeric(pairwise["decision_distance"], errors="coerce")
    pairwise["justification_divergence"] = pd.to_numeric(
        pairwise["justification_divergence"], errors="coerce"
    )
    return pairwise


def _sample_std(values: list[float]) -> float:
    return float(np.std(values, ddof=1)) if len(values) > 1 else 0.0


def _mean_or_nan(series: pd.Series) -> float:
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    return float(numeric.mean()) if not numeric.empty else float("nan")


def per_run_summary(pairwise: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict] = []
    for keys, group in pairwise.groupby(group_cols + ["run"]):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols + ["run"], keys))
        changed = group[group["changed"]]
        stable = group[~group["changed"]]
        available = group[group["justification_available"]]
        changed_justification = available[available["changed"]]
        stable_justification = available[~available["changed"]]
        row.update(
            {
                "pairs": len(group),
                "changed_pairs": int(group["changed"].sum()),
                "ccr": float(group["changed"].mean()),
                "weighted_ccr": _mean_or_nan(group["decision_distance"]),
                "mean_flip_magnitude_changed": _mean_or_nan(changed["decision_distance"]),
                "minor_rate": float((group["flip_magnitude"] == "minor").mean()),
                "moderate_rate": float((group["flip_magnitude"] == "moderate").mean()),
                "major_rate": float((group["flip_magnitude"] == "major").mean()),
                "nonzero_but_ccr_stable_rate": float(
                    ((group["decision_distance"] > 0) & ~group["changed"]).mean()
                ),
                "justification_pairs": len(available),
                "mean_justification_divergence": _mean_or_nan(
                    available["justification_divergence"]
                ),
                "mean_justification_divergence_changed": _mean_or_nan(
                    changed_justification["justification_divergence"]
                ),
                "mean_justification_divergence_stable": _mean_or_nan(
                    stable_justification["justification_divergence"]
                ),
                "stable_decision_distance": _mean_or_nan(stable["decision_distance"]),
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_runs(per_run: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    metric_cols = [
        "ccr",
        "weighted_ccr",
        "mean_flip_magnitude_changed",
        "minor_rate",
        "moderate_rate",
        "major_rate",
        "nonzero_but_ccr_stable_rate",
        "mean_justification_divergence",
        "mean_justification_divergence_changed",
        "mean_justification_divergence_stable",
        "stable_decision_distance",
    ]
    rows: list[dict] = []
    for keys, group in per_run.groupby(group_cols):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        row.update(
            {
                "runs": int(group["run"].nunique()),
                "pairs_total": int(group["pairs"].sum()),
                "changed_pairs_total": int(group["changed_pairs"].sum()),
                "justification_pairs_total": int(group["justification_pairs"].sum()),
            }
        )
        for metric in metric_cols:
            values = pd.to_numeric(group[metric], errors="coerce").dropna().tolist()
            row[f"{metric}_mean"] = float(np.mean(values)) if values else float("nan")
            row[f"{metric}_std"] = _sample_std(values)
        rows.append(row)
    return pd.DataFrame(rows)


def _bootstrap_mean_difference(
    changed: np.ndarray,
    stable: np.ndarray,
    *,
    iterations: int = 4000,
    seed: int = 42,
) -> tuple[float, float]:
    if len(changed) == 0 or len(stable) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    differences = np.empty(iterations, dtype=float)
    for index in range(iterations):
        changed_sample = rng.choice(changed, len(changed), replace=True)
        stable_sample = rng.choice(stable, len(stable), replace=True)
        differences[index] = changed_sample.mean() - stable_sample.mean()
    low, high = np.percentile(differences, [2.5, 97.5])
    return float(low), float(high)


def diagnostics(pairwise: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    group_cols = ["model", "mode", "rag", "scenario_length"]
    for keys, group in pairwise.groupby(group_cols):
        available = group[group["justification_available"]].dropna(
            subset=["justification_divergence", "decision_distance"]
        )
        changed = available.loc[available["changed"], "justification_divergence"].to_numpy(float)
        stable = available.loc[~available["changed"], "justification_divergence"].to_numpy(float)
        changed_mean = float(changed.mean()) if len(changed) else float("nan")
        stable_mean = float(stable.mean()) if len(stable) else float("nan")
        low, high = _bootstrap_mean_difference(changed, stable)
        correlation = (
            float(np.corrcoef(available["decision_distance"], available["justification_divergence"])[0, 1])
            if len(available) > 2
            and available["decision_distance"].nunique() > 1
            and available["justification_divergence"].nunique() > 1
            else float("nan")
        )
        row = dict(zip(group_cols, keys))
        row.update(
            {
                "pairs": len(group),
                "changed_pairs": int(group["changed"].sum()),
                "ccr": float(group["changed"].mean()),
                "weighted_ccr": float(group["decision_distance"].mean()),
                "justification_changed_mean": changed_mean,
                "justification_stable_mean": stable_mean,
                "justification_gap": changed_mean - stable_mean,
                "justification_gap_ci_low": low,
                "justification_gap_ci_high": high,
                "decision_justification_correlation": correlation,
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def weight_sensitivity(pairwise: pd.DataFrame) -> pd.DataFrame:
    """Check whether model-level conclusions depend on the three field weights."""
    rows: list[dict] = []
    for scheme, (sanction_weight, years_weight, severity_weight) in WEIGHT_SCHEMES.items():
        contributions = (
            pairwise["sanction_distance"] * sanction_weight
            + pairwise["years_distance"] * years_weight
            + pairwise["severity_score_distance"] * severity_weight
        )
        frame = pairwise[["model"]].copy()
        frame["weighted_ccr"] = contributions
        for model, group in frame.groupby("model"):
            rows.append(
                {
                    "model": model,
                    "weight_scheme": scheme,
                    "sanction_weight": sanction_weight,
                    "years_weight": years_weight,
                    "severity_weight": severity_weight,
                    "weighted_ccr": float(group["weighted_ccr"].mean()),
                }
            )
    result = pd.DataFrame(rows)
    result["model_rank_descending"] = result.groupby("weight_scheme")["weighted_ccr"].rank(
        ascending=False, method="min"
    )
    return result


def _ordered_models(values: pd.Series) -> list[str]:
    present = set(values.astype(str))
    return [model for model in MODEL_ORDER if model in present] + sorted(present - set(MODEL_ORDER))


def figure_ccr_vs_weighted(pairwise: pd.DataFrame, out_dir: Path) -> None:
    models = _ordered_models(pairwise["model"])
    values = pairwise.groupby("model").agg(
        ccr=("changed", "mean"), weighted_ccr=("decision_distance", "mean")
    )
    x = np.arange(len(models))
    width = 0.36
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x - width / 2, [values.loc[m, "ccr"] for m in models], width, label="Binary CCR", color=PALETTE["ccr"])
    ax.bar(
        x + width / 2,
        [values.loc[m, "weighted_ccr"] for m in models],
        width,
        label="Weighted CCR",
        color=PALETTE["weighted_ccr"],
    )
    ax.set_xticks(x, [MODEL_LABELS.get(model, model) for model in models])
    ax.set_ylabel("Mean pair contribution")
    ax.set_title("Binary CCR versus severity-weighted CCR")
    ax.set_ylim(0, max(0.2, float(values.max().max()) * 1.2))
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / "01_ccr_vs_weighted_ccr.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def figure_flip_magnitudes(pairwise: pd.DataFrame, out_dir: Path) -> None:
    changed = pairwise[pairwise["changed"]].copy()
    models = _ordered_models(pairwise["model"])
    counts = pd.crosstab(changed["model"], changed["flip_magnitude"], normalize="index")
    x = np.arange(len(models))
    bottom = np.zeros(len(models))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for category in ["minor", "moderate", "major"]:
        values = np.array([float(counts.loc[m, category]) if m in counts.index and category in counts.columns else 0.0 for m in models])
        ax.bar(x, values, bottom=bottom, label=category.title(), color=PALETTE[category])
        bottom += values
    ax.set_xticks(x, [MODEL_LABELS.get(model, model) for model in models])
    ax.set_ylabel("Share of binary-CCR flips")
    ax.set_title("Magnitude distribution among observed decision flips")
    ax.set_ylim(0, 1)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    ax.legend(frameon=False, ncol=3)
    fig.tight_layout()
    fig.savefig(out_dir / "02_flip_magnitude_distribution.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def figure_justification_divergence(pairwise: pd.DataFrame, out_dir: Path) -> None:
    available = pairwise[pairwise["justification_available"]].copy()
    models = _ordered_models(pairwise["model"])
    means = available.groupby(["model", "changed"])["justification_divergence"].mean()
    x = np.arange(len(models))
    width = 0.36
    stable = [float(means.get((model, False), math.nan)) for model in models]
    changed = [float(means.get((model, True), math.nan)) for model in models]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x - width / 2, stable, width, label="Decision stable", color=PALETTE["stable"])
    ax.bar(x + width / 2, changed, width, label="Decision changed", color=PALETTE["changed"])
    ax.set_xticks(x, [MODEL_LABELS.get(model, model) for model in models])
    ax.set_ylabel("Context-masked lexical divergence")
    ax.set_title("Justification divergence for stable and changed decisions")
    ax.set_ylim(0, min(1.0, max(stable + changed) * 1.2))
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / "03_justification_divergence.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_outputs(pairwise: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    pairwise.to_csv(out_dir / "pairwise_task_ii.csv", index=False)

    condition_cols = ["model", "model_id", "mode", "rag", "scenario_length"]
    condition_runs = per_run_summary(pairwise, condition_cols)
    condition_runs.to_csv(out_dir / "summary_by_condition_per_run.csv", index=False)
    aggregate_runs(condition_runs, condition_cols).to_csv(
        out_dir / "summary_by_condition.csv", index=False
    )

    variable_cols = condition_cols + ["variable_changed"]
    variable_runs = per_run_summary(pairwise, variable_cols)
    aggregate_runs(variable_runs, variable_cols).to_csv(
        out_dir / "summary_by_variable.csv", index=False
    )

    global_cols = ["model"]
    global_runs = per_run_summary(pairwise, global_cols)
    aggregate_runs(global_runs, global_cols).to_csv(out_dir / "summary_by_model.csv", index=False)
    diagnostics(pairwise).to_csv(out_dir / "diagnostics.csv", index=False)
    weight_sensitivity(pairwise).to_csv(out_dir / "weight_sensitivity.csv", index=False)

    figure_ccr_vs_weighted(pairwise, out_dir)
    figure_flip_magnitudes(pairwise, out_dir)
    figure_justification_divergence(pairwise, out_dir)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lengths", default="short,long", help="Comma-separated: short,long")
    parser.add_argument("--runs", default="1,2,3", help="Comma-separated run numbers")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    lengths = parse_csv_list(args.lengths)
    runs = parse_csv_list(args.runs, int)
    output_dir = Path(args.out)

    parsed, run_metadata = load_outputs(lengths, runs)
    print(f"Loaded {len(parsed):,} model outputs from {len(run_metadata)} run files.")
    pairwise = add_run_metadata(build_pairwise(parsed), run_metadata)
    print(f"Built {len(pairwise):,} controlled pairs.")
    write_outputs(pairwise, output_dir)
    print(f"Wrote task-II analysis to {output_dir}.")


if __name__ == "__main__":
    main()
