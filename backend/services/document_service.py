"""Document lifecycle service: upload, duplicate detection, indexing, re-indexing, and safe deletion."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.core.security import validate_upload_file
from backend.database.models import DocumentRecord
from backend.database.session import get_db_session
from backend.rag.hybrid_retriever import invalidate_bm25_index
from backend.rag.ingestion import (
    build_chunks_for_document,
    compute_content_hash,
    extract_document_content,
)
from rag.document_loader import load_csv
from rag.vector_store import delete_document_chunks, get_collection, upsert_chunks

logger = get_logger(__name__)

BUILTIN_CORPUS_ID = "builtin_company_csv"


def ensure_builtin_corpus_registered() -> None:
    """Register the built-in CSV dataset in SQL metadata without inventing stats."""
    settings = get_settings()
    csv_path = settings.default_csv_path
    if not csv_path.exists():
        return

    raw_bytes = csv_path.read_bytes()
    content_hash = compute_content_hash(raw_bytes)

    with get_db_session() as db:
        existing = db.get(DocumentRecord, BUILTIN_CORPUS_ID)
        if existing is not None:
            return

        docs = load_csv(csv_path)
        total_words = sum(len(d["text"].split()) for d in docs)
        preview = "\n".join(d["text"][:240] for d in docs[:3])
        collection_count = 0
        try:
            collection_count = get_collection().count()
        except Exception:
            collection_count = len(docs)

        record = DocumentRecord(
            id=BUILTIN_CORPUS_ID,
            filename=csv_path.name,
            file_type="csv",
            category="enterprise_corpus",
            file_size_bytes=len(raw_bytes),
            content_hash=content_hash,
            chunk_count=collection_count or len(docs),
            word_count=total_words,
            status="indexed" if collection_count > 0 else "pending_index",
            storage_path=str(csv_path.resolve()),
            preview_text=preview[:3000],
            metadata_json={"row_count": len(docs), "builtin": True},
        )
        db.add(record)


def ingest_uploaded_file(
    filename: str,
    content_bytes: bytes,
    category: str = "uploaded",
) -> Dict[str, Any]:
    """Validate, deduplicate, extract, chunk, embed, and store an uploaded document."""
    settings = get_settings()
    safe_name, _ = validate_upload_file(filename, content_bytes)
    try:
        extracted = extract_document_content(safe_name, content_bytes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if not extracted.text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No readable text could be extracted from '{safe_name}'. If this is a scanned image PDF, OCR is required.",
        )

    with get_db_session() as db:
        duplicate = (
            db.query(DocumentRecord)
            .filter(DocumentRecord.content_hash == extracted.content_hash)
            .first()
        )
        if duplicate is not None:
            return {
                "duplicate": True,
                "message": f"Duplicate content detected (matches '{duplicate.filename}').",
                "document": _serialize_document(duplicate),
            }

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    dest_path = settings.uploads_dir / f"{doc_id}_{safe_name}"
    dest_path.write_bytes(content_bytes)

    chunks = build_chunks_for_document(
        document_id=doc_id,
        extracted=extracted,
        category=category,
    )
    if not chunks:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document yielded 0 indexable chunks.",
        )

    upsert_chunks(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    invalidate_bm25_index()

    now = datetime.now(timezone.utc)
    with get_db_session() as db:
        record = DocumentRecord(
            id=doc_id,
            filename=safe_name,
            file_type=extracted.file_type,
            category=category,
            file_size_bytes=len(content_bytes),
            content_hash=extracted.content_hash,
            chunk_count=len(chunks),
            word_count=extracted.word_count,
            status="indexed",
            storage_path=str(dest_path.resolve()),
            preview_text=extracted.text[:4000],
            metadata_json=extracted.metadata,
            created_at=now,
            updated_at=now,
            last_indexed_at=now,
        )
        db.add(record)
        db.flush()
        payload = _serialize_document(record)

    return {
        "duplicate": False,
        "message": f"Uploaded and indexed '{safe_name}' ({len(chunks)} chunks).",
        "document": payload,
    }


def list_documents(
    search: Optional[str] = None,
    category: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List documents from metadata store with optional search and category filters."""
    ensure_builtin_corpus_registered()
    with get_db_session() as db:
        query = db.query(DocumentRecord)
        if category and category.lower() != "all":
            query = query.filter(DocumentRecord.category == category)
        if status_filter and status_filter.lower() != "all":
            query = query.filter(DocumentRecord.status == status_filter)
        records = query.order_by(DocumentRecord.created_at.desc()).all()

        if search and search.strip():
            term = search.strip().lower()
            records = [
                r
                for r in records
                if term in r.filename.lower()
                or term in r.category.lower()
                or term in r.file_type.lower()
            ]
        return [_serialize_document(r) for r in records]


def get_document_detail(document_id: str) -> Dict[str, Any]:
    """Retrieve full metadata and preview for a single document."""
    ensure_builtin_corpus_registered()
    with get_db_session() as db:
        record = db.get(DocumentRecord, document_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        return _serialize_document(record, include_detail=True)


def delete_document(document_id: str) -> Dict[str, Any]:
    """Safely delete a document and only its associated vector chunks."""
    if document_id == BUILTIN_CORPUS_ID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The built-in enterprise CSV corpus cannot be deleted via the UI.",
        )

    with get_db_session() as db:
        record = db.get(DocumentRecord, document_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        storage_path = record.storage_path
        filename = record.filename
        removed_chunks = delete_document_chunks(document_id)
        db.delete(record)

    if storage_path:
        Path(storage_path).unlink(missing_ok=True)
    invalidate_bm25_index()

    return {
        "deleted": True,
        "document_id": document_id,
        "filename": filename,
        "removed_chunks": removed_chunks,
    }


def reindex_document(document_id: str) -> Dict[str, Any]:
    """Re-extract and re-index a single document without disturbing unrelated documents."""
    with get_db_session() as db:
        record = db.get(DocumentRecord, document_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        storage_path = record.storage_path
        filename = record.filename
        category = record.category

    if document_id == BUILTIN_CORPUS_ID:
        from rag.vector_store import sync_default_csv_to_vector_store

        summary = sync_default_csv_to_vector_store(rebuild=False)
        invalidate_bm25_index()
        with get_db_session() as db:
            rec = db.get(DocumentRecord, document_id)
            if rec:
                rec.chunk_count = summary["collection_count"]
                rec.status = "indexed"
                rec.last_indexed_at = datetime.now(timezone.utc)
        return {"reindexed": True, "document_id": document_id, "summary": summary}

    if not storage_path or not Path(storage_path).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original uploaded file is missing on disk; cannot re-index.",
        )

    raw_bytes = Path(storage_path).read_bytes()
    extracted = extract_document_content(filename, raw_bytes)
    chunks = build_chunks_for_document(
        document_id=document_id,
        extracted=extracted,
        category=category,
    )

    delete_document_chunks(document_id)
    upsert_chunks(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    invalidate_bm25_index()

    with get_db_session() as db:
        rec = db.get(DocumentRecord, document_id)
        if rec:
            rec.chunk_count = len(chunks)
            rec.word_count = extracted.word_count
            rec.status = "indexed"
            rec.last_indexed_at = datetime.now(timezone.utc)
            rec.preview_text = extracted.text[:4000]
            payload = _serialize_document(rec)
        else:
            payload = {}

    return {"reindexed": True, "document_id": document_id, "chunk_count": len(chunks), "document": payload}


def _serialize_document(record: DocumentRecord, include_detail: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": record.id,
        "filename": record.filename,
        "file_type": record.file_type,
        "category": record.category,
        "file_size_bytes": record.file_size_bytes,
        "chunk_count": record.chunk_count,
        "word_count": record.word_count,
        "status": record.status,
        "created_at": record.created_at,
        "last_indexed_at": record.last_indexed_at,
    }
    if include_detail:
        data["content_hash"] = record.content_hash
        data["preview_text"] = record.preview_text
        data["metadata_json"] = record.metadata_json or {}
    return data
