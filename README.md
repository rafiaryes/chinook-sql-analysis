# Chinook SQL Multi-Table & Python Analysis

A guided intermediate data analysis project focused on **SQL `JOIN`s** using four core tables from the public **Chinook** digital media store database inside **DuckDB**, paired with **Python (`pandas`, `matplotlib`, `seaborn`)** in **VS Code**. Built as a progressive 2-table → 3-table → 4-table learning workflow covering `INNER JOIN`, `LEFT JOIN` anti-joins, *fan-out* pitfalls, CTEs (`WITH`), and window functions (`RANK()`).

---

## Project Overview

Rather than starting with all 11 Chinook tables at once, this project intentionally focuses on the 4 core transactional tables (`Customer`, `Invoice`, `InvoiceLine`, `Track`) to build durable habits for relational SQL: checking row counts before and after joins, avoiding revenue inflation from one-to-many *fan-out*, using explicit table aliases for ambiguous columns, and grouping by primary key IDs when display names repeat.

---

## Dataset & Schema (4 Core Tables)

- **Source:** [Chinook Database (`lerocha/chinook-database`)](https://github.com/lerocha/chinook-database) — official SQLite release converted locally into a 4-table DuckDB database via `scripts/prepare_db.py`.
- **Coverage:** January 2021 – December 2025 (`59` customers across `24` countries, `412` invoices, `2,240` invoice line items, `3,503` catalog tracks — note that `Track` includes both music tracks and TV episodes).
- **Analytical Types:** `Invoice.InvoiceDate` is cast to `TIMESTAMP`; `Invoice.Total`, `InvoiceLine.UnitPrice`, and `Track.UnitPrice` are cast to `DECIMAL(10, 2)`.

```text
+--------------------+     +--------------------+     +--------------------+     +--------------------+
|      Customer      |     |      Invoice       |     |    InvoiceLine     |     |       Track        |
|     (59 rows)      |     |    (412 rows)      |     |   (2,240 rows)     |     |   (3,503 rows)     |
+--------------------+     +--------------------+     +--------------------+     +--------------------+
| PK CustomerId      |---< | PK InvoiceId       |---< | PK InvoiceLineId   | >---| PK TrackId         |
|    FirstName       | 1:N | FK CustomerId      | 1:N | FK InvoiceId       | N:1 |    Name            |
|    LastName        |     |    InvoiceDate     |     | FK TrackId         |     |    Composer        |
|    Company         |     |    BillingAddress  |     |    UnitPrice       |     |    Milliseconds    |
|    Address, City,  |     |    BillingCity,    |     |    Quantity        |     |    Bytes           |
|    State, Country, |     |    BillingState,   |     +--------------------+     |    UnitPrice       |
|    PostalCode,     |     |    BillingCountry, |                                |    (AlbumId*,      |
|    Phone, Fax,     |     |  BillingPostalCode |                                |     MediaTypeId*,  |
|    Email           |     |    Total           |                                |     GenreId*)      |
|    (SupportRepId*) |     +--------------------+                                +--------------------+
+--------------------+
```

*\*Columns marked with `*` (`Customer.SupportRepId`, `Track.AlbumId`, `Track.MediaTypeId`, `Track.GenreId`) point to the other 7 Chinook tables intentionally excluded from `chinook_core.duckdb` to keep this project focused on 4 tables. All original columns of the 4 kept tables are preserved without foreign-key constraints.*

---

## Tech Stack

- **SQL Engine:** DuckDB (PostgreSQL-like analytical SQL, opened `read_only=True` in the notebook)
- **Data Ingestion:** Python `sqlite3` (stdlib) → DuckDB via `scripts/prepare_db.py` (no runtime DuckDB extensions required)
- **Analysis & Visualization:** Python 3.14, `pandas`, `matplotlib`, `seaborn`
- **Environment & Testing:** VS Code (`ipykernel`), `pytest`

---

## Project Structure

```text
chinook-sql-analysis/
├── data/
│   ├── raw/
│   │   └── Chinook_Sqlite.sqlite          # Raw official SQLite download (gitignored)
│   └── processed/
│       └── chinook_core.duckdb            # 4-table analytical DuckDB file (gitignored)
├── docs/
│   └── sql-join-cheatsheet.md             # Visual SQL JOIN reference guide (Indonesian)
├── notebooks/
│   └── 01_chinook_sql_joins.ipynb         # Single guided SQL + Python notebook
├── scripts/
│   └── prepare_db.py                      # Download, validate, and build chinook_core.duckdb
├── tests/
│   ├── conftest.py
│   ├── test_prepare_db.py
│   ├── test_notebook_structure.py
│   └── test_readme_template.py
├── requirements.txt
└── README.md
```

---

## How to Set Up & Run in VS Code

1. **Create a virtual environment and install dependencies** (if cloning fresh):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. **Download the raw SQLite database and build `chinook_core.duckdb`** (if missing locally):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.prepare_db --download-if-missing
   ```
3. **Open the notebook in VS Code:**
   - Open this folder in VS Code (**File → Open Folder**).
   - Open `notebooks/01_chinook_sql_joins.ipynb`, click **Select Kernel**, and pick `.venv` (`Python 3.14`).
   - Keep [docs/sql-join-cheatsheet.md](docs/sql-join-cheatsheet.md) handy as a reference while completing the `# TODO` cells and checkpoint assertions.
4. **Run the automated project tests:**
   ```powershell
   .\.venv\Scripts\pytest.exe -v
   ```

---

## Key Business Questions

- **Q1 (2 tables — `INNER JOIN`):** Who are the top 10 customers by total spend and invoice count?
- **Q2a (2 tables — `INNER JOIN`):** Which countries generate the highest total revenue and customer counts?
- **Q2b (Date functions):** How does annual revenue trend from 2021 to 2025?
- **Q3 (2 tables — *Fan-Out*):** How does `SUM(i.Total)` after joining `Invoice` to `InvoiceLine` inflate revenue compared to `SUM(il.UnitPrice * il.Quantity)`?
- **Q4a & Q4b (2 tables — `LEFT JOIN`):** Which tracks have never been purchased, and what is the catalog breakdown (`Purchased` vs. `Never Purchased`)?
- **Q5 (2 tables — *Anti-Join*):** Are there any customers with zero invoices?
- **Q6 (3 tables — `Invoice` + `InvoiceLine` + `Track`):** What are the top 10 catalog items by revenue, including `times_sold` and `countries_sold` (grouped by `TrackId` to handle duplicate titles, with deterministic tie-breaking)?
- **Q7 (4 tables — *Capstone* + CTE):** Per country, what are the unique customers, unique tracks purchased, total revenue, total duration purchased in minutes (`Track.Milliseconds`), and average spend per customer?
- **Q8 (2 tables — CTE + Window Function):** Who is the top-spending customer (`RANK() = 1`) in each country?

---

## Key Findings & Business Recommendations

### Summary Metrics (2021 – 2025)
- **Total Revenue:** `$2,328.60`
- **Customers / Invoices / Line Items:** `59` customers (`24` countries) / `412` invoices / `2,240` line items
- **Top Country by Revenue:** USA (`$523.06`, `22.46%` of total revenue)
- **Catalog Purchased vs. Never Purchased:** `1,984` tracks (`56.64%`) purchased / `1,519` tracks (`43.36%`) never purchased

### Key Insights
1. **Geographic Concentration vs. Per-Customer Spend:** The USA led total revenue (`$523.06`, `13` customers), followed by Canada (`$303.96`, `8`), France (`$195.10`), Brazil (`$190.10`), and Germany (`$156.48`). Highest average spend per customer occurred in Chile (`$46.62`), Ireland (`$45.62`), and Hungary (`$45.62`), though each represents only `1` customer (small sample size).
2. **Steady Annual Revenue:** Full-year revenue stayed tightly bounded between `$449.46` and `$481.45` across `2021–2025`, peaking in full-year `2022` (`$481.45`). The slight dip in `2025` (`$450.58`, `80` invoices vs. `83` in `2021–2024`) reflects the dataset ending on `2025-12-22`.
3. **Large Unsold Catalog Share:** Nearly half of the `3,503` catalog items (`1,519` tracks, `43.36%`) were never purchased once, even though `100%` of the `59` customers made at least one purchase (`0` customers without invoices).
4. **Mixed Media Catalog & Ties:** The top 8 revenue-generating items tied at `$3.98` (each sold twice) and consisted of `$1.99` TV episodes rather than `$0.99` music tracks—highlighting why inspecting `Track` contents matters before labeling items as "songs."
5. **SQL `JOIN` Integrity Takeaways:** Summing `i.Total` after joining `Invoice` (`412` rows) to `InvoiceLine` (`2,240` rows) inflated revenue nearly 9× to `$20,848.62` (fan-out) versus the true `$2,328.60`. Grouping by `TrackId, Name` avoids merging `246` duplicate track titles, and `RANK()` in Q8 returned `26` rows across `24` countries due to a 3-way tie for #1 in the United Kingdom.

### Business Recommendations
- **Activate or Audit the Unsold Catalog (`43.36%`):** Run targeted bundles, curated discovery promotions, or discounted sampling on the `1,519` never-purchased tracks, and review licensing value for persistently unsold items.
- **Grow Customer Count in High-Spend Secondary Markets:** Total revenue closely tracks customer headcount (USA & Canada lead). Pilot acquisition campaigns in markets with strong per-customer spend—such as the Czech Republic (`2` customers, `$45.12` avg)—while accounting for small sample sizes.
- **Report Music and TV Episodes Separately:** Separate `$0.99` audio tracks from `$1.99` TV episodes in dashboards and promotions so higher-priced video items do not skew track-level rankings.