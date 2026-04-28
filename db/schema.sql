-- ═══════════════════════════════════════════════════════════════════
-- Data-Furnishing-ETL  —  Full Database Schema
-- Run: psql $DATABASE_URL -f db/schema.sql
-- ═══════════════════════════════════════════════════════════════════

-- ─── Extensions ──────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "pgcrypto";     -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS "pg_trgm";      -- trigram fuzzy search


-- ─── source_registry ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS public.source_registry (
    id                   BIGSERIAL PRIMARY KEY,
    source_name          TEXT NOT NULL,
    source_url           TEXT NOT NULL UNIQUE,
    source_type          TEXT NOT NULL,
        -- official_company_page | product_page | faq_help_center
        -- pricing_page | partner_disclosure_page | eligibility_terms_page
    category_focus       TEXT,
        -- rent_reporting | bill_reporting | secured_cards
        -- authorized_user_tradelines | net_30_vendor | fuel_fleet_cards | etc.
    lane_focus           TEXT,
        -- consumer | business | both
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    last_scraped_at      TIMESTAMPTZ,
    source_quality_score INTEGER      DEFAULT 50
                         CHECK (source_quality_score BETWEEN 0 AND 100),
    scrape_config        JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_source_registry_category
    ON public.source_registry (category_focus);

CREATE INDEX IF NOT EXISTS idx_source_registry_active
    ON public.source_registry (is_active);


-- ─── products ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS public.products (
    id                   BIGSERIAL PRIMARY KEY,
    source_id            BIGINT REFERENCES public.source_registry(id)
                         ON DELETE SET NULL,
    legal_name           TEXT,
    dba_name             TEXT,
    product_name         TEXT NOT NULL,
    lane                 TEXT NOT NULL,
        -- consumer | business
    category             TEXT NOT NULL,
    subcategory          TEXT,
    bureaus              TEXT[]  NOT NULL DEFAULT ARRAY[]::TEXT[],
        -- Experian | Equifax | TransUnion | D&B | SBFE
        -- Experian Business | Equifax Business
    reporting_method     TEXT,
        -- direct | indirect | unknown
    intermediary         TEXT,
        -- e.g. SBFE | CredHub | Broker
    reporting_frequency  TEXT,
        -- monthly | quarterly | on_event | unknown
    positive_only        BOOLEAN,
    historical_backfill  BOOLEAN,
    pricing              TEXT,
    eligibility_notes    TEXT,
    approval_type        TEXT,
    source_url           TEXT,
    captured_at          TIMESTAMPTZ  DEFAULT NOW(),
    last_verified_at     TIMESTAMPTZ,
    confidence_score     INTEGER      DEFAULT 50
                         CHECK (confidence_score BETWEEN 0 AND 100),
    verified_by          TEXT DEFAULT 'scraper',
        -- scraper | manual_review | vendor_self_reported
    freshness_status     TEXT DEFAULT 'fresh',
        -- fresh | aging | stale
    notes                TEXT,
    raw_data             JSONB  NOT NULL DEFAULT '{}'::jsonb,
    is_approved          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- Required for ON CONFLICT upsert in scraper
CREATE UNIQUE INDEX IF NOT EXISTS uq_products_source_name
    ON public.products (source_id, product_name);

CREATE INDEX IF NOT EXISTS idx_products_category
    ON public.products (category);

CREATE INDEX IF NOT EXISTS idx_products_lane
    ON public.products (lane);

CREATE INDEX IF NOT EXISTS idx_products_bureaus
    ON public.products USING gin (bureaus);

CREATE INDEX IF NOT EXISTS idx_products_freshness
    ON public.products (freshness_status);

CREATE INDEX IF NOT EXISTS idx_products_raw_data
    ON public.products USING gin (raw_data);

-- Trigram index for fuzzy product name search
CREATE INDEX IF NOT EXISTS idx_products_name_trgm
    ON public.products USING gin (product_name gin_trgm_ops);


-- ─── scrape_run_log ──────────────────────────────────────────────
-- Tracks every pipeline execution for auditing and debugging
CREATE TABLE IF NOT EXISTS public.scrape_run_log (
    id           BIGSERIAL PRIMARY KEY,
    source_id    BIGINT REFERENCES public.source_registry(id) ON DELETE CASCADE,
    started_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at  TIMESTAMPTZ,
    status       TEXT NOT NULL DEFAULT 'running',
        -- running | success | partial | failed
    records_found    INTEGER DEFAULT 0,
    records_inserted INTEGER DEFAULT 0,
    records_updated  INTEGER DEFAULT 0,
    records_unchanged INTEGER DEFAULT 0,
    records_errored  INTEGER DEFAULT 0,
    error_message    TEXT,
    run_metadata     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_run_log_source
    ON public.scrape_run_log (source_id, started_at DESC);


-- ─── Auto-update updated_at trigger ─────────────────────────────
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger WHERE tgname = 'trg_source_registry_updated_at'
    ) THEN
        CREATE TRIGGER trg_source_registry_updated_at
        BEFORE UPDATE ON public.source_registry
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger WHERE tgname = 'trg_products_updated_at'
    ) THEN
        CREATE TRIGGER trg_products_updated_at
        BEFORE UPDATE ON public.products
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
    END IF;
END $$;