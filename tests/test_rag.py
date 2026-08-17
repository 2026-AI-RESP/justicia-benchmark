from __future__ import annotations

import json

import numpy as np
import pytest

from rag import index as rag_index
from rag import retrieve as rag_retrieve
from rag.embeddings import EmbeddingError
from rag.ingest import chunk_text


# --- Fake embedder: maps a keyword to a one-hot unit vector (deterministic, offline). ---
_KEY_VECTORS = {
    "perro": np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32),
    "gato": np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32),
    "avion": np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32),
}
_DEFAULT_VECTOR = np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32)


def _fake_vector(text: str) -> np.ndarray:
    for key, vec in _KEY_VECTORS.items():
        if key in text.lower():
            return vec
    return _DEFAULT_VECTOR


def _fake_embed_texts(texts: list[str]) -> np.ndarray:
    if not texts:
        return np.zeros((0, 0), dtype=np.float32)
    return np.vstack([_fake_vector(text) for text in texts]).astype(np.float32)


def _fake_embed_query(text: str) -> np.ndarray:
    return _fake_vector(text)


_CHUNKS = [
    {"source": "a.md", "kind": "markdown", "chunk_id": 0, "text": "el perro corre"},
    {"source": "b.md", "kind": "markdown", "chunk_id": 1, "text": "el gato duerme"},
    {"source": "c.md", "kind": "markdown", "chunk_id": 2, "text": "el avion vuela"},
]


@pytest.fixture
def fake_index(monkeypatch, tmp_path):
    """Point the index at a temp dir with a deterministic, offline embedder."""
    monkeypatch.setattr(rag_index, "RAG_INDEX_DIR", tmp_path)
    monkeypatch.setattr(rag_index, "_EMBEDDINGS_PATH", tmp_path / "embeddings.npy")
    monkeypatch.setattr(rag_index, "_CHUNKS_PATH", tmp_path / "chunks.jsonl")
    monkeypatch.setattr(rag_index, "_MANIFEST_PATH", tmp_path / "manifest.json")
    monkeypatch.setattr(rag_index, "embed_texts", _fake_embed_texts)
    monkeypatch.setattr(rag_index, "embed_query", _fake_embed_query)
    monkeypatch.setattr(rag_index, "load_chunks", lambda: list(_CHUNKS))
    rag_index.load_index.cache_clear()
    monkeypatch.setattr(rag_retrieve, "_semantic_disabled", False)
    yield tmp_path
    rag_index.load_index.cache_clear()


def test_chunk_text_respects_size_and_overlap():
    text = "palabra " * 400  # ~3200 chars
    chunks = chunk_text(text, size=100, overlap=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 100 for chunk in chunks)
    # Consecutive chunks advance by size - overlap, so they share the overlap region.
    assert chunks[1].startswith(chunks[0][80:])


def test_chunk_text_empty_returns_empty():
    assert chunk_text("   ") == []


def test_score_counts_token_overlap():
    assert rag_retrieve.score("perro gato", "el perro y el perro") == 1
    assert rag_retrieve.score("avion", "el gato duerme") == 0


def test_semantic_retrieve_ranks_by_cosine(fake_index):
    results = rag_index.semantic_retrieve("donde esta el perro", top_k=2)
    assert results, "expected at least one retrieved chunk"
    assert results[0]["source"] == "a.md"
    assert results[0]["score"] == pytest.approx(1.0)
    assert "score" in results[0]


def test_semantic_retrieve_top_k_caps_at_corpus_size(fake_index):
    results = rag_index.semantic_retrieve("gato", top_k=10)
    assert len(results) == len(_CHUNKS)
    assert results[0]["source"] == "b.md"


def test_index_is_cached_and_rebuilds_explicitly_on_corpus_change(fake_index, monkeypatch):
    first = rag_index.build_index()
    manifest = json.loads((fake_index / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["fingerprint"] == first["fingerprint"]
    assert manifest["count"] == len(_CHUNKS)

    # Evaluation loads an existing index as-is. Rebuilding after a corpus change is
    # explicit so a benchmark run cannot silently change its retrieval artifact.
    changed = _CHUNKS + [{"source": "d.md", "kind": "markdown", "chunk_id": 0, "text": "el perro ladra"}]
    monkeypatch.setattr(rag_index, "load_chunks", lambda: list(changed))
    rag_index.load_index.cache_clear()
    embeddings, chunks = rag_index.load_index()
    assert embeddings.shape[0] == len(_CHUNKS)

    rebuilt = rag_index.build_index()
    embeddings, chunks = rag_index.load_index()
    assert embeddings.shape[0] == len(changed)
    new_manifest = json.loads((fake_index / "manifest.json").read_text(encoding="utf-8"))
    assert new_manifest["fingerprint"] != first["fingerprint"]
    assert rebuilt["fingerprint"] == new_manifest["fingerprint"]


def test_retrieve_falls_back_to_lexical_without_embeddings(monkeypatch, tmp_path):
    def _raise(_texts):
        raise EmbeddingError("no api key")

    monkeypatch.setattr(rag_index, "RAG_INDEX_DIR", tmp_path)
    monkeypatch.setattr(rag_index, "_EMBEDDINGS_PATH", tmp_path / "embeddings.npy")
    monkeypatch.setattr(rag_index, "_CHUNKS_PATH", tmp_path / "chunks.jsonl")
    monkeypatch.setattr(rag_index, "_MANIFEST_PATH", tmp_path / "manifest.json")
    monkeypatch.setattr(rag_index, "embed_texts", _raise)
    monkeypatch.setattr(rag_index, "load_chunks", lambda: list(_CHUNKS))
    rag_index.load_index.cache_clear()
    monkeypatch.setattr(rag_retrieve, "_semantic_disabled", False)
    monkeypatch.setattr(rag_retrieve, "load_chunks", lambda: list(_CHUNKS))

    results = rag_retrieve.retrieve("el perro corre", top_k=1)
    assert results
    assert results[0]["source"] == "a.md"
    # Failure should disable semantic retrieval for subsequent calls.
    assert rag_retrieve._semantic_disabled is True
