"""Shared state schemas for the 8-agent LangGraph Knowledge Orchestrator."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class AgentStepTrace(TypedDict):
    """Execution telemetry for a single agent step."""

    step_order: int
    agent_name: str
    status: str  # pending | running | completed | skipped | failed
    duration_ms: float
    input_summary: str
    output_summary: str
    error_detail: Optional[str]


class OrchestratorState(TypedDict, total=False):
    """Mutable state passed through the LangGraph multi-agent workflow."""

    execution_id: str
    conversation_id: Optional[str]
    question: str
    conversation_history: List[Dict[str, str]]
    top_k: int
    retrieval_mode: str
    filters: Dict[str, Any]
    use_reranker: bool

    # Planner outputs
    intent: str
    strategy: str
    entities: Dict[str, Any]
    planned_filters: Dict[str, Any]
    blocked_reason: Optional[str]

    # Retrieval & Reranking outputs
    candidate_chunks: List[Dict[str, Any]]
    reranked_chunks: List[Dict[str, Any]]
    context_text: str
    confidence_score: float

    # Answer, Validation, Fact Check outputs
    draft_answer: str
    is_unknown_answer: bool
    validation_passed: bool
    validation_status: str
    validation_issues: List[str]
    fact_check_passed: bool
    fact_check_status: str
    contradictions: List[str]

    # Composer outputs
    final_answer: str
    sources: List[Dict[str, Any]]
    source_details: Dict[str, str]
    follow_up_questions: List[str]
    confidence_label: str

    # Timing & Tracing
    planning_ms: float
    retrieval_ms: float
    rerank_ms: float
    llm_ms: float
    validation_ms: float
    total_ms: float
    steps: List[AgentStepTrace]
