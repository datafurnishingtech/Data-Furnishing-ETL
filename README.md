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

 
## Project Structure
 
```
Data-Furnishing-ETL/
│
├── config/
│   └── settings.py          # All config loaded from .env
│
├── db/
│   ├── schema.sql            # Full PostgreSQL schema (run once)
│   ├── connection.py         # Thread-safe connection pool
│   ├── models.py             # SourceRegistry, Products, RunLog queries
│   └── migrations/           # Incremental schema changes
│
├── crawlers/
│   ├── base.py               # Abstract BaseCrawler
│   ├── static/               # BeautifulSoup scrapers (static pages)
│   └── dynamic/
│       ├── base_dynamic.py   # Playwright base crawler
│       └── tradeline_supply.py
│
├── extractors/
│   ├── base.py               # Abstract BaseExtractor
│   └── au_tradelines/
│       └── tradeline_supply_extractor.py
│
├── transforms/
│   ├── normalizer.py         # Field normalization (bureaus, pricing, lane)
│   ├── deduplicator.py       # In-batch + cross-source fuzzy dedup
│   └── tagger.py             # Category / bureau / lane inference
│
├── pipeline/
│   └── runner.py             # Full ETL orchestration + CLI
│
├── refresh/
│   └── scheduler.py          # APScheduler cron daemon
│
├── tests/
│   ├── test_extractors.py
│   └── test_transforms.py
│
├── .env.example
├── requirements.txt
├── Makefile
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



# Credit Furnishing Ecosystem — Source Discovery & System Design Strategy

**Classification:** Intelligence Architecture Document  
**Version:** 1.0  
**Scope:** All 22 credit furnishing categories across consumer, business, and commercial credit  

---

## EXECUTIVE SUMMARY

This document defines a complete, production-grade strategy for discovering, classifying, prioritizing, and continuously expanding a comprehensive map of all websites operating in the credit furnishing ecosystem. The system is designed as a *discovery engine*, not a scraper — its job is to build an authoritative, structured index of every relevant source before any data extraction begins.

The architecture is built on four core pillars:
1. **Multi-vector discovery** — no single search method; simultaneous seeding from search, directories, competitors, and link graphs
2. **Automated classification** — every discovered URL is typed and scored before queuing
3. **Expansion loops** — the system feeds itself; each discovered page generates new discovery targets
4. **Coverage intelligence** — the system knows which categories are thin and rebalances automatically

---

## STEP 1 — CATEGORY BREAKDOWN

Each category is defined by what qualifies as a valid member, who typically operates in it, and how they present online.

---

### 1.1 Consumer Credit Builders

**Qualifies as:** Any platform whose primary product is helping consumers build or establish personal credit history, typically targeting thin-file or no-file individuals.

**Typical companies:** Self Financial, Kikoff, Credit Strong, Grow Credit, Cleo, Bright Money

**Online presentation pattern:**
- Landing pages emphasizing "build credit from scratch," "no credit check required"
- Credit score progress dashboards, testimonials
- Blog content targeting "credit building tips," "how to build credit fast"
- Heavy SEO around "best credit builder," "credit builder loan"

---

### 1.2 Rent Reporting Platforms

**Qualifies as:** Services that report monthly rent payments to one or more of the three major credit bureaus (Equifax, Experian, TransUnion) on behalf of tenants or landlords.

**Typical companies:** Rental Kharma, RentTrack, Boom, Piñata, LevelCredit, Experian RentBureau, PayYourRent

**Online presentation pattern:**
- Dual audience pages (tenant-facing and landlord/property manager-facing)
- Bureau logos prominently displayed (proof of reporting)
- FAQ sections about which bureaus they report to
- Integration pages with property management software (Yardi, AppFolio, etc.)

---

### 1.3 Bill Reporting Platforms

**Qualifies as:** Services that report utility, phone, subscription, or other recurring bill payments to credit bureaus, typically as add-on credit-building features.

**Typical companies:** Experian Boost, UltraFICO, eCredable Lift, LevelCredit, PaymentReport.com, Rent Reporters

**Online presentation pattern:**
- "Free" hook messaging (Experian Boost is free)
- List of supported bill types (Netflix, phone, utilities, etc.)
- Clear bureau reporting disclosures
- Often embedded in larger credit monitoring platforms

---

### 1.4 Authorized User Tradeline Vendors

**Qualifies as:** Companies that facilitate the purchase of authorized user (AU) positions on aged, high-limit credit card accounts to boost credit scores.

**Typical companies:** Tradeline Supply Company, BoostCredit101, CreditPros, 800 Credit Score, PersonalTradelines.com

**Online presentation pattern:**
- Tables of tradeline inventory (age, limit, utilization, price)
- "How authorized user tradelines work" educational content
- Pricing calculators
- Often carefully worded to avoid language that implies credit repair
- Heavy affiliate ecosystem; many reseller/white-label pages

---

### 1.5 Secured Cards

**Qualifies as:** Credit cards requiring a security deposit, designed primarily for credit building or rebuilding, with bureau reporting as a core feature.

**Typical companies:** Discover it Secured, Capital One Secured, OpenSky, Chime Credit Builder, First Progress, Citi Secured, Applied Bank

**Online presentation pattern:**
- Bank/fintech product pages
- Comparison tables (deposit required, credit limit, annual fee, bureaus reported to)
- "Graduate to unsecured" upgrade path messaging
- Heavy presence on comparison aggregators (NerdWallet, Bankrate, Credit Karma)

---

### 1.6 Revolving Credit-Building Products

**Qualifies as:** Any revolving credit product (credit line, credit card variant, or virtual credit line) where the primary positioning is credit building rather than purchasing power.

**Typical companies:** Grow Credit, Kikoff Credit Account, Chime Credit Builder, Extra Debit Card, Zolve

**Online presentation pattern:**
- Emphasize "reports to all 3 bureaus"
- Low or no fees, small credit limits
- Fintech-forward branding; mobile app screenshots
- Often subscription-based access models

---

### 1.7 Installment Credit-Building Products

**Qualifies as:** Loan products (often not distributing funds) where the consumer makes installment payments that are reported to credit bureaus, building installment credit history.

**Typical companies:** Self Financial (Credit Builder Account), Credit Strong, MoneyLion Credit Builder Plus, DCU Credit Builder Loan, Digital Federal Credit Union

**Online presentation pattern:**
- "Pay yourself" loan messaging
- Side-by-side tables showing savings + credit benefit
- APR disclosures (often in fine print)
- Credit union + fintech blend

---

### 1.8 BNPL-Style Reporting Products

**Qualifies as:** Buy Now Pay Later services that now report installment payment history to credit bureaus, or services specifically designed to convert BNPL usage into credit-reported events.

**Typical companies:** Experian Go, Zilch, Klarna (reporting pilot), Affirm (reporting to Experian), PayPal Pay Later, Perpay

**Online presentation pattern:**
- Explicit "we report to credit bureaus" disclosures (differentiator vs. traditional BNPL)
- "Build credit while you shop" messaging
- Often buried in FAQ or terms — requires deeper scraping
- Comparison content: "BNPL that builds credit"

---

### 1.9 Business Credit Builders

**Qualifies as:** Services helping small businesses or sole proprietors establish and build a business credit profile with commercial credit bureaus (Dun & Bradstreet, Experian Business, Equifax Business, SBFE).

**Typical companies:** Nav, Tillful, CreditSuite, Business Credit Workshop, Credit Suite, Funding Gates, Fundid

**Online presentation pattern:**
- DUNS number guidance, Paydex score education
- "Separate business from personal credit" messaging
- Often paired with business credit monitoring
- Course/coaching upsells common

---

### 1.10 Commercial Tradelines

**Qualifies as:** Business-facing tradelines — credit accounts opened in the company's name that are reported to commercial credit bureaus.

**Typical companies:** Uline (Net 30), Grainger, Quill, Home Depot Pro, Summa Office Supplies, Crown Office Supplies

**Online presentation pattern:**
- Business account application pages
- "Reports to D&B / Experian Business" badge or fine print
- Wholesale/bulk purchasing framing
- Often embedded in distributor/supplier websites

---

### 1.11 Fuel Cards

**Qualifies as:** Fleet or business fuel cards that report payment history to commercial credit bureaus, used for business credit building.

**Typical companies:** WEX Fleet Card, Fuelman, ExxonMobil Business Card, Shell Fleet Plus, BP Business Solutions, Chevron Texaco Business Card

**Online presentation pattern:**
- Savings/rebates on fuel purchases front-and-center
- "Reports to commercial credit bureaus" as secondary feature
- Approval requirements (often EIN-only for some)
- Fleet management features (mileage tracking, driver controls)

---

### 1.12 Fleet Cards

**Qualifies as:** General fleet management and purchasing cards for businesses operating vehicles, reporting to commercial bureaus.

**Typical companies:** Comdata, FleetCor, WEX, Mastercard Fleet, Visa Fleet, Corpay

**Online presentation pattern:**
- Enterprise-facing; B2B sales language
- Integration with telematics and fleet management systems
- Bureau reporting often requires navigating to FAQ or business credit section

---

### 1.13 Charge Cards

**Qualifies as:** Cards requiring full monthly payment (no revolving balance) used by businesses, that report to commercial or personal credit bureaus.

**Typical companies:** American Express Business Charge Cards, Divvy (now BILL Spend), Brex, Ramp, Airbase

**Online presentation pattern:**
- Expense management and cash flow framing
- Rewards programs prominently featured
- Credit reporting is often in fine print
- Heavy enterprise and startup targeting

---

### 1.14 Net 30 Vendors

**Qualifies as:** Suppliers offering net-30 payment terms to businesses, specifically reporting those payment histories to commercial credit bureaus to help build business credit.

**Typical companies:** Uline, Quill, Grainger, Amazon Business (net terms), Crown Office Supplies, Summa Office Supplies, Wise Business Plans

**Online presentation pattern:**
- "Net 30 accounts that build business credit" — high SEO competition
- Application pages with EIN requirements
- Lists of "starter" vendors with low barriers
- Heavy blog/list coverage (e.g., "50 Net 30 vendors that report to D&B")

---

### 1.15 Net 60 Vendors

**Qualifies as:** Same as Net 30, but with 60-day payment terms. Less common, often offered to established businesses.

**Typical companies:** Some Grainger accounts, larger distributors, B2B software vendors with extended terms

**Online presentation pattern:** Similar to Net 30 but fewer dedicated list-type resources; more likely buried in vendor terms pages.

---

### 1.16 Net 90 / Net 120 Vendors

**Qualifies as:** Extended-term vendors offering 90–120-day net payment windows, often for larger business purchases, reporting to commercial bureaus.

**Typical companies:** Large distributors, some construction supply vendors, specialized B2B platforms

**Online presentation pattern:** Rare as a standalone category; mostly appears in "advanced business credit" courses and coaching content.

---

### 1.17 Trade Credit Products

**Qualifies as:** Umbrella category for any business-to-business credit arrangement (open account, line of credit with a vendor) where payments are reported to commercial bureaus.

**Typical companies:** Dun & Bradstreet Trade Credit, Creditsafe, Cortera, Red Flag Alert, CreditSafe

**Online presentation pattern:**
- Often bundled with commercial credit monitoring
- "Trade references" and "trade lines" language
- API and data feed products for credit bureaus and lenders

---

### 1.18 Specialty Reporting Products

**Qualifies as:** Niche reporting services that capture non-traditional payment data (telecom, insurance premiums, medical payments, student loans, gig income, crypto, etc.) and route it to bureaus.

**Typical companies:** Experian's alternative data programs, PRBC (Pay Rent Build Credit), eCredable, Rental Exchange UK (Experian UK), FinRegLab participants

**Online presentation pattern:**
- Alternative data / "trended data" language
- Often academic/research tone with white papers
- Partnerships with financial institutions highlighted

---

### 1.19 Direct Furnishers

**Qualifies as:** Entities that have direct data-furnishing agreements with one or more credit bureaus and submit data directly under their own furnisher code.

**Typical companies:** Major banks, credit unions, mortgage servicers, auto lenders, student loan servicers, large fintech lenders

**Online presentation pattern:**
- Privacy policy and credit reporting disclosures
- "We report to Equifax, Experian, TransUnion" in terms/FAQ
- FCRA compliance language
- Not typically marketed as "credit builders" but are furnishers

---

### 1.20 Indirect Furnishers

**Qualifies as:** Entities that submit credit data through an intermediary or data aggregator rather than directly to bureaus.

**Typical companies:** Small credit unions, community banks, BNPL startups using CoreLogic or similar, rent reporting platforms routing through LevelCredit

**Online presentation pattern:**
- Often no explicit mention of furnishing method
- Partnership disclosures referencing intermediary (e.g., "powered by LevelCredit")
- Terms of service with data-sharing clauses

---

### 1.21 Reporting Intermediaries

**Qualifies as:** Technology platforms that sit between furnishers and credit bureaus, aggregating and standardizing data submission at scale.

**Typical companies:** LevelCredit, FactorTrust, CoreLogic SafeRent, DataX, Microbilt, L2C (Look2Credit), TransAct Systems, Clarity Services (Experian)

**Online presentation pattern:**
- B2B platform language; API documentation
- "Become a data furnisher" CTAs
- FCRA compliance tools and Metro 2 formatting services
- Partner/integration pages listing client types

---

## STEP 2 — SOURCE DISCOVERY STRATEGY

The discovery system operates across five parallel vectors, each contributing different signal types.

---

### 2.1 Search Engine Strategies

**Principle:** Search engines are the fastest seed source but require systematic query engineering to avoid surface-level coverage.

#### Keyword Pattern Library

Each category should have a dedicated keyword matrix:

```
SEED TERMS (broad):
  credit builder, rent reporting, bill reporting, tradeline vendor,
  secured card, business credit, net 30 vendor, fleet card,
  authorized user, direct furnisher, credit reporting intermediary

QUALIFIER TERMS (narrow + intent):
  "reports to all 3 bureaus"
  "reports to Equifax Experian TransUnion"
  "DUNS number reporting"
  "Metro 2 format"
  "data furnisher agreement"
  "FCRA compliant reporting"
  "Paydex score"
  "EIN only approval"
  "no personal guarantee"
  "reports to D&B"

CATEGORY-SPECIFIC LONG-TAILS:
  "net 30 accounts that report to dun and bradstreet"
  "rent reporting service landlord"
  "BNPL that builds credit 2024"
  "authorized user tradeline for sale"
  "secured credit card no credit check reports all bureaus"
  "credit builder loan no hard inquiry"
  "bill payment reporting service experian boost alternative"
  "fleet card that reports to business credit bureaus"
```

#### Query Templates

```python
QUERY_TEMPLATES = [
    "best {category} sites 2024",
    "top {category} platforms",
    "{category} that report to credit bureaus",
    "{category} alternatives",
    "list of {category} companies",
    "{category} reviews comparison",
    "how {category} works site:reddit.com",
    "{category} fintech startup",
    "{category} \"reports to\" bureau",
    "{category} FCRA furnisher",
    'site:linkedin.com "{category}" company',
    'filetype:pdf "{category}" "credit bureau reporting"',
]
```

#### Advanced Search Operators

```
# Find comparison pages
"{category}" "vs" "comparison" site:nerdwallet.com OR site:bankrate.com OR site:creditkarma.com

# Find industry directories
"{category}" "directory" OR "list" OR "database" site:gov OR site:edu

# Find forum discussions with company mentions
site:reddit.com/r/personalfinance "{category}"
site:reddit.com/r/CRedit "{category}"
site:bogleheads.org "{category}"

# Find trade publications
"{category}" site:pymnts.com OR site:crowdfundinsider.com OR site:tearsheet.co

# Find regulatory filings mentioning furnishers
site:consumerfinance.gov "data furnisher" "{category}"
site:ftc.gov "credit reporting" "{category}"
```

---

### 2.2 Competitor Expansion Loops

**Principle:** Every discovered company becomes a seed for discovering its competitors, alternatives, and adjacent products.

#### Loop Structure

```
DISCOVERED URL → Extract company name
               → Query: "alternatives to {company name}"
               → Query: "companies like {company name}"
               → Query: "{company name} competitors"
               → Query: "{company name} vs"
               → Scrape comparison pages → extract all mentioned competitors
               → Each new competitor → repeat loop
```

#### Expansion Sources

- `getapp.com`, `g2.com`, `capterra.com` — software comparison (for fintech credit tools)
- `producthunt.com` — startup discoveries
- `alternativeto.net` — crowd-sourced alternatives
- `crunchbase.com` — competitors tab on company profiles
- `similarweb.com` — "similar sites" feature
- `semrush.com` organic competitor data (if API access available)

---

### 2.3 Aggregator & Directory Sites

**Principle:** List-based sites do the categorization work for you — harvest them systematically.

#### High-Value Aggregator Targets

```
CONSUMER CREDIT:
  nerdwallet.com/best/credit-cards/credit-builder
  bankrate.com/credit-cards/secured/
  creditkarma.com (articles and comparison pages)
  wallethub.com
  investopedia.com/best-credit-builder-loans
  thebalancemoney.com

BUSINESS CREDIT:
  nav.com/business-credit-cards/
  fundera.com/business-credit
  nerdwallet.com/small-business/best-business-credit-cards/
  creditdonkey.com
  cardbenefit.com

RENT / BILL REPORTING:
  apartmentlist.com (articles)
  apartmenttherapy.com
  self.inc/blog/rent-reporting (competitor blogs)

TRADELINES:
  myfico.com/credit-education/forums (community mentions)
  reddit.com/r/CRedit (user discussions with company names)
  reddit.com/r/personalfinance

NET 30 / BUSINESS CREDIT:
  nav.com/blog/net-30-accounts/
  businesscreditworkshop.com
  creditsuite.com/blog/
  nav.com/blog/business-credit-vendors/
```

#### Directory Mining Process

```
1. Fetch aggregator page HTML
2. Extract all outbound links
3. Filter to: links leaving the domain, not social media, not generic
4. Score by anchor text relevance to category keywords
5. Add to URL queue with source = "aggregator"
6. Re-fetch aggregator on cadence (monthly) for new additions
```

---

### 2.4 Affiliate & Blog Ecosystems

**Principle:** Affiliate marketing creates a dense web of review content that names every player in the market — including niche ones not on major comparison sites.

#### Blog Discovery Queries

```python
AFFILIATE_QUERIES = [
    '"{category}" "affiliate program" review',
    '"{category}" "I earn a commission" review',
    '"{category}" "this post contains affiliate links"',
    '"{category}" "best of" review blog',
    '"credit builder" "review" site:medium.com',
    '"rent reporting" "my experience" blog',
    '"net 30 vendor" review 2024',
    '"authorized user tradeline" "honest review"',
]
```

#### Key Fintech Blog Targets

```
General fintech coverage:
  tearsheet.co, pymnts.com, finovate.com, bankingdive.com,
  americanbanker.com, crowdfundinsider.com, fintechfutures.com

Credit-specific:
  creditcards.com, creditkarma.com/advice,
  self.inc/blog, experian.com/blogs/ask-experian/

Business credit:
  nav.com/blog, creditsuite.com/blog,
  businesscreditworkshop.com, creditstrong.com/blog

Affiliate/review:
  financebuzz.com, moneyunder30.com, thepennyhoarder.com,
  dollarsprout.com, crediful.com, sapling.com
```

---

### 2.5 Internal Expansion (Link Graph Traversal)

**Principle:** Every discovered site is itself a discovery source — its outbound links, partner pages, and integrations reveal more ecosystem members.

#### Extraction Targets per Site

```
PARTNER / INTEGRATION PAGES:
  /partners, /integrations, /ecosystem, /marketplace

FOOTER LINKS:
  Often contain partner logos and affiliated services

"POWERED BY" DISCLOSURES:
  "Powered by [intermediary]" reveals furnisher relationships

PRESS RELEASE PAGES:
  /news, /press, /media — mentions of partner companies

TERMS OF SERVICE / PRIVACY POLICY:
  Data sharing clauses name third parties
  "We share your data with our partners including..." → new sources

HELP CENTER / FAQ:
  "Which bureaus do you report to?" → often names reporting partner

API DOCUMENTATION:
  Reveals integration partners and data flow
```

---

## STEP 3 — SOURCE CLASSIFICATION

Every discovered URL must be classified before storage. Classification drives prioritization and downstream processing.

---

### 3.1 Classification Schema

```
TYPE A: Official Company Site
  The primary domain of a credit furnishing company or product
  Signal: company name in domain, product pages, pricing, apply/signup CTAs

TYPE B: Product Page (on another company's site)
  A product within a larger platform (e.g., Experian Boost on experian.com)
  Signal: URL path depth ≥ 2, parent domain is financial institution

TYPE C: Aggregator / Comparison Site
  Sites that list and compare multiple products
  Signal: multiple company names on page, comparison tables, affiliate disclaimers

TYPE D: Review / Blog Content
  Individual review or editorial content about products
  Signal: author byline, date, no signup CTA, opinion language

TYPE E: Forum / Community Discussion
  User-generated content mentioning companies
  Signal: Reddit/forum URL pattern, multiple users, threaded structure

TYPE F: Documentation / Help Center
  Technical or support content from a company
  Signal: /docs, /help, /support, /faq in URL path

TYPE G: Regulatory / Government
  CFPB, FTC, state regulatory filings, NMLS database
  Signal: .gov domain, regulatory language

TYPE H: Data Provider / API
  B2B data furnishing infrastructure companies
  Signal: API documentation, "data furnisher," "Metro 2," "FCRA compliance" language
```

---

### 3.2 Automated Detection Logic

```python
def classify_url(url: str, page_text: str, page_html: str) -> dict:
    """
    Multi-signal classifier for discovered URLs.
    Returns classification type, confidence, and supporting signals.
    """

    signals = {}

    # --- URL PATTERN SIGNALS ---
    url_lower = url.lower()
    signals['has_docs_path']    = any(p in url_lower for p in ['/docs', '/help', '/support', '/faq'])
    signals['is_gov_domain']    = url_lower.endswith('.gov') or '.gov/' in url_lower
    signals['is_reddit']        = 'reddit.com' in url_lower
    signals['is_known_agg']     = any(d in url_lower for d in [
                                    'nerdwallet', 'bankrate', 'creditkarma', 'investopedia',
                                    'wallethub', 'nav.com', 'fundera', 'g2.com', 'capterra'])
    signals['deep_path']        = url.count('/') >= 4  # likely a sub-page

    # --- PAGE CONTENT SIGNALS ---
    text_lower = page_text.lower()

    # Affiliate signals
    signals['has_affiliate_disc'] = any(phrase in text_lower for phrase in [
        'affiliate', 'commission', 'sponsored', 'advertiser disclosure',
        'we may earn', 'compensated'])

    # Official product signals
    signals['has_pricing']      = any(t in text_lower for t in ['pricing', 'plans', 'subscribe', 'per month', '$'])
    signals['has_apply_cta']    = any(t in text_lower for t in ['apply now', 'get started', 'sign up', 'open account'])
    signals['has_bureau_mention'] = any(b in text_lower for b in ['equifax', 'experian', 'transunion', 'dun & bradstreet'])
    signals['has_metro2']       = 'metro 2' in text_lower or 'metro2' in text_lower
    signals['has_fcra']         = 'fcra' in text_lower or 'fair credit reporting' in text_lower

    # Comparison signals
    signals['has_comparison_table'] = '<table' in page_html.lower() and signals['has_bureau_mention']
    signals['mentions_multiple_products'] = count_product_mentions(text_lower) > 3

    # --- CLASSIFICATION RULES ---
    if signals['is_gov_domain']:
        return {'type': 'G', 'label': 'Regulatory', 'confidence': 0.95}
    if signals['is_reddit'] or 'forum' in url_lower:
        return {'type': 'E', 'label': 'Forum/Community', 'confidence': 0.9}
    if signals['has_docs_path']:
        return {'type': 'F', 'label': 'Documentation', 'confidence': 0.85}
    if signals['is_known_agg'] or (signals['has_affiliate_disc'] and signals['mentions_multiple_products']):
        return {'type': 'C', 'label': 'Aggregator', 'confidence': 0.88}
    if signals['has_affiliate_disc'] and not signals['has_apply_cta']:
        return {'type': 'D', 'label': 'Review/Blog', 'confidence': 0.82}
    if signals['has_metro2'] or (signals['has_fcra'] and not signals['has_apply_cta']):
        return {'type': 'H', 'label': 'Data Provider/API', 'confidence': 0.80}
    if signals['has_apply_cta'] and signals['has_bureau_mention']:
        return {'type': 'A', 'label': 'Official Company Site', 'confidence': 0.87}
    if signals['deep_path'] and signals['has_apply_cta']:
        return {'type': 'B', 'label': 'Product Page', 'confidence': 0.78}

    return {'type': 'UNKNOWN', 'label': 'Unclassified', 'confidence': 0.0}
```

---

## STEP 4 — PRIORITIZATION STRATEGY

Not all discovered URLs are equally valuable. The prioritization system scores each URL across four axes.

---

### 4.1 Scoring Dimensions

```
DIMENSION 1: Data Richness (0–30 points)
  - Contains explicit bureau reporting details            +10
  - Contains pricing / fee structure                      +8
  - Contains eligibility / approval criteria             +6
  - Contains reporting frequency information              +6

DIMENSION 2: Reporting Likelihood (0–25 points)
  - "Reports to [bureau]" explicitly stated              +15
  - Metro 2 / FCRA / furnisher language present          +10
  - Only "credit building" language (implied reporting)   +5

DIMENSION 3: Authority / Reliability (0–25 points)
  - Domain Authority proxy (Alexa rank, backlinks)       +10
  - .gov or .edu domain                                  +8
  - Major known brand (first-party)                      +7
  - Unknown/new domain                                   +0

DIMENSION 4: Uniqueness (0–20 points)
  - First source for this category                       +20
  - New company not seen before                          +15
  - Known company, new product page                      +8
  - Duplicate or near-duplicate of existing entry        -10
```

### 4.2 Priority Tiers

```
TIER 1 (Score 70–100):  Official product pages with explicit bureau reporting details
TIER 2 (Score 50–69):   Official sites without explicit reporting details; major aggregators
TIER 3 (Score 30–49):   Review/blog content; forum discussions; indirect references
TIER 4 (Score 0–29):    Duplicates, thin content, no reporting relevance
```

---

## STEP 5 — SYSTEM ARCHITECTURE

```
╔══════════════════════════════════════════════════════════════════════════╗
║                  CREDIT FURNISHING DISCOVERY ENGINE                      ║
╚══════════════════════════════════════════════════════════════════════════╝

┌─────────────────────────────────────────────────────────────────────────┐
│                         SEED LAYER                                       │
│                                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │ Search Engine│  │ Aggregator   │  │  Competitor  │  │  Manual     │ │
│  │ Query Runner │  │ Harvester    │  │  Expander    │  │  Seed List  │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘ │
│         └─────────────────┴─────────────────┴─────────────────┘        │
│                                    │                                     │
└────────────────────────────────────┼────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       URL INGESTION & DEDUP LAYER                        │
│                                                                          │
│   Raw URL → Normalize (lowercase, strip params) → SHA256 hash           │
│           → Check against Bloom Filter / Redis SET → Discard if seen    │
│           → Add metadata: source_type, category, timestamp              │
│           → Push to URL Queue                                           │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          URL QUEUE SYSTEM                                │
│                                                                          │
│   Redis Sorted Set (priority score as rank)                             │
│                                                                          │
│   TIER 1 ●●●●●●●●●●●● (highest score → processed first)                │
│   TIER 2 ●●●●●●●●                                                       │
│   TIER 3 ●●●●                                                           │
│   TIER 4 ●                                                              │
│                                                                          │
│   Separate queues per category for rebalancing                          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        FETCH & PARSE LAYER                               │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Worker Pool (async, rotating proxies, rate-limited per domain)  │   │
│  │                                                                  │   │
│  │  Playwright (JS-rendered pages) + httpx (static pages)          │   │
│  │  Retry logic: 3x with exponential backoff                       │   │
│  │  Robots.txt compliance check before fetch                       │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                          │                                               │
│                          ▼                                               │
│  Raw HTML + Rendered Text → BeautifulSoup parse                         │
│  Extract: title, meta description, h1-h3, body text, outbound links     │
│  Extract: structured data (JSON-LD, OpenGraph)                          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      CLASSIFICATION MODULE                               │
│                                                                          │
│  ┌────────────────────┐    ┌──────────────────────────────────────────┐ │
│  │  Rule-Based         │    │  ML Classifier (optional enhancement)    │ │
│  │  Classifier         │    │                                          │ │
│  │  (fast, ~95% acc.) │───▶│  Fine-tuned on labeled credit domain     │ │
│  │  See Step 3.2       │    │  data. Used when rule confidence < 0.75  │ │
│  └────────────────────┘    └──────────────────────────────────────────┘ │
│                          │                                               │
│                          ▼                                               │
│  Output: type, category, subcategory, confidence, signals_dict          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       SCORING & PRIORITIZATION                           │
│                                                                          │
│  Priority Score = Σ(data_richness + reporting_likelihood                │
│                    + authority + uniqueness)                             │
│                                                                          │
│  Triggers TIER assignment → updates queue rank                          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        STORAGE LAYER                                     │
│                                                                          │
│  ┌──────────────────────────┐    ┌───────────────────────────────────┐  │
│  │   RAW STORE (S3/GCS)     │    │   STRUCTURED STORE (PostgreSQL)   │  │
│  │                          │    │                                   │  │
│  │  /raw/{date}/{hash}.json │    │   TABLE: discovered_sources       │  │
│  │  Full HTML + parse       │    │   TABLE: category_coverage        │  │
│  │  artifacts per fetch     │    │   TABLE: expansion_queue_log      │  │
│  └──────────────────────────┘    └───────────────────────────────────┘  │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      EXPANSION LOOP ENGINE                               │
│                                                                          │
│  For each processed source:                                              │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │  1. Extract all outbound links → filter by relevance score     │     │
│  │  2. Extract company names → run competitor queries             │     │
│  │  3. Check partner/integration pages → add to queue             │     │
│  │  4. Check category coverage table                              │     │
│  │     → if category < threshold → boost that category's queries  │     │
│  └────────────────────────────────────────────────────────────────┘     │
└────────────────────────────────────┬────────────────────────────────────┘
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    COVERAGE MONITORING DASHBOARD                         │
│                                                                          │
│  Category        | Known Sources | Coverage Score | Status              │
│  ────────────────┼───────────────┼────────────────┼──────               │
│  Consumer Credit │     847       │      91%       │  ✅ STRONG          │
│  Net 30 Vendors  │     234       │      67%       │  ⚠️  EXPANDING      │
│  Net 90+ Vendors │      23       │      18%       │  🔴 WEAK            │
│  Spec. Reporting │      41       │      34%       │  🔴 WEAK            │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## STEP 6 — DATA STRUCTURE (DISCOVERY PHASE)

### 6.1 Primary Table: `discovered_sources`

```sql
CREATE TABLE discovered_sources (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    website_url         TEXT NOT NULL UNIQUE,
    url_hash            CHAR(64) NOT NULL UNIQUE,        -- SHA256 of normalized URL
    domain              TEXT NOT NULL,                   -- apex domain only
    category            TEXT NOT NULL,                   -- e.g. 'net_30_vendor'
    subcategory         TEXT,                            -- e.g. 'office_supplies'
    source_type         TEXT NOT NULL,                   -- A/B/C/D/E/F/G/H
    source_type_label   TEXT NOT NULL,                   -- human-readable
    discovery_method    TEXT NOT NULL,                   -- search | competitor | aggregator | blog | internal_link | manual
    discovery_query     TEXT,                            -- the query that found it (if applicable)
    discovery_source    TEXT,                            -- parent URL that linked here
    priority_score      NUMERIC(5,2) NOT NULL DEFAULT 0,
    priority_tier       SMALLINT,                        -- 1/2/3/4
    confidence          NUMERIC(4,3),                    -- classifier confidence 0.000–1.000

    -- Bureau reporting signals
    reports_equifax     BOOLEAN,
    reports_experian    BOOLEAN,
    reports_transunion  BOOLEAN,
    reports_dnb         BOOLEAN,
    reports_equifax_biz BOOLEAN,
    reports_experian_biz BOOLEAN,
    has_metro2_language BOOLEAN DEFAULT false,
    has_fcra_language   BOOLEAN DEFAULT false,

    -- Metadata
    page_title          TEXT,
    meta_description    TEXT,
    first_seen          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_fetched        TIMESTAMPTZ,
    last_checked        TIMESTAMPTZ,
    fetch_status        SMALLINT,                        -- HTTP status of last fetch
    is_active           BOOLEAN DEFAULT true,
    is_duplicate_of     UUID REFERENCES discovered_sources(id),
    notes               TEXT,

    -- Expansion tracking
    outbound_links_extracted BOOLEAN DEFAULT false,
    competitor_queries_run   BOOLEAN DEFAULT false,
    expansion_depth     SMALLINT DEFAULT 0              -- 0 = seed, 1 = first-hop, etc.
);

CREATE INDEX idx_ds_category         ON discovered_sources(category);
CREATE INDEX idx_ds_priority         ON discovered_sources(priority_score DESC);
CREATE INDEX idx_ds_domain           ON discovered_sources(domain);
CREATE INDEX idx_ds_source_type      ON discovered_sources(source_type);
CREATE INDEX idx_ds_first_seen       ON discovered_sources(first_seen);
CREATE INDEX idx_ds_tier             ON discovered_sources(priority_tier);
```

### 6.2 Coverage Tracking Table: `category_coverage`

```sql
CREATE TABLE category_coverage (
    category            TEXT PRIMARY KEY,
    total_sources       INT DEFAULT 0,
    tier1_sources       INT DEFAULT 0,
    tier2_sources       INT DEFAULT 0,
    coverage_score      NUMERIC(5,2),                   -- computed 0–100
    last_rebalanced     TIMESTAMPTZ,
    target_minimum      INT NOT NULL DEFAULT 50,        -- alert if below this
    status              TEXT DEFAULT 'BUILDING'         -- STRONG / EXPANDING / WEAK
);
```

### 6.3 Expansion Queue Log: `expansion_queue_log`

```sql
CREATE TABLE expansion_queue_log (
    id              SERIAL PRIMARY KEY,
    source_id       UUID REFERENCES discovered_sources(id),
    query_type      TEXT,       -- 'competitor_search' | 'outbound_link' | 'category_rebalance'
    query_text      TEXT,
    queued_at       TIMESTAMPTZ DEFAULT NOW(),
    processed_at    TIMESTAMPTZ,
    results_found   INT,
    new_urls_added  INT
);
```

---

## STEP 7 — CONTINUOUS EXPANSION LOOP

The system must never reach a "finished" state. The expansion loop runs in perpetuity across three mechanisms:

---

### 7.1 Temporal Re-discovery

```python
REFRESH_SCHEDULE = {
    "search_queries":       "weekly",    # Re-run all seed queries
    "aggregator_harvest":   "monthly",   # Re-scrape known aggregators
    "competitor_expansion": "bi-weekly", # Re-run competitor queries for top 50 known companies
    "link_traversal":       "monthly",   # Re-extract links from known Tier 1 sources
    "forum_monitoring":     "daily",     # Monitor Reddit/forums for new mentions
}
```

### 7.2 Category Rebalancing Logic

```python
def rebalance_categories(db_session):
    coverage = db_session.query(CategoryCoverage).all()

    for cat in coverage:
        if cat.total_sources < cat.target_minimum:
            # Boost discovery for this category
            additional_queries = generate_deep_queries(cat.category, count=20)
            enqueue_queries(additional_queries, priority='HIGH', category=cat.category)
            
            # Specifically target: forum posts, niche directories, LinkedIn company pages
            enqueue_linkedin_search(cat.category)
            enqueue_reddit_search(cat.category)
            enqueue_crunchbase_search(cat.category)
            
            log_rebalance(cat.category, queries_added=len(additional_queries))
```

### 7.3 Deduplication Strategy

```python
class DeduplicationPipeline:
    """
    Three-layer dedup to handle:
    - Exact URL duplicates (hash check)
    - Same page, different URL variants (canonical URL normalization)
    - Same company, different domain (domain fingerprint check)
    """

    def normalize_url(self, url: str) -> str:
        """Remove UTM params, trailing slashes, www prefix, http/https variance"""
        from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
        parsed = urlparse(url.lower().rstrip('/'))
        # Strip tracking params
        clean_params = {k: v for k, v in parse_qs(parsed.query).items()
                       if k not in ['utm_source','utm_medium','utm_campaign','ref','source']}
        cleaned = parsed._replace(
            scheme='https',
            netloc=parsed.netloc.replace('www.', ''),
            query=urlencode(clean_params, doseq=True)
        )
        return urlunparse(cleaned)

    def is_duplicate(self, url: str) -> bool:
        """Bloom filter check first (fast), then DB check (accurate)"""
        normalized = self.normalize_url(url)
        url_hash = sha256(normalized.encode()).hexdigest()

        if url_hash in self.bloom_filter:    # Fast path: ~0.1% false positive rate
            return self.db_exact_check(url_hash)  # Confirm with DB
        return False

    def is_same_company(self, domain1: str, domain2: str) -> bool:
        """Detect same company across multiple domains"""
        # Check: shared WHOIS registrant, shared IP, cross-domain links, shared brand name
        whois1 = get_registrant(domain1)
        whois2 = get_registrant(domain2)
        if whois1 and whois1 == whois2:
            return True
        # Additional: check if domain2 appears in domain1's outbound links
        return False
```

### 7.4 New Signal Sources for Ongoing Discovery

- **CFPB complaint database:** Companies named in complaints are furnishers — extract as direct furnisher seeds
- **FTC action database:** Enforcement actions reveal active furnishing companies
- **NMLS database:** Licensed lenders are potential direct furnishers
- **SEC filings:** 10-K filings often name credit reporting relationships
- **LinkedIn company search:** New "credit builder," "fintech lending" companies incorporated in last 12 months
- **Product Hunt new launches:** Filter by "fintech," "credit," "personal finance" tags
- **Crunchbase funding announcements:** Series A+ fintech rounds in credit building category
- **App Store search:** Mobile apps in "Finance > Credit Building" category reveal new entrants

---

## STEP 8 — PRACTICAL IMPLEMENTATION

### 8.1 Technology Stack

```
LANGUAGE:           Python 3.11+
ASYNC FRAMEWORK:    asyncio + aiohttp / httpx
JS RENDERING:       Playwright (for SPA/React pages)
HTML PARSING:       BeautifulSoup4 + lxml
QUEUE:              Redis (Sorted Sets for priority queue)
DEDUP:              Redis Bloom Filter (RedisBloom module)
DATABASE:           PostgreSQL 15+ (structured store)
OBJECT STORAGE:     AWS S3 or GCS (raw HTML/JSON store)
TASK ORCHESTRATION: Celery + Redis broker (or Prefect for workflow)
SEARCH API:         SerpAPI or ValueSERP (Google results without CAPTCHA)
PROXY ROTATION:     Bright Data / Oxylabs / Residential proxy pool
MONITORING:         Grafana + PostgreSQL metrics
```

### 8.2 Core Python Libraries

```python
# requirements.txt
httpx[asyncio]>=0.27        # Async HTTP client
playwright>=1.44            # JS rendering
beautifulsoup4>=4.12        # HTML parsing
lxml>=5.2                   # Fast HTML parser backend
redis[hiredis]>=5.0         # Queue + Bloom filter
psycopg2-binary>=2.9        # PostgreSQL driver
sqlalchemy>=2.0             # ORM
celery>=5.4                 # Task queue
boto3>=1.34                 # S3 storage
serpapi>=0.1                # Search API wrapper
tldextract>=5.1             # Domain extraction
python-whois>=0.9           # WHOIS lookups
pydantic>=2.7               # Data validation
structlog>=24.1             # Structured logging
prometheus-client>=0.20     # Metrics
```

### 8.3 Core Workflow (Pseudocode)

```python
# orchestrator.py — main discovery loop

async def run_discovery_cycle():

    # Phase 1: Seed
    seed_urls = await run_search_queries(QUERY_TEMPLATES, categories=ALL_CATEGORIES)
    seed_urls += await harvest_aggregators(AGGREGATOR_TARGETS)
    seed_urls += load_manual_seeds('seeds/manual_seed_list.csv')

    # Phase 2: Ingest
    for url in seed_urls:
        normalized = dedup_pipeline.normalize_url(url)
        if not dedup_pipeline.is_duplicate(normalized):
            url_queue.push(normalized, priority=0)  # Initial priority 0

    # Phase 3: Process queue
    async with WorkerPool(concurrency=20) as pool:
        while not url_queue.empty():
            url, metadata = url_queue.pop()
            result = await pool.submit(process_url, url, metadata)

            # Classify and score
            classification = classifier.classify(result.url, result.text, result.html)
            score = scorer.score(result, classification)

            # Store
            source = DiscoveredSource(
                website_url=url,
                url_hash=sha256(url),
                category=metadata['category'],
                source_type=classification['type'],
                priority_score=score,
                **classification
            )
            db.save(source)
            raw_store.save(url, result.raw_html)

            # Expand
            expansion_queue.add(extract_expansion_targets(result, source.id))

    # Phase 4: Expansion
    await run_expansion_loop()

    # Phase 5: Rebalance
    rebalance_categories(db)


async def process_url(url: str, metadata: dict) -> FetchResult:
    # Robots.txt check
    if not robots_allowed(url):
        return FetchResult(url=url, skipped=True, reason='robots_disallowed')

    # Try static first, fall back to Playwright
    try:
        result = await httpx_fetch(url)
        if is_js_rendered(result.html):
            result = await playwright_fetch(url)
    except Exception as e:
        return FetchResult(url=url, error=str(e))

    return result
```

---

## KEY RISKS AND MITIGATIONS

```
RISK 1: IP blocking / rate limiting
MITIGATION: Rotating residential proxy pool, per-domain rate limits (≤1 req/2s),
            Playwright fingerprint randomization, respect robots.txt

RISK 2: JavaScript-heavy SPAs missing data
MITIGATION: Playwright for all pages where static fetch returns <500 words of text

RISK 3: Category imbalance (some categories over-represented)
MITIGATION: coverage_score monitoring + automatic rebalance trigger

RISK 4: Stale data (companies shut down or changed)
MITIGATION: Monthly re-check of all Tier 1 sources; HTTP 404/301 handling
            with is_active flag updates

RISK 5: Duplicate companies across domains (white-labels, affiliates)
MITIGATION: WHOIS + cross-domain link check; domain fingerprinting

RISK 6: Misclassification (e.g., review blog classified as official site)
MITIGATION: Multi-signal classifier + confidence threshold;
            human review queue for confidence < 0.70

RISK 7: Legal / ToS compliance
MITIGATION: Robots.txt compliance enforced; no login-walled data;
            rate limiting; no circumvention of anti-scraping measures;
            consult legal on any gray-area sources

RISK 8: Search API costs at scale
MITIGATION: Cache all search results for 7 days;
            use Google Custom Search JSON API (100 free/day) for lower-volume
            categories; batch SerpAPI calls

RISK 9: Changing website structures breaking parsers
MITIGATION: Store raw HTML; re-parse from raw on schema changes;
            alert on unexpected classification confidence drops

RISK 10: Missing niche categories (Net 90/120, specialty reporting)
MITIGATION: Minimum source threshold per category;
            manual expert review for categories below threshold
```

---

## APPENDIX: SEED KEYWORD MASTER LIST

```python
SEED_KEYWORDS_BY_CATEGORY = {
    "consumer_credit_builder":     ["credit builder loan", "build credit from scratch", "no credit check credit building"],
    "rent_reporting":              ["rent reporting service", "report rent to credit bureaus", "rent credit reporting"],
    "bill_reporting":              ["bill payment credit reporting", "utility payment credit bureau", "experian boost alternative"],
    "au_tradeline":                ["authorized user tradeline", "buy tradeline", "seasoned tradeline for sale"],
    "secured_card":                ["secured credit card credit building", "secured card reports all bureaus", "best secured card no credit"],
    "revolving_credit_builder":    ["revolving credit builder", "credit building credit card", "virtual credit card credit building"],
    "installment_credit_builder":  ["credit builder loan payments", "installment loan credit building", "self lender alternative"],
    "bnpl_reporting":              ["bnpl that builds credit", "buy now pay later credit reporting", "bnpl credit bureau"],
    "business_credit_builder":     ["business credit builder", "build business credit fast", "establish business credit EIN only"],
    "commercial_tradeline":        ["commercial tradeline", "business tradeline", "b2b tradeline reporting"],
    "fuel_card":                   ["fuel card business credit", "fleet fuel card reports credit bureau", "gas card for business credit"],
    "fleet_card":                  ["fleet card business credit reporting", "fleet management card credit bureau"],
    "charge_card":                 ["charge card credit reporting", "business charge card bureaus"],
    "net_30_vendor":               ["net 30 accounts report to dun bradstreet", "net 30 vendor business credit", "starter net 30"],
    "net_60_vendor":               ["net 60 vendor business credit", "net 60 trade account"],
    "net_90_vendor":               ["net 90 business credit vendor", "net 90 trade credit"],
    "net_120_vendor":              ["net 120 vendor trade credit", "net 120 trade account"],
    "trade_credit":                ["trade credit reporting", "b2b trade credit bureau reporting"],
    "specialty_reporting":         ["alternative data credit reporting", "non-traditional credit data bureaus", "rental exchange credit reporting"],
    "direct_furnisher":            ["direct credit bureau furnisher", "data furnisher agreement credit bureau", "furnish credit data directly"],
    "indirect_furnisher":          ["indirect credit reporting", "reporting through intermediary bureau", "powered by levelcredit"],
    "reporting_intermediary":      ["credit reporting intermediary", "metro 2 format service", "data aggregator credit bureau submission"],
}
```

---

*Document ends. Total categories covered: 22. Architecture layers: 7. Expansion vectors: 5.*
*Next phase: ETL pipeline design and per-category scraping schema.*