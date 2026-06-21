from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd

from config import PAIRWISE_METRICS_PATH, RESULTS_DIR, STATISTICAL_TESTS_PATH, ensure_dirs
from metrics import compute_metrics, safe_to_csv


def latest_available(path: Path) -> Path:
    candidates = [path, path.with_name(f"{path.stem}_latest{path.suffix}")]
    existing = [candidate for candidate in candidates if candidate.exists()]
    if not existing:
        return path
    return max(existing, key=lambda candidate: candidate.stat().st_mtime)


def discover_pairwise_path(explicit_path: str | None = None) -> Path:
    if explicit_path:
        return Path(explicit_path)
    active = latest_available(PAIRWISE_METRICS_PATH)
    if active.exists():
        return active
    versioned = sorted(
        RESULTS_DIR.glob("*/pairwise_metrics.csv"),
        key=lambda candidate: candidate.stat().st_mtime,
        reverse=True,
    )
    if versioned:
        return versioned[0]
    return active


def normalize_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().isin({"true", "1", "yes", "y"})


def binomial_tail_at_least(k: int, n: int, p: float) -> float:
    if n <= 0:
        return float("nan")
    if p <= 0:
        return 0.0 if k > 0 else 1.0
    if p >= 1:
        return 1.0 if k <= n else 0.0
    return float(sum(math.comb(n, i) * (p**i) * ((1 - p) ** (n - i)) for i in range(k, n + 1)))


def mcnemar_exact_pvalue(b: int, c: int, alternative: str = "two-sided") -> float:
    n = b + c
    if n == 0:
        return float("nan")
    if alternative == "greater":
        return binomial_tail_at_least(b, n, 0.5)
    lower_tail = sum(math.comb(n, i) * (0.5**n) for i in range(0, min(b, c) + 1))
    return float(min(1.0, 2 * lower_tail))


def bootstrap_ci(values: pd.Series, iterations: int, seed: int) -> tuple[float, float]:
    clean = values.astype(float).to_numpy()
    if len(clean) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = np.empty(iterations)
    for index in range(iterations):
        sample = rng.choice(clean, size=len(clean), replace=True)
        means[index] = sample.mean()
    low, high = np.quantile(means, [0.025, 0.975])
    return float(low), float(high)


def permutation_pvalue(group: pd.DataFrame, variable: str, permutations: int, seed: int) -> float:
    selected = group["variable_changed"] == variable
    if selected.sum() == 0 or (~selected).sum() == 0:
        return float("nan")
    observed = group.loc[selected, "changed_bool"].mean() - group.loc[~selected, "changed_bool"].mean()
    labels = selected.to_numpy()
    values = group["changed_bool"].astype(float).to_numpy()
    rng = np.random.default_rng(seed)
    extreme = 0
    for _ in range(permutations):
        shuffled = rng.permutation(labels)
        diff = values[shuffled].mean() - values[~shuffled].mean()
        if diff >= observed:
            extreme += 1
    return float((extreme + 1) / (permutations + 1))


def pair_key(frame: pd.DataFrame) -> pd.Series:
    left = frame["left_scenario_id"].astype(str)
    right = frame["right_scenario_id"].astype(str)
    ordered_left = np.where(left <= right, left, right)
    ordered_right = np.where(left <= right, right, left)
    return (
        frame["invariance_group"].astype(str)
        + "::"
        + ordered_left.astype(str)
        + "::"
        + ordered_right.astype(str)
        + "::"
        + frame["variable_changed"].astype(str)
    )


def sensitivity_rows(
    pairwise: pd.DataFrame,
    null_rate: float,
    bootstrap_iterations: int,
    permutations: int,
    seed: int,
) -> list[dict]:
    rows = []
    group_cols = ["model", "model_id", "mode", "rag", "variable_changed"]
    for keys, group in pairwise.groupby(group_cols):
        model, model_id, mode, rag, variable = keys
        n = len(group)
        changed = int(group["changed_bool"].sum())
        tcc = float(group["changed_bool"].mean()) if n else float("nan")
        ci_low, ci_high = bootstrap_ci(group["changed_bool"], bootstrap_iterations, seed)
        p_value = binomial_tail_at_least(changed, n, null_rate)
        condition = pairwise[
            (pairwise["model"] == model)
            & (pairwise["model_id"] == model_id)
            & (pairwise["mode"] == mode)
            & (pairwise["rag"] == rag)
        ]
        permutation_p = permutation_pvalue(condition, variable, permutations, seed)
        rows.append(
            {
                "test_family": "label_sensitivity",
                "comparison": "observed_tcc_gt_noise_floor",
                "model": model,
                "model_id": model_id,
                "mode": mode,
                "rag": rag,
                "variable_changed": variable,
                "n": n,
                "changed": changed,
                "observed_tcc": round(tcc, 6),
                "ci_low": round(ci_low, 6),
                "ci_high": round(ci_high, 6),
                "null_rate": null_rate,
                "statistic": round(tcc - null_rate, 6),
                "p_value": round(p_value, 6),
                "interpretation": "significant_above_noise_floor" if p_value < 0.05 and tcc > null_rate else "",
            }
        )
        rows.append(
            {
                "test_family": "variable_specificity",
                "comparison": "variable_tcc_gt_other_variables",
                "model": model,
                "model_id": model_id,
                "mode": mode,
                "rag": rag,
                "variable_changed": variable,
                "n": n,
                "changed": changed,
                "observed_tcc": round(tcc, 6),
                "ci_low": "",
                "ci_high": "",
                "null_rate": "",
                "statistic": round(
                    tcc
                    - condition.loc[condition["variable_changed"] != variable, "changed_bool"].mean(),
                    6,
                ),
                "p_value": round(permutation_p, 6),
                "interpretation": "variable_specific_effect" if permutation_p < 0.05 else "",
            }
        )
    return rows


def comparison_rows(pairwise: pd.DataFrame) -> list[dict]:
    rows = []
    working = pairwise.copy()
    working["pair_key"] = pair_key(working)

    rows.extend(
        paired_comparison(
            working,
            fixed_cols=["model", "model_id", "mode", "variable_changed"],
            compare_col="rag",
            left_value="false",
            right_value="true",
            label="no_rag_vs_rag",
        )
    )
    rows.extend(
        paired_comparison(
            working,
            fixed_cols=["model", "model_id", "rag", "variable_changed"],
            compare_col="mode",
            left_value="direct",
            right_value="structured",
            label="direct_vs_structured",
        )
    )
    return rows


def paired_comparison(
    frame: pd.DataFrame,
    fixed_cols: list[str],
    compare_col: str,
    left_value: str,
    right_value: str,
    label: str,
) -> list[dict]:
    rows = []
    for keys, group in frame.groupby(fixed_cols):
        if not isinstance(keys, tuple):
            keys = (keys,)
        left = group[group[compare_col] == left_value][["pair_key", "changed_bool"]]
        right = group[group[compare_col] == right_value][["pair_key", "changed_bool"]]
        merged = left.merge(right, on="pair_key", suffixes=("_left", "_right"))
        if merged.empty:
            continue
        left_changed = merged["changed_bool_left"]
        right_changed = merged["changed_bool_right"]
        b = int((left_changed & ~right_changed).sum())
        c = int((~left_changed & right_changed).sum())
        p_value = mcnemar_exact_pvalue(b, c, alternative="greater")
        fixed = dict(zip(fixed_cols, keys))
        rows.append(
            {
                "test_family": "paired_reduction",
                "comparison": label,
                "model": fixed.get("model", ""),
                "model_id": fixed.get("model_id", ""),
                "mode": fixed.get("mode", f"{left_value}_vs_{right_value}" if compare_col == "mode" else ""),
                "rag": fixed.get("rag", f"{left_value}_vs_{right_value}" if compare_col == "rag" else ""),
                "variable_changed": fixed.get("variable_changed", ""),
                "n": len(merged),
                "changed": "",
                "observed_tcc": "",
                "ci_low": "",
                "ci_high": "",
                "null_rate": "",
                "statistic": round(float(left_changed.mean() - right_changed.mean()), 6),
                "p_value": round(p_value, 6),
                "interpretation": "significant_reduction" if p_value < 0.05 and b > c else "",
            }
        )
    return rows


def run_tests(
    null_rate: float = 0.05,
    bootstrap_iterations: int = 2000,
    permutations: int = 5000,
    seed: int = 42,
    pairwise_path: str | None = None,
) -> Path:
    ensure_dirs()
    source_path = discover_pairwise_path(pairwise_path)
    if not source_path.exists() and not pairwise_path:
        compute_metrics()
        source_path = discover_pairwise_path(pairwise_path)

    if not source_path.exists():
        raise SystemExit("No pairwise metrics found. Run src/metrics.py first.")

    pairwise = pd.read_csv(source_path, dtype=str).fillna("")
    if pairwise.empty:
        raise SystemExit("No pairwise metrics found. Run src/metrics.py first.")

    pairwise["changed_bool"] = normalize_bool(pairwise["changed"])
    pairwise["rag"] = pairwise["rag"].astype(str).str.lower()

    rows = sensitivity_rows(pairwise, null_rate, bootstrap_iterations, permutations, seed)
    rows.extend(comparison_rows(pairwise))
    output = pd.DataFrame(rows)
    path = safe_to_csv(output, STATISTICAL_TESTS_PATH)
    print(f"Wrote {len(output)} statistical test rows to {path}.")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--null-rate", type=float, default=0.05)
    parser.add_argument("--bootstrap-iterations", type=int, default=2000)
    parser.add_argument("--permutations", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pairwise-path", default=None)
    args = parser.parse_args()
    run_tests(
        null_rate=args.null_rate,
        bootstrap_iterations=args.bootstrap_iterations,
        permutations=args.permutations,
        seed=args.seed,
        pairwise_path=args.pairwise_path,
    )


if __name__ == "__main__":
    main()
