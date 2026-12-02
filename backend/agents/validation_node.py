"""Agent 5: Validation Agent — checks grounding, order IDs, numeric prices, and evidence sufficiency."""

from __future__ import annotations

import time
from typing import Any, Dict

from agents.validation_agent import validate_answer_detailed
from backend.agents.state import OrchestratorState


def run_validation_agent(state: OrchestratorState) -> Dict[str, Any]:
    """Validate draft answer against retrieved context chunks."""
    t0 = time.perf_counter()
    draft = state.get("draft_answer") or ""
    context = state.get("context_text") or ""
    is_unknown = bool(state.get("is_unknown_answer"))

    if is_unknown:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 5,
            "agent_name": "Validation Agent",
            "status": "skipped",
            "duration_ms": duration_ms,
            "input_summary": "Insufficient-evidence response",
            "output_summary": "Skipped validation (no factual claim made)",
            "error_detail": None,
        }
        return {
            "validation_passed": True,
            "validation_status": "insufficient_evidence",
            "validation_issues": [],
            "validation_ms": duration_ms,
            "steps": [*(state.get("steps") or []), step],
        }

    result = validate_answer_detailed(draft, context)
    passed = bool(result["passed"])
    issues = list(result.get("issues") or [])
    status = "passed" if passed else "failed"

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    step = {
        "step_order": 5,
        "agent_name": "Validation Agent",
        "status": "completed",
        "duration_ms": duration_ms,
        "input_summary": f"Draft answer ({len(draft)} chars)",
        "output_summary": str(result["message"]),
        "error_detail": "; ".join(issues) if issues else None,
    }
    return {
        "validation_passed": passed,
        "validation_status": status,
        "validation_issues": issues,
        "validation_ms": duration_ms,
        "steps": [*(state.get("steps") or []), step],
    }
