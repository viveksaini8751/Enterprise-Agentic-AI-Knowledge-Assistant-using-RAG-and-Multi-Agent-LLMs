"""Agent 7: Response Composer Agent — formats final answer, citations, metadata, and follow-ups."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from agents.knowledge_agent import extract_source_details
from backend.agents.answer_node import UNKNOWN_ANSWER_TEXT
from backend.agents.state import OrchestratorState


def _build_follow_ups(question: str, details: Dict[str, str], chunks: List[Dict[str, Any]]) -> List[str]:
    if not chunks:
        return [
            "Which order IDs or invoices are available in the knowledge base?",
            "Show recent stock report summaries.",
        ]

    suggestions: List[str] = []
    order_id = details.get("Order ID")
    q_lower = question.lower()
    if order_id:
        if "price" not in q_lower and "total" not in q_lower:
            suggestions.append(f"What is the total price for order {order_id}?")
        if "customer" not in q_lower:
            suggestions.append(f"Who is the customer for order {order_id}?")
        if "date" not in q_lower:
            suggestions.append(f"What is the order date and shipping country for order {order_id}?")
        if "product" not in q_lower:
            suggestions.append(f"Which products were included in order {order_id}?")
    else:
        top_label = chunks[0].get("metadata", {}).get("label", "document")
        suggestions.append(f"Summarize key metrics from related {top_label} records.")
        suggestions.append("Which customers or products appear most frequently in these results?")

    return suggestions[:3]


def _confidence_label(score: float, is_unknown: bool, validation_passed: bool) -> str:
    if is_unknown or not validation_passed:
        return "low"
    if score >= 0.70:
        return "high"
    if score >= 0.40:
        return "medium"
    return "low"


def run_response_composer(state: OrchestratorState) -> Dict[str, Any]:
    """Compose structured final answer with verifiable citations and follow-up suggestions."""
    t0 = time.perf_counter()
    blocked_reason = state.get("blocked_reason")
    question = state.get("question", "")
    chunks = state.get("reranked_chunks") or []
    draft = state.get("draft_answer") or UNKNOWN_ANSWER_TEXT
    is_unknown = bool(state.get("is_unknown_answer"))
    validation_passed = bool(state.get("validation_passed", True))
    validation_issues = state.get("validation_issues") or []
    fact_check_passed = bool(state.get("fact_check_passed", True))
    contradictions = state.get("contradictions") or []
    confidence_score = float(state.get("confidence_score") or 0.0)

    if blocked_reason:
        final_answer = "Your query could not be processed because it triggered prompt-injection protection."
        sources: List[Dict[str, Any]] = []
        details: Dict[str, str] = {}
        follow_ups: List[str] = ["Ask a direct factual question about company orders, invoices, or reports."]
        conf_label = "blocked"
        validation_status = "blocked"
    else:
        if not validation_passed:
            issues_text = "; ".join(validation_issues) or "Unverified numeric or entity claim."
            final_answer = (
                f"{UNKNOWN_ANSWER_TEXT}\n\n"
                f"_Validation note: Draft answer was rejected because it could not be verified against retrieved evidence ({issues_text})._"
            )
            is_unknown = True
        elif not fact_check_passed and contradictions:
            final_answer = (
                f"{draft}\n\n"
                f"_Fact-check warning: {'; '.join(contradictions)}_"
            )
        else:
            final_answer = draft

        sources = []
        for idx, chunk in enumerate(chunks, start=1):
            meta = chunk.get("metadata") or {}
            sources.append(
                {
                    "rank": idx,
                    "chunk_id": chunk.get("chunk_id"),
                    "document_id": meta.get("document_id"),
                    "source_name": meta.get("source_name", "company-document-text.csv"),
                    "label": meta.get("label", "document"),
                    "order_id": meta.get("order_id"),
                    "relevance_score": chunk.get("rerank_score", 0.0),
                    "semantic_score": chunk.get("semantic_score", 0.0),
                    "bm25_score": chunk.get("bm25_score", 0.0),
                    "match_type": chunk.get("match_type", "hybrid"),
                    "excerpt": chunk.get("text", ""),
                }
            )

        combined_text = "\n\n".join(c.get("text", "") for c in chunks)
        details = extract_source_details(combined_text) if combined_text else {}
        follow_ups = _build_follow_ups(question, details, chunks)
        conf_label = _confidence_label(confidence_score, is_unknown, validation_passed)
        validation_status = state.get("validation_status") or "passed"

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 7,
        "agent_name": "Response Composer Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"Validation={validation_status}, Sources={len(sources)}",
        "output_summary": f"Composed response with {len(sources)} citations and {len(follow_ups)} follow-ups",
        "error_detail": None,
    }
    return {
        "final_answer": final_answer,
        "is_unknown_answer": is_unknown,
        "sources": sources,
        "source_details": details,
        "follow_up_questions": follow_ups,
        "confidence_label": conf_label,
        "validation_status": validation_status,
        "steps": [*(state.get("steps") or []), step],
    }
