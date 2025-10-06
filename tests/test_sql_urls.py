from urllib.parse import unquote
from transducer import SQLServer, Snowflake, Oracle, MySQL, Postgres, SQLite


def test_sqlserver_urls(patch_registry_get):
    ds = SQLServer("m1", {"host": "h", "trusted_connection": True})
    ds.create_engine()
    u = unquote(patch_registry_get["last_url"])
    assert "Trusted_Connection=Yes" in u

    ds = SQLServer(
        "m2",
        {
            "host": "h",
            "port": 1435,
            "database": "D",
            "user": "u",
            "password": "p",
            "query": {"applicationintent": "ReadOnly"},
        },
    )
    ds.create_engine()
    u = unquote(patch_registry_get["last_url"])
    assert "SERVER=h,1435" in u and "DATABASE=D" in u and "UID=u" in u


def test_snowflake_urls(patch_registry_get):
    ds = Snowflake(
        "sf",
        {
            "user": "u",
            "password": "p",
            "account": "acc",
            "database": "DB",
            "schema": "SC",
            "warehouse": "W",
            "role": "R",
        },
    )
    ds.create_engine()
    u = patch_registry_get["last_url"]
    assert u.startswith("snowflake://u:p@acc/DB/SC")
    assert "warehouse=W" in u and "role=R" in u


def test_oracle_service_sid_thick_only_once(
    patch_registry_get, inject_module, reset_oracle_thick, monkeypatch
):
    calls = {"n": 0}
    fake = inject_module("oracledb")

    def init_oracle_client(lib_dir=None):
        calls["n"] += 1

    fake.init_oracle_client = init_oracle_client
    Oracle(
        "ora",
        {
            "user": "u",
            "password": "p",
            "host": "h",
            "service_name": "svc",
            "thick": True,
            "lib_dir": "/x",
        },
    ).create_engine()
    assert "service_name=svc" in patch_registry_get["last_url"] and calls["n"] == 1
    Oracle("ora2", {"user": "u", "password": "p", "host": "h", "sid": "ORCL", "thick": True}).create_engine()
    assert "sid=ORCL" in patch_registry_get["last_url"] and calls["n"] == 1


def test_mysql_postgres_urls(patch_registry_get):
    MySQL("my", {"user": "u", "password": "p", "host": "h", "database": "d", "params": {"charset": "utf8mb4"}}).create_engine()
    assert patch_registry_get["last_url"].startswith("mysql+pymysql://u:p@h")

    Postgres("pg", {"user": "u", "password": "p", "host": "h", "database": "d", "params": {"sslmode": "require"}}).create_engine()
    assert "postgresql+psycopg://u:p@h" in patch_registry_get["last_url"]


def test_sqlite_urls(patch_registry_get, tmp_path):
    SQLite("sq", {"path": str(tmp_path / "t.db")}).create_engine()
    assert patch_registry_get["last_url"].endswith(".db")
