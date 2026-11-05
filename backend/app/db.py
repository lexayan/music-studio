"""Database access on plain SQL via psycopg 3 (no ORM)."""
from collections.abc import Generator
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .config import settings

SCHEMA_FILE = Path(__file__).parent / "sql" / "schema.sql"

Conn = psycopg.Connection


def connect() -> Conn:
    return psycopg.connect(settings.dsn, row_factory=dict_row)


def get_db() -> Generator[Conn, None, None]:
    """One connection and transaction per request: commit on success, rollback on any error."""
    with connect() as conn:
        yield conn


def fetch_all(conn: Conn, query, params: Any = None) -> list[dict]:
    return conn.execute(query, params).fetchall()


def fetch_one(conn: Conn, query, params: Any = None) -> dict | None:
    return conn.execute(query, params).fetchone()


def fetch_value(conn: Conn, query, params: Any = None):
    row = conn.execute(query, params).fetchone()
    return next(iter(row.values())) if row else None


def insert(conn: Conn, table: str, data: dict) -> int:
    """INSERT ... RETURNING id; column names are SQL identifiers, values are bound parameters."""
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, data)),
        sql.SQL(", ").join(sql.Placeholder() * len(data)),
    )
    return conn.execute(query, list(data.values())).fetchone()["id"]


def update(conn: Conn, table: str, row_id: int, data: dict) -> int:
    """UPDATE only the given columns; returns the number of affected rows."""
    if not data:
        return fetch_value(conn, sql.SQL("SELECT count(*) FROM {} WHERE id = %s").format(sql.Identifier(table)), [row_id])
    query = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(
        sql.Identifier(table),
        sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(k)) for k in data),
    )
    return conn.execute(query, [*data.values(), row_id]).rowcount


def delete(conn: Conn, table: str, row_id: int) -> int:
    return conn.execute(sql.SQL("DELETE FROM {} WHERE id = %s").format(sql.Identifier(table)), [row_id]).rowcount


def schema_exists(conn: Conn) -> bool:
    return fetch_value(conn, "SELECT to_regclass('public.bookings') IS NOT NULL")


def create_schema(conn: Conn) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def upgrade_schema(conn: Conn) -> None:
    """Bring a database created before the client portal up to date."""
    if fetch_value(conn, "SELECT to_regclass('public.v_clients') IS NULL"):
        conn.execute((SCHEMA_FILE.parent / "001_client_portal.sql").read_text(encoding="utf-8"))
