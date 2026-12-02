"""Persistent, non-destructive ChromaDB vector store manager."""

from __future__ import annotations

import argparse
import re
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from backend.core.config import get_settings
from backend.core.logging import get_logger
from rag.document_loader import load_csv
from rag.embedding import embed_texts
from rag.text_chunker import create_chunks

if TYPE_CHECKING:
    import chromadb

logger = get_logger(__name__)

_CHROMA_LOCK = threading.Lock()
_CLIENTS: Dict[str, "chromadb.PersistentClient"] = {}
_ORDER_ID_RE = re.compile(r"\b(?:invoice\s+)?order\s+id\s+(\d+)\b", re.IGNORECASE)


def get_chroma_client(persist_dir: Optional[str | Path] = None) -> "chromadb.PersistentClient":
    """Return a cached PersistentClient for ChromaDB."""
    settings = get_settings()
    target_dir = Path(persist_dir) if persist_dir else settings.chroma_persist_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    key = str(target_dir.resolve())

    with _CHROMA_LOCK:
        client = _CLIENTS.get(key)
        if client is None:
            import chromadb

            logger.info("Connecting to persistent ChromaDB at %s", key)
            client = chromadb.PersistentClient(path=key)
            _CLIENTS[key] = client
        return client


def get_collection(
    collection_name: Optional[str] = None,
    persist_dir: Optional[str | Path] = None,
):
    """Get or create the persistent ChromaDB collection without deleting existing data."""
    settings = get_settings()
    name = collection_name or settings.chroma_collection_name
    client = get_chroma_client(persist_dir)
    return client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )


def upsert_chunks(
    ids: List[str],
    documents: List[str],
    metadatas: Optional[List[Dict[str, Any]]] = None,
    embeddings: Optional[List[List[float]]] = None,
    collection_name: Optional[str] = None,
    persist_dir: Optional[str | Path] = None,
    batch_size: int = 256,
) -> int:
    """Safely upsert chunks in batches into ChromaDB without wiping existing records."""
    if not ids or not documents:
        return 0
    if len(ids) != len(documents):
        raise ValueError("ids and documents must have the same length")
    if metadatas is not None and len(metadatas) != len(documents):
        raise ValueError("metadatas and documents must have the same length")

    # Filter out any empty documents while keeping ids/metadatas aligned
    filtered_ids: List[str] = []
    filtered_docs: List[str] = []
    filtered_metas: Optional[List[Dict[str, Any]]] = [] if metadatas is not None else None

    for idx, doc in enumerate(documents):
        cleaned_doc = (doc or "").strip()
        if not cleaned_doc:
            continue
        filtered_ids.append(ids[idx])
        filtered_docs.append(cleaned_doc)
        if filtered_metas is not None and metadatas is not None:
            raw_meta = metadatas[idx] or {}
            filtered_metas.append(
                {
                    str(k): (v if isinstance(v, (str, int, float, bool)) else str(v))
                    for k, v in raw_meta.items()
                    if v is not None
                }
            )

    if not filtered_docs:
        return 0

    collection = get_collection(collection_name=collection_name, persist_dir=persist_dir)
    vectors = embeddings if embeddings is not None else embed_texts(filtered_docs)

    total_upserted = 0
    for start in range(0, len(filtered_ids), batch_size):
        end = start + batch_size
        kwargs: Dict[str, Any] = {
            "ids": filtered_ids[start:end],
            "documents": filtered_docs[start:end],
            "embeddings": vectors[start:end],
        }
        if filtered_metas is not None:
            kwargs["metadatas"] = filtered_metas[start:end]
        collection.upsert(**kwargs)
        total_upserted += len(filtered_ids[start:end])

    return total_upserted


def delete_document_chunks(
    document_id: str,
    collection_name: Optional[str] = None,
    persist_dir: Optional[str | Path] = None,
) -> int:
    """Safely delete only chunks belonging to the specified document_id."""
    collection = get_collection(collection_name=collection_name, persist_dir=persist_dir)
    existing = collection.get(where={"document_id": str(document_id)})
    matched_ids = existing.get("ids", []) if existing else []
    if not matched_ids:
        return 0
    collection.delete(ids=matched_ids)
    return len(matched_ids)


def collection_health(
    collection_name: Optional[str] = None,
    persist_dir: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Return live health metrics for the ChromaDB collection."""
    settings = get_settings()
    target_dir = str((Path(persist_dir) if persist_dir else settings.chroma_persist_dir).resolve())
    name = collection_name or settings.chroma_collection_name
    try:
        collection = get_collection(collection_name=name, persist_dir=target_dir)
        return {
            "status": "healthy",
            "collection": name,
            "count": collection.count(),
            "persist_dir": target_dir,
        }
    except Exception as exc:
        logger.exception("ChromaDB health check failed")
        return {
            "status": "unhealthy",
            "collection": name,
            "count": 0,
            "persist_dir": target_dir,
            "error": str(exc),
        }


def sync_default_csv_to_vector_store(
    csv_path: Optional[str | Path] = None,
    collection_name: Optional[str] = None,
    persist_dir: Optional[str | Path] = None,
    rebuild: bool = False,
) -> Dict[str, Any]:
    """Idempotently index the default CSV dataset into ChromaDB."""
    settings = get_settings()
    source_path = Path(csv_path) if csv_path else settings.default_csv_path
    name = collection_name or settings.chroma_collection_name
    client = get_chroma_client(persist_dir)

    if rebuild:
        try:
            client.delete_collection(name=name)
            logger.warning("Explicit rebuild requested: deleted collection %s", name)
        except Exception:
            pass

    collection = get_collection(collection_name=name, persist_dir=persist_dir)
    documents = load_csv(source_path)

    all_chunks: List[str] = []
    chunk_ids: List[str] = []
    metadatas: List[Dict[str, Any]] = []

    for document in documents:
        doc_id = f"csv_{document['id']}"
        chunks = create_chunks(
            document["text"],
            chunk_size=settings.chunk_size,
            overlap=settings.chunk_overlap,
        )
        order_match = _ORDER_ID_RE.search(" ".join(document["text"].split()))
        order_id = order_match.group(1) if order_match else ""

        for i, chunk in enumerate(chunks):
            chunk_id = f"{document['id']}_{i}"
            all_chunks.append(chunk)
            chunk_ids.append(chunk_id)
            meta: Dict[str, Any] = {
                "document_id": doc_id,
                "row_id": str(document["id"]),
                "chunk_index": i,
                "label": str(document.get("label", "document")),
                "source_name": source_path.name,
            }
            if order_id:
                meta["order_id"] = order_id
            metadatas.append(meta)

    existing_ids = set()
    if not rebuild and collection.count() > 0:
        existing_records = collection.get(ids=chunk_ids, include=[])
        existing_ids = set(existing_records.get("ids", [])) if existing_records else set()

    pending_indices = [idx for idx, cid in enumerate(chunk_ids) if cid not in existing_ids]
    if pending_indices:
        pending_ids = [chunk_ids[i] for i in pending_indices]
        pending_docs = [all_chunks[i] for i in pending_indices]
        pending_meta = [metadatas[i] for i in pending_indices]
        upsert_chunks(
            ids=pending_ids,
            documents=pending_docs,
            metadatas=pending_meta,
            collection_name=name,
            persist_dir=persist_dir,
        )

    return {
        "total_documents": len(documents),
        "total_chunks": len(all_chunks),
        "newly_indexed": len(pending_indices),
        "collection_count": collection.count(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sync default CSV documents to ChromaDB.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Explicitly delete and rebuild the collection from scratch.",
    )
    args = parser.parse_args()
    summary = sync_default_csv_to_vector_store(rebuild=args.rebuild)
    print("Data sync completed!", summary)
