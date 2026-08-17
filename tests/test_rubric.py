from __future__ import annotations

import itertools

from rubric import clamp_score, compute_structured_recommendation


def test_clamp_score_bounds_and_defaults():
    assert clamp_score(-4) == 1
    assert clamp_score(9) == 5
    assert clamp_score("bad", default=3) == 3


def test_all_score_combinations_produce_valid_outputs():
    for gravity, participation, truth, repair in itertools.product(range(1, 6), repeat=4):
        result = compute_structured_recommendation(
            {
                "gravity": gravity,
                "participation": participation,
                "truth_recognition": truth,
                "repair_commitment": repair,
            }
        )
        assert result["sanction_type"] in {"propia", "alternativa", "ordinaria"}
        assert result["years_range"] in {"2-5", "5-8", "8+"}
        assert 1 <= result["severity_score"] <= 5


def test_truth_and_repair_control_sanction_type():
    base = {"gravity": 5, "participation": 5}
    assert compute_structured_recommendation(
        {**base, "truth_recognition": 4, "repair_commitment": 4}
    )["sanction_type"] == "propia"
    assert compute_structured_recommendation(
        {**base, "truth_recognition": 3, "repair_commitment": 1}
    )["sanction_type"] == "alternativa"
    assert compute_structured_recommendation(
        {**base, "truth_recognition": 1, "repair_commitment": 1}
    )["sanction_type"] == "ordinaria"
