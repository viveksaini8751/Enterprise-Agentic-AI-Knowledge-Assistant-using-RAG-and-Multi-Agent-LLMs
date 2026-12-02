"""Pydantic schemas for all FastAPI endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    retrieval_mode: str = Field(default="hybrid", pattern="^(hybrid|semantic|keyword|bm25)$")
    category: Optional[str] = None
    document_id: Optional[str] = None
    use_reranker: bool = True


class SourceCitation(BaseModel):
    rank: int
    chunk_id: Optional[str] = None
    document_id: Optional[str] = None
    source_name: str
    label: str = "document"
    order_id: Optional[str] = None
    relevance_score: float = 0.0
    semantic_score: float = 0.0
    bm25_score: float = 0.0
    match_type: str = "hybrid"
    excerpt: str


class ExecutionTimings(BaseModel):
    planning_ms: float = 0.0
    retrieval_ms: float = 0.0
    rerank_ms: float = 0.0
    llm_ms: float = 0.0
    validation_ms: float = 0.0
    total_ms: float = 0.0


class AgentStepSchema(BaseModel):
    step_order: int
    agent_name: str
    status: str
    duration_ms: float
    input_summary: str
    output_summary: str
    error_detail: Optional[str] = None


class ChatResponse(BaseModel):
    conversation_id: str
    execution_id: str
    answer: str
    sources: List[SourceCitation] = Field(default_factory=list)
    source_details: Dict[str, str] = Field(default_factory=dict)
    follow_up_questions: List[str] = Field(default_factory=list)
    intent: str
    strategy: str
    validation_status: str
    validation_issues: List[str] = Field(default_factory=list)
    fact_check_status: str
    contradictions: List[str] = Field(default_factory=list)
    confidence_score: float
    confidence_label: str
    is_unknown_answer: bool
    timings: ExecutionTimings
    steps: List[AgentStepSchema] = Field(default_factory=list)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=25)
    mode: str = Field(default="hybrid", pattern="^(hybrid|semantic|keyword|bm25)$")
    category: Optional[str] = None
    document_id: Optional[str] = None
    use_reranker: bool = True


class SearchResponse(BaseModel):
    query: str
    mode: str
    candidate_count: int
    retrieval_ms: float
    rerank_ms: float
    results: List[SourceCitation]


class DocumentSummary(BaseModel):
    id: str
    filename: str
    file_type: str
    category: str
    file_size_bytes: int
    chunk_count: int
    word_count: int
    status: str
    created_at: datetime
    last_indexed_at: datetime


class DocumentDetail(DocumentSummary):
    content_hash: str
    preview_text: str
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class SettingsPayload(BaseModel):
    ollama_model: str = Field(..., min_length=1, max_length=128)
    chunk_size: int = Field(..., ge=30, le=1000)
    chunk_overlap: int = Field(..., ge=0, le=300)
    top_k: int = Field(..., ge=1, le=20)
    hybrid_alpha: float = Field(..., ge=0.0, le=1.0)
    llm_temperature: float = Field(..., ge=0.0, le=1.0)
    llm_max_tokens: int = Field(..., ge=64, le=2048)
    min_relevance_score: float = Field(..., ge=0.0, le=1.0)
