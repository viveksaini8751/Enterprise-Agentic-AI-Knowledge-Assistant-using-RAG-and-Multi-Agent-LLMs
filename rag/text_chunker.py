"""Configurable text chunking utilities preserving document metadata."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from rag.document_loader import load_csv


def create_chunks(text: str, chunk_size: int = 100, overlap: int = 20) -> List[str]:
    """Split text into overlapping word-based chunks with boundary safety."""
    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")

    safe_overlap = max(0, min(overlap, chunk_size - 1))
    words = text.split()
    if len(words) <= chunk_size:
        return [" ".join(words)]

    chunks: List[str] = []
    start = 0
    step = chunk_size - safe_overlap

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk:
            chunks.append(chunk)
        if end >= len(words):
            break
        start += step

    return chunks


def chunk_document_records(
    documents: List[Dict[str, Any]],
    chunk_size: int = 120,
    overlap: int = 20,
) -> List[Dict[str, Any]]:
    """Chunk structured document records while preserving metadata for citations."""
    chunk_records: List[Dict[str, Any]] = []

    for doc in documents:
        doc_id = str(doc.get("document_id") or doc.get("id", "unknown"))
        text = str(doc.get("text", "")).strip()
        if not text:
            continue

        chunks = create_chunks(text, chunk_size=chunk_size, overlap=overlap)
        for idx, chunk_text in enumerate(chunks):
            chunk_records.append(
                {
                    "chunk_id": f"{doc_id}_{idx}",
                    "document_id": doc_id,
                    "chunk_index": idx,
                    "text": chunk_text,
                    "label": str(doc.get("label", "document")),
                    "source_name": str(doc.get("source_name", "company-document-text.csv")),
                }
            )

    return chunk_records


if __name__ == "__main__":
    default_csv = Path(__file__).resolve().parents[1] / "data" / "company-document-text.csv"
    docs = load_csv(default_csv)
    all_chunks = chunk_document_records(docs, chunk_size=100, overlap=20)

    print("Chunking Successful!")
    print("Total Documents:", len(docs))
    print("Total Chunks:", len(all_chunks))

    if all_chunks:
        print("\nFirst Chunk:")
        print(all_chunks[0]["text"])
