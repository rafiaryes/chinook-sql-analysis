from pathlib import Path
import sqlite3
import subprocess
import sys

import duckdb
import pytest

from scripts.prepare_db import (
    CORE_TABLES,
    build_duckdb,
    download_sqlite,
    validate_sqlite_source,
    verify_duckdb,
)


def _create_sample_sqlite(path: Path, *, invoice_total: float = 2.98) -> Path:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE Customer (
            CustomerId INTEGER PRIMARY KEY,
            FirstName NVARCHAR(40),
            LastName NVARCHAR(20),
            Company NVARCHAR(80),
            Address NVARCHAR(70),
            City NVARCHAR(40),
            State NVARCHAR(40),
            Country NVARCHAR(40),
            PostalCode NVARCHAR(10),
            Phone NVARCHAR(24),
            Fax NVARCHAR(24),
            Email NVARCHAR(60),
            SupportRepId INTEGER
        );
        CREATE TABLE Invoice (
            InvoiceId INTEGER PRIMARY KEY,
            CustomerId INTEGER,
            InvoiceDate DATETIME,
            BillingAddress NVARCHAR(70),
            BillingCity NVARCHAR(40),
            BillingState NVARCHAR(40),
            BillingCountry NVARCHAR(40),
            BillingPostalCode NVARCHAR(10),
            Total NUMERIC(10, 2)
        );
        CREATE TABLE InvoiceLine (
            InvoiceLineId INTEGER PRIMARY KEY,
            InvoiceId INTEGER,
            TrackId INTEGER,
            UnitPrice NUMERIC(10, 2),
            Quantity INTEGER
        );
        CREATE TABLE Track (
            TrackId INTEGER PRIMARY KEY,
            Name NVARCHAR(200),
            AlbumId INTEGER,
            MediaTypeId INTEGER,
            GenreId INTEGER,
            Composer NVARCHAR(220),
            Milliseconds INTEGER,
            Bytes INTEGER,
            UnitPrice NUMERIC(10, 2)
        );
        CREATE TABLE Album (
            AlbumId INTEGER PRIMARY KEY,
            Title NVARCHAR(160),
            ArtistId INTEGER
        );
        """
    )
    conn.execute(
        "INSERT INTO Customer VALUES (1, 'Ana', 'Silva', NULL, 'Main St', 'NYC', 'NY', 'USA', '10001', '555', NULL, 'ana@example.com', 3)"
    )
    conn.execute(
        "INSERT INTO Invoice VALUES (10, 1, '2023-05-01 00:00:00', 'Main St', 'NYC', 'NY', 'USA', '10001', ?)",
        (invoice_total,),
    )
    conn.execute("INSERT INTO Track VALUES (100, 'Song A', 1, 1, 1, 'Comp A', 180000, 3000000, 0.99)")
    conn.execute("INSERT INTO Track VALUES (101, 'Episode B', 2, 3, 19, NULL, 1200000, 9000000, 1.99)")
    conn.execute("INSERT INTO Track VALUES (102, 'Unsold Song', 1, 1, 1, 'Comp C', 200000, 4000000, 0.99)")
    conn.execute("INSERT INTO InvoiceLine VALUES (1000, 10, 100, 0.99, 1)")
    conn.execute("INSERT INTO InvoiceLine VALUES (1001, 10, 101, 1.99, 1)")
    conn.execute("INSERT INTO Album VALUES (1, 'Should Be Excluded', 1)")
    conn.commit()
    conn.close()
    return path


def test_validate_sqlite_raises_on_missing_table_or_column(tmp_path: Path) -> None:
    missing_table_db = _create_sample_sqlite(tmp_path / "no_track.sqlite")
    with sqlite3.connect(missing_table_db) as conn:
        conn.execute("DROP TABLE Track")
    with pytest.raises(ValueError, match="Track"):
        validate_sqlite_source(missing_table_db)

    missing_col_db = _create_sample_sqlite(tmp_path / "no_col.sqlite")
    with sqlite3.connect(missing_col_db) as conn:
        conn.execute("DROP TABLE InvoiceLine")
        conn.execute("CREATE TABLE InvoiceLine (InvoiceLineId INTEGER, InvoiceId INTEGER)")
    with pytest.raises(ValueError, match="TrackId"):
        validate_sqlite_source(missing_col_db)


def test_build_duckdb_exports_only_four_core_tables(tmp_path: Path) -> None:
    src = _create_sample_sqlite(tmp_path / "src.sqlite")
    dst = tmp_path / "out.duckdb"

    counts = build_duckdb(src, dst)
    assert counts == {"Customer": 1, "Invoice": 1, "InvoiceLine": 2, "Track": 3}

    with duckdb.connect(str(dst), read_only=True) as con:
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        assert tables == set(CORE_TABLES)
        customer_cols = [row[0] for row in con.execute("DESCRIBE Customer").fetchall()]
        track_cols = [row[0] for row in con.execute("DESCRIBE Track").fetchall()]
        assert "SupportRepId" in customer_cols
        assert {"AlbumId", "MediaTypeId", "GenreId"}.issubset(track_cols)


def test_build_duckdb_casts_analytical_types(tmp_path: Path) -> None:
    src = _create_sample_sqlite(tmp_path / "src.sqlite")
    dst = tmp_path / "out.duckdb"
    build_duckdb(src, dst)

    with duckdb.connect(str(dst), read_only=True) as con:
        inv_types = dict(con.execute("SELECT column_name, column_type FROM (DESCRIBE Invoice)").fetchall())
        line_types = dict(con.execute("SELECT column_name, column_type FROM (DESCRIBE InvoiceLine)").fetchall())
        track_types = dict(con.execute("SELECT column_name, column_type FROM (DESCRIBE Track)").fetchall())

    assert inv_types["InvoiceDate"] == "TIMESTAMP"
    assert inv_types["Total"] == "DECIMAL(10,2)"
    assert line_types["UnitPrice"] == "DECIMAL(10,2)"
    assert track_types["UnitPrice"] == "DECIMAL(10,2)"


def test_build_duckdb_is_idempotent_on_rerun(tmp_path: Path) -> None:
    src = _create_sample_sqlite(tmp_path / "src.sqlite")
    dst = tmp_path / "out.duckdb"
    first = build_duckdb(src, dst)
    second = build_duckdb(src, dst)
    assert first == second == {"Customer": 1, "Invoice": 1, "InvoiceLine": 2, "Track": 3}


def test_verify_duckdb_raises_on_revenue_mismatch(tmp_path: Path) -> None:
    src = _create_sample_sqlite(tmp_path / "bad.sqlite", invoice_total=9.99)
    dst = tmp_path / "bad.duckdb"
    build_duckdb(src, dst)

    with pytest.raises(ValueError, match="Revenue mismatch"):
        verify_duckdb(dst)


def test_download_sqlite_does_not_leave_partial_file_on_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FailingResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self) -> bytes:
            raise OSError("simulated network drop")

    monkeypatch.setattr("scripts.prepare_db.urllib.request.urlopen", lambda *a, **kw: _FailingResponse())
    dest = tmp_path / "Chinook_Sqlite.sqlite"

    with pytest.raises(OSError, match="simulated network drop"):
        download_sqlite("https://example.invalid/chinook.sqlite", dest, timeout=5)

    assert not dest.exists()
    assert list(tmp_path.iterdir()) == []


def test_decimal_query_returns_numeric_or_convertible(tmp_path: Path) -> None:
    src = _create_sample_sqlite(tmp_path / "src.sqlite")
    dst = tmp_path / "out.duckdb"
    build_duckdb(src, dst)

    with duckdb.connect(str(dst), read_only=True) as con:
        df = con.execute("SELECT SUM(Total) AS total_rev FROM Invoice").df()
    assert float(df.loc[0, "total_rev"]) == pytest.approx(2.98)


def test_direct_pytest_collects_without_python_m() -> None:
    pytest_exe = Path(sys.executable).with_name("pytest.exe")
    if not pytest_exe.exists():
        pytest.skip("pytest.exe not present alongside interpreter")
    proc = subprocess.run(
        [str(pytest_exe), "--collect-only", "-q", "tests/test_prepare_db.py"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
