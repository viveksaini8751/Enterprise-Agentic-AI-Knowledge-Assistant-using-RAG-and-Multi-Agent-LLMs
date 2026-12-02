"""Reusable singleton Ollama client with streaming, token caps, and health checks."""

from __future__ import annotations

import threading
from typing import Any, Dict, Generator, List, Optional

import ollama

from backend.core.config import get_settings
from backend.core.logging import get_logger

logger = get_logger(__name__)

_CLIENT_LOCK = threading.Lock()
_OLLAMA_CLIENT: Optional[ollama.Client] = None
_OLLAMA_HOST: Optional[str] = None


def get_ollama_client(base_url: Optional[str] = None) -> ollama.Client:
    """Return a cached singleton ollama.Client instance."""
    global _OLLAMA_CLIENT, _OLLAMA_HOST
    settings = get_settings()
    host = (base_url or settings.ollama_base_url).rstrip("/")

    with _CLIENT_LOCK:
        if _OLLAMA_CLIENT is None or _OLLAMA_HOST != host:
            logger.info("Initializing Ollama client for host %s", host)
            _OLLAMA_CLIENT = ollama.Client(host=host, timeout=settings.ollama_timeout_seconds)
            _OLLAMA_HOST = host
        return _OLLAMA_CLIENT


def check_ollama_health(model_name: Optional[str] = None) -> Dict[str, Any]:
    """Verify Ollama server reachability and whether the configured model is pulled."""
    settings = get_settings()
    target_model = model_name or settings.ollama_model
    try:
        client = get_ollama_client()
        listing = client.list()
        raw_models = listing.get("models", []) if isinstance(listing, dict) else getattr(listing, "models", [])
        model_names: List[str] = []
        for item in raw_models:
            name = item.get("model") or item.get("name") if isinstance(item, dict) else getattr(item, "model", None) or getattr(item, "name", None)
            if name:
                model_names.append(str(name))

        model_available = any(
            m == target_model or m.split(":")[0] == target_model.split(":")[0]
            for m in model_names
        )
        return {
            "status": "healthy" if model_available else "degraded",
            "reachable": True,
            "active_model": target_model,
            "model_available": model_available,
            "available_models": model_names,
            "base_url": settings.ollama_base_url,
        }
    except Exception as exc:
        logger.warning("Ollama health check failed: %s", exc)
        return {
            "status": "unhealthy",
            "reachable": False,
            "active_model": target_model,
            "model_available": False,
            "available_models": [],
            "base_url": settings.ollama_base_url,
            "error": str(exc),
        }


def generate_chat_completion(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """Run a non-streaming chat completion with bounded generation parameters."""
    settings = get_settings()
    client = get_ollama_client()
    response = client.chat(
        model=model or settings.ollama_model,
        messages=messages,
        options={
            "temperature": settings.llm_temperature if temperature is None else temperature,
            "num_predict": settings.llm_max_tokens if max_tokens is None else max_tokens,
        },
    )
    if isinstance(response, dict):
        return response["message"]["content"]
    return response.message.content


def stream_chat_completion(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> Generator[str, None, None]:
    """Stream tokens from Ollama for real-time chat responses."""
    settings = get_settings()
    client = get_ollama_client()
    stream = client.chat(
        model=model or settings.ollama_model,
        messages=messages,
        stream=True,
        options={
            "temperature": settings.llm_temperature if temperature is None else temperature,
            "num_predict": settings.llm_max_tokens if max_tokens is None else max_tokens,
        },
    )
    for chunk in stream:
        content = (
            chunk.get("message", {}).get("content", "")
            if isinstance(chunk, dict)
            else getattr(getattr(chunk, "message", None), "content", "")
        )
        if content:
            yield content
