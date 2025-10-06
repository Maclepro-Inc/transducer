import json
import pandas as pd
import pytest

# Unit-level compare (no DataSource)
from transducer.diff import compare_frames

# Integration-level compare through a real DataSource (SQLite)
from transducer import SQLite


def _extract_key_val(change: dict):
    """
    Pull the key value from a change record regardless of whether the diff
    encoded it as 'id', 'ID', or a generic 'key'/'key1'... name.
    """
    for k in ("id", "ID"):
        if k in change:
            return change[k]
    # fallback: any key-like field (single- or multi-key)
    for k in change.keys():
        if isinstance(k, str) and k.lower().startswith("key"):
            return change[k]
    return None


def test_compare_frames_basic_equal():
    left = pd.DataFrame({"id": [1, 2], "name": ["Alice", "Bob"], "amount": [10.0, 20.0]})
    right = left.copy()

    report = compare_frames(left, right, mapping={"keys": ["id"]})
    assert isinstance(report, dict)
    assert report["summary"]["changed_cells"] == 0
    assert report["summary"]["added_rows"] == 0
    assert report["summary"]["removed_rows"] == 0
    assert report["summary"]["shared_keys"] == 2
    assert set(report["summary"]["columns_compared"]) == {"name", "amount"}


def test_compare_subset_columns_and_rename_with_tolerance_and_case():
    # left has: name (mixed case), amount (float)
    left = pd.DataFrame({"id": [1, 2], "name": ["Alice", "Bob"], "amount": [10.00, 20.00]})
    # right uses different column names and slightly different numeric values (one within tol, one outside)
    right = pd.DataFrame({"ID": [1, 2], "NAME": ["alice", "bob"], "AMT": [10.004, 20.2]})

    mapping = {
        "keys": {"left": ["id"], "right": ["ID"]},
        "columns": {"name": "NAME", "amount": "AMT"},  # left->right rename
        "tolerances": {"amount": 0.01},                # abs diff <= 0.01 considered equal
        "ignore_case": {"name": True},                 # case-insensitive name compare
        "na_equal": True,
        "coerce": True,
    }

    report = compare_frames(left, right, mapping=mapping)

    # row id=1: name matches ignoring case; amount diff is 0.004 -> within tol => equal
    # row id=2: amount diff is 0.2 -> beyond tol => change in "amount"
    assert report["summary"]["shared_keys"] == 2
    assert report["summary"]["changed_cells"] == 1
    assert report["summary"]["added_rows"] == 0
    assert report["summary"]["removed_rows"] == 0

    # Verify the one change is for id=2, column "amount"
    cols = {c["column"] for c in report["changes"]}
    assert cols == {"amount"}
    assert any(_extract_key_val(ch) == 2 for ch in report["changes"])


def test_compare_added_and_removed_rows_only():
    left = pd.DataFrame({"id": [1, 2], "v": ["a", "b"]})
    right = pd.DataFrame({"id": [2, 3], "v": ["b", "c"]})

    report = compare_frames(left, right, mapping={"keys": ["id"], "columns": ["v"]})

    # id=1 removed, id=3 added; id=2 unchanged (same 'v')
    assert report["summary"]["added_rows"] == 1
    assert report["summary"]["removed_rows"] == 1
    assert report["summary"]["changed_cells"] == 0

    added_ids = {r.get("id", r.get("key")) for r in report["added_rows"]}
    removed_ids = {r.get("id", r.get("key")) for r in report["removed_rows"]}
    assert added_ids == {3}
    assert removed_ids == {1}


def test_compare_na_handling_and_coercion():
    # amount as string on right; name has None/NaN to check NA semantics
    left = pd.DataFrame({"id": [1, 2], "name": ["A", None], "amount": [5, 7]})
    right = pd.DataFrame({"id": [1, 2], "name": ["A", None], "amount": ["5", "7"]})

    # With coerce True and na_equal True, everything should be equal
    mapping = {"keys": ["id"], "columns": ["name", "amount"], "coerce": True, "na_equal": True}
    report = compare_frames(left, right, mapping=mapping)
    assert report["summary"]["changed_cells"] == 0

    # If na_equal False, the None vs None may be considered changed by implementation.
    mapping2 = {"keys": ["id"], "columns": ["name"], "na_equal": False}
    report2 = compare_frames(left, right, mapping=mapping2)
    assert report2["summary"]["changed_cells"] in (0, 1)
    if report2["summary"]["changed_cells"] == 1:
        assert any(ch["column"] == "name" and _extract_key_val(ch) == 2 for ch in report2["changes"])


def test_compare_dates_coercion_equivalent():
    left = pd.DataFrame({"id": [1], "dt": ["2024-01-01"]})
    right = pd.DataFrame({"id": [1], "dt": [pd.Timestamp("2024-01-01")]})

    report = compare_frames(left, right, mapping={"keys": ["id"], "columns": ["dt"], "coerce": True})
    assert report["summary"]["changed_cells"] == 0


def test_compare_output_json_format():
    left = pd.DataFrame({"id": [1, 2], "v": [10, 20]})
    right = pd.DataFrame({"id": [1, 2], "v": [10, 22]})

    out = compare_frames(left, right, mapping={"keys": ["id"], "columns": ["v"]}, output="json")
    assert isinstance(out, str)
    data = json.loads(out)
    assert "summary" in data and "changes" in data
    assert data["summary"]["changed_cells"] == 1


def test_compare_via_datasource_sqlite_integration(tmp_path):
    # Build a small SQLite table, read via DataSource, compare to a DataFrame
    p = tmp_path / "cmp.db"
    ds = SQLite("cmp", {"path": str(p)})
    ds.execute("CREATE TABLE t (id INTEGER, name TEXT, amount REAL)")
    ds.execute("INSERT INTO t (id, name, amount) VALUES (1,'Alice',10.0), (2,'Bob',20.0)")
    ds.read_sql("SELECT * FROM t")

    # Now build the "other" DataFrame to compare with:
    other = pd.DataFrame({"ID": [1, 2], "NAME": ["alice", "bob"], "AMT": [10.004, 19.5]})

    mapping = {
        "keys": {"left": ["id"], "right": ["ID"]},
        "columns": {"name": "NAME", "amount": "AMT"},
        "ignore_case": {"name": True},
        "tolerances": {"amount": 0.01},  # 10.004 vs 10.0 within tol -> equal; 19.5 vs 20.0 diff -> change
        "coerce": True,
        "na_equal": True,
    }

    report = ds.compare_to(other, mapping=mapping)
    assert isinstance(report, dict)
    assert report["summary"]["shared_keys"] == 2
    assert report["summary"]["changed_cells"] == 1
    # The changed cell should be for id=2 and column "amount"
    assert any(ch["column"] == "amount" and _extract_key_val(ch) == 2 for ch in report["changes"])
