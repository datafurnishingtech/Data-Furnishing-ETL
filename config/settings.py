"""
config/settings.py
==================
Single source of truth for all configuration.
Reads from .env (via python-dotenv) with sensible defaults.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")


# ─── Database ────────────────────────────────────────────────────
DB_HOST     = os.getenv("DB_HOST", "localhost")
DB_PORT     = int(os.getenv("DB_PORT", "5432"))
DB_NAME     = os.getenv("DB_NAME", "furnisher_db")
DB_USER     = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "1"))
DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "5"))

DB_DSN = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# ─── Anthropic ───────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ─── Scraper behaviour ───────────────────────────────────────────
HEADLESS           = os.getenv("HEADLESS", "true").lower() == "true"
SCRAPE_DELAY_MS    = int(os.getenv("SCRAPE_DELAY_MS", "1500"))
REQUEST_TIMEOUT_MS = int(os.getenv("REQUEST_TIMEOUT_MS", "30000"))

# ─── Logging ─────────────────────────────────────────────────────
LOG_LEVEL   = os.getenv("LOG_LEVEL", "INFO")
LOG_TO_FILE = os.getenv("LOG_TO_FILE", "true").lower() == "true"
LOG_DIR     = Path(os.getenv("LOG_DIR", "logs"))

# ─── Scheduler ───────────────────────────────────────────────────
SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "UTC")

# ─── Source schedule config ──────────────────────────────────────
# cron kwargs passed to APScheduler per source slug
SOURCE_SCHEDULES: dict[str, dict] = {
    "tradeline_supply": {"hour": 3, "minute": 0},   # daily 03:00 UTC
}