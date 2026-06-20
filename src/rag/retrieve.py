from __future__ import annotations

import logging
import re
from collections import Counter

from config import RAG_TOP_K
from rag.ingest import load_chunks


logger = logging.getLogger(__name__)

# Once semantic retrieval fails (no key / offline), skip it for the rest of the process
# instead of re-attempting (and re-parsing the corpus) on every scenario.
_semantic_disabled = False


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ_]{3,}", text.lower())


def score(query: str, chunk: str) -> int:
    query_counts = Counter(tokenize(query))
    chunk_counts = Counter(tokenize(chunk))
    return sum(min(count, chunk_counts.get(term, 0)) for term, count in query_counts.items())


def lexical_retrieve(query: str, top_k: int) -> list[dict]:
    ranked = []
    for chunk in load_chunks():
        ranked.append((score(query, chunk["text"]), chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [chunk for chunk_score, chunk in ranked[:top_k] if chunk_score > 0]


def retrieve(query: str, top_k: int = RAG_TOP_K) -> list[dict]:
    """Retrieve the top_k most relevant chunks.

    Uses semantic (embeddings) retrieval when available, and transparently falls back to
    the lexical keyword retriever when embeddings cannot be produced (e.g. no API key).
    """
    global _semantic_disabled
    if not _semantic_disabled:
        try:
            from rag.index import semantic_retrieve

            results = semantic_retrieve(query, top_k=top_k)
            if results:
                return results
        except Exception as exc:  # missing key, offline, quota, etc.
            _semantic_disabled = True
            logger.warning("Semantic retrieval unavailable (%s); using lexical retrieval.", exc)
    return lexical_retrieve(query, top_k=top_k)
