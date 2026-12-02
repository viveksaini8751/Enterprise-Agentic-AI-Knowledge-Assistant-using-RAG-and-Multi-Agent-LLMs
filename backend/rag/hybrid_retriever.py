"""Hybrid retrieval (exact + semantic ChromaDB + BM25) with deterministic reranking."""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from backend.core.config import get_settings
from backend.core.logging import get_logger
from rag.document_loader import get_order_index
from rag.embedding import embed_query
from rag.retriever import extract_order_id_from_question
from rag.vector_store import get_collection

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall((text or "").lower())


@dataclass
class RetrievedChunk:
    """Structured retrieved chunk with multi-signal relevance scores."""

    chunk_id: str
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    semantic_score: float = 0.0
    bm25_score: float = 0.0
    rerank_score: float = 0.0
    match_type: str = "hybrid"


class _BM25CorpusIndex:
    """Thread-safe lazy BM25 index synced with ChromaDB collection count."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._bm25: Optional[BM25Okapi] = None
        self._ids: List[str] = []
        self._docs: List[str] = []
        self._metas: List[Dict[str, Any]] = []
        self._indexed_count: int = -1

    def invalidate(self) -> None:
        with self._lock:
            self._bm25 = None
            self._indexed_count = -1

    def _ensure_built(self) -> None:
        collection = get_collection()
        current_count = collection.count()
        if self._bm25 is not None and self._indexed_count == current_count:
            return

        if current_count == 0:
            self._ids, self._docs, self._metas = [], [], []
            self._bm25 = None
            self._indexed_count = 0
            return

        records = collection.get(include=["documents", "metadatas"])
        ids = records.get("ids") or []
        docs = records.get("documents") or []
        metas = records.get("metadatas") or [{} for _ in docs]

        tokenized = [_tokenize(doc) for doc in docs]
        self._ids = ids
        self._docs = docs
        self._metas = [m or {} for m in metas]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None
        self._indexed_count = current_count
        logger.info("Built BM25 index over %d chunks", len(docs))

    def search(
        self,
        query: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievedChunk]:
        with self._lock:
            self._ensure_built()
            if self._bm25 is None or not self._docs:
                return []

            query_tokens = _tokenize(query)
            if not query_tokens:
                return []

            raw_scores = self._bm25.get_scores(query_tokens)
            max_score = float(max(raw_scores)) if len(raw_scores) else 0.0
            if max_score <= 0.0:
                return []

            ranked_indices = sorted(
                range(len(raw_scores)),
                key=lambda idx: raw_scores[idx],
                reverse=True,
            )

            results: List[RetrievedChunk] = []
            for idx in ranked_indices:
                score = float(raw_scores[idx])
                if score <= 0.0:
                    break
                meta = self._metas[idx]
                if filters and not _matches_filters(meta, filters):
                    continue
                norm_score = min(1.0, score / max_score)
                results.append(
                    RetrievedChunk(
                        chunk_id=self._ids[idx],
                        text=self._docs[idx],
                        metadata=meta,
                        bm25_score=round(norm_score, 4),
                        match_type="bm25",
                    )
                )
                if len(results) >= top_k:
                    break
            return results


_BM25_INDEX = _BM25CorpusIndex()


def invalidate_bm25_index() -> None:
    """Invalidate the cached BM25 index after document uploads, deletions, or re-indexing."""
    _BM25_INDEX.invalidate()


def _matches_filters(metadata: Dict[str, Any], filters: Dict[str, Any]) -> bool:
    for key, expected in filters.items():
        if expected is None or expected == "":
            continue
        actual = metadata.get(key)
        if str(actual).lower() != str(expected).lower():
            return False
    return True


def rerank_chunks(
    query: str,
    candidates: List[RetrievedChunk],
    top_k: int = 5,
    min_score: float = 0.0,
) -> List[RetrievedChunk]:
    """Deterministically rerank retrieved chunks by lexical coverage, exact entities, and fusion score."""
    if not candidates:
        return []

    query_tokens = set(_tokenize(query))
    order_id = extract_order_id_from_question(query)
    seen_texts = set()
    scored: List[RetrievedChunk] = []

    for chunk in candidates:
        norm_text = " ".join(chunk.text.lower().split())
        if norm_text in seen_texts:
            continue
        seen_texts.add(norm_text)

        chunk_tokens = set(_tokenize(chunk.text))
        overlap_ratio = (
            len(query_tokens & chunk_tokens) / max(1, len(query_tokens))
            if query_tokens
            else 0.0
        )

        exact_boost = 0.0
        if chunk.match_type == "exact_order_lookup":
            exact_boost = 0.5
        elif order_id and order_id in chunk.text:
            exact_boost = 0.35

        combined = (
            0.50 * chunk.semantic_score
            + 0.30 * chunk.bm25_score
            + 0.20 * overlap_ratio
            + exact_boost
        )
        chunk.rerank_score = round(min(1.0, combined), 4)
        if chunk.rerank_score >= min_score:
            scored.append(chunk)

    scored.sort(key=lambda item: item.rerank_score, reverse=True)
    return scored[:top_k]


def hybrid_search(
    query: str,
    top_k: Optional[int] = None,
    mode: str = "hybrid",
    filters: Optional[Dict[str, Any]] = None,
    use_reranker: bool = True,
) -> Dict[str, Any]:
    """Execute exact, semantic, BM25, or hybrid retrieval with optional reranking."""
    settings = get_settings()
    k = top_k or settings.top_k
    candidate_k = max(k * 2, settings.candidate_k)
    t_start = time.perf_counter()

    order_id = extract_order_id_from_question(query)
    merged: Dict[str, RetrievedChunk] = {}

    # 1. Exact order lookup fast path
    if order_id and not (filters and filters.get("document_id")):
        order_index = get_order_index(settings.default_csv_path)
        for doc in order_index.get(order_id, []):
            meta = {
                "document_id": f"csv_{doc['id']}",
                "row_id": str(doc["id"]),
                "label": doc.get("label", "document"),
                "source_name": doc.get("source_name", "company-document-text.csv"),
                "order_id": order_id,
                "match_type": "exact_order_lookup",
            }
            if filters and not _matches_filters(meta, filters):
                continue
            cid = f"{doc['id']}_0"
            merged[cid] = RetrievedChunk(
                chunk_id=cid,
                text=doc["text"],
                metadata=meta,
                semantic_score=1.0,
                bm25_score=1.0,
                rerank_score=1.0,
                match_type="exact_order_lookup",
            )

    # 2. Semantic search via ChromaDB
    if mode in {"semantic", "hybrid"} and not merged:
        collection = get_collection()
        total = collection.count()
        if total > 0:
            where_clause = None
            if filters:
                active = {key: val for key, val in filters.items() if val is not None and val != ""}
                if len(active) == 1:
                    where_clause = active
                elif len(active) > 1:
                    where_clause = {"$and": [{key: val} for key, val in active.items()]}

            q_vec = embed_query(query)
            q_kwargs: Dict[str, Any] = {
                "query_embeddings": [q_vec],
                "n_results": min(candidate_k, total),
                "include": ["documents", "metadatas", "distances"],
            }
            if where_clause:
                q_kwargs["where"] = where_clause

            sem_res = collection.query(**q_kwargs)
            ids = (sem_res.get("ids") or [[]])[0]
            docs = (sem_res.get("documents") or [[]])[0]
            metas = (sem_res.get("metadatas") or [[]])[0]
            dists = (sem_res.get("distances") or [[]])[0]

            for cid, doc_text, meta, dist in zip(ids, docs, metas, dists):
                sem_score = round(max(0.0, 1.0 - float(dist)), 4)
                merged[cid] = RetrievedChunk(
                    chunk_id=cid,
                    text=doc_text,
                    metadata=meta or {},
                    semantic_score=sem_score,
                    match_type="semantic",
                )

    # 3. Keyword search via BM25
    if mode in {"keyword", "bm25", "hybrid"} and not (merged and order_id):
        bm25_hits = _BM25_INDEX.search(query, top_k=candidate_k, filters=filters)
        for hit in bm25_hits:
            existing = merged.get(hit.chunk_id)
            if existing:
                existing.bm25_score = hit.bm25_score
                existing.match_type = "hybrid"
            else:
                merged[hit.chunk_id] = hit

    candidates = list(merged.values())
    t_retrieval_ms = round((time.perf_counter() - t_start) * 1000, 2)

    t_rerank_start = time.perf_counter()
    if use_reranker:
        final_chunks = rerank_chunks(
            query,
            candidates,
            top_k=k,
            min_score=settings.min_relevance_score if mode != "keyword" else 0.0,
        )
    else:
        for c in candidates:
            c.rerank_score = round(
                settings.hybrid_alpha * c.semantic_score
                + (1.0 - settings.hybrid_alpha) * c.bm25_score,
                4,
            )
        candidates.sort(key=lambda item: item.rerank_score, reverse=True)
        final_chunks = candidates[:k]
    t_rerank_ms = round((time.perf_counter() - t_rerank_start) * 1000, 2)

    return {
        "chunks": final_chunks,
        "candidate_count": len(candidates),
        "retrieval_ms": t_retrieval_ms,
        "rerank_ms": t_rerank_ms,
        "mode": mode,
    }
