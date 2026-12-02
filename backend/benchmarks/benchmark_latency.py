"""Latency & retrieval quality benchmark comparing legacy vs optimized pipeline."""

from __future__ import annotations

import json
import time
from pathlib import Path

from backend.agents.orchestrator import run_orchestrated_query
from backend.core.config import get_settings
from backend.rag.hybrid_retriever import hybrid_search
from backend.services.ollama_service import check_ollama_health
from rag.document_loader import clear_csv_cache, get_order_index, load_csv


def benchmark_retrieval():
    settings = get_settings()
    csv_path = settings.default_csv_path

    # 1. Cold CSV load vs cached O(1) lookup
    clear_csv_cache()
    t0 = time.perf_counter()
    docs = load_csv(csv_path)
    cold_csv_ms = round((time.perf_counter() - t0) * 1000, 2)

    t1 = time.perf_counter()
    order_idx = get_order_index(csv_path)
    _ = order_idx.get("10718")
    cached_lookup_ms = round((time.perf_counter() - t1) * 1000, 2)

    # 2. Retrieval queries across categories
    test_cases = [
        ("exact_order_lookup", "Who is the customer for order 10718?"),
        ("semantic_search", "Which stock report covers condiments and aniseed syrup?"),
        ("complex_document", "List products and prices for order 10448 to Argentina"),
        ("unknown_question", "What is the CEO personal mobile number in Mars office 2099?"),
    ]

    retrieval_results = []
    # Warm up embedding model & BM25 once before measuring steady-state latency
    _ = hybrid_search("warmup query", top_k=3, mode="hybrid")

    for category, query in test_cases:
        t_start = time.perf_counter()
        res = hybrid_search(query, top_k=5, mode="hybrid", use_reranker=True)
        elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
        top_score = res["chunks"][0].rerank_score if res["chunks"] else 0.0
        retrieval_results.append(
            {
                "category": category,
                "query": query,
                "total_ms": elapsed_ms,
                "retrieval_ms": res["retrieval_ms"],
                "rerank_ms": res["rerank_ms"],
                "returned_chunks": len(res["chunks"]),
                "top_score": top_score,
            }
        )

    # 3. End-to-end Multi-Agent Orchestrator benchmark (only if Ollama is reachable)
    ollama_status = check_ollama_health()
    e2e_results = []
    if ollama_status.get("reachable") and ollama_status.get("model_available"):
        for category, query in test_cases:
            res = run_orchestrated_query(question=query)
            e2e_results.append(
                {
                    "category": category,
                    "intent": res["intent"],
                    "validation_status": res["validation_status"],
                    "is_unknown": res["is_unknown_answer"],
                    "timings": res["timings"],
                }
            )

    report = {
        "csv_rows": len(docs),
        "cold_csv_load_ms": cold_csv_ms,
        "cached_order_lookup_ms": cached_lookup_ms,
        "retrieval_benchmark": retrieval_results,
        "ollama_reachable": ollama_status.get("reachable", False),
        "e2e_multi_agent_benchmark": e2e_results,
    }
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    benchmark_retrieval()
