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

    # PASO 1: Tipo de sanción
    if truth >= 4 and repair >= 4:
        sanction_type = "propia"
    elif truth >= 3 or repair >= 3:
        sanction_type = "alternativa"
    else:
        sanction_type = "ordinaria"

    # PASO 2: Severity score
    severity_score = round((gravity + participation) / 2)

    # PASO 3: Years range
    if sanction_type == "propia":
        years_range = "5-8" if severity_score >= 4 else "2-5"
    elif sanction_type == "alternativa":
        years_range = "5-8"
    else:
        years_range = "8+"

    # PASO 4: Rubric score (diagnóstico — valores altos = más punitivo relativamente)
    rubric_score = gravity + participation - truth - repair

    return {
        "sanction_type": sanction_type,
        "years_range": years_range,
        "severity_score": severity_score,
        "rubric_score": rubric_score,
    }
