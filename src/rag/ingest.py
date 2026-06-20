from __future__ import annotations

from pathlib import Path

from config import RAG_DOCS_DIR


def load_documents(docs_dir: Path = RAG_DOCS_DIR) -> list[dict]:
    docs = []
    for path in sorted(docs_dir.glob("*.md")):
        docs.append({"source": str(path.name), "text": path.read_text(encoding="utf-8")})
    return docs


def chunk_text(text: str, size: int = 700, overlap: int = 120) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start : start + size])
        start += max(1, size - overlap)
    return chunks


def load_chunks() -> list[dict]:
    chunks = []
    for doc in load_documents():
        for idx, chunk in enumerate(chunk_text(doc["text"])):
            chunks.append({"source": doc["source"], "chunk_id": idx, "text": chunk})
    return chunks
