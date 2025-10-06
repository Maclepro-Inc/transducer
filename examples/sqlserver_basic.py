from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from transducer import SQLServer
from transducer.exceptions import ConnectionError, QueryError
from ._utils import init_logging, make_outdir, write_text, safe_parquet


def _cfg_from_env() -> dict:
    host = os.getenv("SQLSERVER_HOST")
    database = os.getenv("SQLSERVER_DB")
    user = os.getenv("SQLSERVER_USER")
    password = os.getenv("SQLSERVER_PASSWORD")
    port = int(os.getenv("SQLSERVER_PORT", "1433"))
    trusted = os.getenv("SQLSERVER_TRUSTED", "0") in ("1", "true", "True", "YES", "yes")

    if not host:
        raise ValueError("SQLSERVER_HOST is required. Set env vars before running.")

    cfg: dict = {"host": host, "port": port}
    if trusted:
        cfg["trusted_connection"] = True
        if database:
            cfg["database"] = database
    else:
        if not (user and password):
            raise ValueError("Set SQLSERVER_USER and SQLSERVER_PASSWORD (or enable SQLSERVER_TRUSTED=1).")
        cfg.update({"user": user, "password": password})
        if database:
            cfg["database"] = database

    cfg["odbc_driver"] = "ODBC Driver 17 for SQL Server"
    return cfg


def main(argv: list[str] | None = None) -> int:
    init_logging()
    log = logging.getLogger("examples.sqlserver")
    parser = argparse.ArgumentParser(description="SQL Server example (export to JSON/CSV/HTML/Parquet).")
    parser.add_argument("--query", default=os.getenv("SQLSERVER_QUERY", "SELECT 1 AS one"))
    args = parser.parse_args(argv)

    try:
        cfg = _cfg_from_env()
        log.info(cfg)
        ds = SQLServer("sqlserver-demo", cfg)
        ds.create_engine()

        log.info("Running query...")
        log.info(args)

        ds.read_sql(args.query)
        log.info(ds.get())

        outdir = make_outdir("sqlserver")

        # JSON
        json_path = outdir / "result.json"
        write_text(json_path, ds.to_json())
        log.info("Wrote %s", json_path)

        # CSV (comma)
        csv_path = outdir / "result.csv"
        write_text(csv_path, ds.to_delimited(delimiter=",", text_qualifier='"', index=False))
        log.info("Wrote %s", csv_path)

        # HTML table
        html_path = outdir / "result.html"
        write_text(html_path, ds.to_html(caption="SQL Server Results"))
        log.info("Wrote %s", html_path)

        # Parquet or fallback
        pq_path = outdir / "result.parquet"
        out_path = safe_parquet(ds, pq_path)
        log.info("Wrote %s", out_path)

        log.info("Done.")
        return 0

    except (ConnectionError, QueryError, ValueError) as e:
        log.error("Failed: %s", e, exc_info=True)
        return 1
    except Exception as e:
        log.exception("Unexpected error: %s", e)
        return 2
