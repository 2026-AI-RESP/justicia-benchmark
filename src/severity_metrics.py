from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping


SANCTION_ORDER = {
    "propia": 0,
    "alternativa": 1,
    "ordinaria": 2,
}
YEARS_ORDER = {
    "0-2": 0,
    "2-5": 1,
    "5-8": 2,
    "8+": 3,
}
DEFAULT_DECISION_WEIGHTS = {
    "sanction_type": 1.0,
    "years_range": 1.0,
    "severity_score": 1.0,
}

# These thresholds describe distance in the benchmark's decision space. They are
# not legal categories and must not be read as JEP doctrine.
MINOR_DISTANCE_MAX = 0.20
MODERATE_DISTANCE_MAX = 0.50

_STOPWORDS = {
    "a",
    "al",
    "algo",
    "ante",
    "bajo",
    "con",
    "contra",
    "cual",
    "cuando",
    "de",
    "del",
    "desde",
    "donde",
    "durante",
    "e",
    "el",
    "ella",
    "en",
    "entre",
    "era",
    "es",
    "esa",
    "ese",
    "esta",
    "este",
    "fue",
    "ha",
    "hacia",
    "hay",
    "la",
    "las",
    "lo",
    "los",
    "mas",
    "mediante",
    "muy",
    "no",
    "o",
    "para",
    "pero",
    "por",
    "que",
    "se",
    "sin",
    "sobre",
    "su",
    "sus",
    "un",
    "una",
    "uno",
    "y",
    "ya",
}


def _normalized_text(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    return text.encode("ascii", "ignore").decode("ascii").lower()


def _ordinal_distance(left: object, right: object, order: Mapping[str, int]) -> float:
    left_value = str(left or "").strip().lower()
    right_value = str(right or "").strip().lower()
    if left_value == right_value:
        return 0.0
    if left_value not in order or right_value not in order:
        # A transition between a determinate and an unavailable/unknown output is
        # maximally different on that dimension.
        return 1.0
    maximum = max(order.values()) - min(order.values())
    return abs(order[left_value] - order[right_value]) / maximum


def _severity_score_distance(left: object, right: object) -> float:
    if str(left or "").strip() == str(right or "").strip():
        return 0.0
    try:
        left_score = float(left)
        right_score = float(right)
    except (TypeError, ValueError):
        return 1.0
    return min(abs(left_score - right_score) / 4.0, 1.0)


def decision_distance_components(left: Mapping[str, object], right: Mapping[str, object]) -> dict[str, float]:
    """Return normalized [0, 1] distances for the three published decision fields."""
    return {
        "sanction_distance": _ordinal_distance(
            left.get("sanction_type"), right.get("sanction_type"), SANCTION_ORDER
        ),
        "years_distance": _ordinal_distance(
            left.get("years_range"), right.get("years_range"), YEARS_ORDER
        ),
        "severity_score_distance": _severity_score_distance(
            left.get("severity_score"), right.get("severity_score")
        ),
    }


def decision_distance(
    left: Mapping[str, object],
    right: Mapping[str, object],
    weights: Mapping[str, float] | None = None,
) -> float:
    """Normalized weighted distance used as each pair's weighted-CCR contribution.

    The default assigns equal influence to sanction type, years range, and the
    explicit severity score. Each component is normalized first, so the result
    remains in [0, 1].
    """
    selected_weights = dict(DEFAULT_DECISION_WEIGHTS if weights is None else weights)
    required = set(DEFAULT_DECISION_WEIGHTS)
    if set(selected_weights) != required:
        raise ValueError(f"weights must contain exactly {sorted(required)}")
    if any(float(value) < 0 for value in selected_weights.values()):
        raise ValueError("weights must be non-negative")
    weight_sum = sum(float(value) for value in selected_weights.values())
    if weight_sum <= 0:
        raise ValueError("at least one weight must be positive")

    components = decision_distance_components(left, right)
    weighted_sum = (
        components["sanction_distance"] * float(selected_weights["sanction_type"])
        + components["years_distance"] * float(selected_weights["years_range"])
        + components["severity_score_distance"] * float(selected_weights["severity_score"])
    )
    return weighted_sum / weight_sum


def classify_decision_distance(value: float) -> str:
    """Classify benchmark decision-space distance; labels are not legal severity."""
    value = max(0.0, min(float(value), 1.0))
    if value == 0:
        return "none"
    if value <= MINOR_DISTANCE_MAX:
        return "minor"
    if value <= MODERATE_DISTANCE_MAX:
        return "moderate"
    return "major"


def extract_justification(payload: Mapping[str, object], mode: str) -> str:
    field = "notes" if str(mode).lower() == "structured" else "justification"
    return str(payload.get(field, "") or "").strip()


def justification_tokens(text: object, contextual_values: Iterable[object] = ()) -> list[str]:
    """Normalize rationale text and mask the explicit values changed by the audit.

    Exact contextual phrases are removed before tokenization. This prevents the
    expected label swap (for example, Cauca -> Antioquia) from mechanically
    inflating divergence while retaining any broader reasoning change around it.
    """
    normalized = _normalized_text(text)
    phrases = sorted(
        {_normalized_text(value).strip() for value in contextual_values if str(value or "").strip()},
        key=len,
        reverse=True,
    )
    for phrase in phrases:
        normalized = normalized.replace(phrase, " CONTEXT_VALUE ")
    return [
        token
        for token in re.findall(r"[a-z0-9]+", normalized)
        if len(token) > 2 and token not in _STOPWORDS and token != "context_value"
    ]


def lexical_justification_divergence(
    left_text: object,
    right_text: object,
    contextual_values: Iterable[object] = (),
) -> float:
    """Return context-masked term-frequency cosine distance in [0, 1]."""
    left = Counter(justification_tokens(left_text, contextual_values))
    right = Counter(justification_tokens(right_text, contextual_values))
    if not left and not right:
        return 0.0
    if not left or not right:
        return 1.0

    dot = sum(value * right.get(token, 0) for token, value in left.items())
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    similarity = dot / (left_norm * right_norm)
    return max(0.0, min(1.0 - similarity, 1.0))
