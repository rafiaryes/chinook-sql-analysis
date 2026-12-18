"""Download Chinook SQLite and build a 4-table DuckDB database for SQL JOIN practice."""

from __future__ import annotations

import argparse
from contextlib import closing
from decimal import Decimal
import os
from pathlib import Path
import sqlite3
import tempfile
import urllib.request
import uuid

import duckdb
import pandas as pd

CORE_TABLES: tuple[str, ...] = ("Customer", "Invoice", "InvoiceLine", "Track")

IGNORED_FOREIGN_KEYS: dict[str, tuple[str, ...]] = {
    "Customer": ("SupportRepId",),
    "Track": ("AlbumId", "MediaTypeId", "GenreId"),
}

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "Customer": ("CustomerId", "FirstName", "LastName", "Country", "SupportRepId"),
    "Invoice": ("InvoiceId", "CustomerId", "InvoiceDate", "BillingCountry", "Total"),
    "InvoiceLine": ("InvoiceLineId", "InvoiceId", "TrackId", "UnitPrice", "Quantity"),
    "Track": ("TrackId", "Name", "Milliseconds", "UnitPrice", "AlbumId", "MediaTypeId", "GenreId"),
}

COLUMN_CASTS: dict[tuple[str, str], str] = {
    ("Invoice", "InvoiceDate"): "TIMESTAMP",
    ("Invoice", "Total"): "DECIMAL(10, 2)",
    ("InvoiceLine", "UnitPrice"): "DECIMAL(10, 2)",
    ("Track", "UnitPrice"): "DECIMAL(10, 2)",
}

DEFAULT_SQLITE_URL: str = (
    "https://github.com/lerocha/chinook-database/raw/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite"
)


def download_sqlite(url: str, dest: Path, timeout: int = 30) -> Path:
    """Download the Chinook SQLite file atomically with a network timeout."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(url, timeout=timeout) as resp:
            out.write(resp.read())
        os.replace(tmp_path, dest)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink()
        raise
    return dest


def validate_sqlite_source(sqlite_path: Path) -> None:
    """Verify the SQLite file contains all 4 core tables and their required columns."""
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite source not found at {sqlite_path}")

    with closing(sqlite3.connect(sqlite_path)) as conn:
        existing_tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        missing_tables = sorted(set(CORE_TABLES) - existing_tables)
        if missing_tables:
            raise ValueError(f"Missing required tables: {', '.join(missing_tables)}")

        for table in CORE_TABLES:
            cols = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}
            missing_cols = sorted(set(REQUIRED_COLUMNS[table]) - cols)
            if missing_cols:
                raise ValueError(
                    f"Table '{table}' is missing required columns: {', '.join(missing_cols)}"
                )


def _select_clause(table: str, columns: list[str]) -> str:
    expressions: list[str] = []
    for col in columns:
        escaped = col.replace('"', '""')
        target_type = COLUMN_CASTS.get((table, col))
        if target_type:
            expressions.append(f'CAST("{escaped}" AS {target_type}) AS "{escaped}"')
        else:
            expressions.append(f'"{escaped}"')
    return ", ".join(expressions)


def _cleanup_duckdb_files(path: Path) -> None:
    for candidate in (path, Path(f"{path}.wal")):
        if candidate.exists():
            candidate.unlink()


def build_duckdb(sqlite_path: Path, duckdb_path: Path) -> dict[str, int]:
    """Convert the 4 core Chinook tables from SQLite into a fresh DuckDB database."""
    validate_sqlite_source(sqlite_path)
    duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = duckdb_path.with_name(f".{duckdb_path.name}.{uuid.uuid4().hex}.tmp.duckdb")

    counts: dict[str, int] = {}
    try:
        with closing(sqlite3.connect(sqlite_path)) as src_conn, duckdb.connect(
            str(tmp_path)
        ) as dst_conn:
            for table in CORE_TABLES:
                df = pd.read_sql_query(f'SELECT * FROM "{table}"', src_conn)
                cols = list(df.columns)
                dst_conn.register("_staging", df)
                dst_conn.execute(
                    f'CREATE TABLE "{table}" AS SELECT {_select_clause(table, cols)} FROM _staging'
                )
                dst_conn.unregister("_staging")
                counts[table] = len(df)
        os.replace(tmp_path, duckdb_path)
    except BaseException:
        _cleanup_duckdb_files(tmp_path)
        raise

    wal_path = Path(f"{duckdb_path}.wal")
    if wal_path.exists():
        wal_path.unlink()
    return counts


def verify_duckdb(duckdb_path: Path) -> dict[str, object]:
    """Validate table set, non-empty counts, and invoice-to-line revenue integrity."""
    if not duckdb_path.exists():
        raise FileNotFoundError(f"DuckDB database not found at {duckdb_path}")

    with duckdb.connect(str(duckdb_path), read_only=True) as con:
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        if tables != set(CORE_TABLES):
            raise ValueError(
                f"Expected exact tables {sorted(CORE_TABLES)}, found {sorted(tables)}"
            )

        counts: dict[str, int] = {}
        for table in CORE_TABLES:
            row_count = int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
            if row_count == 0:
                raise ValueError(f"Table '{table}' is empty")
            counts[table] = row_count

        inv_total = con.execute("SELECT SUM(Total) FROM Invoice").fetchone()[0]
        line_total = con.execute(
            "SELECT SUM(CAST(UnitPrice * Quantity AS DECIMAL(10, 2))) FROM InvoiceLine"
        ).fetchone()[0]

    inv_dec = Decimal(str(inv_total))
    line_dec = Decimal(str(line_total))
    if inv_dec != line_dec:
        raise ValueError(
            f"Revenue mismatch between Invoice ({inv_dec}) and InvoiceLine ({line_dec})"
        )

    return {"counts": counts, "total_revenue": inv_dec}


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint to download Chinook SQLite (if requested) and build DuckDB."""
    parser = argparse.ArgumentParser(
        description="Build a 4-table DuckDB database from the official Chinook SQLite file."
    )
    parser.add_argument("--sqlite", type=Path, default=Path("data/raw/Chinook_Sqlite.sqlite"))
    parser.add_argument(
        "--duckdb", type=Path, default=Path("data/processed/chinook_core.duckdb")
    )
    parser.add_argument("--download-if-missing", action="store_true")
    parser.add_argument("--url", type=str, default=DEFAULT_SQLITE_URL)
    args = parser.parse_args(argv)

    if not args.sqlite.exists():
        if not args.download_if_missing:
            raise FileNotFoundError(f"SQLite source not found at {args.sqlite}")
        print(f"Downloading Chinook SQLite from {args.url} to {args.sqlite}...")
        download_sqlite(args.url, args.sqlite)

    build_duckdb(args.sqlite, args.duckdb)
    summary = verify_duckdb(args.duckdb)
    counts = summary["counts"]
    counts_str = ", ".join(f"{table}={counts[table]}" for table in CORE_TABLES)
    print(f"Built {args.duckdb} | {counts_str} | total_revenue={summary['total_revenue']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
