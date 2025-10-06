from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from transducer import Snowflake
from transducer.exceptions import ConnectionError, QueryError
from ._utils import init_logging, make_outdir, write_text, safe_parquet


def _cfg_from_env() -> dict:
    # Required auth
    user = os.getenv("SNOWFLAKE_USER")
    password = os.getenv("SNOWFLAKE_PASSWORD")

    # Endpoint: prefer ACCOUNT, but allow URL-only (we can derive account/host from it)
    account = os.getenv("SNOWFLAKE_ACCOUNT")
    url = os.getenv("SNOWFLAKE_URL")  # e.g. https://<acct>.<region>.<cloud>.snowflakecomputing.com

    # Database scope
    database = os.getenv("SNOWFLAKE_DB")
    schema = os.getenv("SNOWFLAKE_SCHEMA")

    if not all([user, password, database, schema]) or not (account or url):
        raise ValueError(
            "Set SNOWFLAKE_USER, SNOWFLAKE_PASSWORD, SNOWFLAKE_DB, SNOWFLAKE_SCHEMA, and either SNOWFLAKE_ACCOUNT or SNOWFLAKE_URL."
        )

    cfg = {
        "user": user,
        "password": password,
        "database": database,
        "schema": schema,
    }
    if account:
        cfg["account"] = account
    if url:
        cfg["url"] = url

    # Optional session attributes
    if os.getenv("SNOWFLAKE_WAREHOUSE"):
        cfg["warehouse"] = os.getenv("SNOWFLAKE_WAREHOUSE")
    if os.getenv("SNOWFLAKE_ROLE"):
        cfg["role"] = os.getenv("SNOWFLAKE_ROLE")

    return cfg


def main(argv: list[str] | None = None) -> int:
    init_logging()
    log = logging.getLogger("examples.snowflake")
    parser = argparse.ArgumentParser(description="Snowflake example (export to JSON/CSV/HTML/Parquet).")
    parser.add_argument("--query", default=os.getenv("SNOWFLAKE_QUERY", "SELECT 1 AS one"))
    args = parser.parse_args(argv)

    try:
        cfg = _cfg_from_env()
        ds = Snowflake("snowflake-demo", cfg)

        log.info("Running query...")
        ds.read_sql(args.query)

        log.info(ds.get())

        outdir = make_outdir("snowflake")


        # JSON
        json_path = outdir / "result.json"
        write_text(json_path, ds.to_json())
        log.info("Wrote %s", json_path)

        # CSV
        csv_path = outdir / "result.csv"
        write_text(csv_path, ds.to_delimited(delimiter=",", text_qualifier='"', index=False))
        log.info("Wrote %s", csv_path)

        # HTML
        html_path = outdir / "result.html"
        write_text(html_path, ds.to_html(caption="Snowflake Results"))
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
