"""
db/connection.py
================
Thread-safe PostgreSQL connection pool.
All DB modules import get_conn() from here.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

import psycopg2
import psycopg2.extras
import psycopg2.pool

from config.settings import DB_DSN, DB_POOL_MIN, DB_POOL_MAX

log = logging.getLogger(__name__)

_pool: psycopg2.pool.ThreadedConnectionPool | None = None


def _get_pool() -> psycopg2.pool.ThreadedConnectionPool:
    global _pool
    if _pool is None or _pool.closed:
        log.info("Initialising DB connection pool (min=%d, max=%d)", DB_POOL_MIN, DB_POOL_MAX)
        _pool = psycopg2.pool.ThreadedConnectionPool(
            DB_POOL_MIN,
            DB_POOL_MAX,
            dsn=DB_DSN,
            cursor_factory=psycopg2.extras.RealDictCursor,
        )
    return _pool


@contextmanager
def get_conn() -> Generator[psycopg2.extensions.connection, None, None]:
    """
    Context manager that borrows a connection from the pool.

    Usage:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(...)
            conn.commit()
    """
    pool = _get_pool()
    conn = pool.getconn()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def close_pool() -> None:
    global _pool
    if _pool and not _pool.closed:
        _pool.closeall()
        log.info("DB connection pool closed.")