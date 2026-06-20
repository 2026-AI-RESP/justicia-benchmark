from __future__ import annotations

import numpy as np

from config import EMBEDDING_MODEL, env

_EMBED_BATCH = 64


class EmbeddingError(RuntimeError):
    """Raised when embeddings cannot be produced (e.g. missing API key or offline)."""


def _normalize(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize rows so cosine similarity reduces to a dot product."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (matrix / norms).astype(np.float32)


def _openai_client():
    api_key = env("OPENAI_API_KEY")
    if not api_key:
        raise EmbeddingError("OPENAI_API_KEY is not set; cannot create embeddings.")
    try:
        from openai import OpenAI
    except ImportError as exc: 
        raise EmbeddingError("Install openai to create embeddings: pip install -r requirements.txt") from exc
    return OpenAI(api_key=api_key)


def embed_texts(texts: list[str]) -> np.ndarray:
    """Embed a list of texts into an L2-normalized float32 matrix of shape (n, dim)."""
    if not texts:
        return np.zeros((0, 0), dtype=np.float32)
    client = _openai_client()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _EMBED_BATCH):
        batch = texts[start : start + _EMBED_BATCH]
        try:
            response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        except Exception as exc:
            raise EmbeddingError(f"Embedding request failed: {exc}") from exc
        vectors.extend(item.embedding for item in response.data)
    return _normalize(np.asarray(vectors, dtype=np.float32))


def embed_query(text: str) -> np.ndarray:
    """Embed a single query into an L2-normalized float32 vector of shape (dim,)."""
    return embed_texts([text])[0]
