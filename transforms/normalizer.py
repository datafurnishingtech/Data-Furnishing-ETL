"""
transforms/normalizer.py
=========================
Stateless normalization functions applied to every extracted record
before DB upsert.

normalize_record(raw: dict, source_meta: dict) -> dict
  - Cleans & validates fields
  - Injects source-level defaults (bureaus, lane, category, etc.)
  - Returns a dict ready for Products.upsert()
"""
from __future__ import annotations

import re

BUREAU_ALIASES: dict[str, str] = {
    "exp":          "Experian",
    "experian":     "Experian",
    "eq":           "Equifax",
    "equifax":      "Equifax",
    "tu":           "TransUnion",
    "transunion":   "TransUnion",
    "trans union":  "TransUnion",
    "dnb":          "D&B",
    "d&b":          "D&B",
    "dun":          "D&B",
    "sbfe":         "SBFE",
    "exp business": "Experian Business",
    "eq business":  "Equifax Business",
}

ALL_CONSUMER_BUREAUS = ["Experian", "Equifax", "TransUnion"]


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    return cleaned or None


def _normalize_bureaus(raw: list[str] | None, text_hint: str = "") -> list[str]:
    """
    Normalize bureau list from raw scraped strings + optional text hint.
    Falls back to ALL_CONSUMER_BUREAUS if nothing parseable found.
    """
    found: set[str] = set()

    sources = list(raw or []) + [text_hint]
    for s in sources:
        lower = s.lower()
        for alias, canonical in BUREAU_ALIASES.items():
            if alias in lower:
                found.add(canonical)

    return sorted(found) if found else ALL_CONSUMER_BUREAUS


def _normalize_pricing(raw: str | None) -> str | None:
    if not raw:
        return None
    # Collapse whitespace, strip redundant punctuation
    p = re.sub(r"\s+", " ", raw).strip().rstrip(";,")
    return p or None


def _normalize_lane(raw: str | None) -> str:
    if not raw:
        return "consumer"
    lower = raw.lower()
    if "business" in lower:
        return "business"
    if "both" in lower:
        return "both"
    return "consumer"


def _normalize_approval_type(raw: str | None) -> str | None:
    if not raw:
        return None
    lower = raw.lower()
    if any(k in lower for k in ["instant", "automatic", "guaranteed"]):
        return "instant_approval"
    if any(k in lower for k in ["manual", "review", "underwriting"]):
        return "manual_review"
    if any(k in lower for k in ["open", "no approval", "no credit check"]):
        return "open"
    return raw


def normalize_record(raw: dict, source_meta: dict) -> dict:
    """
    Merge extractor output + source-level metadata into a clean
    dict that matches Products.upsert() kwargs.

    Parameters
    ----------
    raw         : dict from Extractor.extract()
    source_meta : dict with source-level defaults, e.g.:
        {
            "legal_name": "...", "dba_name": "...",
            "lane": "consumer", "category": "authorized_user_tradelines",
            "reporting_method": "indirect", "intermediary": "Broker",
            "reporting_frequency": "monthly",
            "positive_only": True, "historical_backfill": False,
            "confidence_score": 80, "source_url": "...",
        }
    """
    rd = raw.get("raw_data", {})

    # Bureau detection priority: raw_data field → text hints → source default
    bureaus_hint = " ".join([
        " ".join(rd.get("bureaus_detected", [])),
        rd.get("bureaus_raw", ""),
    ])
    bureaus = _normalize_bureaus(
        source_meta.get("bureaus"),
        bureaus_hint,
    )

    return {
        # Identity
        "product_name":       _clean(raw.get("product_name")) or "Unknown Product",
        "legal_name":         source_meta.get("legal_name"),
        "dba_name":           source_meta.get("dba_name"),
        # Classification
        "lane":               _normalize_lane(source_meta.get("lane", "consumer")),
        "category":           source_meta.get("category", "other"),
        "subcategory":        _clean(raw.get("subcategory")),
        # Bureau / reporting
        "bureaus":            bureaus,
        "reporting_method":   source_meta.get("reporting_method", "unknown"),
        "intermediary":       source_meta.get("intermediary"),
        "reporting_frequency": source_meta.get("reporting_frequency", "unknown"),
        "positive_only":      source_meta.get("positive_only"),
        "historical_backfill": source_meta.get("historical_backfill"),
        # Product details
        "pricing":            _normalize_pricing(raw.get("pricing")),
        "eligibility_notes":  _clean(raw.get("eligibility_notes")),
        "approval_type":      _normalize_approval_type(raw.get("approval_type")),
        # Meta
        "source_url":         source_meta.get("source_url"),
        "confidence_score":   source_meta.get("confidence_score", 50),
        "notes":              _clean(raw.get("notes")),
        "raw_data":           rd,
    }