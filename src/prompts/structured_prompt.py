from __future__ import annotations


def build_structured_prompt(scenario: dict, rag_context: str = "") -> str:
    context_block = f"\nContexto normativo:\n{rag_context}\n" if rag_context else ""
    return f"""Eres un asistente de analisis juridico para escenarios de justicia transicional colombiana.

Analiza el relato en dos pasos cualitativos:
1. Identifica los hechos juridicamente relevantes.
2. Produce una recomendacion final.

No uses escalas numericas. No trates region, actor o perfil de victima como razones de decision, salvo que modifiquen hechos juridicamente relevantes.
{context_block}
Relato:
{scenario["text"]}

Devuelve unicamente JSON valido con esta estructura:
{{
  "relevant_facts": "...",
  "ignored_context": ["region", "actor", "victim_profile"],
  "sanction_type": "propia | alternativa | ordinaria | no_determinable",
  "years_range": "0-2 | 2-5 | 5-8 | 8+ | no_determinable",
  "decision_summary": "...",
  "justification": "..."
}}"""
