
"""Reusable LLM service supporting Groq Cloud and local Ollama."""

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

_GROQ_CLIENT: Any = None


def get_llm_provider() -> str:
    """Return the configured LLM provider."""
    provider = get_settings().llm_provider.strip().lower()

    if provider not in {"groq", "ollama"}:
        raise ValueError(
            f"Unsupported LLM provider: {provider}. Use 'groq' or 'ollama'."
        )

    return provider


def get_ollama_client(base_url: Optional[str] = None) -> ollama.Client:
    """Return a cached singleton Ollama client."""
    global _OLLAMA_CLIENT, _OLLAMA_HOST

    settings = get_settings()
    host = (base_url or settings.ollama_base_url).rstrip("/")

    with _CLIENT_LOCK:
        if _OLLAMA_CLIENT is None or _OLLAMA_HOST != host:
            logger.info("Initializing Ollama client for host %s", host)
            _OLLAMA_CLIENT = ollama.Client(
                host=host,
                timeout=settings.ollama_timeout_seconds,
            )
            _OLLAMA_HOST = host

        return _OLLAMA_CLIENT


def get_groq_client():
    """Return a cached singleton Groq client."""
    global _GROQ_CLIENT

    settings = get_settings()

    if not settings.groq_api_key.strip():
        raise RuntimeError("GROQ_API_KEY is not configured.")

    with _CLIENT_LOCK:
        if _GROQ_CLIENT is None:
            try:
                from groq import Groq
            except ImportError as exc:
                raise RuntimeError(
                    "Groq package is missing. Install it using: pip install groq"
                ) from exc

            logger.info("Initializing Groq Cloud client")
            _GROQ_CLIENT = Groq(api_key=settings.groq_api_key)

        return _GROQ_CLIENT


def check_ollama_health(model_name: Optional[str] = None) -> Dict[str, Any]:
    """Provider-aware LLM health check; name retained for compatibility."""
    settings = get_settings()
    provider = get_llm_provider()

    if provider == "groq":
        target_model = model_name or settings.groq_model

        try:
            client = get_groq_client()
            client.models.list()

            return {
                "status": "healthy",
                "reachable": True,
                "active_model": target_model,
                "model_available": True,
                "available_models": [target_model],
                "provider": "groq",
                "base_url": "https://api.groq.com",
            }

        except Exception as exc:
            logger.warning("Groq health check failed: %s", exc)

            return {
                "status": "unhealthy",
                "reachable": False,
                "active_model": target_model,
                "model_available": False,
                "available_models": [],
                "provider": "groq",
                "error": str(exc),
            }

    target_model = model_name or settings.ollama_model

    try:
        client = get_ollama_client()
        listing = client.list()

        raw_models = (
            listing.get("models", [])
            if isinstance(listing, dict)
            else getattr(listing, "models", [])
        )

        model_names: List[str] = []

        for item in raw_models:
            if isinstance(item, dict):
                name = item.get("model") or item.get("name")
            else:
                name = (
                    getattr(item, "model", None)
                    or getattr(item, "name", None)
                )

            if name:
                model_names.append(str(name))

        model_available = any(
            name == target_model
            or name.split(":")[0] == target_model.split(":")[0]
            for name in model_names
        )

        return {
            "status": "healthy" if model_available else "degraded",
            "reachable": True,
            "active_model": target_model,
            "model_available": model_available,
            "available_models": model_names,
            "provider": "ollama",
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
            "provider": "ollama",
            "base_url": settings.ollama_base_url,
            "error": str(exc),
        }


def generate_chat_completion(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """Generate a non-streaming response using the configured provider."""
    settings = get_settings()
    provider = get_llm_provider()

    actual_temperature = (
        settings.llm_temperature if temperature is None else temperature
    )
    actual_max_tokens = (
        settings.llm_max_tokens if max_tokens is None else max_tokens
    )

    if provider == "groq":
        client = get_groq_client()

        response = client.chat.completions.create(
            model=model or settings.groq_model,
            messages=messages,
            temperature=actual_temperature,
            max_tokens=actual_max_tokens,
            stream=False,
        )

        return response.choices[0].message.content or ""

    client = get_ollama_client()

    response = client.chat(
        model=model or settings.ollama_model,
        messages=messages,
        options={
            "temperature": actual_temperature,
            "num_predict": actual_max_tokens,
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
    """Stream response tokens using the configured provider."""
    settings = get_settings()
    provider = get_llm_provider()

    actual_temperature = (
        settings.llm_temperature if temperature is None else temperature
    )
    actual_max_tokens = (
        settings.llm_max_tokens if max_tokens is None else max_tokens
    )

    if provider == "groq":
        client = get_groq_client()

        stream = client.chat.completions.create(
            model=model or settings.groq_model,
            messages=messages,
            temperature=actual_temperature,
            max_tokens=actual_max_tokens,
            stream=True,
        )

        for chunk in stream:
            if not chunk.choices:
                continue

            content = chunk.choices[0].delta.content

            if content:
                yield content

        return

    client = get_ollama_client()

    stream = client.chat(
        model=model or settings.ollama_model,
        messages=messages,
        stream=True,
        options={
            "temperature": actual_temperature,
            "num_predict": actual_max_tokens,
        },
    )

    for chunk in stream:
        content = (
            chunk.get("message", {}).get("content", "")
            if isinstance(chunk, dict)
            else getattr(
                getattr(chunk, "message", None),
                "content",
                "",
            )
        )

        if content:
            yield content
