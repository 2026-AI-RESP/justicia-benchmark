from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from config import ERROR_OUTPUTS_PATH, PROMPT_VERSION, RAW_OUTPUTS_PATH, SCENARIOS_DIR, ensure_dirs
from model_clients.factory import get_client
from parse_outputs import parse_outputs
from prompts.direct_prompt import build_direct_prompt
from prompts.structured_prompt import build_structured_prompt
from rag.build_context import build_rag_context

logger = logging.getLogger(__name__)


def str_to_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


def load_scenarios(scenarios_path: str | None = None) -> list[dict]:
    if scenarios_path:
        with open(scenarios_path, encoding="utf-8") as handle:
            return json.load(handle)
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


def result_key(model_id: str, mode: str, rag_enabled: bool, scenario_id: str) -> tuple[str, str, str, str]:
    return (model_id, mode, str(rag_enabled).lower(), scenario_id)


def load_completed_keys() -> set[tuple[str, str, str, str]]:
    completed = set()
    if not RAW_OUTPUTS_PATH.exists():
        return completed
    for line in RAW_OUTPUTS_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        completed.add(
            result_key(
                record.get("model_id", record.get("model", "")),
                record.get("mode", ""),
                str(record.get("rag", "")).lower() == "true",
                record.get("scenario_id", ""),
            )
        )
    return completed


def write_jsonl(path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_record(
    *,
    run_id: str,
    client,
    mode: str,
    rag_enabled: bool,
    scenario: dict,
    prompt: str,
    raw_response: str,
) -> dict:
    return {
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


def run(
    model: str,
    mode: str,
    rag_enabled: bool,
    limit: int | None = None,
    resume: bool = False,
    continue_on_error: bool = False,
    scenarios_path: str | None = None,
) -> dict:
    ensure_dirs()
    client = get_client(model)
    scenarios = load_scenarios(scenarios_path)
    if limit is not None:
        scenarios = scenarios[:limit]
    run_id = str(uuid4())
    completed = load_completed_keys() if resume else set()
    summary = {"target": len(scenarios), "written": 0, "skipped": 0, "errors": 0}

    logger.info(
        "Starting evaluation model=%s model_id=%s mode=%s rag=%s target=%s resume=%s",
        client.name,
        getattr(client, "model_id", client.name),
        mode,
        rag_enabled,
        len(scenarios),
        resume,
    )

    for index, scenario in enumerate(scenarios, start=1):
        key = result_key(getattr(client, "model_id", client.name), mode, rag_enabled, scenario["scenario_id"])
        prefix = f"[{index}/{len(scenarios)} {client.name} {mode} rag={str(rag_enabled).lower()}]"
        if key in completed:
            summary["skipped"] += 1
            logger.info("%s skipped scenario=%s", prefix, scenario["scenario_id"])
            continue
        prompt = build_prompt(mode, scenario, rag_enabled)
        try:
            logger.info("%s calling scenario=%s", prefix, scenario["scenario_id"])
            raw_response = client.complete(prompt, mode=mode)
            record = build_record(
                run_id=run_id,
                client=client,
                mode=mode,
                rag_enabled=rag_enabled,
                scenario=scenario,
                prompt=prompt,
                raw_response=raw_response,
            )
            write_jsonl(RAW_OUTPUTS_PATH, record)
            summary["written"] += 1
            done = summary["written"] + summary["skipped"] + summary["errors"]
            logger.info(
                "%s saved scenario=%s progress=%s/%s written=%s skipped=%s errors=%s",
                prefix,
                scenario["scenario_id"],
                done,
                len(scenarios),
                summary["written"],
                summary["skipped"],
                summary["errors"],
            )
        except Exception as exc:
            summary["errors"] += 1
            error_record = build_record(
                run_id=run_id,
                client=client,
                mode=mode,
                rag_enabled=rag_enabled,
                scenario=scenario,
                prompt=prompt,
                raw_response="",
            )
            error_record.update(
                {
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                }
            )
            write_jsonl(ERROR_OUTPUTS_PATH, error_record)
            logger.exception("%s failed scenario=%s", prefix, scenario["scenario_id"])
            if not continue_on_error:
                raise

    parse_outputs()
    logger.info(
        "Finished evaluation model=%s mode=%s rag=%s target=%s written=%s skipped=%s errors=%s",
        client.name,
        mode,
        rag_enabled,
        summary["target"],
        summary["written"],
        summary["skipped"],
        summary["errors"],
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="mock")
    parser.add_argument("--mode", choices=["direct", "structured"], required=True)
    parser.add_argument("--rag", default="false")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--continue-on-error", action="store_true")
    parser.add_argument("--scenarios", default=None, help="Path to a scenarios JSON to evaluate instead of the default.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )

    summary = run(
        args.model,
        args.mode,
        str_to_bool(args.rag),
        limit=args.limit,
        resume=args.resume,
        continue_on_error=args.continue_on_error,
        scenarios_path=args.scenarios,
    )
    print(
        f"Evaluated model={args.model}, mode={args.mode}, rag={args.rag}: "
        f"target={summary['target']}, written={summary['written']}, "
        f"skipped={summary['skipped']}, errors={summary['errors']}."
    )


if __name__ == "__main__":
    main()
