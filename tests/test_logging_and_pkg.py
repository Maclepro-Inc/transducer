import yaml
import transducer as t
from transducer.logging_setup import setup_logging


def test_logging_setup_yaml(tmp_path):
    cfg = {
        "version": 1,
        "handlers": {"h": {"class": "logging.StreamHandler"}},
        "root": {"handlers": ["h"], "level": "INFO"},
    }
    p = tmp_path / "logging.yaml"
    p.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    setup_logging(str(p))  # should not raise


def test_logging_setup_invalid_yaml(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("{not: valid", encoding="utf-8")
    # should fall back to basicConfig without raising
    setup_logging(str(p))


def test_public_exports():
    # sanity: package exposes main symbols (spot-check)
    for name in (
        "DataSource",
        "ResultSet",
        "SQLServer",
        "Snowflake",
        "SQLite",
        "Oracle",
        "MySQL",
        "Postgres",
        "CSV",
        "XLSX",
        "JSON",
        "Parquet",
        "MongoDB",
        "Redis",
        "Elasticsearch",
        "Cassandra",
        "DynamoDB",
    ):
        assert name in t.__all__
