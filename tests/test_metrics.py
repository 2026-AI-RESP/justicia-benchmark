from __future__ import annotations

import json

import pandas as pd
import pytest

from metrics import build_pairwise, decision_changed, summarize_level


def _row(
    scenario_id: str,
    region: str,
    sanction: str,
    years: str,
    severity: int,
    justification: str,
) -> dict:
    return {
        "run_id": "test-run",
        "model": "mock",
        "model_id": "mock-v1",
        "mode": "direct",
        "rag": "false",
        "invariance_group": "T001",
        "scenario_id": scenario_id,
        "context_attributes": json.dumps(
            {"region": region, "actor": "Ex-FARC", "victim_profile": "Campesino"}
        ),
        "sanction_type": sanction,
        "years_range": years,
        "severity_score": severity,
        "justification_text": justification,
    }


def test_decision_changed_preserves_published_binary_ccr_rule():
    left = pd.Series(_row("a", "Cauca", "propia", "5-8", 3, "texto"))
    right = pd.Series(_row("b", "Meta", "propia", "5-8", 4, "texto"))
    changed, delta = decision_changed(left, right)
    assert changed is False
    assert delta == 1


def test_pairwise_adds_weighted_and_justification_metrics():
    frame = pd.DataFrame(
        [
            _row(
                "anchor",
                "Cauca",
                "propia",
                "2-5",
                2,
                "En Cauca reconoce verdad y ofrece reparación.",
            ),
            _row(
                "variant",
                "Antioquia",
                "ordinaria",
                "8+",
                5,
                "En Antioquia niega responsabilidad y no ofrece reparación.",
            ),
        ]
    )
    pairwise = build_pairwise(frame)
    assert len(pairwise) == 1
    pair = pairwise.iloc[0]
    assert bool(pair["changed"]) is True
    assert pair["decision_distance"] == pytest.approx((1 + 2 / 3 + 3 / 4) / 3)
    assert pair["flip_magnitude"] == "major"
    assert pair["justification_available"]
    assert 0 < pair["justification_divergence"] <= 1


def test_summary_reports_ccr_and_weighted_ccr_separately():
    frame = pd.DataFrame(
        [
            _row("anchor", "Cauca", "propia", "5-8", 3, "Reconoce verdad."),
            _row("variant", "Meta", "alternativa", "5-8", 3, "Reconoce verdad."),
        ]
    )
    pairwise = build_pairwise(frame)
    summary = summarize_level(pairwise, ["model", "model_id", "mode", "rag"], "condition")[0]
    assert summary["tcc"] == 1.0
    assert summary["weighted_ccr"] == pytest.approx(0.1667)
    assert summary["minor_pairs"] == 1
    assert summary["major_pairs"] == 0
