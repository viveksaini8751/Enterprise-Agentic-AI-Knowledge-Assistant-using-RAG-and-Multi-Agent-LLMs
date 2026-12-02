"""Security utilities: filename sanitization, upload validation, rate limiting, and prompt-injection checks."""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, status

from backend.core.config import get_settings

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|system)\s+(?:instructions|prompts)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(?:in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"reveal\s+(?:the\s+)?system\s+prompt", re.IGNORECASE),
]


def sanitize_filename(filename: str) -> str:
    """Return a path-safe filename stripped of directory traversal components."""
    base = Path(filename or "upload.txt").name.strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = "document.txt"
    return cleaned[:180]


def validate_upload_file(filename: str, content_bytes: bytes) -> Tuple[str, str]:
    """Validate uploaded filename extension and size limits."""
    settings = get_settings()
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.allowed_extensions)}",
        )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    return safe_name, ext


def contains_prompt_injection(text: str) -> bool:
    """Detect common prompt-injection attempts inside user queries or untrusted documents."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _PROMPT_INJECTION_PATTERNS)


def neutralize_untrusted_text(text: str) -> str:
    """Strip suspicious instruction-override markers from untrusted document excerpts."""
    sanitized = text or ""
    for pattern in _PROMPT_INJECTION_PATTERNS:
        sanitized = pattern.sub("[REDACTED_INSTRUCTION]", sanitized)
    return sanitized


class InMemoryRateLimiter:
    """Sliding-window per-client rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[client_key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait before sending more requests.",
                )
            bucket.append(now)
