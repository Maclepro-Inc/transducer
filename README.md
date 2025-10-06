# Transducer

A unified, extensible datasource abstraction for Python projects. Connect to popular SQL/NoSQL databases **and** file/HTTP/S3 sources; run queries or reads; export as JSON/CSV/HTML/Parquet; and **diff** results (JSON or HTML) with rich options.

> Built to be embedded as a library (`poetry add transducer`) and shipped with runnable examples (`poetry run examples …`).

---

## ✨ Features

- **One interface** for many sources  
  SQL Server, Snowflake, Oracle, Postgres, MySQL, SQLite; MongoDB, Redis, Elasticsearch, Cassandra, DynamoDB; CSV/JSON/XLSX/Parquet (local, HTTP(S), S3).
- **Exports**: `to_json()`, `to_delimited()` (CSV/TSV with custom delimiter & quote), `to_html()`, `to_parquet()`.
- **Diffs**: `compare_to(other_df, mapping=..., output_type="json"|"html")`  
  - JSON report: added/removed rows, per-cell changes, numeric tolerances, case-insensitive text, type coercion.  
  - HTML report: “Beyond Compare/Meld”-style grid with keys + left/right/diff triplets, zebra rows, and highlighted changes.
- **Logging**: loads `logging.yaml` if present; otherwise sensible `basicConfig`.
- **Examples**: Typer CLI to run real connections or file comparisons.

---

## 📦 Installation

```bash
# from your project
poetry add transducer
````

> Dev setup for this repo:
>
> ```bash
> poetry install
> poetry run pytest -q
> ```

---

## 🚀 Quickstart

### SQL Server (ODBC driver *or* DSN)

```python
from transducer import SQLServer

cfg = {
    "host": "my-hostname",          # or use "dsn": "MySystemDSN"
    "port": 1433,
    "database": "MyDB",
    "user": "sa",
    "password": "secret",
    "odbc_driver": "ODBC Driver 18 for SQL Server",
    "trusted_connection": False,    # True for integrated auth (Windows)
}

ds = SQLServer("mssql-demo", cfg)
ds.read_sql("SELECT TOP 10 id, name, amount FROM dbo.Users")

print(ds.to_json())                                 # JSON string
print(ds.to_delimited(delimiter=",", index=False))  # CSV text
open("out.html","w").write(ds.to_html())            # HTML table
ds.to_parquet("out.parquet")                        # Parquet (requires pyarrow/fastparquet)
```

### Snowflake (use a **full SQLAlchemy URL** verbatim *or* structured fields)

**URL mode (recommended, used verbatim):**

```python
from transducer import Snowflake
sf = Snowflake("sf-demo", {
    "url": "snowflake://USER:PASSWORD@ACCOUNT/DB/SCHEMA?warehouse=COMPUTE_WH&role=SYSADMIN"
})
sf.read_sql("select current_version() as ver")
print(sf.to_json())
```

**Structured mode (built via `snowflake.sqlalchemy.URL`):**

```python
sf = Snowflake("sf-demo", {
    "user": "USER",
    "password": "PASSWORD",
    "account": "ACCOUNT",
    "database": "DB",
    "schema": "PUBLIC",
    "warehouse": "COMPUTE_WH",
    "role": "SYSADMIN",
    "params": {"application": "transducer"}
})
sf.read_sql("select 1 as one")
```

### Files (local / HTTP(S) / S3)

```python
from transducer import CSV, JSON, XLSX, Parquet

CSV("csv-demo", {"path": "s3://bucket/path/data.csv", "sep": ",", "quotechar": '"'}).read()
JSON("json-demo", {"path": "https://example.com/data.json"}).read()
XLSX("xlsx-demo", {"path": "local.xlsx", "sheet_name": "Sheet1"}).read()
Parquet("pq-demo", {"path": "s3://bucket/path/data.parquet"}).read()
```

---

## 🔍 Comparing DataFrames (`compare_to`)

`compare_to` lets any datasource compare its latest dataframe (`ds.get()`) with another pandas DataFrame and return **JSON** or **HTML**.

```python
right_df = ...  # any pandas DataFrame you built/loaded

mapping = {
  "keys": {"left": ["id"], "right": ["ID"]},     # composite keys supported
  "columns": {                                   # compare subset + optional renames (left -> right)
      "name": "NAME",
      "amount": "AMT",
      "updated_at": "UPDATED_AT",
  },
  "tolerances": {"amount": 0.01},                # numeric tolerance per column
  "ignore_case": {"name": True},                 # case-insensitive compare per column (or True for all)
  "na_equal": True,                              # treat NA/NaN/None as equal
  "coerce": True,                                # numeric/datetime coercion when safe
}

# JSON report
json_report = ds.compare_to(right_df, mapping=mapping, output_type="json")

# HTML diff (Beyond Compare-like grid: keys | col_left | col_right | col_diff)
html_report = ds.compare_to(right_df, mapping=mapping, output_type="html")
open("compare_report.html", "w", encoding="utf-8").write(html_report)
```

**HTML Diff behavior**

* Keys first, then for each compared column: `<col>_left`, `<col>_right`, `<col>_diff`.
* Changed cells in *_left, *_right, *_diff are highlighted.
* `*_diff` shows `added` / `removed` for one-sided rows, numeric deltas for numbers, or `≠` for other changes.
* Zebra rows and compact grid styling included.

---

## 🧪 Tests

* Tests are **fully mocked** for external systems (SQL Server, Snowflake, MongoDB, S3, etc.).
* Run:

  ```bash
  poetry run pytest -q
  ```

---

## 🛠 Examples CLI

Add the repo to a virtualenv with Poetry, then:

```bash
# SQL Server (writes JSON/CSV/HTML/Parquet under ./examples_output/sqlserver/)
poetry run examples sqlserver --query "SELECT TOP 5 * FROM dbo.Users" \
  --host HOST --db DB --user USER --password PASS --odbc-driver "ODBC Driver 18 for SQL Server"

# Snowflake (writes under ./examples_output/snowflake/)
poetry run examples snowflake --query "select current_version()"

# Compare SQL Server ↔ Snowflake (writes ./examples_output/compare_sqlserver_snowflake/compare_report.json)
poetry run examples compare-sqlserver-snowflake --show-json

# Compare SQL Server ↔ File (CSV/XLSX/JSON)
poetry run examples compare-sqlserver-file --file-path data.csv --file-type csv --show-json
```

> The examples read configuration from environment variables too (e.g., `SQLSERVER_*`, `SNOWFLAKE_*`, `FILE_PATH`, `FILE_TYPE`).

---

## 🧩 Supported sources (core modules)

* `sql_server.py`, `snowflake.py`, `oracle.py`, `postgres.py`, `mysql.py`, `sqlite.py`
* `mongo.py`, `redis.py`, `elasticsearch.py`, `cassandra.py`, `dynamodb.py`
* `csv.py`, `xlsx.py`, `json.py`, `parquet.py`
* Common base: `base.py` (`DataSource`) + `diff.py` (comparison engine) + exporters.

---

## 🪵 Logging

* If `logging.yaml` (or `config/logging.yaml`) exists, it’s loaded.
* Else `logging.basicConfig(level=INFO)` is used.
* You’ll see helpful lines like:

  * `[sqlserver-demo] read_sql on mssql+pyodbc://…`
  * `Built ODBC connect (sanitized): DRIVER={ODBC Driver 18 for SQL Server};…`
  * Clear `QueryError` messages that include the DBAPI root cause.

---

## 🔒 Notes

* For SQL Server on Windows, install a recent ODBC driver (e.g., **ODBC Driver 18 for SQL Server**) or use an ODBC **DSN**.
* For Snowflake, you can:

  * pass a **full SQLAlchemy DSN** (`snowflake://…`) and we use it verbatim, or
  * pass structured fields (`user/password/account/...`) and we construct the URL with `snowflake.sqlalchemy.URL`.

---

## 🤝 Contributing

* Issues/PRs welcome. Please include:

  * Repro steps (or a failing test),
  * Clear description of expected vs actual behavior,
  * If it’s a new source/format, add docs + tests.

---

