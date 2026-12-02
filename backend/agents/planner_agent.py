"""Agent 1: Query Planner Agent — deterministic intent classification, entity extraction, and strategy selection."""

from __future__ import annotations

import re
import time
from typing import Any, Dict

from backend.agents.state import OrchestratorState
from backend.core.security import contains_prompt_injection
from rag.retriever import extract_order_id_from_question

_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{4}-\d{2})\b")
_CATEGORY_KEYWORDS = {
    "invoice": ("invoice", "billing", "totalprice"),
    "ShippingOrder": ("shipping", "shipped", "shipper", "freight", "delivery"),
    "purchase Order": ("purchase order", "po "),
    "report": ("stock report", "inventory", "units in stock", "units sold", "category"),
}


def run_query_planner(state: OrchestratorState) -> Dict[str, Any]:
    """Plan retrieval strategy, extract entities, and guard against prompt injection."""
    t0 = time.perf_counter()
    question = (state.get("question") or "").strip()
    requested_mode = state.get("retrieval_mode") or "hybrid"
    user_filters = dict(state.get("filters") or {})

    if contains_prompt_injection(question):
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 1,
            "agent_name": "Query Planner Agent",
            "status": "completed",
            "duration_ms": duration_ms,
            "input_summary": f"Query ({len(question)} chars)",
            "output_summary": "Blocked potential prompt-injection attempt",
            "error_detail": None,
        }
        return {
            "intent": "prompt_injection_blocked",
            "strategy": "none",
            "entities": {},
            "planned_filters": user_filters,
            "blocked_reason": "Prompt injection attempt detected and rejected.",
            "planning_ms": duration_ms,
            "steps": [*(state.get("steps") or []), step],
        }

    order_id = extract_order_id_from_question(question)
    dates = _DATE_RE.findall(question)
    q_lower = question.lower()

    inferred_label = None
    for label, keywords in _CATEGORY_KEYWORDS.items():
        if any(kw in q_lower for kw in keywords):
            inferred_label = label
            break

    entities: Dict[str, Any] = {}
    if order_id:
        entities["order_id"] = order_id
    if dates:
        entities["dates"] = dates
    if inferred_label:
        entities["inferred_label"] = inferred_label

    if order_id:
        intent = "exact_order_lookup"
        strategy = "exact_plus_hybrid"
    elif inferred_label == "report":
        intent = "report_analysis"
        strategy = requested_mode
    elif state.get("conversation_history"):
        intent = "contextual_followup"
        strategy = requested_mode
    else:
        intent = "semantic_qa"
        strategy = requested_mode

    planned_filters = dict(user_filters)

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 1,
        "agent_name": "Query Planner Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"Query: '{question[:80]}'",
        "output_summary": f"Intent={intent}, Strategy={strategy}, Entities={entities or 'none'}",
        "error_detail": None,
    }
    return {
        "intent": intent,
        "strategy": strategy,
        "entities": entities,
        "planned_filters": planned_filters,
        "blocked_reason": None,
        "planning_ms": duration_ms,
        "steps": [*(state.get("steps") or []), step],
    }
