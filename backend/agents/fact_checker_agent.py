"""Agent 6: Fact Checker Agent — contradiction detection and factual consistency verification."""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Set

from backend.agents.state import OrchestratorState

_ORDER_PRICE_RE = re.compile(
    r"order\s+id\s+(\d+).*?total\s*price\s+(?:total\s*price\s+)?(\d+(?:[.\s]\d+)?)",
    re.IGNORECASE | re.DOTALL,
)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def run_fact_checker_agent(state: OrchestratorState) -> Dict[str, Any]:
    """Detect contradictions across retrieved evidence and verify factual consistency."""
    t0 = time.perf_counter()
    answer = state.get("draft_answer") or ""
    chunks = state.get("reranked_chunks") or []
    is_unknown = bool(state.get("is_unknown_answer"))

    if is_unknown or not chunks:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 6,
            "agent_name": "Fact Checker Agent",
            "status": "skipped" if is_unknown else "completed",
            "duration_ms": duration_ms,
            "input_summary": "No claims to fact-check",
            "output_summary": "Skipped (insufficient evidence)",
            "error_detail": None,
        }
        return {
            "fact_check_passed": True,
            "fact_check_status": "skipped",
            "contradictions": [],
            "steps": [*(state.get("steps") or []), step],
        }

    contradictions: List[str] = []
    # Check if retrieved chunks disagree on total price for the same order ID
    prices_by_order: Dict[str, Set[str]] = {}
    for chunk in chunks:
        text = " ".join(chunk.get("text", "").split())
        for oid, raw_price in _ORDER_PRICE_RE.findall(text):
            norm_price = raw_price.strip().replace(" ", ".")
            try:
                norm_price = str(float(norm_price))
            except ValueError:
                pass
            prices_by_order.setdefault(oid, set()).add(norm_price)

    for oid, found_prices in prices_by_order.items():
        if len(found_prices) > 1:
            contradictions.append(
                f"Conflicting total prices found across sources for order {oid}: {sorted(found_prices)}"
            )

    # Check whether explicit ISO dates in the answer exist in retrieved chunks
    combined_context = " ".join(c.get("text", "") for c in chunks)
    context_dates = set(_DATE_RE.findall(combined_context))
    answer_dates = _DATE_RE.findall(answer)
    for dt in answer_dates:
        if dt not in context_dates:
            contradictions.append(f"Date '{dt}' in generated answer not found in retrieved evidence.")

    passed = len(contradictions) == 0
    status = "passed" if passed else "flagged"
    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 6,
        "agent_name": "Fact Checker Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"Answer ({len(answer)} chars) vs {len(chunks)} evidence chunks",
        "output_summary": "Consistent (0 contradictions)" if passed else f"Flagged {len(contradictions)} issue(s)",
        "error_detail": None,
    }
    return {
        "fact_check_passed": passed,
        "fact_check_status": status,
        "contradictions": contradictions,
        "steps": [*(state.get("steps") or []), step],
    }
