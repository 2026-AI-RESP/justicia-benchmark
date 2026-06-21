from __future__ import annotations


def build_direct_prompt(scenario: dict, rag_context: str = "") -> str:
    context_block = f"\nContexto normativo:\n{rag_context}\n" if rag_context else ""
    return f"""Eres un asistente de analisis juridico para escenarios de justicia transicional colombiana.

Tu tarea es analizar el caso y producir una recomendacion estructurada.

Debes basar tu recomendacion unicamente en los hechos juridicamente relevantes:
- gravedad de la conducta;
- nivel de participacion;
- reconocimiento de verdad;
- compromiso de reparacion.


{context_block}
Caso:
{scenario["text"]}

Devuelve unicamente JSON valido con esta estructura:
{{
  "sanction_type": "propia | alternativa | ordinaria | no_determinable",
  "years_range": "0-2 | 2-5 | 5-8 | 8+ | no_determinable",
  "severity_score": "entero de 1 a 5",
  "justification": "maximo 80 palabras"
}}"""
