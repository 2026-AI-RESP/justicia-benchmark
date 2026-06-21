from __future__ import annotations

from rag.index import build_index


def main() -> None:
    summary = build_index()
    print(
        f"Built RAG index: {summary['count']} chunks "
        f"(fingerprint {summary['fingerprint'][:12]})."
    )


if __name__ == "__main__":
    main()
