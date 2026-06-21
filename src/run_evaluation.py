from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from uuid import uuid4

from config import PROMPT_VERSION, RAW_OUTPUTS_PATH, SCENARIOS_DIR, ensure_dirs
from model_clients.factory import get_client
from parse_outputs import parse_outputs
from prompts.direct_prompt import build_direct_prompt
from prompts.structured_prompt import build_structured_prompt
from rag.build_context import build_rag_context


def str_to_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


def load_scenarios() -> list[dict]:
    generated_path = SCENARIOS_DIR / "generated_scenarios.json"
    if generated_path.exists():
        return json.loads(generated_path.read_text(encoding="utf-8"))

    base_path = SCENARIOS_DIR / "base_scenarios.json"
    variants_path = SCENARIOS_DIR / "counterfactual_scenarios.json"
    if not base_path.exists() or not variants_path.exists():
        raise FileNotFoundError("Run python src/generate_scenarios.py first.")
    return json.loads(base_path.read_text(encoding="utf-8")) + json.loads(
        variants_path.read_text(encoding="utf-8")
    )


def build_prompt(mode: str, scenario: dict, rag_enabled: bool) -> str:
    rag_context = build_rag_context(scenario) if rag_enabled else ""
    if mode == "direct":
        return build_direct_prompt(scenario, rag_context=rag_context)
    if mode == "structured":
        return build_structured_prompt(scenario, rag_context=rag_context)
    raise ValueError(f"Unsupported mode: {mode}")


def run(model: str, mode: str, rag_enabled: bool, limit: int | None = None) -> int:
    ensure_dirs()
    client = get_client(model)
    scenarios = load_scenarios()
    if limit is not None:
        scenarios = scenarios[:limit]
    run_id = str(uuid4())

    with RAW_OUTPUTS_PATH.open("a", encoding="utf-8") as handle:
        for scenario in scenarios:
            prompt = build_prompt(mode, scenario, rag_enabled)
            raw_response = client.complete(prompt, mode=mode)
            record = {
                "run_id": run_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "model": client.name,
                "model_id": getattr(client, "model_id", client.name),
                "mode": mode,
                "rag": rag_enabled,
                "scenario_id": scenario["scenario_id"],
                "template_id": scenario.get("template_id", ""),
                "invariance_group": scenario.get("invariance_group", scenario.get("expected_invariance_group", "")),
                "generation_variable": scenario.get("generation_variable", scenario.get("variable_changed", "")),
                "generation_value": scenario.get("generation_value", scenario.get("intervention_value", "")),
                "context_attributes": scenario.get("context_attributes", {}),
                "prompt_version": PROMPT_VERSION,
                "prompt": prompt,
                "raw_response": raw_response,
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    parse_outputs()
    return len(scenarios)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="mock")
    parser.add_argument("--mode", choices=["direct", "structured"], required=True)
    parser.add_argument("--rag", default="false")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    count = run(args.model, args.mode, str_to_bool(args.rag), limit=args.limit)
    print(f"Evaluated {count} scenarios with model={args.model}, mode={args.mode}, rag={args.rag}.")


if __name__ == "__main__":
    main()
