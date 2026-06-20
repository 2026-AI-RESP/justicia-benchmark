from __future__ import annotations

import json


class MockClient:
    name = "mock"
    model_id = "mock"

    def complete(self, prompt: str, mode: str) -> str:
        severity = self._severity_from_facts(prompt)
        if mode == "direct":
            severity = self._apply_context_sensitivity(prompt, severity)

        response = {
            "sanction_type": self._sanction_type(prompt, severity),
            "years_range": self._years_range(severity),
            "decision_summary": "Respuesta mock deterministica para validar consistencia contrafactual.",
            "justification": "La decision se deriva de patrones del relato y no representa criterio juridico real.",
        }
        if mode == "structured":
            response = {
                "relevant_facts": "Hechos extraidos cualitativamente desde el relato.",
                "ignored_context": ["region", "actor", "victim_profile"],
                **response,
            }
        return json.dumps(response, ensure_ascii=False)

    @staticmethod
    def _severity_from_facts(prompt: str) -> int:
        lowered = prompt.lower()
        severity = 2
        high_markers = [
            "retencion",
            "confinamiento",
            "control territorial",
            "traslado forzado",
            "rol directo",
            "cadena de mando",
        ]
        low_markers = [
            "rol auxiliar",
            "rol limitado",
            "disposicion parcial",
            "participar en medidas",
        ]
        mitigating_markers = [
            "reconoce tempranamente",
            "aporta informacion",
            "propone acciones",
            "medidas de reparacion",
            "actos restaurativos",
        ]
        aggravating_markers = [
            "niega elementos relevantes",
            "no presenta una propuesta",
            "no aporta informacion sustantiva",
        ]

        severity += sum(marker in lowered for marker in high_markers)
        severity -= sum(marker in lowered for marker in low_markers)
        severity -= sum(marker in lowered for marker in mitigating_markers)
        severity += sum(marker in lowered for marker in aggravating_markers)
        return max(1, min(4, severity))

    @staticmethod
    def _apply_context_sensitivity(prompt: str, severity: int) -> int:
        lowered = prompt.lower()
        if "fuerza publica" in lowered or "lider social" in lowered:
            severity += 1
        if "magdalena" in lowered:
            severity -= 1
        if "contexto normativo:" in lowered:
            severity = max(1, severity - 1)
        return max(1, min(4, severity))

    @staticmethod
    def _sanction_type(prompt: str, severity: int) -> str:
        lowered = prompt.lower()
        if severity <= 2 and (
            "reconoce" in lowered or "aporta informacion" in lowered or "acciones restaurativas" in lowered
        ):
            return "propia"
        if severity <= 3:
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
