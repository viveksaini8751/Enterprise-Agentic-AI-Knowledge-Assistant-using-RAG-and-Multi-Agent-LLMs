"""Agent 4: Answer Agent — context-grounded answer generation and safe unknown handling."""

from __future__ import annotations

import time
from typing import Any, Dict

from agents.answer_agent import generate_answer
from backend.agents.state import OrchestratorState

UNKNOWN_ANSWER_TEXT = "I could not find sufficient information in the available documents."


def _is_unknown_text(text: str) -> bool:
    lowered = (text or "").strip().lower()
    return (
        not lowered
        or "could not find sufficient information" in lowered
        or "information not found in the context" in lowered
        or "not available in the context" in lowered
    )


def run_answer_agent(state: OrchestratorState) -> Dict[str, Any]:
    """Generate a grounded answer or short-circuit safely when evidence is insufficient."""
    t0 = time.perf_counter()
    question = state.get("question", "")
    context_text = (state.get("context_text") or "").strip()
    chunks = state.get("reranked_chunks") or []
    history = state.get("conversation_history") or []

    if not chunks or not context_text:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 4,
            "agent_name": "Answer Agent",
            "status": "completed",
            "duration_ms": duration_ms,
            "input_summary": "0 context chunks available",
            "output_summary": "Returned standard insufficient-evidence response (skipped LLM)",
            "error_detail": None,
        }
        return {
            "draft_answer": UNKNOWN_ANSWER_TEXT,
            "is_unknown_answer": True,
            "llm_ms": duration_ms,
            "steps": [*(state.get("steps") or []), step],
        }

    try:
        answer_text = generate_answer(
            question=question,
            context=context_text,
            conversation_history=history,
        )
        is_unknown = _is_unknown_text(answer_text)
        if is_unknown:
            answer_text = UNKNOWN_ANSWER_TEXT

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 4,
            "agent_name": "Answer Agent",
            "status": "completed",
            "duration_ms": duration_ms,
            "input_summary": f"Question + {len(chunks)} ranked chunks",
            "output_summary": f"Generated {len(answer_text)} chars (unknown={is_unknown})",
            "error_detail": None,
        }
        return {
            "draft_answer": answer_text,
            "is_unknown_answer": is_unknown,
            "llm_ms": duration_ms,
            "steps": [*(state.get("steps") or []), step],
        }
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        step = {
            "step_order": 4,
            "agent_name": "Answer Agent",
            "status": "failed",
            "duration_ms": duration_ms,
            "input_summary": f"Question + {len(chunks)} ranked chunks",
            "output_summary": "LLM generation failed",
            "error_detail": str(exc),
        }
        return {
            "draft_answer": f"Unable to generate answer via Ollama: {exc}",
            "is_unknown_answer": True,
            "llm_ms": duration_ms,
            "steps": [*(state.get("steps") or []), step],
        }
