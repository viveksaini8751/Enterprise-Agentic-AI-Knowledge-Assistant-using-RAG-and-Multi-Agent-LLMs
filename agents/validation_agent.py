"""Deterministic validation agent checking numeric, order ID, and grounding alignment."""

from __future__ import annotations

import re
from typing import Dict, List, Set


def _normalize_numeric_tokens(text: str) -> Set[str]:
    """Extract normalized numeric tokens, handling CSV space-separated decimals like '3463 0'."""
    tokens: Set[str] = set()
    for match in re.findall(r"\d+(?:[.,]\d+)?", text):
        cleaned = match.replace(",", "")
        tokens.add(cleaned)
        try:
            tokens.add(str(float(cleaned)))
        except ValueError:
            pass

    for whole, frac in re.findall(r"\b(\d+)\s+(\d{1,2})\b", text):
        combined = f"{whole}.{frac}"
        tokens.add(combined)
        try:
            tokens.add(str(float(combined)))
        except ValueError:
            pass

    return tokens


def validate_answer_detailed(answer: str, context: str) -> Dict[str, object]:
    """Return structured validation results with reasons and unsupported claims."""
    answer_lower = (answer or "").lower()
    context_lower = (context or "").lower()
    issues: List[str] = []

    answer_order_ids = re.findall(r"order\s*(?:id)?\s*[:#]?\s*(\d+)", answer_lower)
    context_order_ids = set(re.findall(r"order\s*(?:id)?\s*[:#]?\s*(\d+)", context_lower))

    for order_id in answer_order_ids:
        if order_id not in context_order_ids:
            return {
                "passed": False,
                "status": "failed",
                "message": "Validation failed: order ID not found in context.",
                "issues": [f"Order ID {order_id} was not found in retrieved context."],
            }

    if "total price" in answer_lower or "totalprice" in answer_lower:
        prices = re.findall(r"\d+(?:\.\d+)?", answer)
        context_numbers = _normalize_numeric_tokens(context)
        if prices:
            for price in prices:
                if price in answer_order_ids:
                    continue
                normalized_price = price
                try:
                    normalized_float = str(float(price))
                except ValueError:
                    normalized_float = price
                if normalized_price not in context_numbers and normalized_float not in context_numbers:
                    return {
                        "passed": False,
                        "status": "failed",
                        "message": "Validation failed: price not found in context.",
                        "issues": [f"Numeric price {price} was not found in retrieved context."],
                    }

    return {
        "passed": True,
        "status": "passed",
        "message": "Validation passed.",
        "issues": issues,
    }


def validate_answer(answer: str, context: str) -> str:
    """Validate an answer against retrieved context (preserves legacy string contract)."""
    result = validate_answer_detailed(answer, context)
    return str(result["message"])


if __name__ == "__main__":
    sample_context = "Order ID 10718. Total price 3463.0."
    sample_answer = "The total price of order 10718 is 3463.0."
    print(validate_answer(sample_answer, sample_context))
