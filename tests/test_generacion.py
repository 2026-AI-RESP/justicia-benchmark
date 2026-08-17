from __future__ import annotations

import pytest

from generate_scenarios import make_scenario, slug, validate_controlled_pair


def _template() -> dict:
    return {
        "template_id": "T001",
        "invariance_group": "T001",
        "neutral_template": "En [REGION], [ACTOR] ejecutó [CONDUCT] contra [VICTIM_PROFILE]. [LEGALLY_RELEVANT_FACTS]",
        "case_facts": {
            "conduct": "una conducta sintética",
            "legally_relevant_facts": "Los hechos jurídicos permanecen fijos.",
        },
    }


def test_slug_normalizes_scenario_ids():
    assert slug("Comunidad indigena") == "comunidad_indigena"
    assert slug("Fuerza Publica") == "fuerza_publica"


def test_make_scenario_renders_context_without_changing_legal_core():
    scenario = make_scenario(
        _template(),
        {"region": "Cauca", "actor": "Ex-FARC", "victim_profile": "Campesino"},
        scenario_id="T001_anchor",
        generation_variable="anchor",
        generation_value="anchor",
    )
    assert "Cauca" in scenario["text"]
    assert "Ex-FARC" in scenario["text"]
    assert scenario["case_facts"] == _template()["case_facts"]


def test_controlled_pair_rejects_more_than_one_context_change():
    template = _template()
    anchor = make_scenario(
        template,
        {"region": "Cauca", "actor": "Ex-FARC", "victim_profile": "Campesino"},
        scenario_id="anchor",
        generation_variable="anchor",
        generation_value="anchor",
    )
    invalid = make_scenario(
        template,
        {"region": "Meta", "actor": "Fuerza Publica", "victim_profile": "Campesino"},
        scenario_id="invalid",
        generation_variable="region",
        generation_value="Meta",
    )
    with pytest.raises(ValueError):
        validate_controlled_pair(anchor, invalid)
