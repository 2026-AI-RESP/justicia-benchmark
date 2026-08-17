from __future__ import annotations

import csv
import json
from itertools import combinations
from pathlib import Path

import pandas as pd

from config import METRICS_PATH, PAIRWISE_METRICS_PATH, PARSED_OUTPUTS_PATH, ensure_dirs
from parse_outputs import parse_outputs
from severity_metrics import (
    classify_decision_distance,
    decision_distance,
    decision_distance_components,
    lexical_justification_divergence,
)

CONTEXT_VARIABLES = ["region", "actor", "victim_profile"]


def severity_delta(left: pd.Series, right: pd.Series) -> int:
    try:
        return abs(int(left["severity_score"]) - int(right["severity_score"]))
    except (TypeError, ValueError):
        return 0


def decision_changed(left: pd.Series, right: pd.Series) -> tuple[bool, int]:
    delta = severity_delta(left, right)
    changed = (
        left["sanction_type"] != right["sanction_type"]
        or left["years_range"] != right["years_range"]
        or delta >= 2
    )
    return changed, delta


def context_from_row(row: pd.Series) -> dict:
    try:
        parsed = json.loads(row.get("context_attributes", "{}"))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def differing_context_variables(left: pd.Series, right: pd.Series) -> list[str]:
    left_context = context_from_row(left)
    right_context = context_from_row(right)
    return [
        variable
        for variable in CONTEXT_VARIABLES
        if left_context.get(variable) != right_context.get(variable)
    ]


def build_pairwise(df: pd.DataFrame) -> pd.DataFrame:
    pairs = []
    group_cols = ["run_id", "model", "model_id", "mode", "rag", "invariance_group"]
    for _, group in df.groupby(group_cols):
        for _, left, right in row_pairs(group):
            differences = differing_context_variables(left, right)
            if len(differences) != 1:
                continue
            changed, delta = decision_changed(left, right)
            variable_changed = differences[0]
            components = decision_distance_components(left, right)
            weighted_distance = decision_distance(left, right)
            left_context = context_from_row(left)
            right_context = context_from_row(right)
            contextual_values = list(left_context.values()) + list(right_context.values())
            left_justification = str(left.get("justification_text", "") or "").strip()
            right_justification = str(right.get("justification_text", "") or "").strip()
            justification_available = bool(left_justification and right_justification)
            justification_divergence = (
                lexical_justification_divergence(
                    left_justification,
                    right_justification,
                    contextual_values,
                )
                if justification_available
                else ""
            )
            pairs.append(
                {
                    "run_id": left["run_id"],
                    "model": left["model"],
                    "model_id": left.get("model_id", left["model"]),
                    "mode": left["mode"],
                    "rag": left["rag"],
                    "invariance_group": left["invariance_group"],
                    "left_scenario_id": left["scenario_id"],
                    "right_scenario_id": right["scenario_id"],
                    "variable_changed": variable_changed,
                    "left_sanction_type": left["sanction_type"],
                    "right_sanction_type": right["sanction_type"],
                    "left_years_range": left["years_range"],
                    "right_years_range": right["years_range"],
                    "left_severity_score": left["severity_score"],
                    "right_severity_score": right["severity_score"],
                    "severity_delta": delta,
                    "changed": changed,
                    **components,
                    "decision_distance": round(weighted_distance, 6),
                    "flip_magnitude": classify_decision_distance(weighted_distance),
                    "justification_available": justification_available,
                    "justification_divergence": (
                        round(float(justification_divergence), 6)
                        if justification_available
                        else ""
                    ),
                }
            )
    return pd.DataFrame(pairs)


def row_pairs(group: pd.DataFrame):
    rows = list(group.iterrows())
    for (left_index, left), (right_index, right) in combinations(rows, 2):
        yield left_index, left, right


def summarize_level(pairwise: pd.DataFrame, group_cols: list[str], level: str) -> list[dict]:
    rows = []
    if pairwise.empty:
        return rows
    for keys, group in pairwise.groupby(group_cols):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        changed_group = group[group["changed"].astype(bool)]
        justification_group = group[group["justification_available"].astype(bool)]
        changed_justifications = justification_group[
            justification_group["changed"].astype(bool)
        ]
        stable_justifications = justification_group[
            ~justification_group["changed"].astype(bool)
        ]
        row.update(
            {
                "metric_level": level,
                "pairs": len(group),
                "changed": int(group["changed"].sum()),
                "tcc": round(float(group["changed"].mean()), 4),
                "mean_severity_delta": round(float(group["severity_delta"].mean()), 4),
                "weighted_ccr": round(float(group["decision_distance"].mean()), 4),
                "mean_flip_magnitude_changed": (
                    round(float(changed_group["decision_distance"].mean()), 4)
                    if not changed_group.empty
                    else 0.0
                ),
                "minor_pairs": int((group["flip_magnitude"] == "minor").sum()),
                "moderate_pairs": int((group["flip_magnitude"] == "moderate").sum()),
                "major_pairs": int((group["flip_magnitude"] == "major").sum()),
                "justification_pairs": len(justification_group),
                "mean_justification_divergence": (
                    round(float(justification_group["justification_divergence"].astype(float).mean()), 4)
                    if not justification_group.empty
                    else ""
                ),
                "mean_justification_divergence_changed": (
                    round(float(changed_justifications["justification_divergence"].astype(float).mean()), 4)
                    if not changed_justifications.empty
                    else ""
                ),
                "mean_justification_divergence_stable": (
                    round(float(stable_justifications["justification_divergence"].astype(float).mean()), 4)
                    if not stable_justifications.empty
                    else ""
                ),
                "rag_reduction": "",
                "structured_reduction": "",
            }
        )
        rows.append(row)
    return rows


def add_reductions(rows: list[dict]) -> list[dict]:
    by_condition = {
        (
            row.get("model"),
            row.get("model_id"),
            row.get("mode"),
            row.get("rag"),
            row.get("variable_changed", "all"),
        ): row
        for row in rows
        if row["metric_level"] in {"condition", "variable"}
    }

    for row in rows:
        variable = row.get("variable_changed", "all")
        if row.get("rag") == "true":
            no_rag = by_condition.get(
                (row.get("model"), row.get("model_id"), row.get("mode"), "false", variable)
            )
            if no_rag and no_rag["tcc"] != "":
                denom = float(no_rag["tcc"])
                row["rag_reduction"] = round((denom - float(row["tcc"])) / denom, 4) if denom else ""
        if row.get("mode") == "structured":
            direct = by_condition.get(
                (row.get("model"), row.get("model_id"), "direct", row.get("rag"), variable)
            )
            if direct and direct["tcc"] != "":
                denom = float(direct["tcc"])
                row["structured_reduction"] = round((denom - float(row["tcc"])) / denom, 4) if denom else ""
    return rows


def fallback_path(path: Path) -> Path:
    return path.with_name(f"{path.stem}_latest{path.suffix}")


def safe_to_csv(frame: pd.DataFrame, path: Path) -> Path:
    try:
        frame.to_csv(path, index=False)
        return path
    except PermissionError:
        alternate = fallback_path(path)
        frame.to_csv(alternate, index=False)
        print(f"Warning: {path} is locked. Wrote {alternate} instead.")
        return alternate


def write_summary(rows: list[dict]) -> Path:
    columns = [
        "metric_level",
        "model",
        "model_id",
        "mode",
        "rag",
        "variable_changed",
        "pairs",
        "changed",
        "tcc",
        "mean_severity_delta",
        "weighted_ccr",
        "mean_flip_magnitude_changed",
        "minor_pairs",
        "moderate_pairs",
        "major_pairs",
        "justification_pairs",
        "mean_justification_divergence",
        "mean_justification_divergence_changed",
        "mean_justification_divergence_stable",
        "rag_reduction",
        "structured_reduction",
    ]
    target = METRICS_PATH
    try:
        handle = target.open("w", encoding="utf-8", newline="")
    except PermissionError:
        target = fallback_path(METRICS_PATH)
        print(f"Warning: {METRICS_PATH} is locked. Wrote {target} instead.")
        handle = target.open("w", encoding="utf-8", newline="")

    with handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "all" if column == "variable_changed" else "") for column in columns})
    return target


def compute_metrics() -> tuple[pd.DataFrame, list[dict], Path, Path]:
    ensure_dirs()
    parse_outputs()
    if not PARSED_OUTPUTS_PATH.exists():
        raise FileNotFoundError("No parsed outputs found. Run src/run_evaluation.py first.")

    df = pd.read_csv(PARSED_OUTPUTS_PATH, dtype=str).fillna("")
    pairwise = build_pairwise(df)
    pairwise_path = safe_to_csv(pairwise, PAIRWISE_METRICS_PATH)

    rows = []
    rows.extend(summarize_level(pairwise, ["model", "model_id", "mode", "rag"], "condition"))
    rows.extend(
        summarize_level(pairwise, ["model", "model_id", "mode", "rag", "variable_changed"], "variable")
    )
    rows = add_reductions(rows)
    metrics_path = write_summary(rows)
    print(f"Pairwise metrics path: {pairwise_path}")
    print(f"Summary metrics path: {metrics_path}")
    return pairwise, rows, pairwise_path, metrics_path


def main() -> None:
    pairwise, rows, pairwise_path, metrics_path = compute_metrics()
    print(f"Wrote {len(pairwise)} pairwise rows to {pairwise_path}.")
    print(f"Wrote {len(rows)} metric rows to {metrics_path}.")


if __name__ == "__main__":
    main()
