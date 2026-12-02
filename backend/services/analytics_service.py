"""Real-data analytics and telemetry aggregation service."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, List

from sqlalchemy import func

from backend.core.config import get_settings
from backend.database.models import (
    AgentExecutionRecord,
    AgentStepLogRecord,
    DocumentRecord,
)
from backend.database.session import check_database_health, get_db_session
from backend.services.document_service import ensure_builtin_corpus_registered
from rag.vector_store import collection_health


def get_analytics_overview() -> Dict[str, Any]:
    """Compute real overview dashboard metrics from SQLite/PostgreSQL and ChromaDB."""
    ensure_builtin_corpus_registered()
    settings = get_settings()
    chroma_info = collection_health()
    db_info = check_database_health()

    with get_db_session() as db:
        docs = db.query(DocumentRecord).all()
        total_documents = len(docs)
        total_chunks_sql = sum(d.chunk_count for d in docs)
        last_indexed_at = max((d.last_indexed_at for d in docs), default=None)

        executions = (
            db.query(AgentExecutionRecord)
            .order_by(AgentExecutionRecord.created_at.desc())
            .all()
        )
        total_queries = len(executions)
        avg_response_ms = (
            round(sum(e.total_duration_ms for e in executions) / total_queries, 2)
            if total_queries > 0
            else 0.0
        )
        successful_queries = sum(1 for e in executions if e.success)
        known_queries = sum(1 for e in executions if e.success and not e.is_unknown_answer)
        retrieval_success_rate = (
            round((known_queries / total_queries) * 100, 1)
            if total_queries > 0
            else 0.0
        )
        failed_queries = sum(1 for e in executions if not e.success)
        unknown_answers = sum(1 for e in executions if e.is_unknown_answer)

        recent_queries = [
            {
                "execution_id": e.id,
                "question": e.question,
                "intent": e.intent,
                "strategy": e.strategy,
                "total_duration_ms": e.total_duration_ms,
                "success": e.success,
                "is_unknown_answer": e.is_unknown_answer,
                "created_at": e.created_at,
            }
            for e in executions[:8]
        ]

        recent_documents = [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "category": d.category,
                "chunk_count": d.chunk_count,
                "status": d.status,
                "last_indexed_at": d.last_indexed_at,
            }
            for d in sorted(docs, key=lambda x: x.created_at, reverse=True)[:6]
        ]

        # Document breakdown by type for chart
        by_type: Dict[str, int] = defaultdict(int)
        for d in docs:
            by_type[d.file_type.upper()] += d.chunk_count

    return {
        "total_documents": total_documents,
        "total_indexed_chunks": chroma_info.get("count", 0) or total_chunks_sql,
        "total_queries": total_queries,
        "avg_response_ms": avg_response_ms,
        "retrieval_success_rate": retrieval_success_rate,
        "failed_queries": failed_queries,
        "unknown_answers": unknown_answers,
        "active_model": settings.ollama_model,
        "database_status": db_info.get("status", "unknown"),
        "database_backend": db_info.get("backend", "sqlite"),
        "vector_store_status": chroma_info.get("status", "unknown"),
        "last_indexing_time": last_indexed_at,
        "recent_queries": recent_queries,
        "recent_documents": recent_documents,
        "chunks_by_type": [{"type": k, "chunks": v} for k, v in by_type.items()],
    }


def get_analytics_queries() -> Dict[str, Any]:
    """Return real daily query volume, intent breakdown, and top searched terms."""
    with get_db_session() as db:
        executions = (
            db.query(AgentExecutionRecord)
            .order_by(AgentExecutionRecord.created_at.asc())
            .all()
        )

    daily_counts: Dict[str, Dict[str, Any]] = {}
    intent_counts: Counter[str] = Counter()
    topic_counts: Counter[str] = Counter()

    stop_words = {
        "what", "is", "the", "for", "of", "who", "are", "in", "on", "to",
        "and", "or", "a", "an", "which", "how", "many", "much", "show", "me",
    }

    for ex in executions:
        day_key = ex.created_at.strftime("%Y-%m-%d") if ex.created_at else "unknown"
        bucket = daily_counts.setdefault(
            day_key,
            {"date": day_key, "queries": 0, "avg_ms": 0.0, "_sum_ms": 0.0, "unknown": 0},
        )
        bucket["queries"] += 1
        bucket["_sum_ms"] += ex.total_duration_ms
        if ex.is_unknown_answer:
            bucket["unknown"] += 1

        intent_counts[ex.intent] += 1
        for token in ex.question.lower().replace("?", "").split():
            cleaned = token.strip(".,:#\"'")
            if len(cleaned) >= 3 and cleaned not in stop_words:
                topic_counts[cleaned] += 1

    daily_series = []
    for day in sorted(daily_counts.keys()):
        b = daily_counts[day]
        daily_series.append(
            {
                "date": b["date"],
                "queries": b["queries"],
                "avg_ms": round(b["_sum_ms"] / b["queries"], 2) if b["queries"] else 0.0,
                "unknown": b["unknown"],
            }
        )

    return {
        "total_queries": len(executions),
        "daily_activity": daily_series,
        "intent_breakdown": [{"intent": k, "count": v} for k, v in intent_counts.items()],
        "top_topics": [{"topic": k, "count": v} for k, v in topic_counts.most_common(10)],
        "recent_executions": [
            {
                "execution_id": ex.id,
                "question": ex.question,
                "intent": ex.intent,
                "strategy": ex.strategy,
                "total_duration_ms": ex.total_duration_ms,
                "retrieval_ms": ex.retrieval_ms,
                "llm_ms": ex.llm_ms,
                "success": ex.success,
                "is_unknown_answer": ex.is_unknown_answer,
                "created_at": ex.created_at,
            }
            for ex in reversed(executions[-25:])
        ],
    }


def get_analytics_performance() -> Dict[str, Any]:
    """Return real stage-by-stage and per-agent latency metrics."""
    with get_db_session() as db:
        executions = (
            db.query(AgentExecutionRecord)
            .order_by(AgentExecutionRecord.created_at.desc())
            .limit(100)
            .all()
        )
        step_rows = (
            db.query(
                AgentStepLogRecord.agent_name,
                func.count(AgentStepLogRecord.id),
                func.avg(AgentStepLogRecord.duration_ms),
                func.max(AgentStepLogRecord.duration_ms),
            )
            .group_by(AgentStepLogRecord.agent_name)
            .all()
        )

    n = len(executions)
    stage_averages = {
        "planning_ms": round(sum(e.planning_ms for e in executions) / n, 2) if n else 0.0,
        "retrieval_ms": round(sum(e.retrieval_ms for e in executions) / n, 2) if n else 0.0,
        "rerank_ms": round(sum(e.rerank_ms for e in executions) / n, 2) if n else 0.0,
        "llm_ms": round(sum(e.llm_ms for e in executions) / n, 2) if n else 0.0,
        "validation_ms": round(sum(e.validation_ms for e in executions) / n, 2) if n else 0.0,
        "total_ms": round(sum(e.total_duration_ms for e in executions) / n, 2) if n else 0.0,
    }

    latency_series = [
        {
            "label": f"#{idx + 1}",
            "execution_id": e.id,
            "retrieval_ms": e.retrieval_ms,
            "llm_ms": e.llm_ms,
            "total_ms": e.total_duration_ms,
        }
        for idx, e in enumerate(reversed(executions[:20]))
    ]

    agent_timings = [
        {
            "agent_name": name,
            "executions": int(count),
            "avg_ms": round(float(avg_ms or 0.0), 2),
            "max_ms": round(float(max_ms or 0.0), 2),
        }
        for name, count, avg_ms, max_ms in step_rows
    ]

    return {
        "sample_size": n,
        "stage_averages": stage_averages,
        "latency_series": latency_series,
        "agent_timings": agent_timings,
    }
