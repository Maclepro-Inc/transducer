from __future__ import annotations

import argparse
import logging
import json
import os
from pathlib import Path

import pandas as pd

from transducer import SQLServer, CSV, XLSX, JSON as JSONSource
from transducer.exceptions import ConnectionError, QueryError
from ._utils import init_logging, make_outdir, write_text, print_json


def _sqlserver_cfg() -> dict:
    host = os.getenv("SQLSERVER_HOST")
    database = os.getenv("SQLSERVER_DB")
    user = os.getenv("SQLSERVER_USER")
    password = os.getenv("SQLSERVER_PASSWORD")
    port = int(os.getenv("SQLSERVER_PORT", "1433"))
    trusted = os.getenv("SQLSERVER_TRUSTED", "0") in ("1", "true", "True", "YES", "yes")
    if not host:
        raise ValueError("SQLSERVER_HOST is required.")
    cfg: dict = {"host": host, "port": port}
    if trusted:
        cfg["trusted_connection"] = True
        if database:
            cfg["database"] = database
    else:
        if not (user and password):
            raise ValueError("Set SQLSERVER_USER and SQLSERVER_PASSWORD (or set SQLSERVER_TRUSTED=1).")
        cfg.update({"user": user, "password": password})
        if database:
            cfg["database"] = database
    return cfg


def _load_file_df(path: str, file_type: str) -> pd.DataFrame:
    """
    Load CSV/XLSX/JSON via Transducer sources (supports local, http(s), s3).
    Allows custom CSV delimiter and quotechar via env: CSV_SEP, CSV_QUOTECHAR.
    """
    file_type = file_type.lower()
    if file_type == "csv":
        sep = os.getenv("CSV_SEP", ",")
        quotechar = os.getenv("CSV_QUOTECHAR", '"')
        ds = CSV("csv-input", {"path": path, "sep": sep, "quotechar": quotechar})
        ds.read()
        return ds.get()
    if file_type == "xlsx":
        sheet = os.getenv("XLSX_SHEET_NAME")  # optional
        cfg = {"path": path}
        if sheet:
            cfg["sheet_name"] = sheet
        ds = XLSX("xlsx-input", cfg)
        ds.read()
        return ds.get()
    if file_type == "json":
        lines = os.getenv("JSON_LINES", "0") in ("1", "true", "True", "YES", "yes")
        normalize = os.getenv("JSON_NORMALIZE", "0") in ("1", "true", "True", "YES", "yes")
        ds = JSONSource("json-input", {"path": path, "lines": lines, "normalize": normalize})
        ds.read()
        return ds.get()
    raise ValueError("file_type must be one of: csv, xlsx, json")


def main(argv: list[str] | None = None) -> int:
    init_logging()
    log = logging.getLogger("examples.compare.sqlserver_file")
    parser = argparse.ArgumentParser(description="Compare results between SQL Server and a file (CSV/XLSX/JSON).")
    parser.add_argument("--sqlserver-query", default=os.getenv("SQLSERVER_QUERY", "SELECT 1 AS id, 'A' AS name"))
    parser.add_argument("--file-path", required=False, default=os.getenv("FILE_PATH"))
    parser.add_argument("--file-type", required=False, default=os.getenv("FILE_TYPE"))  # csv|xlsx|json
    parser.add_argument("--show-json", action="store_true", help="Print JSON report to stdout as well as saving.")
    args = parser.parse_args(argv)

    try:
        if not args.file_path or not args.file_type:
            raise ValueError("Set --file-path and --file-type (csv|xlsx|json) or env FILE_PATH / FILE_TYPE.")

        ds_mssql = SQLServer("sqlserver-cmp-file", _sqlserver_cfg())

        log.info("Running SQL Server query...")
        ds_mssql.read_sql(args.sqlserver_query)

        log.info("Loading file: %s (%s)", args.file_path, args.file_type)
        other_df = _load_file_df(args.file_path, args.file_type)

        # Default mapping: keys=["id"] and compare "name" only (demo); customize via env if needed
        mapping = {
            "keys": ["id"],
            "columns": ["name"],
            "ignore_case": {"name": True},
            "na_equal": True,
            "coerce": True,
        }

        report = ds_mssql.compare_to(other_df, mapping=mapping)

        outdir = make_outdir("compare_sqlserver_file")
        json_path = outdir / "compare_report.json"
        write_text(json_path, json.dumps(report, indent=2, ensure_ascii=False))  # type: ignore[name-defined]
        log.info("Wrote %s", json_path)

        if args.show_json:
            print_json(report)

        log.info("Done.")
        return 0

    except (ConnectionError, QueryError, ValueError) as e:
        log.error("Failed: %s", e, exc_info=True)
        return 1
    except Exception as e:
        log.exception("Unexpected error: %s", e)
        return 2
