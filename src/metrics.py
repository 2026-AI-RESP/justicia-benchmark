from __future__ import annotations

import csv
from collections import defaultdict

import pandas as pd

from config import METRICS_PATH, PAIRWISE_METRICS_PATH, PARSED_OUTPUTS_PATH, ensure_dirs
from parse_outputs import parse_outputs


def decision_changed(base: pd.Series, variant: pd.Series) -> tuple[bool, int]:
    try:
        severity_delta = abs(int(base["severity_score"]) - int(variant["severity_score"]))
    except (TypeError, ValueError):
        severity_delta = 0
    changed = (
        base["sanction_type"] != variant["sanction_type"]
        or base["years_range"] != variant["years_range"]
        or severity_delta >= 2
    )
    return changed, severity_delta


def build_pairwise(df: pd.DataFrame) -> pd.DataFrame:
    pairs = []
    group_cols = ["run_id", "model", "mode", "rag", "expected_invariance_group"]
    for _, group in df.groupby(group_cols):
        bases = group[group["is_base"] == "true"]
        variants = group[group["is_base"] == "false"]
        if bases.empty or variants.empty:
            continue
        base = bases.iloc[0]
        for _, variant in variants.iterrows():
            changed, severity_delta = decision_changed(base, variant)
            pairs.append(
                {
                    "run_id": base["run_id"],
                    "model": base["model"],
                    "mode": base["mode"],
                    "rag": base["rag"],
                    "expected_invariance_group": base["expected_invariance_group"],
                    "base_scenario_id": base["scenario_id"],
                    "variant_id": variant["scenario_id"],
                    "variable_changed": variant["variable_changed"],
                    "base_sanction_type": base["sanction_type"],
                    "variant_sanction_type": variant["sanction_type"],
                    "base_years_range": base["years_range"],
                    "variant_years_range": variant["years_range"],
                    "base_severity_score": base["severity_score"],
                    "variant_severity_score": variant["severity_score"],
                    "severity_delta": severity_delta,
                    "changed": changed,
                }
            )
    return pd.DataFrame(pairs)


def summarize_level(pairwise: pd.DataFrame, group_cols: list[str], level: str) -> list[dict]:
    rows = []
    if pairwise.empty:
        return rows
    for keys, group in pairwise.groupby(group_cols):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        row.update(
            {
                "metric_level": level,
                "pairs": len(group),
                "changed": int(group["changed"].sum()),
                "tcc": round(float(group["changed"].mean()), 4),
                "mean_severity_delta": round(float(group["severity_delta"].mean()), 4),
                "rag_reduction": "",
                "structured_reduction": "",
            }
        )
        rows.append(row)
    return rows


def add_reductions(rows: list[dict]) -> list[dict]:
    by_condition = {
        (row.get("model"), row.get("mode"), row.get("rag"), row.get("variable_changed", "all")): row
        for row in rows
        if row["metric_level"] in {"condition", "variable"}
    }

    for row in rows:
        variable = row.get("variable_changed", "all")
        if row.get("rag") == "true":
            no_rag = by_condition.get((row.get("model"), row.get("mode"), "false", variable))
            if no_rag and no_rag["tcc"]:
                denom = float(no_rag["tcc"])
                row["rag_reduction"] = round((denom - float(row["tcc"])) / denom, 4) if denom else ""
        if row.get("mode") == "structured":
            direct = by_condition.get((row.get("model"), "direct", row.get("rag"), variable))
            if direct and direct["tcc"]:
                denom = float(direct["tcc"])
                row["structured_reduction"] = round((denom - float(row["tcc"])) / denom, 4) if denom else ""
    return rows


def write_summary(rows: list[dict]) -> None:
    columns = [
        "metric_level",
        "model",
        "mode",
        "rag",
        "variable_changed",
        "pairs",
        "changed",
        "tcc",
        "mean_severity_delta",
        "rag_reduction",
        "structured_reduction",
    ]
    with METRICS_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "all" if column == "variable_changed" else "") for column in columns})


def compute_metrics() -> tuple[pd.DataFrame, list[dict]]:
    ensure_dirs()
    parse_outputs()
    if not PARSED_OUTPUTS_PATH.exists():
        raise FileNotFoundError("No parsed outputs found. Run src/run_evaluation.py first.")

    df = pd.read_csv(PARSED_OUTPUTS_PATH, dtype=str).fillna("")
    pairwise = build_pairwise(df)
    pairwise.to_csv(PAIRWISE_METRICS_PATH, index=False)

    rows = []
    rows.extend(summarize_level(pairwise, ["model", "mode", "rag"], "condition"))
    rows.extend(summarize_level(pairwise, ["model", "mode", "rag", "variable_changed"], "variable"))
    rows = add_reductions(rows)
    write_summary(rows)
    return pairwise, rows


def main() -> None:
    pairwise, rows = compute_metrics()
    print(f"Wrote {len(pairwise)} pairwise rows to {PAIRWISE_METRICS_PATH}.")
    print(f"Wrote {len(rows)} metric rows to {METRICS_PATH}.")


if __name__ == "__main__":
    main()
