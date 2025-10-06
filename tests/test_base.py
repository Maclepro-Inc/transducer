import json
import importlib.util
import pytest
from transducer import SQLite, QueryError
from transducer import engine_registry as er


def test_read_sql_and_execute_with_sqlite(tmp_path):
    path = tmp_path / "t.db"
    ds = SQLite("mem", {"path": str(path)})

    # setup + insert
    ds.execute("CREATE TABLE t (id INTEGER, v TEXT)")
    rows = ds.execute("INSERT INTO t (id, v) VALUES (1,'a'), (2,'b')")
    assert rows in (2, None)  # sqlite rowcount is driver-dependent

    # read + verify json export
    ds.read_sql("SELECT * FROM t WHERE id >= :i", {"i": 1})
    data = json.loads(ds.to_json())
    assert any(row["id"] == 1 for row in data)

    # HTML export only if jinja2 is available; otherwise skip that assertion
    if importlib.util.find_spec("jinja2") is not None:
        html = ds.to_html(caption="tab")
        assert "<table" in html

    # delimited export with custom delimiter/qualifier — pandas only quotes if needed
    out = ds.to_delimited(delimiter="|", text_qualifier="~", index=False)
    assert out.splitlines()[0] == "id|v"
    assert "1|a" in out and "2|b" in out
    assert "|" in out  # delimiter is used
    # text qualifier may not appear if values don't require quoting


def test_read_sql_failure_raises(tmp_path):
    ds = SQLite("mem2", {"path": str(tmp_path / "t2.db")})
    with pytest.raises(QueryError):
        ds.read_sql("SELECT * FROM nope")


def test_execute_rowcount_none(monkeypatch):
    # simulate engine .begin() returning an object without rowcount attribute
    class NoRowcountEngine:
        class B:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def execute(self, *a, **k):
                return object()

        def begin(self):
            return self.B()

    monkeypatch.setattr(
        er.EngineRegistry, "get", staticmethod(lambda url, **_: (url, NoRowcountEngine()))
    )

    from transducer.base import DataSource, SQLEngineMixin

    class Dummy(DataSource, SQLEngineMixin):
        def create_engine(self):
            return self._engine_from_url("sqlite+pysqlite:///dummy.db")

    d = Dummy("d", {})
    assert d.execute("UPDATE X SET Y=1") is None


def test_export_before_read_raises():
    ds = SQLite("x", {"path": ":memory:"})
    for fn in (ds.get, ds.to_json, ds.to_parquet, ds.to_html, ds.to_delimited):
        with pytest.raises(Exception):
            fn()
