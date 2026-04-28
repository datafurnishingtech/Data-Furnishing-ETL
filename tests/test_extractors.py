"""
tests/test_extractors.py
=========================
Unit tests for the Tradeline Supply extractor.
No DB or browser required — tests pure extraction logic.
"""
import pytest
from crawlers.base import CrawlResult
from extractors.au_tradelines.tradeline_supply_extractor import (
    TradelineSupplyExtractor,
    _detect_bureaus, _parse_price, _parse_credit_limit, _parse_age,
    _build_product_name,
)


EXTRACTOR = TradelineSupplyExtractor()

SOURCE_SLUG = "tradeline_supply"
SOURCE_URL  = "https://www.tradelinesupply.com/pricing/"


def make_result(**kwargs) -> CrawlResult:
    defaults = {
        "source_slug": SOURCE_SLUG,
        "source_url":  SOURCE_URL,
        "success":     True,
        "raw": {"table_rows": [], "card_elements": [], "page_text": "", "page_url": SOURCE_URL},
    }
    defaults["raw"].update(kwargs)
    return CrawlResult(**{k: v for k, v in defaults.items() if k != "raw"},
                       raw=defaults["raw"])


# ── Parsing helpers ───────────────────────────────────────────────

class TestParsePrice:
    def test_basic(self):
        assert _parse_price("Price: $149.00") == "$149.00"

    def test_no_price(self):
        assert _parse_price("no price here") is None

    def test_with_commas(self):
        assert _parse_price("$1,200.00") == "$1,200.00"


class TestParseCreditLimit:
    def test_explicit_label(self):
        result = _parse_credit_limit("Credit Limit: $5,000")
        assert result == "$5,000"

    def test_k_notation(self):
        result = _parse_credit_limit("credit limit: $10k")
        assert result == "$10,000"

    def test_no_limit(self):
        assert _parse_credit_limit("no info") is None


class TestParseAge:
    def test_years_and_months(self):
        result = _parse_age("3 years 6 months old")
        assert result == "3 yr 6 mo"

    def test_years_only(self):
        result = _parse_age("5 years")
        assert result == "5 yr"

    def test_no_age(self):
        assert _parse_age("no age data") is None


class TestDetectBureaus:
    def test_all_three(self):
        bureaus = _detect_bureaus("Reports to Experian, Equifax, and TransUnion")
        assert set(bureaus) == {"Experian", "Equifax", "TransUnion"}

    def test_defaults_to_all_three(self):
        bureaus = _detect_bureaus("no bureau mentioned")
        assert bureaus == ["Experian", "Equifax", "TransUnion"]

    def test_partial(self):
        bureaus = _detect_bureaus("only Experian reporting")
        assert bureaus == ["Experian"]


class TestBuildProductName:
    def test_full(self):
        assert _build_product_name("Chase Sapphire", "$10,000", "5 yr") == \
               "Chase Sapphire | $10,000 | 5 yr"

    def test_no_extras(self):
        assert _build_product_name("Chase Sapphire", None, None) == "Chase Sapphire"


# ── Extractor strategies ──────────────────────────────────────────

class TestTableStrategy:
    def test_basic_table_row(self):
        result = make_result(table_rows=[{
            "_headers": ["card name", "credit limit", "age", "price"],
            "_cells":   ["Chase Freedom", "$5,000", "3 years", "$149"],
            "card name":    "Chase Freedom",
            "credit limit": "$5,000",
            "age":          "3 years",
            "price":        "$149",
        }])
        records = EXTRACTOR.safe_extract(result)
        assert len(records) == 1
        assert "Chase Freedom" in records[0]["product_name"]
        assert records[0]["pricing"] is not None

    def test_skips_empty_rows(self):
        result = make_result(table_rows=[
            {"_headers": ["card", "price"], "_cells": ["", ""]},
        ])
        records = EXTRACTOR.safe_extract(result)
        assert records == []


class TestCardStrategy:
    def test_basic_card(self):
        result = make_result(
            table_rows=[],   # force card strategy
            card_elements=[{
                "_selector": "[class*='tradeline-item']",
                "text": "Discover It\nCredit Limit: $2,000\n2 years\n$89.00",
            }],
        )
        records = EXTRACTOR.safe_extract(result)
        assert len(records) == 1
        assert "Discover" in records[0]["product_name"]


class TestRawTextFallback:
    def test_fallback_returns_one_record(self):
        result = make_result(
            table_rows=[],
            card_elements=[],
            page_text="Some pricing page text about tradelines.",
        )
        records = EXTRACTOR.safe_extract(result)
        assert len(records) == 1
        assert records[0]["raw_data"]["_needs_ai"] is True

    def test_failed_crawl_returns_empty(self):
        result = CrawlResult(
            source_slug=SOURCE_SLUG,
            source_url=SOURCE_URL,
            success=False,
            error="Connection refused",
        )
        records = EXTRACTOR.safe_extract(result)
        assert records == []