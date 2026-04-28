"""
db/models.py
============
All SQL queries in one place — no magic, plain psycopg2.
Organised into three namespaced classes:
  SourceRegistry  — CRUD for source_registry
  Products        — CRUD + incremental upsert for products
  RunLog          — insert / close scrape_run_log entries
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any

import psycopg2.extras

from db.connection import get_conn

log = logging.getLogger(__name__)


# ─── Shared helpers ──────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stable_hash(obj: Any) -> str:
    """SHA-256 of a JSON-serialisable object (deterministic)."""
    dumped = json.dumps(obj, sort_keys=True, default=str)
    return hashlib.sha256(dumped.encode()).hexdigest()


# ─── SourceRegistry ──────────────────────────────────────────────

class SourceRegistry:

    @staticmethod
    def upsert(
        *,
        source_name: str,
        source_url: str,
        source_type: str,
        category_focus: str | None = None,
        lane_focus: str | None = None,
        quality_score: int = 50,
        scrape_config: dict | None = None,
    ) -> int:
        """
        Insert or update a source. Returns the source id.
        On conflict (source_url), refreshes last_scraped_at and is_active.
        """
        sql = """
        INSERT INTO public.source_registry (
            source_name, source_url, source_type,
            category_focus, lane_focus,
            is_active, last_scraped_at,
            source_quality_score, scrape_config
        ) VALUES (
            %(source_name)s, %(source_url)s, %(source_type)s,
            %(category_focus)s, %(lane_focus)s,
            TRUE, %(now)s,
            %(quality_score)s, %(scrape_config)s
        )
        ON CONFLICT (source_url) DO UPDATE SET
            last_scraped_at      = EXCLUDED.last_scraped_at,
            is_active            = TRUE,
            source_quality_score = EXCLUDED.source_quality_score,
            updated_at           = NOW()
        RETURNING id;
        """
        params = {
            "source_name":    source_name,
            "source_url":     source_url,
            "source_type":    source_type,
            "category_focus": category_focus,
            "lane_focus":     lane_focus,
            "quality_score":  quality_score,
            "scrape_config":  psycopg2.extras.Json(scrape_config or {}),
            "now":            _now(),
        }
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                row = cur.fetchone()
            conn.commit()
        return row["id"]

    @staticmethod
    def get_by_url(source_url: str) -> dict | None:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM public.source_registry WHERE source_url = %s",
                    (source_url,),
                )
                return cur.fetchone()

    @staticmethod
    def list_active() -> list[dict]:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM public.source_registry WHERE is_active = TRUE ORDER BY id"
                )
                return cur.fetchall()


# ─── Products ────────────────────────────────────────────────────

class Products:

    @staticmethod
    def _get_existing_hash(conn, source_id: int, product_name: str) -> str | None:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT raw_data->>'_content_hash'
                FROM   public.products
                WHERE  source_id = %s AND product_name = %s
                LIMIT  1
                """,
                (source_id, product_name),
            )
            row = cur.fetchone()
        return row[0] if row else None

    @staticmethod
    def upsert(
        *,
        source_id: int,
        product_name: str,
        lane: str,
        category: str,
        raw_data: dict,
        legal_name: str | None = None,
        dba_name: str | None = None,
        subcategory: str | None = None,
        bureaus: list[str] | None = None,
        reporting_method: str | None = None,
        intermediary: str | None = None,
        reporting_frequency: str | None = None,
        positive_only: bool | None = None,
        historical_backfill: bool | None = None,
        pricing: str | None = None,
        eligibility_notes: str | None = None,
        approval_type: str | None = None,
        source_url: str | None = None,
        confidence_score: int = 50,
        notes: str | None = None,
    ) -> str:
        """
        Incremental upsert.
        Returns: 'inserted' | 'updated' | 'unchanged'
        """
        # Build hash from raw_data (excluding the hash key itself)
        hashable = {k: v for k, v in raw_data.items() if k != "_content_hash"}
        new_hash = _stable_hash(hashable)

        with get_conn() as conn:
            old_hash = Products._get_existing_hash(conn, source_id, product_name)

            if old_hash == new_hash:
                # No content change — just refresh verification timestamp
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE public.products
                        SET    last_verified_at = NOW(),
                               freshness_status = 'fresh',
                               updated_at       = NOW()
                        WHERE  source_id = %s AND product_name = %s
                        """,
                        (source_id, product_name),
                    )
                conn.commit()
                return "unchanged"

            raw_data["_content_hash"] = new_hash

            sql = """
            INSERT INTO public.products (
                source_id, legal_name, dba_name, product_name,
                lane, category, subcategory,
                bureaus, reporting_method, intermediary,
                reporting_frequency, positive_only, historical_backfill,
                pricing, eligibility_notes, approval_type,
                source_url, captured_at, last_verified_at,
                confidence_score, verified_by, freshness_status,
                notes, raw_data, is_approved
            ) VALUES (
                %(source_id)s, %(legal_name)s, %(dba_name)s, %(product_name)s,
                %(lane)s, %(category)s, %(subcategory)s,
                %(bureaus)s, %(reporting_method)s, %(intermediary)s,
                %(reporting_frequency)s, %(positive_only)s, %(historical_backfill)s,
                %(pricing)s, %(eligibility_notes)s, %(approval_type)s,
                %(source_url)s, %(captured_at)s, %(captured_at)s,
                %(confidence_score)s, 'scraper', 'fresh',
                %(notes)s, %(raw_data)s, FALSE
            )
            ON CONFLICT (source_id, product_name) DO UPDATE SET
                pricing             = EXCLUDED.pricing,
                eligibility_notes   = EXCLUDED.eligibility_notes,
                bureaus             = EXCLUDED.bureaus,
                reporting_method    = EXCLUDED.reporting_method,
                reporting_frequency = EXCLUDED.reporting_frequency,
                positive_only       = EXCLUDED.positive_only,
                raw_data            = EXCLUDED.raw_data,
                last_verified_at    = EXCLUDED.last_verified_at,
                confidence_score    = EXCLUDED.confidence_score,
                freshness_status    = 'fresh',
                notes               = EXCLUDED.notes,
                updated_at          = NOW()
            """
            params = {
                "source_id":          source_id,
                "legal_name":         legal_name,
                "dba_name":           dba_name,
                "product_name":       product_name,
                "lane":               lane,
                "category":           category,
                "subcategory":        subcategory,
                "bureaus":            bureaus or [],
                "reporting_method":   reporting_method,
                "intermediary":       intermediary,
                "reporting_frequency": reporting_frequency,
                "positive_only":      positive_only,
                "historical_backfill": historical_backfill,
                "pricing":            pricing,
                "eligibility_notes":  eligibility_notes,
                "approval_type":      approval_type,
                "source_url":         source_url,
                "captured_at":        _now(),
                "confidence_score":   confidence_score,
                "notes":              notes,
                "raw_data":           psycopg2.extras.Json(raw_data),
            }
            with conn.cursor() as cur:
                cur.execute(sql, params)
            conn.commit()

        return "inserted" if old_hash is None else "updated"

    @staticmethod
    def mark_stale(days_without_verification: int = 14) -> int:
        """Mark products not verified in N days as stale."""
        sql = """
        UPDATE public.products
        SET    freshness_status = 'stale', updated_at = NOW()
        WHERE  last_verified_at < NOW() - INTERVAL '1 day' * %s
          AND  freshness_status != 'stale'
        """
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (days_without_verification,))
                count = cur.rowcount
            conn.commit()
        return count

    @staticmethod
    def mark_aging(days: int = 7) -> int:
        """Mark products not verified in N days as aging."""
        sql = """
        UPDATE public.products
        SET    freshness_status = 'aging', updated_at = NOW()
        WHERE  last_verified_at < NOW() - INTERVAL '1 day' * %s
          AND  freshness_status = 'fresh'
        """
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (days,))
                count = cur.rowcount
            conn.commit()
        return count


# ─── RunLog ──────────────────────────────────────────────────────

class RunLog:

    @staticmethod
    def start(source_id: int, metadata: dict | None = None) -> int:
        sql = """
        INSERT INTO public.scrape_run_log (source_id, started_at, status, run_metadata)
        VALUES (%s, NOW(), 'running', %s)
        RETURNING id
        """
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (source_id, psycopg2.extras.Json(metadata or {})))
                row = cur.fetchone()
            conn.commit()
        return row["id"]

    @staticmethod
    def finish(
        run_id: int,
        *,
        status: str,
        found: int = 0,
        inserted: int = 0,
        updated: int = 0,
        unchanged: int = 0,
        errored: int = 0,
        error_message: str | None = None,
    ) -> None:
        sql = """
        UPDATE public.scrape_run_log SET
            finished_at        = NOW(),
            status             = %(status)s,
            records_found      = %(found)s,
            records_inserted   = %(inserted)s,
            records_updated    = %(updated)s,
            records_unchanged  = %(unchanged)s,
            records_errored    = %(errored)s,
            error_message      = %(error_message)s
        WHERE id = %(run_id)s
        """
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, {
                    "run_id":        run_id,
                    "status":        status,
                    "found":         found,
                    "inserted":      inserted,
                    "updated":       updated,
                    "unchanged":     unchanged,
                    "errored":       errored,
                    "error_message": error_message,
                })
            conn.commit()