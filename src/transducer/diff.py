from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, List, Tuple

import json
import math
import warnings  # <-- REQUIRED for the datetime coercion path
import pandas as pd
import numpy as np


@dataclass
class _ComparePlan:
    left_keys: List[str]
    right_keys: List[str]
    left_cols: List[str]          # columns (on the left names) to compare
    right_rename: Dict[str, str]  # map right->left column names
    na_equal: bool
    coerce: bool
    tolerances: Dict[str, float]
    ignore_case: Dict[str, bool]


def _ensure_list(x: Any | None) -> List[str]:
    if x is None:
        return []
    if isinstance(x, (list, tuple)):
        return list(x)
    if isinstance(x, str):
        return [x]
    raise TypeError(f"Expected list/tuple/str, got: {type(x).__name__}")


def _normalize_mapping(left: pd.DataFrame, right: pd.DataFrame, mapping: Mapping[str, Any] | None) -> _ComparePlan:
    mapping = mapping or {}

    # --- keys ---
    keys = mapping.get("keys")
    if isinstance(keys, dict):
        left_keys = _ensure_list(keys.get("left") or keys.get("source"))
        right_keys = _ensure_list(keys.get("right") or keys.get("target"))
    else:
        left_keys = _ensure_list(keys)
        right_keys = list(left_keys)

    # If no keys provided, try unique named index on both sides.
    if not left_keys or not right_keys:
        if left.index.is_unique and right.index.is_unique and any(left.index.names) and any(right.index.names):
            left_keys = [n for n in left.index.names if n is not None]
            right_keys = [n for n in right.index.names if n is not None]
        else:
            raise ValueError(
                "Compare mapping must include `keys` or both DataFrames must have a unique named index."
            )

    # --- columns to compare ---
    cols = mapping.get("columns")
    right_rename: Dict[str, str] = {}
    if cols is None:
        # use intersection of left/right (after accounting for keys)
        common = set(left.columns).intersection(set(right.columns))
        left_cols = sorted(list(common.difference(set(left_keys))))
    elif isinstance(cols, dict):
        # left->right mapping; we need a right->left rename dict
        left_cols = list(cols.keys())
        right_rename = {rv: lv for lv, rv in cols.items()}
    else:
        left_cols = _ensure_list(cols)

    # tolerances
    tolerances = {str(k): float(v) for k, v in (mapping.get("tolerances") or {}).items()}

    # ignore_case -> per-column dict
    icfg = mapping.get("ignore_case", False)
    if isinstance(icfg, dict):
        ignore_case = {str(k): bool(v) for k, v in icfg.items()}
    else:
        ignore_case = {c: bool(icfg) for c in left_cols}

    na_equal = bool(mapping.get("na_equal", True))
    coerce = bool(mapping.get("coerce", True))

    return _ComparePlan(
        left_keys=left_keys,
        right_keys=right_keys,
        left_cols=left_cols,
        right_rename=right_rename,
        na_equal=na_equal,
        coerce=coerce,
        tolerances=tolerances,
        ignore_case=ignore_case,
    )


def _maybe_coerce_pair(a: pd.Series, b: pd.Series) -> Tuple[pd.Series, pd.Series]:
    """
    Try to align dtypes for fair comparison:
    - numeric-ish -> numeric (only if all non-null values convert)
    - datetime-ish -> datetime (only if all non-null values convert)
    Otherwise leave as-is.
    """
    # -------- numeric path --------
    a_num = pd.to_numeric(a, errors="coerce")
    b_num = pd.to_numeric(b, errors="coerce")
    a_num_ok = a_num.notna().sum() == a.notna().sum()
    b_num_ok = b_num.notna().sum() == b.notna().sum()
    if a_num_ok and b_num_ok:
        return a_num, b_num

    # -------- datetime path --------
    # Pandas may warn when inferring formats element-by-element; ignore that scoped warning.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        a_dt = pd.to_datetime(a, errors="coerce", utc=False, cache=True)
        b_dt = pd.to_datetime(b, errors="coerce", utc=False, cache=True)
    a_dt_ok = a_dt.notna().sum() == a.notna().sum()
    b_dt_ok = b_dt.notna().sum() == b.notna().sum()
    if a_dt_ok and b_dt_ok:
        return a_dt, b_dt

    # Fallback: leave original types unchanged
    return a, b


def _equals_with_options(a: pd.Series, b: pd.Series, *, tol: float, ignore_case: bool, na_equal: bool) -> pd.Series:
    # Align nulls
    a_isna = a.isna()
    b_isna = b.isna()

    if tol > 0:
        # Try numeric compare with tolerance
        try:
            a_num = pd.to_numeric(a, errors="coerce")
            b_num = pd.to_numeric(b, errors="coerce")
            num_comp = (a_num - b_num).abs() <= tol
        except Exception:
            num_comp = pd.Series(False, index=a.index)
        base_eq = num_comp
    else:
        # strings with ignore_case
        if ignore_case and (pd.api.types.is_string_dtype(a) or pd.api.types.is_object_dtype(a)):
            a_cmp = a.astype("string").str.lower()
            b_cmp = b.astype("string").str.lower()
            base_eq = a_cmp.eq(b_cmp)
        else:
            base_eq = a.eq(b)

    if na_equal:
        base_eq = base_eq | (a_isna & b_isna)

    return base_eq.fillna(False)


def _key_record(index: Any, names: List[str]) -> Dict[str, Any]:
    if isinstance(index, tuple):
        return {names[i] if names[i] is not None else f"key{i+1}": index[i] for i in range(len(index))}
    else:
        name = names[0] if names and names[0] is not None else "key"
        return {name: index}


def _json_default(o: Any):
    # Make numpy & pandas scalars JSON-serializable
    if isinstance(o, (np.generic,)):
        return o.item()
    if isinstance(o, (pd.Timestamp, pd.Timedelta)):
        return str(o)
    # pd.isna handles numpy and pandas NaT/NaN/None
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def compare_frames(
    left: pd.DataFrame,
    right: pd.DataFrame,
    mapping: Mapping[str, Any] | None = None,
    output: str | None = None,
) -> Dict[str, Any] | str:
    """
    Compare two DataFrames and return a detailed difference report.

    Parameters
    ----------
    left : DataFrame
        The "source" or baseline DataFrame (from the DataSource).
    right : DataFrame
        The DataFrame to compare against.
    mapping : dict, optional
        Schema:
          - keys: list[str] or {"left":[...], "right":[...]}
          - columns: list[str] (same names) or {left_name: right_name, ...}
          - tolerances: {col: float}
          - ignore_case: bool or {col: bool}
          - na_equal: bool (default True)
          - coerce: bool (default True)
    output : {"json", None}, optional
        If "json", returns a JSON string; otherwise returns a Python dict.

    Returns
    -------
    dict or str
        A report with summary counts, added/removed rows, and per-cell changes.
    """
    plan = _normalize_mapping(left, right, mapping)

    # Prepare aligned frames
    R = right.rename(columns=plan.right_rename)
    L = left.copy()

    # Restrict to compare columns (on LEFT names)
    missing_left = [c for c in plan.left_cols if c not in L.columns]
    missing_right = [c for c in plan.left_cols if c not in R.columns]
    if missing_left:
        raise KeyError(f"Left is missing compare columns: {missing_left}")
    if missing_right:
        raise KeyError(f"Right is missing compare columns (after rename): {missing_right}")

    Lc = L.set_index(plan.left_keys)[plan.left_cols]
    Rc = R.set_index(plan.right_keys)[plan.left_cols]

    # Unions & intersections
    shared_idx = Lc.index.intersection(Rc.index)
    added_idx = Rc.index.difference(Lc.index)
    removed_idx = Lc.index.difference(Rc.index)

    added_rows = Rc.loc[added_idx].reset_index()
    removed_rows = Lc.loc[removed_idx].reset_index()

    # Changed cells over shared keys
    eq_all = pd.Series(True, index=shared_idx)
    changes: List[Dict[str, Any]] = []

    for col in plan.left_cols:
        a = Lc.loc[shared_idx, col]
        b = Rc.loc[shared_idx, col]
        if plan.coerce:
            a, b = _maybe_coerce_pair(a, b)
        tol = float(plan.tolerances.get(col, 0.0))
        ignore_case = bool(plan.ignore_case.get(col, False))
        eq = _equals_with_options(a, b, tol=tol, ignore_case=ignore_case, na_equal=plan.na_equal)
        eq_all = eq_all & eq

        diffs = ~eq
        if diffs.any():
            ad = a[diffs]
            bd = b[diffs]
            for idx, aval in ad.items():
                bval = bd.loc[idx]
                rec = _key_record(idx, list(shared_idx.names))
                rec.update({
                    "column": col,
                    "left": None if pd.isna(aval) else aval,
                    "right": None if pd.isna(bval) else bval,
                })
                # numeric delta for convenience
                if pd.api.types.is_numeric_dtype(ad) and pd.api.types.is_numeric_dtype(bd) and pd.notna(aval) and pd.notna(bval):
                    try:
                        rec["delta"] = float(bval) - float(aval)
                    except Exception:
                        pass
                changes.append(rec)

    report: Dict[str, Any] = {
        "summary": {
            "left_rows": int(len(left)),
            "right_rows": int(len(right)),
            "left_keys": int(Lc.index.nunique()),
            "right_keys": int(Rc.index.nunique()),
            "shared_keys": int(len(shared_idx)),
            "added_rows": int(len(added_idx)),
            "removed_rows": int(len(removed_idx)),
            "changed_cells": int(len(changes)),
            "unchanged_rows": int(eq_all.sum()),
            "keys": {"left": plan.left_keys, "right": plan.right_keys},
            "columns_compared": plan.left_cols,
        },
        "added_rows": added_rows.to_dict(orient="records"),
        "removed_rows": removed_rows.to_dict(orient="records"),
        "changes": changes,
    }

    if output == "json":
        return json.dumps(report, default=_json_default, ensure_ascii=False)
    return report
