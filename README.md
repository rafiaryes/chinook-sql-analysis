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

> *Note: Complete the analysis in `notebooks/01_chinook_sql_joins.ipynb` first, then replace the placeholders below with your verified results.*

### Summary Metrics (2021 – 2025)
- **Total Revenue:** `[Fill after completing analysis]`
- **Customers / Invoices / Line Items:** `[Fill after completing analysis]`
- **Top Country by Revenue:** `[Fill after completing analysis]`
- **Catalog Purchased vs. Never Purchased:** `[Fill after completing analysis]`

### Key Insights
1. `[Fill after completing analysis]`
2. `[Fill after completing analysis]`
3. `[Fill after completing analysis]`

### Business Recommendations
- `[Fill after completing analysis]`
- `[Fill after completing analysis]`
