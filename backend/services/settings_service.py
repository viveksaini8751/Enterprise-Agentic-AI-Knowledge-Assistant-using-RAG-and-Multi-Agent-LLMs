"""Persistent application settings synchronized with runtime config."""

from __future__ import annotations

from typing import Any, Dict

from backend.core.config import get_settings
from backend.database.models import AppSettingRecord
from backend.database.session import get_db_session
from backend.schemas.api_schemas import SettingsPayload


def get_runtime_settings() -> Dict[str, Any]:
    """Return current runtime settings overlaid with any persisted overrides."""
    cfg = get_settings()
    data: Dict[str, Any] = {
        "ollama_model": cfg.ollama_model,
        "chunk_size": cfg.chunk_size,
        "chunk_overlap": cfg.chunk_overlap,
        "top_k": cfg.top_k,
        "hybrid_alpha": cfg.hybrid_alpha,
        "llm_temperature": cfg.llm_temperature,
        "llm_max_tokens": cfg.llm_max_tokens,
        "min_relevance_score": cfg.min_relevance_score,
    }

    with get_db_session() as db:
        rows = db.query(AppSettingRecord).all()
        for row in rows:
            if row.key in data:
                data[row.key] = row.value_json
                setattr(cfg, row.key, row.value_json)

    return data


def update_runtime_settings(payload: SettingsPayload) -> Dict[str, Any]:
    """Validate, persist, and apply runtime configuration updates."""
    if payload.chunk_overlap >= payload.chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    cfg = get_settings()
    updates = payload.model_dump()

    with get_db_session() as db:
        for key, value in updates.items():
            existing = db.get(AppSettingRecord, key)
            if existing is None:
                db.add(AppSettingRecord(key=key, value_json=value))
            else:
                existing.value_json = value
            setattr(cfg, key, value)

    return updates
