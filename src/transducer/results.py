from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Iterable, Mapping
import pandas as pd
import json
from io import StringIO
import plotly.express as px

@dataclass(slots=True)
class ResultSet:
    """Wrapper around a DataFrame with convenient exporters."""
    df: pd.DataFrame

    # --- Exports ---
    def to_json(self, orient: str = "records", indent: int | None = 2) -> str:
        return self.df.to_json(orient=orient, indent=indent, date_format="iso")

    def to_csv(self, index: bool = False) -> str:
        buf = StringIO()
        self.df.to_csv(buf, index=index)
        return buf.getvalue()

    def to_parquet(self, path: str, **kwargs: Any) -> str:
        self.df.to_parquet(path, index=False, **kwargs)
        return path

    def to_html_table(
        self,
        classes: str | None = "table table-sm table-striped",
        caption: str | None = None,
        precision: int | None = None,
        hide_index: bool = True,
        table_styles: list[dict[str, Any]] | None = None,
        formatters: Mapping[str, Any] | None = None,
    ) -> str:
        styler = self.df.style
        if precision is not None:
            styler = styler.format(precision=precision)
        if formatters:
            styler = styler.format(formatters)
        if hide_index:
            styler = styler.hide(axis="index")
        if table_styles:
            styler = styler.set_table_styles(table_styles, overwrite=False)
        if caption:
            styler = styler.set_caption(caption)
        return styler.to_html(table_attributes=f'class="{classes}"')

    # --- Quick charts (returns Plotly Figure; caller can .to_html()) ---
    def plot(self, x: str | None, y: Iterable[str] | str, chart: str = "line", **kwargs: Any):
        y_cols = list(y) if isinstance(y, (list, tuple)) else [y]
        if chart == "line":
            return px.line(self.df, x=x, y=y_cols, **kwargs)
        if chart == "bar":
            return px.bar(self.df, x=x, y=y_cols, barmode=kwargs.pop("barmode", "group"), **kwargs)
        if chart == "scatter":
            return px.scatter(self.df, x=x, y=y_cols[0], **kwargs)
        if chart == "pie":
            if x is None or not y_cols:
                raise ValueError("Pie requires x (names) and a single y (values).")
            return px.pie(self.df, names=x, values=y_cols[0], **kwargs)
        if chart == "hist":
            return px.histogram(self.df, x=y_cols[0], **kwargs)
        raise ValueError(f"Unsupported chart type: {chart}")

    def compare_to(self, compare_pd_dataframe: pd.DataFrame, mapping: Dict[str, Any] | None = None, Output_Report: str | None = None):
        """Convenience wrapper to compare this ResultSet's DataFrame to another DataFrame."""
        from .diff import compare_frames
        if compare_pd_dataframe is None or not isinstance(compare_pd_dataframe, pd.DataFrame):
            raise TypeError("compare_pd_dataframe must be a pandas DataFrame")
        # Adjust below to your DataFrame attribute name if different:
        df = getattr(self, "df", None) or getattr(self, "_df", None)
        if df is None:
            raise RuntimeError("ResultSet has no underlying DataFrame attribute 'df' or '_df'.")
        return compare_frames(df, compare_pd_dataframe, mapping=mapping, output=Output_Report)
