"""Document loading and caching utilities for the legacy CSV dataset and RAG pipeline."""

from __future__ import annotations

import csv
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


_CACHE_LOCK = threading.Lock()
_CSV_CACHE: Dict[str, Tuple[float, int, List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]] = {}

_ORDER_ID_PATTERN = re.compile(r"\b(?:invoice\s+)?order\s+id\s+(\d+)\b", re.IGNORECASE)


def _extract_order_ids(text: str) -> List[str]:
    """Extract order/invoice IDs from normalized document text."""
    normalized = " ".join(text.split())
    return _ORDER_ID_PATTERN.findall(normalized)


def clear_csv_cache() -> None:
    """Clear the in-memory CSV document cache."""
    with _CACHE_LOCK:
        _CSV_CACHE.clear()


def load_csv(file_path: str | Path) -> List[Dict[str, Any]]:
    """Load CSV documents cleanly with mtime/size caching to avoid repeated disk reads."""
    path = Path(file_path)
    if not path.exists():
        return []

    resolved = str(path.resolve())
    stat = path.stat()

    with _CACHE_LOCK:
        cached = _CSV_CACHE.get(resolved)
        if cached and cached[0] == stat.st_mtime and cached[1] == stat.st_size:
            return cached[2]

    documents: List[Dict[str, Any]] = []
    order_index: Dict[str, List[Dict[str, Any]]] = {}

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, None)
        if header is None:
            return []

        for row_number, row in enumerate(reader, start=1):
            if not row:
                continue

            if len(row) >= 3:
                text = ",".join(row[:-2]).strip()
                label = row[-2].strip()
                word_count = row[-1].strip()
            elif len(row) == 2:
                text = row[0].strip()
                label = row[1].strip()
                word_count = str(len(text.split()))
            else:
                text = row[0].strip()
                label = "document"
                word_count = str(len(text.split()))

            if not text:
                continue

            doc = {
                "id": row_number,
                "text": text,
                "label": label,
                "word_count": word_count,
                "source_name": path.name,
            }
            documents.append(doc)

            for order_id in _extract_order_ids(text):
                order_index.setdefault(order_id, []).append(doc)

    with _CACHE_LOCK:
        _CSV_CACHE[resolved] = (stat.st_mtime, stat.st_size, documents, order_index)

    return documents


def get_order_index(file_path: str | Path) -> Dict[str, List[Dict[str, Any]]]:
    """Return an O(1) lookup map from order_id to matching CSV document records."""
    path = Path(file_path)
    if not path.exists():
        return {}

    resolved = str(path.resolve())
    load_csv(path)
    with _CACHE_LOCK:
        cached = _CSV_CACHE.get(resolved)
        return cached[3] if cached else {}


if __name__ == "__main__":
    default_csv = Path(__file__).resolve().parents[1] / "data" / "company-document-text.csv"
    docs = load_csv(default_csv)

    print("CSV Successfully Loaded!")
    print("Total Documents:", len(docs))
    print("\nFirst 3 Documents:\n")

    for document in docs[:3]:
        print(document["text"])
        print("Label:", document["label"])
        print("Word Count:", document["word_count"])
        print("-" * 50)
