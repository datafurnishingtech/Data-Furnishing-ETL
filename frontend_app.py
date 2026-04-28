import os
import pandas as pd
import streamlit as st
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

DB_DSN = os.getenv("DB_DSN", "postgresql://postgres:dost@localhost:5432/data_furnishing")

st.set_page_config(page_title="Data Furnishing MVP", layout="wide")

st.title("Data Furnishing MVP Dashboard")


@st.cache_data(ttl=60)
def load_products():
    query = """
        SELECT
            p.id,
            p.product_name,
            p.legal_name,
            p.dba_name,
            p.lane,
            p.category,
            p.subcategory,
            p.bureaus,
            p.reporting_method,
            p.intermediary,
            p.reporting_frequency,
            p.pricing,
            p.eligibility_notes,
            p.confidence_score,
            p.freshness_status,
            p.is_approved,
            p.source_url,
            p.captured_at,
            p.last_verified_at,
            sr.source_name,
            sr.category_focus,
            sr.lane_focus,
            sr.source_quality_score
        FROM public.products p
        LEFT JOIN public.source_registry sr
            ON sr.id = p.source_id
        ORDER BY p.updated_at DESC NULLS LAST, p.id DESC;
    """

    with psycopg2.connect(DB_DSN) as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=60)
def load_sources():
    query = """
        SELECT
            id,
            source_name,
            source_url,
            source_type,
            category_focus,
            lane_focus,
            is_active,
            last_scraped_at,
            source_quality_score,
            created_at,
            updated_at
        FROM public.source_registry
        ORDER BY updated_at DESC NULLS LAST, id DESC;
    """

    with psycopg2.connect(DB_DSN) as conn:
        return pd.read_sql(query, conn)


@st.cache_data(ttl=60)
def load_run_logs():
    query = """
        SELECT
            rl.id,
            sr.source_name,
            rl.started_at,
            rl.finished_at,
            rl.status,
            rl.records_found,
            rl.records_inserted,
            rl.records_updated,
            rl.records_unchanged,
            rl.records_errored,
            rl.error_message
        FROM public.scrape_run_log rl
        LEFT JOIN public.source_registry sr
            ON sr.id = rl.source_id
        ORDER BY rl.started_at DESC
        LIMIT 100;
    """

    with psycopg2.connect(DB_DSN) as conn:
        return pd.read_sql(query, conn)


products_df = load_products()
sources_df = load_sources()

tab1, tab2, tab3 = st.tabs(["Products", "Sources", "Run Logs"])


with tab1:
    st.subheader("Products")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        category_filter = st.multiselect(
            "Category",
            sorted(products_df["category"].dropna().unique())
        )

    with col2:
        lane_filter = st.multiselect(
            "Lane",
            sorted(products_df["lane"].dropna().unique())
        )

    with col3:
        method_filter = st.multiselect(
            "Reporting Method",
            sorted(products_df["reporting_method"].dropna().unique())
        )

    with col4:
        approved_filter = st.selectbox(
            "Approved",
            ["All", "Approved", "Not Approved"]
        )

    search = st.text_input("Search product/company/source")

    filtered = products_df.copy()

    if category_filter:
        filtered = filtered[filtered["category"].isin(category_filter)]

    if lane_filter:
        filtered = filtered[filtered["lane"].isin(lane_filter)]

    if method_filter:
        filtered = filtered[filtered["reporting_method"].isin(method_filter)]

    if approved_filter == "Approved":
        filtered = filtered[filtered["is_approved"] == True]
    elif approved_filter == "Not Approved":
        filtered = filtered[filtered["is_approved"] == False]

    if search:
        s = search.lower()
        filtered = filtered[
            filtered["product_name"].fillna("").str.lower().str.contains(s)
            | filtered["legal_name"].fillna("").str.lower().str.contains(s)
            | filtered["dba_name"].fillna("").str.lower().str.contains(s)
            | filtered["source_name"].fillna("").str.lower().str.contains(s)
        ]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Products", len(filtered))
    k2.metric("Sources", filtered["source_name"].nunique())
    k3.metric("Approved", int(filtered["is_approved"].fillna(False).sum()))
    k4.metric("Avg Confidence", round(filtered["confidence_score"].dropna().mean(), 2) if len(filtered) else 0)

    st.dataframe(filtered, use_container_width=True, height=550)

    csv = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Filtered CSV",
        csv,
        "products_filtered.csv",
        "text/csv"
    )


with tab2:
    st.subheader("Sources")

    source_search = st.text_input("Search source", key="source_search")

    source_filtered = sources_df.copy()

    if source_search:
        s = source_search.lower()
        source_filtered = source_filtered[
            source_filtered["source_name"].fillna("").str.lower().str.contains(s)
            | source_filtered["source_url"].fillna("").str.lower().str.contains(s)
            | source_filtered["category_focus"].fillna("").str.lower().str.contains(s)
        ]

    st.metric("Total Sources", len(source_filtered))
    st.dataframe(source_filtered, use_container_width=True, height=550)


with tab3:
    st.subheader("Scrape Run Logs")

    logs_df = load_run_logs()

    st.dataframe(logs_df, use_container_width=True, height=550)