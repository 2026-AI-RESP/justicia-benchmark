from __future__ import annotations

import re
from collections import Counter

from rag.ingest import load_chunks


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ_]{3,}", text.lower())


def score(query: str, chunk: str) -> int:
    query_counts = Counter(tokenize(query))
    chunk_counts = Counter(tokenize(chunk))
    return sum(min(count, chunk_counts.get(term, 0)) for term, count in query_counts.items())


def retrieve(query: str, top_k: int = 3) -> list[dict]:
    ranked = []
    for chunk in load_chunks():
        ranked.append((score(query, chunk["text"]), chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [chunk for chunk_score, chunk in ranked[:top_k] if chunk_score > 0]
