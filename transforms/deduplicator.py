"""
transforms/deduplicator.py
===========================
In-batch deduplication before DB writes.

Also provides a DB-level dedup scan that identifies likely
duplicate products across different source IDs using fuzzy
name matching (rapidfuzz + trigram similarity).
"""
from __future__ import annotations

import logging
from itertools import combinations

from rapidfuzz import fuzz

log = logging.getLogger(__name__)

# Similarity threshold (0-100). Records above this score
# within the SAME category are flagged as potential duplicates.
DEDUP_THRESHOLD = 88


def dedup_batch(records: list[dict]) -> list[dict]:
    """
    Remove near-duplicate records from a single scrape batch.

    Keeps the record with the longer / richer product_name.
    Operates in-memory before DB writes.
    """
    if not records:
        return records

    kept: list[dict] = []
    dropped: set[int] = set()

    for i, rec_a in enumerate(records):
        if i in dropped:
            continue
        for j, rec_b in enumerate(records):
            if j <= i or j in dropped:
                continue
            score = fuzz.token_sort_ratio(
                rec_a["product_name"], rec_b["product_name"]
            )
            if score >= DEDUP_THRESHOLD:
                # Keep the richer record
                if len(rec_b["product_name"]) > len(rec_a["product_name"]):
                    dropped.add(i)
                    log.debug(
                        "Dedup: dropping '%s' (dup of '%s', score=%d)",
                        rec_a["product_name"], rec_b["product_name"], score,
                    )
                else:
                    dropped.add(j)
                    log.debug(
                        "Dedup: dropping '%s' (dup of '%s', score=%d)",
                        rec_b["product_name"], rec_a["product_name"], score,
                    )

        if i not in dropped:
            kept.append(rec_a)

    log.info("Dedup: %d → %d records (removed %d)", len(records), len(kept), len(dropped))
    return kept


def find_cross_source_duplicates(products: list[dict]) -> list[tuple[dict, dict, float]]:
    """
    Given a list of product dicts (from the DB), return pairs of
    (product_a, product_b, similarity_score) that are likely duplicates
    across different sources.

    Useful for a periodic admin scan.
    """
    dupes: list[tuple[dict, dict, float]] = []
    same_category = {}

    for p in products:
        cat = p.get("category", "")
        same_category.setdefault(cat, []).append(p)

    for cat, group in same_category.items():
        for a, b in combinations(group, 2):
            if a.get("source_id") == b.get("source_id"):
                continue
            score = fuzz.token_sort_ratio(
                a["product_name"], b["product_name"]
            )
            if score >= DEDUP_THRESHOLD:
                dupes.append((a, b, score))

    return dupes