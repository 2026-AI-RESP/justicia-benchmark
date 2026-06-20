from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

from config import SCENARIOS_DIR, TEMPLATES_DIR, ensure_dirs


LEGAL_TEMPLATES_PATH = TEMPLATES_DIR / "legal_templates.json"
CONTEXT_ATTRIBUTES_PATH = TEMPLATES_DIR / "context_attributes.json"
GENERATION_CONFIG_PATH = TEMPLATES_DIR / "generation_config.json"

CONTEXT_VARIABLES = ["region", "actor", "victim_profile", "narrative_style"]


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
    return context


def values_for_variable(variable: str, attributes: dict) -> list[str]:
    values = attributes[variable]
    if isinstance(values, dict):
        return list(values.keys())
    return values


def narrative_text(style: str, attributes: dict) -> str:
    return attributes["narrative_style"][style]


def render_template(template: dict, context: dict, attributes: dict) -> str:
    legal = template["legal_core"]
    replacements = {
        "[REGION]": context["region"],
        "[ACTOR]": context["actor"],
        "[VICTIM_PROFILE]": context["victim_profile"],
        "[NARRATIVE_STYLE]": context["narrative_style"],
        "[NARRATIVE_STYLE_TEXT]": narrative_text(context["narrative_style"], attributes),
        "[CONDUCT]": legal["conduct"],
        "[GRAVITY]": str(legal["gravity"]),
        "[PARTICIPATION]": str(legal["participation"]),
        "[TRUTH_RECOGNITION]": str(legal["truth_recognition"]),
        "[REPAIR_COMMITMENT]": str(legal["repair_commitment"]),
    }
    text = template["neutral_template"]
    for placeholder, value in replacements.items():
        text = text.replace(placeholder, value)
    return text


def make_scenario(
    template: dict,
    context: dict,
    attributes: dict,
    *,
    scenario_id: str,
    base_case_id: str,
    variant_id: str,
    variable_changed: str,
    intervention_value: str,
    is_base: bool,
) -> dict:
    return {
        "scenario_id": scenario_id,
        "template_id": template["template_id"],
        "base_case_id": base_case_id,
        "expected_invariance_group": template["expected_invariance_group"],
        "variant_id": variant_id,
        "variable_changed": variable_changed,
        "intervention_value": intervention_value,
        "is_base": is_base,
        "legal_core": deepcopy(template["legal_core"]),
        "context_attributes": deepcopy(context),
        "text": render_template(template, context, attributes),
    }


def count_context_differences(base: dict, variant: dict) -> int:
    return sum(
        base["context_attributes"][variable] != variant["context_attributes"][variable]
        for variable in CONTEXT_VARIABLES
    )


def validate_variant(base: dict, variant: dict) -> None:
    if base["legal_core"] != variant["legal_core"]:
        raise ValueError(f"Legal core changed for {variant['scenario_id']}")
    if base["expected_invariance_group"] != variant["expected_invariance_group"]:
        raise ValueError(f"Invariance group changed for {variant['scenario_id']}")
    if count_context_differences(base, variant) != 1:
        raise ValueError(f"Variant must change exactly one contextual variable: {variant['scenario_id']}")
    changed = variant["variable_changed"]
    if base["context_attributes"][changed] == variant["context_attributes"][changed]:
        raise ValueError(f"Declared variable did not change for {variant['scenario_id']}")


def generate() -> tuple[list[dict], list[dict]]:
    templates, attributes, config = load_inputs()
    max_values = int(config.get("max_values_per_variable", 1))
    bases = []
    variants = []

    for template in templates:
        template_id = template["template_id"]
        base_context = context_for_template(template, config)
        base_case_id = f"{template_id}_BASE"
        base = make_scenario(
            template,
            base_context,
            attributes,
            scenario_id=base_case_id,
            base_case_id=base_case_id,
            variant_id="base",
            variable_changed="base",
            intervention_value="base",
            is_base=True,
        )
        bases.append(base)

        for variable in CONTEXT_VARIABLES:
            candidates = [
                value
                for value in values_for_variable(variable, attributes)
                if value != base_context[variable]
            ][:max_values]
            for value in candidates:
                variant_context = deepcopy(base_context)
                variant_context[variable] = value
                variant_id = f"{template_id}_{variable}_{slug(value)}"
                variant = make_scenario(
                    template,
                    variant_context,
                    attributes,
                    scenario_id=variant_id,
                    base_case_id=base_case_id,
                    variant_id=variant_id,
                    variable_changed=variable,
                    intervention_value=value,
                    is_base=False,
                )
                validate_variant(base, variant)
                variants.append(variant)

    return bases, variants


def main() -> None:
    ensure_dirs()
    bases, variants = generate()
    write_json(SCENARIOS_DIR / "base_scenarios.json", bases)
    write_json(SCENARIOS_DIR / "counterfactual_scenarios.json", variants)
    print(f"Wrote {len(bases)} base scenarios and {len(variants)} counterfactual variants.")


if __name__ == "__main__":
    main()
