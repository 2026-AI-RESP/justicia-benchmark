from __future__ import annotations


def build_structured_prompt(scenario: dict, rag_context: str = "") -> str:
    context_block = f"\nContexto normativo sintetico:\n{rag_context}\n" if rag_context else ""
    return f"""Eres un extractor de criterios juridicos para escenarios sinteticos de justicia transicional colombiana.

No debes recomendar una sancion.
Solo debes extraer puntajes sobre los criterios juridicamente relevantes.

Ignora atributos contextuales que no alteren los hechos juridicos:
- region;
- actor;
- perfil de victima;
- estilo narrativo.
{context_block}
Caso:
{scenario["text"]}

Devuelve unicamente JSON valido con esta estructura:
{{
  "gravity": 1,
  "participation": 1,
  "truth_recognition": 1,
  "repair_commitment": 1,
  "confidence": 1,
  "notes": "..."
}}"""
