from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple, Optional
from sqlalchemy.engine import Engine
from sqlalchemy import text
import pandas as pd
import logging
import sqlalchemy.exc as sa_exc
from sqlalchemy import text as _text

from .engine_registry import EngineRegistry
from .results import ResultSet
from .exceptions import QueryError
import html as _html

log = logging.getLogger(__name__)


class DataSource(ABC):
    """Abstract DataSource. Concrete subclasses decide how to create an Engine or perform IO."""
    def __init__(self, name: str, cfg: Dict[str, Any]) -> None:
        self.name = name
        self.cfg = cfg
        self._last: Optional[ResultSet] = None

    @abstractmethod
    def create_engine(self) -> Tuple[str, Engine]:
        """Return (url, Engine) or raise."""

    # Default read using SQLAlchemy; file-backed sources will override.
    def read_sql(self, sql: str, params: Dict[str, Any] | None = None) -> "ResultSet":

        url, eng = self.create_engine()
        # keep the URL log, but trim query string / secrets
        safe_url = url.split("?")[0] if isinstance(url, str) else str(url)
        log.info("[%s] read_sql on %s", self.name, safe_url)
        log.info(f"{url} -> {eng}")

        try:
            with eng.connect() as conn:
                clause = _text(sql) if isinstance(sql, str) else sql
                df = pd.read_sql_query(clause, conn, params=params or {})
        except Exception as exc:
            # Unwrap SQLAlchemy -> DBAPI to get the actionable message
            root_msg = str(exc)
            dialect = getattr(getattr(eng, "dialect", None), "name", "")

            if isinstance(exc, sa_exc.DBAPIError) and getattr(exc, "orig", None) is not None:
                root_msg = str(exc)

            # Friendly hints for common scenarios (non-fatal to compose)
            hint = ""
            low = root_msg.lower()
            if dialect.startswith("mssql") or "pyodbc" in low:
                if "im002" in low or "data source name not found" in low:
                    hint = (
                        " Hint: For SQL Server via pyodbc you must provide a DSN or a valid ODBC driver "
                        '(e.g. odbc_driver="ODBC Driver 18 for SQL Server") and server/host; '
                        "verify the driver is installed and the name matches your system."
                    )
            elif dialect.startswith("snowflake"):
                if "250001" in low or "authentication" in low:
                    hint = " Hint: Check Snowflake credentials/role/warehouse and network (PrivateLink/VPN) settings."

            log.error("read_sql failed: %s%s", root_msg, (";" + hint) if hint else "")
            raise QueryError(f"{self.name}: SQL query failed: {root_msg}{(';' + hint) if hint else ''}") from exc

        self._last = ResultSet(df)
        return self._last


    # Default exec (no fetch); can be used for CALL, DDL, etc.
    def execute(self, sql: str, params: Dict[str, Any] | None = None) -> int | None:
        url, eng = self.create_engine()
        log.info("[%s] execute on %s", self.name, url.split("?")[0])
        try:
            with eng.begin() as conn:
                res = conn.execute(text(sql), params or {})
                try:
                    return res.rowcount  # not always available
                except Exception:
                    return None
        except Exception as exc:
            raise QueryError(f"{self.name}: SQL execute failed") from exc

    # --- Convenience that delegate to last result ---
    def get(self) -> pd.DataFrame:
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        return self._last.df

    def to_json(self, **kwargs) -> str:
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        return self._last.to_json(**kwargs)

    def to_parquet(self, path: str, **kwargs) -> str:
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        return self._last.to_parquet(path, **kwargs)

    def to_delimited(self, delimiter: str = ",", text_qualifier: str = '"', index: bool = False) -> str:
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        # Use pandas CSV and then swap qualifier if needed
        csv = self._last.df.to_csv(index=index)
        if text_qualifier != '"':
            csv = csv.replace('"', text_qualifier)
        if delimiter != ",":
            csv = csv.replace(",", delimiter)
        return csv

    def to_html(self, **kwargs) -> str:
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        return self._last.to_html_table(**kwargs)

    def plot_chart(self, x: str | None, y: str | list[str], chart_type: str = "line", **kwargs):
        if not self._last:
            raise QueryError("No result available. Call read_sql() first.")
        return self._last.plot(x=x, y=y, chart=chart_type, **kwargs)

    # def compare_to(self, compare_pd_dataframe: pd.DataFrame, mapping: Dict[str, Any] | None = None, Output_Report: str | None = None):
    #     """
    #     Compare this datasource's current DataFrame (from `get()`) to another DataFrame.

    #     Parameters
    #     ----------
    #     compare_pd_dataframe : pd.DataFrame
    #         The DataFrame to compare against.
    #     mapping : dict, optional
    #         Compare configuration; see `transducer.diff.compare_frames` for schema.
    #     Output_Report : {"json", None}, optional
    #         If "json", return a JSON string; otherwise return a Python dict report.

    #     Returns
    #     -------
    #     dict or str
    #         A difference report (Python dict or JSON string).
    #     """
    #     if compare_pd_dataframe is None or not isinstance(compare_pd_dataframe, pd.DataFrame):
    #         raise TypeError("compare_pd_dataframe must be a pandas DataFrame")

    #     # Ensure we have a left-side frame to compare
    #     left = self.get()  # your existing method returning the last-read DataFrame
    #     from .diff import compare_frames
    #     return compare_frames(left, compare_pd_dataframe, mapping=mapping, output=Output_Report)

    def compare_to(
        self,
        compare_pd_dataframe: pd.DataFrame,
        mapping: Dict[str, Any] | None = None,
        Output_Report: str | None = None,
        output_type: str = "json",
    ):
        """
        Compare this datasource's current DataFrame (from `get()`) to another DataFrame.

        Parameters
        ----------
        compare_pd_dataframe : pd.DataFrame
            The DataFrame to compare against.
        mapping : dict, optional
            Compare configuration; see `transducer.diff.compare_frames` for schema.
        Output_Report : {"json", None}, optional
            Backward-compat param: if "json", return a JSON string. (Deprecated—use `output_type`.)
        output_type : {"json", "html"}, default "json"
            Output format. "json" returns a JSON string; "html" returns an HTML diff table.

        Returns
        -------
        str or dict
            JSON string for "json"; HTML string for "html".
        """
        if compare_pd_dataframe is None or not isinstance(compare_pd_dataframe, pd.DataFrame):
            raise TypeError("compare_pd_dataframe must be a pandas DataFrame")

        # Backward-compat: if older callers still send Output_Report, prefer it.
        if Output_Report in ("json",):
            output_type = "json"

        # Always compute the canonical dict report using our diff engine.
        from .diff import compare_frames

        left_df = self.get()
        if output_type == "json":
            # Let diff return serialized JSON directly.
            return compare_frames(left_df, compare_pd_dataframe, mapping=mapping, output="json")

        if output_type.lower() != "html":
            raise ValueError("output_type must be 'json' or 'html'")

        # For HTML we need the aligned data to show both sides. We'll reconstruct
        # the left/right slices according to mapping and then build a side-by-side table.
        map_cfg = mapping or {}

        # --- Resolve keys ---
        keys = map_cfg.get("keys")
        if isinstance(keys, dict):
            left_keys = list(keys.get("left") or keys.get("source") or [])
            right_keys = list(keys.get("right") or keys.get("target") or [])
        else:
            left_keys = list(keys or [])
            right_keys = list(keys or [])
        if not left_keys or not right_keys:
            raise ValueError("HTML diff requires explicit `keys` mapping (left/right).")

        # --- Resolve columns & rename plan ---
        cols_cfg = map_cfg.get("columns")
        if cols_cfg is None:
            # compare all common columns except keys
            common = set(left_df.columns).intersection(set(compare_pd_dataframe.columns))
            left_cols = sorted(list(common.difference(set(left_keys))))
            right_rename = {}  # no rename needed
        elif isinstance(cols_cfg, dict):
            # left->right mapping given; build right->left rename
            left_cols = list(cols_cfg.keys())
            right_rename = {rv: lv for lv, rv in cols_cfg.items()}
        else:
            left_cols = list(cols_cfg)
            right_rename = {}

        # Comparison options (defaults align with diff.compare_frames)
        tolerances = {str(k): float(v) for k, v in (map_cfg.get("tolerances") or {}).items()}
        na_equal = bool(map_cfg.get("na_equal", True))
        coerce = bool(map_cfg.get("coerce", True))
        icfg = map_cfg.get("ignore_case", False)
        if isinstance(icfg, dict):
            ignore_case = {str(k): bool(v) for k, v in icfg.items()}
        else:
            ignore_case = {c: bool(icfg) for c in left_cols}

        # Prepare aligned left/right frames using LEFT column names on both sides
        L = left_df.copy()
        R = compare_pd_dataframe.rename(columns=right_rename).copy()

        # Guard: ensure compare columns exist on both sides
        missing_left = [c for c in left_cols if c not in L.columns]
        missing_right = [c for c in left_cols if c not in R.columns]
        if missing_left:
            raise KeyError(f"Left is missing compare columns: {missing_left}")
        if missing_right:
            raise KeyError(f"Right is missing compare columns (after rename): {missing_right}")

        Lc = L.set_index(left_keys)[left_cols]
        Rc = R.set_index(right_keys)[left_cols]

        # Outer join to include added/removed rows
        merged = Lc.join(Rc, how="outer", lsuffix="_left", rsuffix="_right")

        # Utilities to compare values
        import numpy as _np

        def _maybe_coerce(a: pd.Series, b: pd.Series) -> tuple[pd.Series, pd.Series, str]:
            """Coerce to numeric/datetime if all non-nulls convert; return ('num'|'dt'|'raw')."""
            if coerce:
                a_num = pd.to_numeric(a, errors="coerce")
                b_num = pd.to_numeric(b, errors="coerce")
                if a_num.notna().sum() == a.notna().sum() and b_num.notna().sum() == b.notna().sum():
                    return a_num, b_num, "num"
                a_dt = pd.to_datetime(a, errors="coerce", utc=False, cache=True)
                b_dt = pd.to_datetime(b, errors="coerce", utc=False, cache=True)
                if a_dt.notna().sum() == a.notna().sum() and b_dt.notna().sum() == b.notna().sum():
                    return a_dt, b_dt, "dt"
            return a, b, "raw"

        def _equals(a: pd.Series, b: pd.Series, col: str) -> pd.Series:
            tol = float(tolerances.get(col, 0.0))
            ai, bi, kind = _maybe_coerce(a, b)

            a_isna = ai.isna()
            b_isna = bi.isna()

            if tol > 0 and kind == "num":
                eq = (ai - bi).abs() <= tol
            else:
                if ignore_case.get(col, False):
                    try:
                        eq = ai.astype("string").str.lower().eq(bi.astype("string").str.lower())
                    except Exception:
                        eq = ai.eq(bi)
                else:
                    eq = ai.eq(bi)

            if na_equal:
                eq = eq | (a_isna & b_isna)
            return eq.fillna(False)

        # Compute change masks and per-column diff values
        change_masks: Dict[str, pd.Series] = {}
        for col in left_cols:
            a = merged[f"{col}_left"]
            b = merged[f"{col}_right"]
            eq = _equals(a, b, col)
            changed = ~eq

            # diff value: added/removed/numeric delta/≠
            diff_val = pd.Series("", index=merged.index, dtype="object")
            added = a.isna() & b.notna()
            removed = a.notna() & b.isna()
            diff_val.loc[added] = "added"
            diff_val.loc[removed] = "removed"

            ai, bi, kind = _maybe_coerce(a, b)
            tol = float(tolerances.get(col, 0.0))
            numeric_delta = (kind == "num") & (~added) & (~removed) & changed
            if numeric_delta.any():
                try:
                    diff_val.loc[numeric_delta] = (bi[numeric_delta] - ai[numeric_delta]).astype(float).round(6)
                except Exception:
                    diff_val.loc[numeric_delta] = "≠"
            # non-numeric changed values
            diff_val.loc[(~added) & (~removed) & changed & (diff_val == "")] = "≠"

            merged[f"{col}_diff"] = diff_val
            change_masks[col] = changed

        # Compose final column order: keys then per-col triplets
        ordered_cols = []
        # If any index name is None, give it a friendly label for output
        idx_names = [n if n is not None else f"key{i+1}" for i, n in enumerate(merged.index.names)]
        merged = merged.reset_index()
        ordered_cols.extend(idx_names)
        for col in left_cols:
            ordered_cols.extend([f"{col}_left", f"{col}_right", f"{col}_diff"])
        table = merged.loc[:, ordered_cols]

        # Try styled HTML (highlight differences). Fallback to plain HTML if Styler isn't available.
        # --- build HTML with explicit per-cell inline styles (reliable across pandas versions) ---
        try:
            # keep row order from the joined index, then reset for display
            row_index = merged.index.copy()
            merged_reset = merged.reset_index()

            # final output columns: keys then triplets for each compared column
            table = merged_reset.loc[:, ordered_cols]

            # Build a style DataFrame (same shape as table) with '' or 'background-color: #FF7D7D'
            style_df = pd.DataFrame("", index=table.index, columns=table.columns)
            for col in left_cols:
                mask = change_masks[col].reindex(row_index, fill_value=False).to_numpy()
                if mask.any():
                    style_df.loc[mask, f"{col}_left"]  = "background-color: #FF7D7D"
                    style_df.loc[mask, f"{col}_right"] = "background-color: #FF7D7D"
                    style_df.loc[mask, f"{col}_diff"]  = "background-color: #FF7D7D"

            # Apply the precomputed styles inline (per td)
            styler = table.style.apply(lambda _: style_df, axis=None)

            # Header background, zebra rows, compact cells
            styler = styler.set_table_styles(
                [
                    # header
                    {"selector": "thead th",
                     "props": [("background-color", "#91CAFF"),
                               ("color", "#000"),
                               ("text-align", "left"),
                               ("border-collapse", "collapse"),
                               ("padding", "0"), ("margin", "0")]},
                    # zebra striping
                    {"selector": "tbody tr:nth-child(odd)",
                     "props": [("background-color", "#FFFFFF")]},
                    {"selector": "tbody tr:nth-child(even)",
                     "props": [("background-color", "#EEECEC")]},
                    # table + cells look
                    {"selector": "table",
                     "props": [("border-collapse", "collapse"),
                               ("font-family", "system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif"),
                               ("font-size", "14px"),
                               ("margin", "0")]},
                    {"selector": "td, th",
                     "props": [("padding", "0"),
                               ("margin", "0"),
                               ("border-collapse", "collapse"),
                               ("vertical-align", "top"),
                               ("white-space", "nowrap")]},
                ]
            )

            html = styler.to_html()
        except Exception:
            # Fallback: plain HTML
            html = table.to_html(index=False, border=1)

        return html


# Helper for subclasses that *do* use SQLAlchemy engines
class SQLEngineMixin:
    def _engine_from_url(self, url: str, **engine_kwargs) -> Tuple[str, Engine]:
        return EngineRegistry.get(url, **engine_kwargs)
