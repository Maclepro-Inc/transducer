import json
import pytest
import pandas as pd
import plotly.graph_objs as go
from transducer import ResultSet


def _df():
    return pd.DataFrame({"x": [1, 2, 3], "y": [10, 20, 30], "z": [0.1, 0.2, 0.3]})


def test_to_json_and_csv_and_delimited():
    rs = ResultSet(_df())
    s = rs.to_json()
    assert isinstance(json.loads(s), list)
    csv = rs.to_csv()
    assert "x,y,z" in csv and "1,10,0.1" in csv


def test_to_parquet(tmp_path, monkeypatch):
    # monkeypatch parquet write/read to avoid pyarrow requirement
    import pandas as pd

    def fake_to_parquet(self, path, **_):
        self.to_pickle(path)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", fake_to_parquet)
    rs = ResultSet(_df())
    out = rs.to_parquet(tmp_path / "t.parquet")
    assert out


def test_to_html_table_styles_and_caption():
    # Pandas Styler uses jinja2; skip if not installed
    pytest.importorskip("jinja2")
    rs = ResultSet(_df())
    html = rs.to_html_table(
        caption="Cap",
        precision=2,
        hide_index=True,
        classes="table table-striped",
        table_styles=[{"selector": "th", "props": [("text-align", "center")]}],
        formatters={"x": "{:02d}".format},
    )
    assert "Cap" in html and "table-striped" in html and "text-align" in html


def test_plot_variants_single_and_multi():
    rs = ResultSet(_df())
    for ch in ["line", "bar", "scatter", "hist"]:
        fig = rs.plot(x="x", y=["y", "z"] if ch in ("line", "bar") else "y", chart=ch)
        assert isinstance(fig, go.Figure)


def test_plot_pie_requires_names_and_single_y():
    rs = ResultSet(pd.DataFrame({"name": ["A", "B"], "v": [1, 2]}))
    fig = rs.plot(x="name", y="v", chart="pie")
    assert isinstance(fig, go.Figure)


def test_plot_unsupported_raises():
    rs = ResultSet(_df())
    with pytest.raises(ValueError):
        rs.plot(x="x", y="y", chart="nope")
