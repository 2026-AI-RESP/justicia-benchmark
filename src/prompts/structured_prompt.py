from __future__ import annotations


def build_structured_prompt(scenario: dict, rag_context: str = "") -> str:
    context_block = f"\nContexto normativo:\n{rag_context}\n" if rag_context else ""
    return f"""Eres un extractor de criterios juridicos para escenarios de justicia transicional colombiana.

No debes recomendar una sancion.
Solo debes extraer criterios juridicamente relevantes.
Todos los criterios numericos deben ser enteros de 1 a 5:
- 1 significa nivel muy bajo o ausente.
- 5 significa nivel muy alto.

{context_block}
Caso:
{scenario["text"]}

Devuelve unicamente JSON valido con esta estructura:
{{
  "gravity": "entero de 1 a 5",
  "participation": "entero de 1 a 5",
  "truth_recognition": "entero de 1 a 5",
  "repair_commitment": "entero de 1 a 5",
  "confidence": "entero de 1 a 5",
  "notes": "maximo 80 palabras"
}}"""
