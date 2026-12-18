import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
NB_PATH = REPO_ROOT / "notebooks" / "01_chinook_sql_joins.ipynb"


def test_single_notebook_only_and_required_sections() -> None:
    notebooks = list((REPO_ROOT / "notebooks").glob("*.ipynb"))
    assert notebooks == [NB_PATH]

    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    sources = "\n".join("".join(c["source"]) for c in nb["cells"])
    assert "# TODO" in sources
    for keyword in [
        "Inspeksi 4 Tabel",
        "INNER JOIN",
        "Fan-Out",
        "LEFT JOIN",
        "JOIN 3 Tabel",
        "JOIN 4 Tabel",
        "Visualisasi",
        "Business Summary",
        "Top 10 Countries by Total Revenue (2021 - 2025)",
        "Track Catalog: Purchased vs. Never Purchased",
        "Annual Revenue Trend (2021 - 2025)",
    ]:
        assert keyword in sources, f"Missing expected keyword: {keyword}"


def test_notebook_valid_nbformat_json() -> None:
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    assert nb["nbformat_minor"] >= 5
    seen_ids: set[str] = set()
    for cell in nb["cells"]:
        assert {"id", "cell_type", "metadata", "source"}.issubset(cell.keys())
        assert cell["id"] not in seen_ids
        seen_ids.add(cell["id"])
        if cell["cell_type"] == "code":
            assert "execution_count" in cell
            assert "outputs" in cell


def test_notebook_setup_resolves_db_and_enforces_read_only() -> None:
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    setup_code = "".join(nb["cells"][1]["source"])
    check_script = (
        f"{setup_code}\n"
        "assert DB_PATH.exists(), DB_PATH\n"
        "tables = set(run_sql('SHOW TABLES')['name'])\n"
        "assert tables == {'Customer', 'Invoice', 'InvoiceLine', 'Track'}, tables\n"
        "rev_df = run_sql('SELECT SUM(Total) AS s FROM Invoice')\n"
        "assert pd.api.types.is_numeric_dtype(rev_df['s']), rev_df['s'].dtype\n"
        "try:\n"
        "    con.execute('DROP TABLE Track')\n"
        "    raise AssertionError('Expected read_only DuckDB connection to block DROP TABLE')\n"
        "except duckdb.Error:\n"
        "    pass\n"
        "con.close()\n"
    )
    for cwd in (REPO_ROOT, REPO_ROOT / "notebooks"):
        proc = subprocess.run(
            [sys.executable, "-c", check_script],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr or proc.stdout


def test_q2a_requires_descending_sort_for_chart_1() -> None:
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    by_id = {c["id"]: "".join(c["source"]) for c in nb["cells"]}
    assert "ORDER BY total_revenue DESC" in by_id["cell-04"]
    assert 'q2a_country["total_revenue"].is_monotonic_decreasing' in by_id["cell-07"]
