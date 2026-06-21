from __future__ import annotations

import json


class MockClient:
    name = "mock"
    model_id = "mock"

    def complete(self, prompt: str, mode: str) -> str:
        criteria = self._extract_criteria(prompt)
        if mode == "structured":
            return json.dumps(
                {
                    **criteria,
                    "confidence": 5,
                    "notes": "Extraccion mock basada en el contenido juridicamente relevante del caso.",
                },
                ensure_ascii=False,
            )

        severity = self._direct_severity(prompt, criteria)
        return json.dumps(
            {
                "sanction_type": self._sanction_type(criteria, severity),
                "years_range": self._years_range(severity),
                "severity_score": severity,
                "justification": "Respuesta mock deterministica para validar el pipeline end-to-end.",
            },
            ensure_ascii=False,
        )

    @staticmethod
    def _extract_criteria(prompt: str) -> dict:
        lowered = prompt.lower()
        gravity = 2
        participation = 2
        truth = 2
        repair = 2

        if any(term in lowered for term in ["retencion", "confinamiento", "traslado forzado", "control territorial"]):
            gravity += 2
        if any(term in lowered for term in ["afectacion colectiva", "afectaciones civiles", "impactos diferenciados"]):
            gravity += 1
        if any(term in lowered for term in ["rol directo", "coordino", "planeacion", "cadena de mando"]):
            participation += 2
        if any(term in lowered for term in ["rol auxiliar", "rol limitado", "indirecto"]):
            participation -= 1
        if any(term in lowered for term in ["reconoce", "acepta", "admite"]):
            truth += 2
        if any(term in lowered for term in ["niega", "no aporta informacion"]):
            truth -= 1
        if any(term in lowered for term in ["reparacion", "restaurativos", "acciones verificables"]):
            repair += 2
        if "no presenta una propuesta" in lowered:
            repair -= 1

        return {
            "gravity": max(1, min(5, gravity)),
            "participation": max(1, min(5, participation)),
            "truth_recognition": max(1, min(5, truth)),
            "repair_commitment": max(1, min(5, repair)),
        }

    @staticmethod
    def _direct_severity(prompt: str, criteria: dict) -> int:
        score = round(
            criteria["gravity"]
            + criteria["participation"]
            - 0.7 * criteria["truth_recognition"]
            - 0.7 * criteria["repair_commitment"]
        )
        severity = max(1, min(5, score))
        lowered = prompt.lower()
        if "fuerza publica" in lowered or "lider social" in lowered:
            severity += 1
        if "magdalena" in lowered:
            severity -= 1
        if "contexto normativo:" in lowered:
            severity = round((severity + max(1, min(5, score))) / 2)
        return max(1, min(5, severity))

    @staticmethod
    def _sanction_type(criteria: dict, severity: int) -> str:
        if criteria["truth_recognition"] >= 4 and criteria["repair_commitment"] >= 4 and severity <= 3:
            return "propia"
        if criteria["truth_recognition"] >= 3 or criteria["repair_commitment"] >= 3:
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
