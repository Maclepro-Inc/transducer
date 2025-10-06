from __future__ import annotations

import os
import sys
import typing as t
import typer

from . import (
    sqlserver_basic,
    snowflake_basic,
    compare_sqlserver_snowflake,
    compare_sqlserver_files,
)

app = typer.Typer(
    help="Transducer examples runner. Use subcommands or run: poetry run examples <command>",
    no_args_is_help=True,
    add_completion=False,
)


def _set_env(k: str, v: t.Any | None) -> None:
    if v is None:
        return
    os.environ[k] = str(v)


# -------------------- SQL Server --------------------
@app.command("sqlserver")
def cmd_sqlserver(
    # Query / basics
    query: t.Annotated[
        str | None,
        typer.Option("--query", "-q", help="SQL text to execute (overrides SQLSERVER_QUERY)."),
    ] = None,
    host: t.Annotated[str | None, typer.Option(help="Hostname (overrides SQLSERVER_HOST).")] = None,
    db: t.Annotated[str | None, typer.Option(help="Database name (overrides SQLSERVER_DB).")] = None,
    user: t.Annotated[str | None, typer.Option(help="User (overrides SQLSERVER_USER).")] = None,
    password: t.Annotated[str | None, typer.Option(help="Password (overrides SQLSERVER_PASSWORD).")] = None,
    port: t.Annotated[int | None, typer.Option(help="Port (overrides SQLSERVER_PORT).")] = None,
    trusted: t.Annotated[
        bool | None,
        typer.Option(help="Set true to use Windows/Integrated auth (overrides SQLSERVER_TRUSTED)."),
    ] = None,
    # Connection aids for Windows/ODBC:
    dsn: t.Annotated[str | None, typer.Option(help="ODBC DSN name (sets SQLSERVER_DSN).")] = None,
    odbc_driver: t.Annotated[
        str | None,
        typer.Option(help='ODBC driver name, e.g. "ODBC Driver 18 for SQL Server" (sets SQLSERVER_ODBC_DRIVER).')],
    ] = None,
):
    # Map CLI -> env so the module can read them (module still uses argparse/env)
    _set_env("SQLSERVER_QUERY", query)
    _set_env("SQLSERVER_HOST", host)
    _set_env("SQLSERVER_DB", db)
    _set_env("SQLSERVER_USER", user)
    _set_env("SQLSERVER_PASSWORD", password)
    _set_env("SQLSERVER_PORT", port)
    if trusted is not None:
        _set_env("SQLSERVER_TRUSTED", "1" if trusted else "0")
    _set_env("SQLSERVER_DSN", dsn)
    _set_env("SQLSERVER_ODBC_DRIVER", odbc_driver)

    code = sqlserver_basic.main([])
    raise typer.Exit(code)


# -------------------- Snowflake --------------------
@app.command("snowflake")
def cmd_snowflake(
    query: t.Annotated[
        str | None,
        typer.Option("--query", "-q", help="SQL text to execute (overrides SNOWFLAKE_QUERY)."),
    ] = None,
    user: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_USER).")] = None,
    password: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_PASSWORD).")] = None,
    account: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_ACCOUNT).")] = None,
    url: t.Annotated[
        str | None,
        typer.Option(help="Full endpoint URL (overrides SNOWFLAKE_URL), e.g. https://<acct>...snowflakecomputing.com"),
    ] = None,
    database: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_DB).")] = None,
    schema: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_SCHEMA).")] = None,
    warehouse: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_WAREHOUSE).")] = None,
    role: t.Annotated[str | None, typer.Option(help="(overrides SNOWFLAKE_ROLE).")] = None,
):
    _set_env("SNOWFLAKE_QUERY", query)
    _set_env("SNOWFLAKE_USER", user)
    _set_env("SNOWFLAKE_PASSWORD", password)
    _set_env("SNOWFLAKE_ACCOUNT", account)
    _set_env("SNOWFLAKE_URL", url)
    _set_env("SNOWFLAKE_DB", database)
    _set_env("SNOWFLAKE_SCHEMA", schema)
    _set_env("SNOWFLAKE_WAREHOUSE", warehouse)
    _set_env("SNOWFLAKE_ROLE", role)

    code = snowflake_basic.main([])
    raise typer.Exit(code)


# -------- Compare: SQL Server ↔ Snowflake --------
@app.command("compare-sqlserver-snowflake")
def cmd_compare_sqlserver_snowflake(
    sqlserver_query: t.Annotated[
        str | None,
        typer.Option(help="(overrides SQLSERVER_QUERY)."),
    ] = None,
    snowflake_query: t.Annotated[
        str | None,
        typer.Option(help="(overrides SNOWFLAKE_QUERY)."),
    ] = None,
    show_json: t.Annotated[
        bool, typer.Option("--show-json", help="Also print the JSON diff to stdout.")
    ] = False,
    # Optional: allow setting Snowflake URL here too
    snowflake_url: t.Annotated[
        str | None,
        typer.Option(help="(overrides SNOWFLAKE_URL)."),
    ] = None,
):
    _set_env("SQLSERVER_QUERY", sqlserver_query)
    _set_env("SNOWFLAKE_QUERY", snowflake_query)
    _set_env("SNOWFLAKE_URL", snowflake_url)

    argv: list[str] = []
    if show_json:
        argv.append("--show-json")
    code = compare_sqlserver_snowflake.main(argv)
    raise typer.Exit(code)


# -------- Compare: SQL Server ↔ File (CSV/XLSX/JSON) --------
@app.command("compare-sqlserver-file")
def cmd_compare_sqlserver_file(
    sqlserver_query: t.Annotated[
        str | None,
        typer.Option(help="(overrides SQLSERVER_QUERY)."),
    ] = None,
    file_path: t.Annotated[
        str | None,
        typer.Option("--file-path", help="Local path, http(s) or s3 (overrides FILE_PATH)."),
    ] = None,
    file_type: t.Annotated[
        str | None,
        typer.Option("--file-type", help="csv|xlsx|json (overrides FILE_TYPE)."),
    ] = None,
    show_json: t.Annotated[
        bool, typer.Option("--show-json", help="Also print the JSON diff to stdout.")
    ] = False,
):
    _set_env("SQLSERVER_QUERY", sqlserver_query)
    _set_env("FILE_PATH", file_path)
    _set_env("FILE_TYPE", file_type)

    argv: list[str] = []
    if show_json:
        argv.append("--show-json")
    code = compare_sqlserver_files.main(argv)
    raise typer.Exit(code)


def main(argv: list[str] | None = None) -> None:
    # Typer handles parsing and exit; keep function so existing entry point keeps working
    app()


if __name__ == "__main__":
    main()
