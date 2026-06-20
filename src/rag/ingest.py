from __future__ import annotations

from pathlib import Path

from config import RAG_CHUNK_OVERLAP, RAG_CHUNK_SIZE, RAG_DOCS_DIR, RAG_PDFS_DIR


def load_documents(docs_dir: Path = RAG_DOCS_DIR) -> list[dict]:
    docs = []
    for path in sorted(docs_dir.glob("*.md")):
        docs.append({"source": path.name, "kind": "markdown", "text": path.read_text(encoding="utf-8")})
    for path in sorted(docs_dir.glob("*.txt")):
        docs.append({"source": path.name, "kind": "text", "text": path.read_text(encoding="utf-8")})
    for path in sorted(RAG_PDFS_DIR.glob("*.pdf")):
        docs.extend(load_pdf_pages(path))
    return docs


def load_pdf_pages(path: Path) -> list[dict]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install pypdf to ingest RAG PDFs: pip install -r requirements.txt") from exc

    reader = PdfReader(str(path))
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append({"source": f"{path.name}:p{page_number}", "kind": "pdf", "text": text})
    return pages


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
        for idx, chunk in enumerate(chunk_text(doc["text"], size=RAG_CHUNK_SIZE, overlap=RAG_CHUNK_OVERLAP)):
            chunks.append(
                {
                    "source": doc["source"],
                    "kind": doc["kind"],
                    "chunk_id": idx,
                    "text": chunk,
                }
            )
    return chunks
