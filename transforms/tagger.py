"""
transforms/tagger.py
=====================
Stateless tagging helpers.

Used by the pipeline to add/correct category and bureau tags
based on product name and raw data signals when the extractor
can't determine them with certainty.
"""
from __future__ import annotations

import re

# ── Category keyword map ─────────────────────────────────────────
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "authorized_user_tradelines": [
        "authorized user", "au tradeline", "tradeline", "piggybacking",
    ],
    "secured_cards": [
        "secured card", "secured credit", "secured visa", "secured mastercard",
    ],
    "credit_builder_loans": [
        "credit builder loan", "credit-builder", "cb loan", "share secured",
    ],
    "rent_reporting": [
        "rent report", "rental report", "rent to credit",
    ],
    "bill_reporting": [
        "bill report", "utility report", "subscription report",
    ],
    "net_30_vendor": [
        "net 30", "net30", "net 60", "net 90", "net 120", "trade credit",
    ],
    "fuel_fleet_cards": [
        "fuel card", "fleet card", "gas card", "wex", "fleet fuel",
    ],
    "revolving_credit_builders": [
        "revolving", "store card", "retail card",
    ],
    "installment_credit_builders": [
        "installment", "personal loan", "ssl",
    ],
    "commercial_business_credit": [
        "business credit", "business line", "commercial", "d&b", "sbfe",
    ],
}

BUREAU_KEYWORDS: dict[str, list[str]] = {
    "Experian":         ["experian", "exp "],
    "Equifax":          ["equifax", "eq "],
    "TransUnion":       ["transunion", "trans union", "tu "],
    "D&B":              ["d&b", "dun & bradstreet", "dnb"],
    "SBFE":             ["sbfe"],
    "Experian Business":["experian business"],
    "Equifax Business": ["equifax business"],
}


def infer_category(product_name: str, raw_text: str = "") -> str | None:
    """
    Try to infer category from product name + raw text signals.
    Returns the category string or None if unknown.
    """
    combined = (product_name + " " + raw_text).lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in combined for kw in keywords):
            return category
    return None


def infer_bureaus(text: str) -> list[str]:
    """
    Detect bureau mentions in any text string.
    Returns list of canonical bureau names.
    """
    lower = text.lower()
    found = []
    for bureau, keywords in BUREAU_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            found.append(bureau)
    return found


def infer_lane(text: str) -> str:
    """Infer consumer / business / both from text."""
    lower = text.lower()
    has_business = any(k in lower for k in [
        "business", "commercial", "ein", "llc", "corporation", "vendor",
    ])
    has_consumer = any(k in lower for k in [
        "personal", "consumer", "individual", "ssn",
    ])
    if has_business and has_consumer:
        return "both"
    if has_business:
        return "business"
    return "consumer"


def apply_tags(record: dict) -> dict:
    """
    Mutates and returns a record dict with category/bureau/lane
    filled in if they were missing or 'unknown'.
    """
    text = record.get("product_name", "") + " " + str(
        record.get("raw_data", {}).get("full_text", "")
    )

    if not record.get("category") or record["category"] == "other":
        inferred = infer_category(record.get("product_name", ""), text)
        if inferred:
            record["category"] = inferred

    if not record.get("bureaus"):
        record["bureaus"] = infer_bureaus(text) or ["Experian", "Equifax", "TransUnion"]

    if not record.get("lane") or record["lane"] == "unknown":
        record["lane"] = infer_lane(text)

    return record