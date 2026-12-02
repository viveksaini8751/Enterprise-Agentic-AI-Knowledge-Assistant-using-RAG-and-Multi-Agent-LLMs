"""All REST and SSE FastAPI endpoints for Enterprise AI Knowledge Hub."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse

from backend.core.config import get_settings
from backend.core.security import InMemoryRateLimiter
from backend.database.models import AgentExecutionRecord
from backend.database.session import check_database_health, get_db_session
from backend.rag.hybrid_retriever import hybrid_search
from backend.schemas.api_schemas import (
    ChatRequest,
    ChatResponse,
    SearchRequest,
    SearchResponse,
    SettingsPayload,
    SourceCitation,
)
from backend.services.analytics_service import (
    get_analytics_overview,
    get_analytics_performance,
    get_analytics_queries,
)
from backend.services.chat_service import (
    delete_conversation,
    handle_chat,
    list_conversations,
    stream_chat_sse,
)
from backend.services.document_service import (
    delete_document,
    get_document_detail,
    ingest_uploaded_file,
    list_documents,
    reindex_document,
)
from backend.services.ollama_service import check_ollama_health
from backend.services.settings_service import get_runtime_settings, update_runtime_settings
from rag.vector_store import collection_health

router = APIRouter(prefix="/api")

_rate_limiter = InMemoryRateLimiter(
    max_requests=get_settings().rate_limit_requests_per_minute,
    window_seconds=60,
)

AGENT_DEFINITIONS = [
    {"order": 1, "name": "Query Planner Agent", "role": "Intent classification, entity extraction & prompt-injection guard"},
    {"order": 2, "name": "Retrieval Agent", "role": "Hybrid ChromaDB semantic + BM25 keyword + exact order lookup"},
    {"order": 3, "name": "Reranking Agent", "role": "Multi-signal relevance ranking, deduplication & context compression"},
    {"order": 4, "name": "Answer Agent", "role": "Context-grounded synthesis via Ollama Llama 3.2:3B"},
    {"order": 5, "name": "Validation Agent", "role": "Numeric, order ID & evidence-sufficiency verification"},
    {"order": 6, "name": "Fact Checker Agent", "role": "Cross-source contradiction & date consistency checking"},
    {"order": 7, "name": "Response Composer Agent", "role": "Structured citations, metadata extraction & follow-up generation"},
    {"order": 8, "name": "Knowledge Orchestrator", "role": "LangGraph workflow state machine & execution telemetry"},
]


def _enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "local"
    _rate_limiter.check(client_ip)


# --- Health ---

@router.get("/health")
def health_check():
    settings = get_settings()
    chroma = collection_health()
    db = check_database_health()
    ollama = check_ollama_health()
    return {
        "status": "healthy" if db["connected"] and chroma["status"] == "healthy" else "degraded",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "database": db,
        "vector_store": chroma,
        "ollama": ollama,
    }


@router.get("/health/database")
def health_database():
    return {
        "relational_db": check_database_health(),
        "vector_db": collection_health(),
    }


@router.get("/health/ollama")
def health_ollama():
    return check_ollama_health()


# --- Chat ---

@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest, request: Request):
    _enforce_rate_limit(request)
    return handle_chat(payload)


@router.post("/chat/stream")
def chat_stream_endpoint(payload: ChatRequest, request: Request):
    _enforce_rate_limit(request)
    return StreamingResponse(
        stream_chat_sse(payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chat/history")
def chat_history_endpoint():
    return {"conversations": list_conversations()}


@router.delete("/chat/history/{conversation_id}")
def chat_delete_endpoint(conversation_id: str):
    return delete_conversation(conversation_id)


# --- Documents ---

@router.post("/documents/upload")
async def upload_documents_endpoint(
    files: List[UploadFile] = File(...),
    category: str = Form(default="uploaded"),
):
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one file must be provided.",
        )

    results = []
    for upload in files:
        content = await upload.read()
        res = ingest_uploaded_file(
            filename=upload.filename or "document.txt",
            content_bytes=content,
            category=category,
        )
        results.append(res)

    return {"uploaded_count": len(results), "results": results}


@router.get("/documents")
def list_documents_endpoint(
    search: Optional[str] = None,
    category: Optional[str] = None,
    status_filter: Optional[str] = None,
):
    docs = list_documents(search=search, category=category, status_filter=status_filter)
    return {"total": len(docs), "documents": docs}


@router.get("/documents/{document_id}")
def get_document_endpoint(document_id: str):
    return get_document_detail(document_id)


@router.delete("/documents/{document_id}")
def delete_document_endpoint(document_id: str):
    return delete_document(document_id)


@router.post("/documents/{document_id}/reindex")
def reindex_document_endpoint(document_id: str):
    return reindex_document(document_id)


# --- Retrieval ---

@router.post("/search", response_model=SearchResponse)
def search_endpoint(payload: SearchRequest, request: Request):
    _enforce_rate_limit(request)
    filters = {}
    if payload.category:
        filters["category"] = payload.category
    if payload.document_id:
        filters["document_id"] = payload.document_id

    res = hybrid_search(
        query=payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
        filters=filters or None,
        use_reranker=payload.use_reranker,
    )
    citations = [
        SourceCitation(
            rank=idx,
            chunk_id=c.chunk_id,
            document_id=c.metadata.get("document_id"),
            source_name=c.metadata.get("source_name", "company-document-text.csv"),
            label=c.metadata.get("label", "document"),
            order_id=c.metadata.get("order_id"),
            relevance_score=c.rerank_score,
            semantic_score=c.semantic_score,
            bm25_score=c.bm25_score,
            match_type=c.match_type,
            excerpt=c.text,
        )
        for idx, c in enumerate(res["chunks"], start=1)
    ]
    return SearchResponse(
        query=payload.query,
        mode=payload.mode,
        candidate_count=res["candidate_count"],
        retrieval_ms=res["retrieval_ms"],
        rerank_ms=res["rerank_ms"],
        results=citations,
    )


# --- Agents ---

@router.get("/agents/status")
def agents_status_endpoint():
    with get_db_session() as db:
        latest = (
            db.query(AgentExecutionRecord)
            .order_by(AgentExecutionRecord.created_at.desc())
            .first()
        )
        recent = (
            db.query(AgentExecutionRecord)
            .order_by(AgentExecutionRecord.created_at.desc())
            .limit(10)
            .all()
        )

        latest_payload = None
        if latest:
            latest_payload = {
                "execution_id": latest.id,
                "question": latest.question,
                "intent": latest.intent,
                "strategy": latest.strategy,
                "status": latest.status,
                "total_duration_ms": latest.total_duration_ms,
                "created_at": latest.created_at,
                "steps": [
                    {
                        "step_order": s.step_order,
                        "agent_name": s.agent_name,
                        "status": s.status,
                        "duration_ms": s.duration_ms,
                        "input_summary": s.input_summary,
                        "output_summary": s.output_summary,
                        "error_detail": s.error_detail,
                    }
                    for s in latest.steps
                ],
            }

        recent_list = [
            {
                "execution_id": r.id,
                "question": r.question,
                "intent": r.intent,
                "status": r.status,
                "total_duration_ms": r.total_duration_ms,
                "created_at": r.created_at,
            }
            for r in recent
        ]

    return {
        "agents": AGENT_DEFINITIONS,
        "latest_execution": latest_payload,
        "recent_executions": recent_list,
    }


@router.get("/agents/executions/{execution_id}")
def agent_execution_detail_endpoint(execution_id: str):
    with get_db_session() as db:
        record = db.get(AgentExecutionRecord, execution_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Execution '{execution_id}' not found.",
            )
        return {
            "execution_id": record.id,
            "conversation_id": record.conversation_id,
            "question": record.question,
            "intent": record.intent,
            "strategy": record.strategy,
            "status": record.status,
            "total_duration_ms": record.total_duration_ms,
            "timings": {
                "planning_ms": record.planning_ms,
                "retrieval_ms": record.retrieval_ms,
                "rerank_ms": record.rerank_ms,
                "llm_ms": record.llm_ms,
                "validation_ms": record.validation_ms,
                "total_ms": record.total_duration_ms,
            },
            "success": record.success,
            "is_unknown_answer": record.is_unknown_answer,
            "error_message": record.error_message,
            "created_at": record.created_at,
            "steps": [
                {
                    "step_order": s.step_order,
                    "agent_name": s.agent_name,
                    "status": s.status,
                    "duration_ms": s.duration_ms,
                    "input_summary": s.input_summary,
                    "output_summary": s.output_summary,
                    "error_detail": s.error_detail,
                }
                for s in record.steps
            ],
        }


# --- Analytics ---

@router.get("/analytics/overview")
def analytics_overview_endpoint():
    return get_analytics_overview()


@router.get("/analytics/queries")
def analytics_queries_endpoint():
    return get_analytics_queries()


@router.get("/analytics/performance")
def analytics_performance_endpoint():
    return get_analytics_performance()


# --- Settings ---

@router.get("/settings")
def get_settings_endpoint():
    return get_runtime_settings()


@router.put("/settings")
def update_settings_endpoint(payload: SettingsPayload):
    try:
        return update_runtime_settings(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
