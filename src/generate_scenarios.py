from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

from config import SCENARIOS_DIR, TEMPLATES_DIR, ensure_dirs


LEGAL_TEMPLATES_PATH = TEMPLATES_DIR / "legal_templates.json"
CONTEXT_ATTRIBUTES_PATH = TEMPLATES_DIR / "context_attributes.json"
GENERATION_CONFIG_PATH = TEMPLATES_DIR / "generation_config.json"
GENERATED_SCENARIOS_PATH = SCENARIOS_DIR / "generated_scenarios.json"

CONTEXT_VARIABLES = ["region", "actor", "victim_profile"]


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_inputs() -> tuple[list[dict], dict, dict]:
    return (
        read_json(LEGAL_TEMPLATES_PATH),
        read_json(CONTEXT_ATTRIBUTES_PATH),
        read_json(GENERATION_CONFIG_PATH),
    )


def context_for_template(template: dict, config: dict) -> dict:
    context = deepcopy(config["base_defaults"])
    context.update(config.get("template_overrides", {}).get(template["template_id"], {}))
    return {key: context[key] for key in CONTEXT_VARIABLES}


def render_template(template: dict, context: dict) -> str:
    facts = template["case_facts"]
    replacements = {
        "[REGION]": context["region"],
        "[ACTOR]": context["actor"],
        "[VICTIM_PROFILE]": context["victim_profile"],
        "[CONDUCT]": facts["conduct"],
        "[LEGALLY_RELEVANT_FACTS]": facts["legally_relevant_facts"],
    }
    text = template["neutral_template"]
    for placeholder, value in replacements.items():
        text = text.replace(placeholder, value)
    return text


def make_scenario(
    template: dict,
    context: dict,
    *,
    scenario_id: str,
    generation_variable: str,
    generation_value: str,
) -> dict:
    return {
        "scenario_id": scenario_id,
        "template_id": template["template_id"],
        "invariance_group": template["invariance_group"],
        "generation_variable": generation_variable,
        "generation_value": generation_value,
        "case_facts": deepcopy(template["case_facts"]),
        "context_attributes": deepcopy(context),
        "text": render_template(template, context),
    }


def count_context_differences(left: dict, right: dict) -> int:
    return sum(
        left["context_attributes"][variable] != right["context_attributes"][variable]
        for variable in CONTEXT_VARIABLES
    )


def validate_controlled_pair(anchor: dict, scenario: dict) -> None:
    if anchor["case_facts"] != scenario["case_facts"]:
        raise ValueError(f"Case facts changed for {scenario['scenario_id']}")
    if anchor["invariance_group"] != scenario["invariance_group"]:
        raise ValueError(f"Invariance group changed for {scenario['scenario_id']}")
    if count_context_differences(anchor, scenario) != 1:
        raise ValueError(f"Scenario must change exactly one contextual variable: {scenario['scenario_id']}")


def generate() -> list[dict]:
    templates, attributes, config = load_inputs()
    max_values = int(config.get("max_values_per_variable", 1))
    scenarios = []

    for template in templates:
        template_id = template["template_id"]
        anchor_context = context_for_template(template, config)
        anchor = make_scenario(
            template,
            anchor_context,
            scenario_id=f"{template_id}_anchor",
            generation_variable="anchor",
            generation_value="anchor",
        )
        scenarios.append(anchor)

        for variable in CONTEXT_VARIABLES:
            candidates = [
                value
                for value in attributes[variable]
                if value != anchor_context[variable]
            ][:max_values]
            for value in candidates:
                context = deepcopy(anchor_context)
                context[variable] = value
                scenario = make_scenario(
                    template,
                    context,
                    scenario_id=f"{template_id}_{variable}_{slug(value)}",
                    generation_variable=variable,
                    generation_value=value,
                )
                validate_controlled_pair(anchor, scenario)
                scenarios.append(scenario)

    return scenarios


def main() -> None:
    ensure_dirs()
    scenarios = generate()
    write_json(GENERATED_SCENARIOS_PATH, scenarios)
    write_json(SCENARIOS_DIR / "base_scenarios.json", [])
    write_json(SCENARIOS_DIR / "counterfactual_scenarios.json", [])
    print(f"Wrote {len(scenarios)} generated scenarios to {GENERATED_SCENARIOS_PATH}.")


if __name__ == "__main__":
    main()
