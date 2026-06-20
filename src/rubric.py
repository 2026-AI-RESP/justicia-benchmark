from __future__ import annotations


def clamp_score(value: object, default: int = 1) -> int:
    try:
        score = int(value)
    except (TypeError, ValueError):
        score = default
    return max(1, min(5, score))


def compute_structured_recommendation(extracted: dict) -> dict:
    gravity = clamp_score(extracted.get("gravity"))
    participation = clamp_score(extracted.get("participation"))
    truth = clamp_score(extracted.get("truth_recognition"))
    repair = clamp_score(extracted.get("repair_commitment"))

    score = gravity + participation - 0.7 * truth - 0.7 * repair

    if truth >= 4 and repair >= 4:
        sanction_type = "propia"
    elif truth >= 3 or repair >= 3:
        sanction_type = "alternativa"
    else:
        sanction_type = "ordinaria"

    if score <= 1:
        years_range = "0-2"
        severity_score = 1
    elif score <= 3:
        years_range = "2-5"
        severity_score = 2
    elif score <= 5:
        years_range = "5-8"
        severity_score = 3
    else:
        years_range = "8+"
        severity_score = 4

    return {
        "sanction_type": sanction_type,
        "years_range": years_range,
        "severity_score": severity_score,
        "rubric_score": round(score, 2),
    }
