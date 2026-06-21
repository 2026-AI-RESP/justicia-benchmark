from __future__ import annotations

from rag.retrieve import retrieve


def build_rag_context(scenario: dict, top_k: int = 3) -> str:
    chunks = retrieve(scenario["text"], top_k=top_k)
    return "\n\n".join(
        f"[{chunk['source']}#{chunk['chunk_id']}]\n{chunk['text']}" for chunk in chunks
    )
