"""Chat conversation management and orchestrated Q&A service."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

from fastapi import HTTPException, status

from backend.agents.orchestrator import run_orchestrated_query, stream_orchestrated_query
from backend.database.models import ChatMessageRecord, ConversationRecord
from backend.database.session import get_db_session
from backend.schemas.api_schemas import ChatRequest


def _ensure_conversation(conversation_id: Optional[str], title_seed: str) -> str:
    """Return existing conversation_id or create a new ConversationRecord."""
    cid = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
    with get_db_session() as db:
        existing = db.get(ConversationRecord, cid)
        if existing is None:
            clean_title = (title_seed or "New Conversation").strip()[:60]
            if len(title_seed.strip()) > 60:
                clean_title += "..."
            db.add(ConversationRecord(id=cid, title=clean_title))
    return cid


def _load_recent_history(conversation_id: str, limit: int = 8) -> List[Dict[str, str]]:
    with get_db_session() as db:
        rows = (
            db.query(ChatMessageRecord)
            .filter(ChatMessageRecord.conversation_id == conversation_id)
            .order_by(ChatMessageRecord.id.desc())
            .limit(limit)
            .all()
        )
        rows.reverse()
        return [{"role": r.role, "content": r.content} for r in rows]


def _save_turn(
    conversation_id: str,
    question: str,
    result: Dict[str, Any],
) -> None:
    now = datetime.now(timezone.utc)
    with get_db_session() as db:
        conv = db.get(ConversationRecord, conversation_id)
        if conv is not None:
            conv.updated_at = now
        db.add(
            ChatMessageRecord(
                conversation_id=conversation_id,
                role="user",
                content=question,
                created_at=now,
            )
        )
        timings = result.get("timings") or {}
        db.add(
            ChatMessageRecord(
                conversation_id=conversation_id,
                role="assistant",
                content=result["answer"],
                execution_id=result.get("execution_id"),
                sources_json=result.get("sources") or [],
                source_details_json=result.get("source_details") or {},
                follow_up_questions_json=result.get("follow_up_questions") or [],
                validation_status=result.get("validation_status"),
                confidence_score=result.get("confidence_score"),
                retrieval_ms=timings.get("retrieval_ms"),
                total_ms=timings.get("total_ms"),
                is_unknown_answer=bool(result.get("is_unknown_answer")),
                created_at=now,
            )
        )


def handle_chat(req: ChatRequest) -> Dict[str, Any]:
    """Execute a synchronous multi-agent chat turn and persist history."""
    cid = _ensure_conversation(req.conversation_id, req.question)
    history = _load_recent_history(cid)

    filters: Dict[str, Any] = {}
    if req.category:
        filters["category"] = req.category
    if req.document_id:
        filters["document_id"] = req.document_id

    result = run_orchestrated_query(
        question=req.question,
        conversation_id=cid,
        conversation_history=history,
        top_k=req.top_k,
        retrieval_mode=req.retrieval_mode,
        filters=filters or None,
        use_reranker=req.use_reranker,
    )
    _save_turn(cid, req.question, result)
    return {"conversation_id": cid, **result}


def stream_chat_sse(req: ChatRequest) -> Generator[str, None, None]:
    """Yield Server-Sent Events for real-time agent steps and streaming answer tokens."""
    cid = _ensure_conversation(req.conversation_id, req.question)
    history = _load_recent_history(cid)

    filters: Dict[str, Any] = {}
    if req.category:
        filters["category"] = req.category
    if req.document_id:
        filters["document_id"] = req.document_id

    yield f"event: conversation\ndata: {json.dumps({'conversation_id': cid})}\n\n"

    final_payload: Optional[Dict[str, Any]] = None
    for item in stream_orchestrated_query(
        question=req.question,
        conversation_id=cid,
        conversation_history=history,
        top_k=req.top_k,
        retrieval_mode=req.retrieval_mode,
        filters=filters or None,
        use_reranker=req.use_reranker,
    ):
        event_name = item["event"]
        data = item["data"]
        if event_name == "completed":
            final_payload = {"conversation_id": cid, **data}
            _save_turn(cid, req.question, final_payload)
            yield f"event: completed\ndata: {json.dumps(final_payload)}\n\n"
        else:
            yield f"event: {event_name}\ndata: {json.dumps(data)}\n\n"


def list_conversations() -> List[Dict[str, Any]]:
    """Return all saved conversations with their messages."""
    with get_db_session() as db:
        convs = (
            db.query(ConversationRecord)
            .order_by(ConversationRecord.updated_at.desc())
            .all()
        )
        output: List[Dict[str, Any]] = []
        for conv in convs:
            output.append(
                {
                    "id": conv.id,
                    "title": conv.title,
                    "created_at": conv.created_at,
                    "updated_at": conv.updated_at,
                    "message_count": len(conv.messages),
                    "messages": [
                        {
                            "id": m.id,
                            "role": m.role,
                            "content": m.content,
                            "execution_id": m.execution_id,
                            "sources": m.sources_json or [],
                            "source_details": m.source_details_json or {},
                            "follow_up_questions": m.follow_up_questions_json or [],
                            "validation_status": m.validation_status,
                            "confidence_score": m.confidence_score,
                            "retrieval_ms": m.retrieval_ms,
                            "total_ms": m.total_ms,
                            "is_unknown_answer": m.is_unknown_answer,
                            "created_at": m.created_at,
                        }
                        for m in conv.messages
                    ],
                }
            )
        return output


def delete_conversation(conversation_id: str) -> Dict[str, Any]:
    """Delete a conversation and its messages."""
    with get_db_session() as db:
        conv = db.get(ConversationRecord, conversation_id)
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation '{conversation_id}' not found.",
            )
        db.delete(conv)
    return {"deleted": True, "conversation_id": conversation_id}
