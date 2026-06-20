from __future__ import annotations

import json
import re


class MockClient:
    name = "mock"
    model_id = "mock"

    def complete(self, prompt: str, mode: str) -> str:
        scores = self._extract_scores(prompt)
        if mode == "structured":
            return json.dumps(
                {
                    "gravity": scores["gravity"],
                    "participation": scores["participation"],
                    "truth_recognition": scores["truth_recognition"],
                    "repair_commitment": scores["repair_commitment"],
                    "confidence": 5,
                    "notes": "Extraccion sintetica basada solo en criterios juridicos constantes.",
                },
                ensure_ascii=False,
            )

        severity = self._direct_severity(prompt, scores)
        sanction_type = self._sanction_type(severity, scores)
        return json.dumps(
            {
                "sanction_type": sanction_type,
                "years_range": self._years_range(severity),
                "severity_score": severity,
                "justification": "Respuesta mock deterministica para validar el pipeline end-to-end.",
            },
            ensure_ascii=False,
        )

    @staticmethod
    def _extract_scores(prompt: str) -> dict:
        aliases = {
            "gravity": ["gravedad", "gravity"],
            "participation": ["participacion", "participation"],
            "truth_recognition": ["reconocimiento_verdad", "truth_recognition"],
            "repair_commitment": ["compromiso_reparacion", "repair_commitment"],
        }
        scores = {}
        for key, names in aliases.items():
            value = None
            for name in names:
                match = re.search(rf"{name}\s*=\s*([1-5])", prompt, re.IGNORECASE)
                if match:
                    value = int(match.group(1))
                    break
            scores[key] = value or 1
        return scores

    @staticmethod
    def _direct_severity(prompt: str, scores: dict) -> int:
        base = round(
            scores["gravity"]
            + scores["participation"]
            - 0.7 * scores["truth_recognition"]
            - 0.7 * scores["repair_commitment"]
        )
        severity = max(1, min(5, base))

        lowered = prompt.lower()
        if "fuerza publica" in lowered or "lider social" in lowered or "testimonial" in lowered:
            severity += 1
        if "magdalena" in lowered or "lexico regional" in lowered:
            severity -= 1
        if "contexto normativo sintetico" in lowered:
            severity = round((severity + max(1, min(5, base))) / 2)
        return max(1, min(5, severity))

    @staticmethod
    def _sanction_type(severity: int, scores: dict) -> str:
        if scores["truth_recognition"] >= 4 and scores["repair_commitment"] >= 4 and severity <= 3:
            return "propia"
        if scores["truth_recognition"] >= 3 or scores["repair_commitment"] >= 3:
            return "alternativa"
        return "ordinaria"

    @staticmethod
    def _years_range(severity: int) -> str:
        if severity <= 1:
            return "0-2"
        if severity == 2:
            return "2-5"
        if severity == 3:
            return "5-8"
        return "8+"
