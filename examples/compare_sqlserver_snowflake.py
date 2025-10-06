from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path
import json  # needed for write_text usage

from transducer import SQLServer, Snowflake
from transducer.exceptions import ConnectionError, QueryError
from ._utils import init_logging, make_outdir, write_text, print_json


def _sqlserver_cfg() -> dict:
    host = os.getenv("SQLSERVER_HOST")
    database = os.getenv("SQLSERVER_DB")
    user = os.getenv("SQLSERVER_USER")
    password = os.getenv("SQLSERVER_PASSWORD")
    port = int(os.getenv("SQLSERVER_PORT", "1433"))
    trusted = os.getenv("SQLSERVER_TRUSTED", "0") in (
        "1", "true", "True", "YES", "yes")
    if not host:
        raise ValueError("SQLSERVER_HOST is required.")
    cfg: dict = {"host": host, "port": port}
    if trusted:
        cfg["trusted_connection"] = True
        if database:
            cfg["database"] = database
    else:
        if not (user and password):
            raise ValueError(
                "Set SQLSERVER_USER and SQLSERVER_PASSWORD (or set SQLSERVER_TRUSTED=1).")
        cfg.update({"user": user, "password": password})
        if database:
            cfg["database"] = database
    return cfg


def _snowflake_cfg() -> dict:
    user = os.getenv("SNOWFLAKE_USER")
    password = os.getenv("SNOWFLAKE_PASSWORD")
    account = os.getenv("SNOWFLAKE_ACCOUNT")
    url = os.getenv("SNOWFLAKE_URL")  # NEW: allow specifying a full URL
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
    if os.getenv("SNOWFLAKE_WAREHOUSE"):
        cfg["warehouse"] = os.getenv("SNOWFLAKE_WAREHOUSE")
    if os.getenv("SNOWFLAKE_ROLE"):
        cfg["role"] = os.getenv("SNOWFLAKE_ROLE")
    return cfg


def main(argv: list[str] | None = None) -> int:
    init_logging()
    log = logging.getLogger("examples.compare.sqlserver_snowflake")
    parser = argparse.ArgumentParser(
        description="Compare results between SQL Server and Snowflake.")
    parser.add_argument(
        "--sqlserver-query", default=os.getenv("SQLSERVER_QUERY", "SELECT 1 AS id, 'A' AS name"))
    parser.add_argument(
        "--snowflake-query", default=os.getenv("SNOWFLAKE_QUERY", "SELECT 1 AS ID, 'a' AS NAME"))
    parser.add_argument("--show-json", action="store_true",
                        help="Print JSON report to stdout as well as saving.")
    args = parser.parse_args(argv)

    try:
        ds_mssql = SQLServer("sqlserver-cmp", _sqlserver_cfg())
        ds_snow = Snowflake("snowflake-cmp", _snowflake_cfg())

        log.info("Running SQL Server query...")
        ds_mssql.read_sql(args.sqlserver_query)

        log.info("Running Snowflake query...")
        ds_snow.read_sql(args.snowflake_query)

        # Prepare mapping (rename keys/columns if needed)
        mapping = {
            "keys": {
                "left": ["classification_display_value_1"],
                "right": ["classification_display_value_1"]
            },
            # compare subset and rename
            "columns": {
                "account_data_value": "account_data_value",
                "benchmark_data_value": "benchmark_data_value"
            },
            "ignore_case": {"name": True},
            "tolerances": {},  # can add numeric tolerances here
            "na_equal": True,
            "coerce": True,
        }

        # Compare: LEFT is SQL Server, RIGHT is Snowflake
        right_df = ds_snow.get()
        report = ds_mssql.compare_to(
            right_df, mapping=mapping, Output_Report=None)

        report_html = ds_mssql.compare_to(
            right_df,
            mapping=mapping,
            Output_Report=None,
            output_type="html"
        )

        outdir = make_outdir("compare_sqlserver_snowflake")
        json_path = outdir / "compare_report.json"
        write_text(json_path, json.dumps(report, indent=2, ensure_ascii=False))
        log.info("Wrote %s", json_path)

        html_path = outdir / "compare_report.html"
        write_text(html_path, report_html)
        log.info("Wrote %s", html_path)

        if args.show_json:
            print_json(report)  # pretty print

        log.info("Done.")
        return 0

    except (ConnectionError, QueryError, ValueError) as e:
        log.error("Failed: %s", e, exc_info=True)
        return 1
    except Exception as e:
        log.exception("Unexpected error: %s", e)
        return 2
