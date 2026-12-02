"""Agent 3: Reranking Agent — multi-signal ranking, deduplication, and context compression."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from backend.agents.state import OrchestratorState
from backend.core.config import get_settings
from backend.rag.hybrid_retriever import RetrievedChunk, rerank_chunks


def _compress_context(chunks: List[RetrievedChunk], max_words: int = 900) -> str:
    """Assemble ranked chunks into bounded, source-tagged context within token limits."""
    blocks: List[str] = []
    used_words = 0

    for idx, chunk in enumerate(chunks, start=1):
        source = chunk.metadata.get("source_name", "document")
        label = chunk.metadata.get("label", "general")
        header = f"[Source {idx} | {source} | {label} | score={chunk.rerank_score:.2f}]"
        words = chunk.text.split()
        remaining = max_words - used_words
        if remaining <= 20:
            break
        snippet = " ".join(words[:remaining]) if len(words) > remaining else chunk.text
        used_words += min(len(words), remaining)
        blocks.append(f"{header}\n{snippet}")

    return "\n\n".join(blocks)


def run_reranking_agent(state: OrchestratorState) -> Dict[str, Any]:
    """Rerank candidate chunks, filter irrelevant noise, and build compressed context."""
    t0 = time.perf_counter()
    settings = get_settings()
    question = state.get("question", "")
    raw_candidates = state.get("candidate_chunks") or []
    top_k = state.get("top_k") or settings.top_k
    use_reranker = state.get("use_reranker", True)

    candidates = [
        RetrievedChunk(
            chunk_id=item["chunk_id"],
            text=item["text"],
            metadata=item.get("metadata") or {},
            semantic_score=float(item.get("semantic_score", 0.0)),
            bm25_score=float(item.get("bm25_score", 0.0)),
            rerank_score=float(item.get("rerank_score", 0.0)),
            match_type=item.get("match_type", "hybrid"),
        )
        for item in raw_candidates
    ]

    if use_reranker:
        ranked = rerank_chunks(
            question,
            candidates,
            top_k=top_k,
            min_score=settings.min_relevance_score,
        )
    else:
        for chunk in candidates:
            chunk.rerank_score = round(
                settings.hybrid_alpha * chunk.semantic_score
                + (1.0 - settings.hybrid_alpha) * chunk.bm25_score,
                4,
            )
        candidates.sort(key=lambda c: c.rerank_score, reverse=True)
        ranked = candidates[:top_k]

    context_text = _compress_context(ranked)
    top_score = ranked[0].rerank_score if ranked else 0.0
    serialized = [
        {
            "chunk_id": c.chunk_id,
            "text": c.text,
            "metadata": c.metadata,
            "semantic_score": c.semantic_score,
            "bm25_score": c.bm25_score,
            "rerank_score": c.rerank_score,
            "match_type": c.match_type,
        }
        for c in ranked
    ]

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 3,
        "agent_name": "Reranking Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"{len(candidates)} candidate chunks",
        "output_summary": f"Selected {len(ranked)} chunks (top_score={top_score:.2f})",
        "error_detail": None,
    }
    return {
        "reranked_chunks": serialized,
        "context_text": context_text,
        "confidence_score": round(top_score, 4),
        "rerank_ms": duration_ms,
        "steps": [*(state.get("steps") or []), step],
    }
