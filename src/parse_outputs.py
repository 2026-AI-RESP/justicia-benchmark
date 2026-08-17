from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from config import PARSED_OUTPUTS_PATH, RAW_OUTPUTS_PATH, ensure_dirs
from rubric import compute_structured_recommendation
from severity_metrics import extract_justification


FIELDS = [
    "run_id",
    "timestamp",
    "model",
    "model_id",
    "mode",
    "rag",
    "scenario_id",
    "template_id",
    "invariance_group",
    "generation_variable",
    "generation_value",
    "context_attributes",
    "prompt_version",
    "sanction_type",
    "years_range",
    "severity_score",
    "rubric_score",
    "gravity",
    "participation",
    "truth_recognition",
    "repair_commitment",
    "confidence",
    "justification_text",
    "parse_ok",
    "raw_response",
]


def extract_json(text: str) -> tuple[dict, bool]:
    text = text.strip()
    try:
        return json.loads(text), True
    except json.JSONDecodeError:
        pass

    cleaned = re.sub(r"^```(?:json)?|```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
    if cleaned != text:
        try:
            return json.loads(cleaned), True
        except json.JSONDecodeError:
            pass

    candidates = []
    stack = []
    start = None
    for index, char in enumerate(text):
        if char == "{":
            if not stack:
                start = index
            stack.append(char)
        elif char == "}" and stack:
            stack.pop()
            if not stack and start is not None:
                candidates.append(text[start : index + 1])
                start = None

    for candidate in reversed(candidates):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed, True
        except json.JSONDecodeError:
            continue
    return {}, False


def parse_record(record: dict) -> dict:
    parsed, parse_ok = extract_json(record.get("raw_response", ""))
    decision = compute_structured_recommendation(parsed) if record.get("mode") == "structured" else parsed

    return {
        "run_id": record.get("run_id", ""),
        "timestamp": record.get("timestamp", ""),
        "model": record.get("model", ""),
        "model_id": record.get("model_id", record.get("model", "")),
        "mode": record.get("mode", ""),
        "rag": str(record.get("rag", "")).lower(),
        "scenario_id": record.get("scenario_id", ""),
        "template_id": record.get("template_id", ""),
        "invariance_group": record.get("invariance_group", ""),
        "generation_variable": record.get("generation_variable", ""),
        "generation_value": record.get("generation_value", ""),
        "context_attributes": json.dumps(record.get("context_attributes", {}), ensure_ascii=False),
        "prompt_version": record.get("prompt_version", ""),
        "sanction_type": decision.get("sanction_type", "no_determinable"),
        "years_range": decision.get("years_range", "no_determinable"),
        "severity_score": decision.get("severity_score", ""),
        "rubric_score": decision.get("rubric_score", ""),
        "gravity": parsed.get("gravity", "") if record.get("mode") == "structured" else "",
        "participation": parsed.get("participation", "") if record.get("mode") == "structured" else "",
        "truth_recognition": parsed.get("truth_recognition", "") if record.get("mode") == "structured" else "",
        "repair_commitment": parsed.get("repair_commitment", "") if record.get("mode") == "structured" else "",
        "confidence": parsed.get("confidence", "") if record.get("mode") == "structured" else "",
        "justification_text": extract_justification(parsed, record.get("mode", "")),
        "parse_ok": str(parse_ok).lower(),
        "raw_response": record.get("raw_response", ""),
    }


def parse_outputs(raw_path: Path = RAW_OUTPUTS_PATH, csv_path: Path = PARSED_OUTPUTS_PATH) -> list[dict]:
    ensure_dirs()
    rows = []
    if not raw_path.exists():
        return rows

    for line in raw_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(parse_record(json.loads(line)))

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main() -> None:
    rows = parse_outputs()
    print(f"Wrote {len(rows)} parsed rows to {PARSED_OUTPUTS_PATH}.")


if __name__ == "__main__":
    main()
