# Data-Furnishing-ETL

A structured Python data pipeline for collecting, normalizing, and maintaining a large-scale database of credit furnishers, reporting platforms, and financial products — powering a marketplace in the financial services / credit infrastructure space.

---

## 🧭 Project Overview

The credit furnisher industry is highly fragmented. This pipeline systematically identifies, extracts, and organizes information from public sources into a clean, queryable schema — forming the **data layer** for a furnisher marketplace platform.

### Categories Covered

| Category | Examples |
|---|---|
| Consumer Credit Builders | Starter accounts, credit-builder loans |
| Rent Reporting | Rent-to-credit platforms |
| Bill Reporting | Utility & subscription reporting |
| Secured Cards | Secured credit card issuers |
| Revolving Credit Builders | Revolving tradeline products |
| Installment Credit Builders | Installment loan products |
| Authorized User Tradelines | AU tradeline vendors |
| Commercial / Business Credit | Business credit builders |
| Fuel & Fleet Cards | Business fuel and fleet card programs |
| Net 30 / 60 / 90 / 120 Vendors | Trade credit vendors |
| Other Furnishers | Any bureau-reporting platform |

---

## 🏗️ Architecture

```
Public Web Sources
       │
       ▼
┌─────────────────────┐
│   Scraping Layer    │  Scrapy + Playwright (JS-heavy sites)
│  (crawlers/)        │  BeautifulSoup / lxml (static pages)
└─────────┬───────────┘
          │  Raw HTML / JSON
          ▼
┌─────────────────────┐
│  Extraction Layer   │  Structured field extraction
│  (extractors/)      │  AI-assisted classification
└─────────┬───────────┘
          │  Normalized records
          ▼
┌─────────────────────┐
│  Transform Layer    │  Entity deduplication
│  (transforms/)      │  Schema normalization
│                     │  Category + bureau tagging
└─────────┬───────────┘
          │  Clean records
          ▼
┌─────────────────────┐
│     PostgreSQL      │  Furnisher / product database
│     Database        │
└─────────────────────┘
          │
          ▼
┌─────────────────────┐
│   Refresh / Update  │  Scheduled re-crawl workflow
│   Workflow          │  Change detection & delta updates
└─────────────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Tools |
|---|---|
| Crawling | `Scrapy`, `Playwright` |
| Parsing | `BeautifulSoup4`, `lxml` |
| Async Scraping | `asyncio`, `httpx` |
| Data Normalization | `pandas`, custom Python |
| Deduplication | Entity matching logic + fuzzy matching |
| Storage | `PostgreSQL` |
| ORM / Queries | `psycopg2` / `SQLAlchemy` |
| Scheduling | `APScheduler` / `cron` |
| AI Classification | Anthropic Claude API (optional assist) |

---

## 📁 Repository Structure

```
Data-Furnishing-ETL/
│
├── crawlers/               # Scrapy spiders + Playwright scrapers
│   ├── static/             # BeautifulSoup-based scrapers
│   └── dynamic/            # Playwright-based scrapers for JS-heavy sites
│
├── extractors/             # Field extraction logic per site/category
│
├── transforms/             # Normalization, deduplication, tagging
│
├── db/
│   ├── schema.sql          # PostgreSQL schema definition
│   ├── migrations/         # Schema version history
│   └── models.py           # SQLAlchemy models
│
├── pipeline/               # Orchestration: run full ETL end-to-end
│
├── refresh/                # Scheduled re-crawl and delta update logic
│
├── config/
│   └── settings.py         # DB credentials, API keys, scrape settings
│
├── tests/                  # Unit + integration tests
│
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🗄️ Database Schema (Overview)

**Core tables:**

- `furnishers` — company/platform records (name, URL, category, description)
- `products` — individual credit products offered by each furnisher
- `bureau_coverage` — which bureaus each product reports to (Equifax, Experian, TransUnion)
- `reporting_types` — type of reporting (rent, bill, tradeline, etc.)
- `scrape_log` — crawl history, timestamps, change tracking

---

## 🚀 Getting Started

### 1. Clone the repo

```bash
git clone https://github.com/datafurnishingtech/Data-Furnishing-ETL.git
cd Data-Furnishing-ETL
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your PostgreSQL credentials and any API keys
```

### 4. Initialize the database

```bash
psql -U youruser -d yourdb -f db/schema.sql
```

### 5. Run the pipeline

```bash
python pipeline/run.py
```

---

## 🔄 Refresh Workflow

The pipeline is designed for **ongoing maintenance**, not a one-time scrape:

- Scheduled re-crawls detect new furnishers and product changes
- Delta updates only write records that have changed
- Scrape logs track last-seen timestamps per source
- Deduplication runs on every refresh cycle

---

## 📌 Roadmap

- [ ] Initial schema design and DB setup
- [ ] Phase 1 scrapers — static sites (BeautifulSoup)
- [ ] Phase 2 scrapers — JS-heavy sites (Playwright)
- [ ] Normalization and deduplication pipeline
- [ ] Bureau coverage tagging
- [ ] Category classification (rule-based + AI assist)
- [ ] Refresh / update scheduler
- [ ] API layer for marketplace app consumption

---

## 🤝 Contributing

This is a private project under active development. Contact the repository owner for contributor access.

---

## 📄 License

Proprietary — All rights reserved. © 2026 Data Furnishing Tech.
