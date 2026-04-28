"""
tests/test_transforms.py
=========================
Unit tests for normalizer, deduplicator, and tagger.
Run: pytest tests/
"""
import pytest
from transforms.normalizer import (
    normalize_record, _normalize_bureaus, _normalize_pricing,
    _normalize_lane, ALL_CONSUMER_BUREAUS,
)
from transforms.deduplicator import dedup_batch
from transforms.tagger import infer_category, infer_bureaus, apply_tags

SOURCE_META = {
    "legal_name":          "Tradeline Supply Company, LLC",
    "dba_name":            "Tradeline Supply",
    "lane":                "consumer",
    "category":            "authorized_user_tradelines",
    "bureaus":             ["Experian", "Equifax", "TransUnion"],
    "reporting_method":    "indirect",
    "intermediary":        "Broker",
    "reporting_frequency": "monthly",
    "positive_only":       True,
    "historical_backfill": False,
    "confidence_score":    80,
    "source_url":          "https://www.tradelinesupply.com/pricing/",
}


# ── Normalizer tests ──────────────────────────────────────────────

class TestNormalizeBureaus:
    def test_all_three_consumer(self):
        result = _normalize_bureaus(["Experian", "Equifax", "TransUnion"])
        assert set(result) == {"Experian", "Equifax", "TransUnion"}

    def test_alias_tu(self):
        result = _normalize_bureaus(None, "reports to TU and EQ")
        assert "TransUnion" in result
        assert "Equifax" in result

    def test_fallback_all_consumer(self):
        result = _normalize_bureaus(None, "no bureau info here")
        assert result == ALL_CONSUMER_BUREAUS

    def test_business_bureau(self):
        result = _normalize_bureaus(None, "D&B and SBFE reporting")
        assert "D&B" in result
        assert "SBFE" in result


class TestNormalizePricing:
    def test_clean_semicolons(self):
        assert _normalize_pricing("Price: $149; CL: $5,000;") == "Price: $149; CL: $5,000"

    def test_none_input(self):
        assert _normalize_pricing(None) is None

    def test_whitespace_collapsed(self):
        assert _normalize_pricing("Price:   $99.00") == "Price: $99.00"


class TestNormalizeLane:
    def test_business(self):
        assert _normalize_lane("business") == "business"

    def test_consumer_default(self):
        assert _normalize_lane(None) == "consumer"

    def test_both(self):
        assert _normalize_lane("both consumer and business") == "both"


class TestNormalizeRecord:
    def test_full_record(self):
        raw = {
            "product_name": "Chase Freedom | $5,000 | 3 yr",
            "pricing":      "Price: $199",
            "subcategory":  "au_tradelines",
            "raw_data":     {"card_name": "Chase Freedom", "price_raw": "$199"},
        }
        result = normalize_record(raw, SOURCE_META)
        assert result["product_name"] == "Chase Freedom | $5,000 | 3 yr"
        assert result["lane"] == "consumer"
        assert result["category"] == "authorized_user_tradelines"
        assert result["reporting_method"] == "indirect"
        assert result["bureaus"] == ["Experian", "Equifax", "TransUnion"]

    def test_empty_product_name_gets_default(self):
        raw = {"product_name": "", "raw_data": {}}
        result = normalize_record(raw, SOURCE_META)
        assert result["product_name"] == "Unknown Product"


# ── Deduplicator tests ────────────────────────────────────────────

class TestDedupBatch:
    def make_rec(self, name):
        return {"product_name": name, "raw_data": {}}

    def test_identical_names_deduped(self):
        records = [
            self.make_rec("Chase Sapphire | $10,000 | 5 yr"),
            self.make_rec("Chase Sapphire | $10,000 | 5 yr"),
        ]
        result = dedup_batch(records)
        assert len(result) == 1

    def test_distinct_names_kept(self):
        records = [
            self.make_rec("Chase Sapphire | $10,000 | 5 yr"),
            self.make_rec("Discover It | $3,000 | 2 yr"),
        ]
        result = dedup_batch(records)
        assert len(result) == 2

    def test_empty_batch(self):
        assert dedup_batch([]) == []

    def test_near_duplicate_deduped(self):
        records = [
            self.make_rec("Chase Sapphire Reserve $10000 5yr"),
            self.make_rec("Chase Sapphire Reserve | $10,000 | 5 yr"),
        ]
        result = dedup_batch(records)
        assert len(result) == 1


# ── Tagger tests ──────────────────────────────────────────────────

class TestInferCategory:
    def test_au_tradeline(self):
        assert infer_category("authorized user tradeline card") == "authorized_user_tradelines"

    def test_rent_reporting(self):
        assert infer_category("rent reporting service") == "rent_reporting"

    def test_net30(self):
        assert infer_category("Net 30 vendor account") == "net_30_vendor"

    def test_unknown(self):
        assert infer_category("xyzzy widget co") is None


class TestInferBureaus:
    def test_all_three(self):
        result = infer_bureaus("Reports to Experian, Equifax, and TransUnion monthly")
        assert set(result) == {"Experian", "Equifax", "TransUnion"}

    def test_none(self):
        assert infer_bureaus("no bureau here") == []


class TestApplyTags:
    def test_fills_missing_category(self):
        rec = {
            "product_name": "authorized user tradeline card",
            "category": "other",
            "bureaus": [],
            "lane": "",
            "raw_data": {},
        }
        result = apply_tags(rec)
        assert result["category"] == "authorized_user_tradelines"

    def test_fills_missing_bureaus(self):
        rec = {
            "product_name": "some card Experian Equifax TransUnion",
            "category":     "authorized_user_tradelines",
            "bureaus":      [],
            "lane":         "consumer",
            "raw_data":     {},
        }
        result = apply_tags(rec)
        assert len(result["bureaus"]) > 0