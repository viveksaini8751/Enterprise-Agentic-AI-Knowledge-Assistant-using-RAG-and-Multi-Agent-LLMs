"""Document retrieval supporting O(1) exact order lookup and ChromaDB semantic search."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.core.config import get_settings
from rag.document_loader import get_order_index
from rag.embedding import embed_query
from rag.vector_store import get_collection

_ORDER_QUERY_RE = re.compile(
    r"\b(?:order|invoice)\s*(?:id)?\s*[:#]?\s*(\d+)\b",
    re.IGNORECASE,
)


def extract_order_id_from_question(question: str) -> Optional[str]:
    """Extract a numeric order or invoice ID from a user question, if present."""
    match = _ORDER_QUERY_RE.search(question or "")
    return match.group(1) if match else None


def search_documents(
    question: str,
    n_results: int = 5,
    where: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Retrieve relevant documents via exact order index or ChromaDB semantic search."""
    settings = get_settings()
    order_id = extract_order_id_from_question(question)

    if order_id and where is None:
        order_index = get_order_index(settings.default_csv_path)
        matched_docs = order_index.get(order_id, [])
        if matched_docs:
            selected = matched_docs[:n_results]
            return {
                "ids": [[f"csv_{doc['id']}" for doc in selected]],
                "documents": [[doc["text"] for doc in selected]],
                "metadatas": [
                    [
                        {
                            "document_id": f"csv_{doc['id']}",
                            "row_id": str(doc["id"]),
                            "label": doc.get("label", "document"),
                            "source_name": doc.get("source_name", "company-document-text.csv"),
                            "order_id": order_id,
                            "match_type": "exact_order_lookup",
                        }
                        for doc in selected
                    ]
                ],
                "distances": [[0.0 for _ in selected]],
            }

    collection = get_collection()
    count = collection.count()
    if count == 0:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

    query_embedding = embed_query(question)
    query_kwargs: Dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": min(n_results, count),
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        query_kwargs["where"] = where

    results = collection.query(**query_kwargs)
    return {
        "ids": results.get("ids") or [[]],
        "documents": results.get("documents") or [[]],
        "metadatas": results.get("metadatas") or [[]],
        "distances": results.get("distances") or [[]],
    }
