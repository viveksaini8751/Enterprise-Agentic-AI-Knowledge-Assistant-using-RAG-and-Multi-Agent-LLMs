"""Agent 8: Knowledge Orchestrator — LangGraph state machine coordinating all specialized agents."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Generator, List, Optional

from langgraph.graph import END, StateGraph

from agents.answer_agent import stream_answer
from backend.agents.answer_node import UNKNOWN_ANSWER_TEXT, _is_unknown_text, run_answer_agent
from backend.agents.composer_agent import run_response_composer
from backend.agents.fact_checker_agent import run_fact_checker_agent
from backend.agents.planner_agent import run_query_planner
from backend.agents.reranking_agent import run_reranking_agent
from backend.agents.retrieval_node import run_retrieval_agent
from backend.agents.state import OrchestratorState
from backend.agents.validation_node import run_validation_agent
from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.database.models import AgentExecutionRecord, AgentStepLogRecord
from backend.database.session import get_db_session

logger = get_logger(__name__)


def _route_after_planner(state: OrchestratorState) -> str:
    if state.get("blocked_reason"):
        return "composer"
    return "retriever"


def _build_workflow_graph():
    graph = StateGraph(OrchestratorState)
    graph.add_node("planner", run_query_planner)
    graph.add_node("retriever", run_retrieval_agent)
    graph.add_node("reranker", run_reranking_agent)
    graph.add_node("answerer", run_answer_agent)
    graph.add_node("validator", run_validation_agent)
    graph.add_node("fact_checker", run_fact_checker_agent)
    graph.add_node("composer", run_response_composer)

    graph.set_entry_point("planner")
    graph.add_conditional_edges(
        "planner",
        _route_after_planner,
        {
            "composer": "composer",
            "retriever": "retriever",
        },
    )
    graph.add_edge("retriever", "reranker")
    graph.add_edge("reranker", "answerer")
    graph.add_edge("answerer", "validator")
    graph.add_edge("validator", "fact_checker")
    graph.add_edge("fact_checker", "composer")
    graph.add_edge("composer", END)

    return graph.compile()


_COMPILED_GRAPH = _build_workflow_graph()


def _persist_execution_trace(state: OrchestratorState, total_ms: float, success: bool, error_message: Optional[str] = None) -> None:
    """Persist multi-agent execution record and per-agent step timings to SQLite/PostgreSQL."""
    try:
        steps = list(state.get("steps") or [])
        orchestrator_step = {
            "step_order": 8,
            "agent_name": "Knowledge Orchestrator",
            "status": "completed" if success else "failed",
            "duration_ms": round(total_ms, 2),
            "input_summary": f"Coordinated {len(steps)} agent steps",
            "output_summary": f"Total time {total_ms:.1f}ms (unknown={bool(state.get('is_unknown_answer'))})",
            "error_detail": error_message,
        }
        all_steps = [*steps, orchestrator_step]
        state["steps"] = all_steps

        with get_db_session() as db:
            record = AgentExecutionRecord(
                id=state["execution_id"],
                conversation_id=state.get("conversation_id"),
                question=state.get("question", ""),
                intent=state.get("intent", "semantic_qa"),
                strategy=state.get("strategy", "hybrid"),
                status="completed" if success else "failed",
                total_duration_ms=round(total_ms, 2),
                planning_ms=float(state.get("planning_ms") or 0.0),
                retrieval_ms=float(state.get("retrieval_ms") or 0.0),
                rerank_ms=float(state.get("rerank_ms") or 0.0),
                llm_ms=float(state.get("llm_ms") or 0.0),
                validation_ms=float(state.get("validation_ms") or 0.0),
                success=success,
                is_unknown_answer=bool(state.get("is_unknown_answer")),
                error_message=error_message,
            )
            db.add(record)
            for s in all_steps:
                db.add(
                    AgentStepLogRecord(
                        execution_id=state["execution_id"],
                        step_order=int(s["step_order"]),
                        agent_name=s["agent_name"],
                        status=s["status"],
                        duration_ms=float(s["duration_ms"]),
                        input_summary=s["input_summary"],
                        output_summary=s["output_summary"],
                        error_detail=s.get("error_detail"),
                    )
                )
    except Exception as exc:
        logger.warning("Failed to persist agent execution trace: %s", exc)


def run_orchestrated_query(
    question: str,
    conversation_id: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None,
    top_k: Optional[int] = None,
    retrieval_mode: str = "hybrid",
    filters: Optional[Dict[str, Any]] = None,
    use_reranker: bool = True,
) -> Dict[str, Any]:
    """Execute the full LangGraph multi-agent RAG pipeline and return structured telemetry."""
    settings = get_settings()
    execution_id = str(uuid.uuid4())
    t0 = time.perf_counter()

    initial_state: OrchestratorState = {
        "execution_id": execution_id,
        "conversation_id": conversation_id,
        "question": question,
        "conversation_history": conversation_history or [],
        "top_k": top_k or settings.top_k,
        "retrieval_mode": retrieval_mode,
        "filters": filters or {},
        "use_reranker": use_reranker,
        "steps": [],
    }

    final_state = _COMPILED_GRAPH.invoke(initial_state)
    total_ms = round((time.perf_counter() - t0) * 1000, 2)
    final_state["total_ms"] = total_ms
    _persist_execution_trace(final_state, total_ms=total_ms, success=True)

    return {
        "execution_id": execution_id,
        "answer": final_state.get("final_answer", UNKNOWN_ANSWER_TEXT),
        "sources": final_state.get("sources", []),
        "source_details": final_state.get("source_details", {}),
        "follow_up_questions": final_state.get("follow_up_questions", []),
        "intent": final_state.get("intent", "semantic_qa"),
        "strategy": final_state.get("strategy", retrieval_mode),
        "validation_status": final_state.get("validation_status", "passed"),
        "validation_issues": final_state.get("validation_issues", []),
        "fact_check_status": final_state.get("fact_check_status", "passed"),
        "contradictions": final_state.get("contradictions", []),
        "confidence_score": final_state.get("confidence_score", 0.0),
        "confidence_label": final_state.get("confidence_label", "low"),
        "is_unknown_answer": bool(final_state.get("is_unknown_answer")),
        "timings": {
            "planning_ms": float(final_state.get("planning_ms") or 0.0),
            "retrieval_ms": float(final_state.get("retrieval_ms") or 0.0),
            "rerank_ms": float(final_state.get("rerank_ms") or 0.0),
            "llm_ms": float(final_state.get("llm_ms") or 0.0),
            "validation_ms": float(final_state.get("validation_ms") or 0.0),
            "total_ms": total_ms,
        },
        "steps": final_state.get("steps", []),
    }


def stream_orchestrated_query(
    question: str,
    conversation_id: Optional[str] = None,
    conversation_history: Optional[List[Dict[str, str]]] = None,
    top_k: Optional[int] = None,
    retrieval_mode: str = "hybrid",
    filters: Optional[Dict[str, Any]] = None,
    use_reranker: bool = True,
) -> Generator[Dict[str, Any], None, None]:
    """Stream agent progress events and answer tokens in real time."""
    settings = get_settings()
    execution_id = str(uuid.uuid4())
    t_total = time.perf_counter()

    state: OrchestratorState = {
        "execution_id": execution_id,
        "conversation_id": conversation_id,
        "question": question,
        "conversation_history": conversation_history or [],
        "top_k": top_k or settings.top_k,
        "retrieval_mode": retrieval_mode,
        "filters": filters or {},
        "use_reranker": use_reranker,
        "steps": [],
    }

    yield {"event": "execution_started", "data": {"execution_id": execution_id}}

    # Step 1: Planner
    state.update(run_query_planner(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    if state.get("blocked_reason"):
        state.update(run_response_composer(state))
        yield {"event": "agent_step", "data": state["steps"][-1]}
        yield {"event": "token", "data": {"token": state["final_answer"]}}
        total_ms = round((time.perf_counter() - t_total) * 1000, 2)
        _persist_execution_trace(state, total_ms=total_ms, success=True)
        yield {"event": "completed", "data": _format_payload(state, total_ms)}
        return

    # Step 2: Retrieval
    state.update(run_retrieval_agent(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    # Step 3: Reranking
    state.update(run_reranking_agent(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    # Step 4: Answer (streaming tokens)
    t_llm = time.perf_counter()
    chunks = state.get("reranked_chunks") or []
    context_text = (state.get("context_text") or "").strip()

    if not chunks or not context_text:
        draft = UNKNOWN_ANSWER_TEXT
        is_unknown = True
        llm_ms = round((time.perf_counter() - t_llm) * 1000, 2)
        yield {"event": "token", "data": {"token": draft}}
        step_4 = {
            "step_order": 4,
            "agent_name": "Answer Agent",
            "status": "completed",
            "duration_ms": llm_ms,
            "input_summary": "0 context chunks available",
            "output_summary": "Returned insufficient-evidence response (skipped LLM)",
            "error_detail": None,
        }
    else:
        collected: List[str] = []
        try:
            for token in stream_answer(
                question=question,
                context=context_text,
                conversation_history=conversation_history or [],
            ):
                collected.append(token)
                yield {"event": "token", "data": {"token": token}}
            draft = "".join(collected).strip() or UNKNOWN_ANSWER_TEXT
            is_unknown = _is_unknown_text(draft)
            llm_ms = round((time.perf_counter() - t_llm) * 1000, 2)
            step_4 = {
                "step_order": 4,
                "agent_name": "Answer Agent",
                "status": "completed",
                "duration_ms": llm_ms,
                "input_summary": f"Question + {len(chunks)} ranked chunks",
                "output_summary": f"Streamed {len(draft)} chars",
                "error_detail": None,
            }
        except Exception as exc:
            llm_ms = round((time.perf_counter() - t_llm) * 1000, 2)
            draft = f"Unable to generate answer via Ollama: {exc}"
            is_unknown = True
            yield {"event": "token", "data": {"token": draft}}
            step_4 = {
                "step_order": 4,
                "agent_name": "Answer Agent",
                "status": "failed",
                "duration_ms": llm_ms,
                "input_summary": f"Question + {len(chunks)} ranked chunks",
                "output_summary": "Streaming LLM call failed",
                "error_detail": str(exc),
            }

    state["draft_answer"] = draft
    state["is_unknown_answer"] = is_unknown
    state["llm_ms"] = llm_ms
    state["steps"] = [*(state.get("steps") or []), step_4]
    yield {"event": "agent_step", "data": step_4}

    # Step 5: Validation
    state.update(run_validation_agent(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    # Step 6: Fact Checker
    state.update(run_fact_checker_agent(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    # Step 7: Response Composer
    state.update(run_response_composer(state))
    yield {"event": "agent_step", "data": state["steps"][-1]}

    total_ms = round((time.perf_counter() - t_total) * 1000, 2)
    _persist_execution_trace(state, total_ms=total_ms, success=True)
    yield {"event": "completed", "data": _format_payload(state, total_ms)}


def _format_payload(state: OrchestratorState, total_ms: float) -> Dict[str, Any]:
    return {
        "execution_id": state["execution_id"],
        "answer": state.get("final_answer", UNKNOWN_ANSWER_TEXT),
        "sources": state.get("sources", []),
        "source_details": state.get("source_details", {}),
        "follow_up_questions": state.get("follow_up_questions", []),
        "intent": state.get("intent", "semantic_qa"),
        "strategy": state.get("strategy", "hybrid"),
        "validation_status": state.get("validation_status", "passed"),
        "validation_issues": state.get("validation_issues", []),
        "fact_check_status": state.get("fact_check_status", "passed"),
        "contradictions": state.get("contradictions", []),
        "confidence_score": state.get("confidence_score", 0.0),
        "confidence_label": state.get("confidence_label", "low"),
        "is_unknown_answer": bool(state.get("is_unknown_answer")),
        "timings": {
            "planning_ms": float(state.get("planning_ms") or 0.0),
            "retrieval_ms": float(state.get("retrieval_ms") or 0.0),
            "rerank_ms": float(state.get("rerank_ms") or 0.0),
            "llm_ms": float(state.get("llm_ms") or 0.0),
            "validation_ms": float(state.get("validation_ms") or 0.0),
            "total_ms": total_ms,
        },
        "steps": state.get("steps", []),
    }
