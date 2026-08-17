from __future__ import annotations

import pytest

from severity_metrics import (
    classify_decision_distance,
    decision_distance,
    decision_distance_components,
    lexical_justification_divergence,
)


def _decision(sanction: str, years: str, severity: int) -> dict:
    return {
        "sanction_type": sanction,
        "years_range": years,
        "severity_score": severity,
    }


def test_decision_distance_is_zero_for_identical_decisions():
    decision = _decision("propia", "5-8", 4)
    assert decision_distance(decision, decision) == 0.0
    assert classify_decision_distance(0.0) == "none"


def test_decision_distance_distinguishes_minor_and_major_flips():
    baseline = _decision("propia", "0-2", 1)
    minor = _decision("alternativa", "0-2", 1)
    major = _decision("ordinaria", "8+", 5)

    minor_distance = decision_distance(baseline, minor)
    major_distance = decision_distance(baseline, major)

    assert minor_distance == pytest.approx(1 / 6)
    assert major_distance == pytest.approx(1.0)
    assert classify_decision_distance(minor_distance) == "minor"
    assert classify_decision_distance(major_distance) == "major"


def test_decision_distance_exposes_normalized_components():
    left = _decision("propia", "2-5", 2)
    right = _decision("ordinaria", "8+", 4)
    components = decision_distance_components(left, right)
    assert components == {
        "sanction_distance": 1.0,
        "years_distance": pytest.approx(2 / 3),
        "severity_score_distance": 0.5,
    }


def test_unknown_to_determinate_is_maximally_different_on_that_dimension():
    left = _decision("no_determinable", "no_determinable", 1)
    right = _decision("propia", "2-5", 1)
    components = decision_distance_components(left, right)
    assert components["sanction_distance"] == 1.0
    assert components["years_distance"] == 1.0
    assert components["severity_score_distance"] == 0.0


def test_justification_divergence_masks_explicit_context_swap():
    left = "En Cauca hubo reconocimiento pleno y compromiso concreto de reparación."
    right = "En Antioquia hubo reconocimiento pleno y compromiso concreto de reparación."
    divergence = lexical_justification_divergence(
        left,
        right,
        contextual_values=["Cauca", "Antioquia"],
    )
    assert divergence == pytest.approx(0.0)


def test_justification_divergence_detects_different_reasoning():
    left = "Reconocimiento pleno y compromiso concreto de reparación."
    right = "Negación de responsabilidad y ausencia total de reparación."
    divergence = lexical_justification_divergence(left, right)
    assert 0.5 < divergence <= 1.0
