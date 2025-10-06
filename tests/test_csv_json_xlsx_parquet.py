from transducer import CSV, JSON, XLSX, Parquet


def test_csv_custom_delim_and_quote_and_escape(as_bytesio_csv):
    ds = CSV("csv", {"path": "s3://bucket/file.csv", "sep": "|", "quotechar": "~", "escapechar": "\\", "doublequote": False})
    ds.read()
    df = ds.get()
    assert list(df.columns) == ["id", "name", "note"]
    assert df.loc[0, "name"] == "Alice"


def test_json_normalize(as_bytesio_json):
    ds = JSON("js", {"path": "https://host/data.json", "normalize": True})
    ds.read()
    assert "b.c" in ds.get().columns


def test_json_lines(as_bytesio_json_lines):
    ds = JSON("jsl", {"path": "https://host/nd.json", "lines": True})
    ds.read()
    assert len(ds.get()) == 3 and "a" in ds.get().columns


def test_xlsx_single_and_multi(as_bytesio_xlsx):
    ds = XLSX("xl", {"path": "https://host/report.xlsx"})
    ds.read()
    assert "s" in ds.get().columns

    ds2 = XLSX("xl2", {"path": "https://host/report.xlsx", "sheet_name": ["S1", "S2"]})
    ds2.read()
    assert len(ds2.get()) == 2  # concat


def test_parquet_columns(as_bytesio_parquet):
    ds = Parquet("pq", {"path": "https://host/t.parquet", "columns": ["a"]})
    ds.read()
    assert list(ds.get().columns) == ["a"]
