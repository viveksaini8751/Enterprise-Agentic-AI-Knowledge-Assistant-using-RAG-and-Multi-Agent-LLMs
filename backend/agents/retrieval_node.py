"""Agent 2: Retrieval Agent — executes hybrid semantic + BM25 + exact lookup search."""

from __future__ import annotations

import time
from typing import Any, Dict

from backend.agents.state import OrchestratorState
from backend.core.config import get_settings
from backend.rag.hybrid_retriever import hybrid_search


def run_retrieval_agent(state: OrchestratorState) -> Dict[str, Any]:
    """Retrieve candidate chunks from ChromaDB, BM25, and exact order index."""
    t0 = time.perf_counter()
    settings = get_settings()
    question = state.get("question", "")
    mode = state.get("retrieval_mode") or "hybrid"
    filters = state.get("planned_filters") or {}
    top_k = state.get("top_k") or settings.top_k

    search_result = hybrid_search(
        query=question,
        top_k=max(top_k * 2, settings.candidate_k),
        mode=mode,
        filters=filters or None,
        use_reranker=False,
    )

    chunks = [
        {
            "chunk_id": c.chunk_id,
            "text": c.text,
            "metadata": c.metadata,
            "semantic_score": c.semantic_score,
            "bm25_score": c.bm25_score,
            "rerank_score": c.rerank_score,
            "match_type": c.match_type,
        }
        for c in search_result["chunks"]
    ]

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 2,
        "agent_name": "Retrieval Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"Mode={mode}, Filters={filters or 'none'}",
        "output_summary": f"Retrieved {len(chunks)} candidate chunks",
        "error_detail": None,
    }
    return {
        "candidate_chunks": chunks,
        "retrieval_ms": duration_ms,
        "steps": [*(state.get("steps") or []), step],
    }
