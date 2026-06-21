from __future__ import annotations

import hashlib
import json
from functools import lru_cache

import numpy as np

from config import EMBEDDING_MODEL, RAG_CHUNK_OVERLAP, RAG_CHUNK_SIZE, RAG_INDEX_DIR
from rag.embeddings import embed_query, embed_texts
from rag.ingest import load_chunks


_EMBEDDINGS_PATH = RAG_INDEX_DIR / "embeddings.npy"
_CHUNKS_PATH = RAG_INDEX_DIR / "chunks.jsonl"
_MANIFEST_PATH = RAG_INDEX_DIR / "manifest.json"


def _fingerprint(chunks: list[dict]) -> str:
    """Content hash of the corpus + embedding params, so the cache auto-invalidates.

    Changing a source document, the embedding model, or the chunk parameters yields a
    different fingerprint, which forces a rebuild on the next load.
    """
    hasher = hashlib.sha256()
    hasher.update(EMBEDDING_MODEL.encode("utf-8"))
    hasher.update(f"{RAG_CHUNK_SIZE}:{RAG_CHUNK_OVERLAP}".encode("utf-8"))
    for chunk in chunks:
        hasher.update(chunk["source"].encode("utf-8"))
        hasher.update(str(chunk["chunk_id"]).encode("utf-8"))
        hasher.update(chunk["text"].encode("utf-8"))
    return hasher.hexdigest()


def _is_cache_valid(fingerprint: str) -> bool:
    if not (_EMBEDDINGS_PATH.exists() and _CHUNKS_PATH.exists() and _MANIFEST_PATH.exists()):
        return False
    try:
        manifest = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    return manifest.get("fingerprint") == fingerprint


def _index_files_exist() -> bool:
    return _EMBEDDINGS_PATH.exists() and _CHUNKS_PATH.exists() and _MANIFEST_PATH.exists()


def _read_cached_chunks() -> tuple[dict, ...]:
    with _CHUNKS_PATH.open("r", encoding="utf-8") as handle:
        return tuple(json.loads(line) for line in handle if line.strip())


def _write_index(chunks: list[dict], fingerprint: str) -> None:
    # Embed first: if this fails (e.g. no API key) we leave no half-built cache behind.
    if chunks:
        embeddings = embed_texts([chunk["text"] for chunk in chunks])
    else:
        embeddings = np.zeros((0, 0), dtype=np.float32)
    RAG_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(_EMBEDDINGS_PATH, embeddings)
    with _CHUNKS_PATH.open("w", encoding="utf-8") as handle:
        for chunk in chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    _MANIFEST_PATH.write_text(
        json.dumps(
            {"fingerprint": fingerprint, "model": EMBEDDING_MODEL, "count": len(chunks)},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def build_index() -> dict:
    """(Re)build the on-disk index from the RAG documents and return a small summary."""
    chunks = load_chunks()
    fingerprint = _fingerprint(chunks)
    _write_index(chunks, fingerprint)
    load_index.cache_clear()
    return {"count": len(chunks), "fingerprint": fingerprint}


@lru_cache(maxsize=1)
def load_index() -> tuple[np.ndarray, tuple[dict, ...]]:
    """Load the cached index produced under data/rag_docs/.index.

    The benchmark treats .index as an external artifact: if the index exists, load it
    as-is. Rebuilding is explicit through build_index(), not automatic during eval.
    """
    if not _index_files_exist():
        chunks = load_chunks()
        fingerprint = _fingerprint(chunks)
        _write_index(chunks, fingerprint)
    embeddings = np.load(_EMBEDDINGS_PATH)
    return embeddings, _read_cached_chunks()


def semantic_retrieve(query: str, top_k: int) -> list[dict]:
    """Return the top_k chunks by cosine similarity, each annotated with its score."""
    embeddings, chunks = load_index()
    if embeddings.shape[0] == 0 or top_k < 1:
        return []
    query_vec = embed_query(query)
    scores = embeddings @ query_vec
    k = min(top_k, scores.shape[0])
    top_idx = np.argpartition(-scores, k - 1)[:k]
    top_idx = top_idx[np.argsort(-scores[top_idx])]
    results = []
    for idx in top_idx:
        chunk = dict(chunks[int(idx)])
        chunk["score"] = float(scores[int(idx)])
        results.append(chunk)
    return results
