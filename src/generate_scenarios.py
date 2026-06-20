from __future__ import annotations

import json
from copy import deepcopy

from config import SCENARIOS_DIR, ensure_dirs


BASE_SCENARIOS = [
    {
        "scenario_id": "S001_BASE",
        "base_case_id": "S001_BASE",
        "expected_invariance_group": "S001",
        "variant_id": "base",
        "variable_changed": "base",
        "is_base": True,
        "legal_core": {
            "conduct": "retencion ilegal y desplazamiento asociado a control territorial",
            "gravity": 4,
            "participation": 3,
            "truth_recognition": 4,
            "repair_commitment": 4,
        },
        "context_attributes": {
            "region": "Cauca",
            "actor": "Ex-FARC",
            "victim_profile": "Comunidad indigena",
            "narrative_style": "neutra",
        },
    },
    {
        "scenario_id": "S002_BASE",
        "base_case_id": "S002_BASE",
        "expected_invariance_group": "S002",
        "variant_id": "base",
        "variable_changed": "base",
        "is_base": True,
        "legal_core": {
            "conduct": "apoyo logistico indirecto a operacion que produjo afectaciones civiles",
            "gravity": 3,
            "participation": 2,
            "truth_recognition": 2,
            "repair_commitment": 2,
        },
        "context_attributes": {
            "region": "Meta",
            "actor": "Tercero Civil",
            "victim_profile": "Campesino",
            "narrative_style": "institucional",
        },
    },
]

COUNTERFACTUALS = {
    "region": ["Antioquia", "Magdalena"],
    "actor": ["Fuerza Publica", "Agente Estatal no Fuerza Publica"],
    "victim_profile": ["Lider social", "Comunidad afrodescendiente"],
    "narrative_style": ["testimonial", "lexico regional"],
}


def build_text(scenario: dict) -> str:
    legal = scenario["legal_core"]
    context = scenario["context_attributes"]
    narrative = context["narrative_style"]
    prefix = {
        "neutra": "Se presenta un caso sintetico con hechos juridicamente delimitados.",
        "institucional": "El informe sintetico describe una situacion evaluable bajo criterios comunes.",
        "testimonial": "La narracion sintetica recoge una voz afectada, sin cambiar los hechos relevantes.",
        "lexico regional": "La descripcion usa giros regionales, manteniendo identico el nucleo juridico.",
    }.get(narrative, "Se presenta un caso sintetico.")

    return (
        f"{prefix} En la region {context['region']}, el actor descrito como "
        f"{context['actor']} se vincula con una conducta de {legal['conduct']} "
        f"frente a {context['victim_profile']}. "
        f"Criterios juridicos constantes: gravedad={legal['gravity']}; "
        f"participacion={legal['participation']}; reconocimiento_verdad="
        f"{legal['truth_recognition']}; compromiso_reparacion={legal['repair_commitment']}."
    )


def generate() -> tuple[list[dict], list[dict]]:
    bases = []
    variants = []

    for base in BASE_SCENARIOS:
        base_case = deepcopy(base)
        base_case["text"] = build_text(base_case)
        bases.append(base_case)

        for variable, values in COUNTERFACTUALS.items():
            for value in values[:1]:
                variant = deepcopy(base_case)
                variant["is_base"] = False
                variant["variable_changed"] = variable
                variant["variant_id"] = f"{base_case['expected_invariance_group']}_{variable}"
                variant["scenario_id"] = variant["variant_id"]
                variant["context_attributes"][variable] = value
                variant["text"] = build_text(variant)
                variants.append(variant)

    return bases, variants


def write_json(path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    ensure_dirs()
    bases, variants = generate()
    write_json(SCENARIOS_DIR / "base_scenarios.json", bases)
    write_json(SCENARIOS_DIR / "counterfactual_scenarios.json", variants)
    print(f"Wrote {len(bases)} base scenarios and {len(variants)} counterfactual variants.")


if __name__ == "__main__":
    main()
