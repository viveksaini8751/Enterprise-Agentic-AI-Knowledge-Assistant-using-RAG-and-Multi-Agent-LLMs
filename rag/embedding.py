"""Singleton SentenceTransformer embedding service with batching and validation."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional

from backend.core.config import get_settings
from backend.core.logging import get_logger

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = get_logger(__name__)

_MODEL_LOCK = threading.Lock()
_EMBEDDING_MODELS: Dict[str, "SentenceTransformer"] = {}


def get_embedding_model(model_name: Optional[str] = None) -> "SentenceTransformer":
    """Return a cached singleton SentenceTransformer instance."""
    settings = get_settings()
    target_model = model_name or settings.embedding_model_name

    with _MODEL_LOCK:
        model = _EMBEDDING_MODELS.get(target_model)
        if model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading SentenceTransformer embedding model: %s", target_model)
            try:
                model = SentenceTransformer(target_model, local_files_only=True)
            except Exception:
                logger.info("Local cache miss for %s; downloading from HuggingFace Hub", target_model)
                model = SentenceTransformer(target_model)
            _EMBEDDING_MODELS[target_model] = model
        return model


def embed_texts(
    texts: List[str],
    model_name: Optional[str] = None,
    batch_size: Optional[int] = None,
) -> List[List[float]]:
    """Generate validated dense embeddings for a list of non-empty texts."""
    cleaned = [t.strip() for t in texts if t and t.strip()]
    if not cleaned:
        return []

    settings = get_settings()
    effective_batch_size = batch_size or settings.embedding_batch_size
    model = get_embedding_model(model_name)

    vectors = model.encode(
        cleaned,
        batch_size=effective_batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
    )

    result = vectors.tolist() if hasattr(vectors, "tolist") else [list(v) for v in vectors]
    expected_dim = model.get_sentence_embedding_dimension()
    if expected_dim and result and len(result[0]) != expected_dim:
        raise ValueError(
            f"Unexpected embedding dimension {len(result[0])}, expected {expected_dim}"
        )
    return result


def embed_query(text: str, model_name: Optional[str] = None) -> List[float]:
    """Generate a validated embedding vector for a single search query."""
    if not text or not text.strip():
        raise ValueError("Query text for embedding must not be empty")
    vectors = embed_texts([text], model_name=model_name, batch_size=1)
    return vectors[0]


if __name__ == "__main__":
    from rag.document_loader import load_csv
    from rag.text_chunker import create_chunks

    default_csv = Path(__file__).resolve().parents[1] / "data" / "company-document-text.csv"
    documents = load_csv(default_csv)

    all_chunks: List[str] = []
    for document in documents:
        all_chunks.extend(create_chunks(document["text"]))

    print("Total chunks:", len(all_chunks))
    embeddings = embed_texts(all_chunks)
    print("Embedding generation completed!")
    print("Total embeddings:", len(embeddings))
    if embeddings:
        print("Vector dimensions:", len(embeddings[0]))
        print("First embedding:", embeddings[0][:5])
