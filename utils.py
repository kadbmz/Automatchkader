from __future__ import annotations

from io import BytesIO
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd
import numpy as np
from unidecode import unidecode
from dateutil.parser import parse as date_parse


# -----------------------------
# File loading helpers
# -----------------------------

def list_excel_sheets(file_bytes: bytes) -> List[str]:
    with pd.ExcelFile(BytesIO(file_bytes)) as xls:
        return xls.sheet_names


def read_csv_bytes(file_bytes: bytes, encoding: Optional[str] = None) -> pd.DataFrame:
    return pd.read_csv(BytesIO(file_bytes), encoding=encoding)  # type: ignore[arg-type]


def read_excel_bytes(file_bytes: bytes, sheet_name: Optional[str] = None) -> pd.DataFrame:
    return pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name)


def load_table(file_bytes: bytes, filename: str, sheet_name: Optional[str] = None) -> pd.DataFrame:
    name = filename.lower()
    if name.endswith(".csv"):
        return read_csv_bytes(file_bytes)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return read_excel_bytes(file_bytes, sheet_name=sheet_name)
    raise ValueError("Unsupported file type. Please upload CSV or XLSX.")


# -----------------------------
# Normalization helpers
# -----------------------------

def _to_str(x) -> str:
    if pd.isna(x):
        return ""
    return str(x)


def normalize_text_series(
    s: pd.Series,
    *,
    trim: bool = True,
    case: Optional[str] = None,  # 'lower' | 'upper' | None
    remove_accents: bool = True,
    collapse_spaces: bool = True,
) -> pd.Series:
    def norm(v: object) -> str:
        t = _to_str(v)
        if remove_accents:
            t = unidecode(t)
        if trim:
            t = t.strip()
        if collapse_spaces:
            t = " ".join(t.split())
        if case == "lower":
            t = t.lower()
        elif case == "upper":
            t = t.upper()
        return t

    return s.apply(norm)


def normalize_numeric_series(
    s: pd.Series,
    *,
    coerce: bool = True,
) -> pd.Series:
    if coerce:
        return pd.to_numeric(s, errors="coerce")
    return s


def normalize_date_series(
    s: pd.Series,
    *,
    dayfirst: bool = True,
    yearfirst: bool = False,
) -> pd.Series:
    def to_dt(v: object):
        if pd.isna(v) or v == "":
            return pd.NaT
        try:
            return pd.to_datetime(v, dayfirst=dayfirst, yearfirst=yearfirst, errors="coerce")
        except Exception:
            try:
                return date_parse(str(v), dayfirst=dayfirst, yearfirst=yearfirst)
            except Exception:
                return pd.NaT

    return s.apply(to_dt)


def apply_normalizations(
    df: pd.DataFrame,
    columns: Iterable[str],
    *,
    text_opts: Optional[Dict] = None,
    numeric_cols: Optional[Iterable[str]] = None,
    date_cols: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    text_opts = text_opts or {"trim": True, "case": None, "remove_accents": True, "collapse_spaces": True}
    numeric_cols = set(numeric_cols or [])
    date_cols = set(date_cols or [])

    df = df.copy()
    for c in columns:
        if c in date_cols:
            df[c] = normalize_date_series(df[c])
        elif c in numeric_cols:
            df[c] = normalize_numeric_series(df[c])
        else:
            df[c] = normalize_text_series(df[c], **text_opts)
    return df


# -----------------------------
# Reconciliation helpers
# -----------------------------

def reconcile(
    a: pd.DataFrame,
    b: pd.DataFrame,
    left_on: List[str],
    right_on: List[str],
    how: str = "outer",
) -> pd.DataFrame:
    merged = a.merge(
        b,
        left_on=left_on,
        right_on=right_on,
        how=how,
        indicator=True,
        suffixes=("_A", "_B"),
    )
    return merged


def compute_diffs(
    merged: pd.DataFrame,
    amount_cols: Optional[Tuple[str, str]] = None,
    amount_tolerance: Optional[float] = None,
    date_cols: Optional[Tuple[str, str]] = None,
    date_tolerance_days: Optional[int] = None,
) -> pd.DataFrame:
    df = merged.copy()

    if amount_cols is not None:
        a_col, b_col = amount_cols
        # Ensure we always operate on Series aligned to df.index
        a_series = df.get(a_col)
        if a_series is None:
            a_series = df.get(f"{a_col}_A")
        if a_series is None:
            a_series = pd.Series(index=df.index, dtype="float64")

        b_series = df.get(b_col)
        if b_series is None:
            b_series = df.get(f"{b_col}_B")
        if b_series is None:
            b_series = pd.Series(index=df.index, dtype="float64")
        a_vals = pd.to_numeric(a_series, errors="coerce")
        b_vals = pd.to_numeric(b_series, errors="coerce")
        df["amount_diff"] = np.abs(a_vals - b_vals)
        if amount_tolerance is not None:
            df["amount_within_tol"] = df["amount_diff"] <= float(amount_tolerance)

    if date_cols is not None:
        a_col, b_col = date_cols
        a_series_dt = df.get(a_col)
        if a_series_dt is None:
            a_series_dt = df.get(f"{a_col}_A")
        if a_series_dt is None:
            a_series_dt = pd.Series(index=df.index, dtype="datetime64[ns]")

        b_series_dt = df.get(b_col)
        if b_series_dt is None:
            b_series_dt = df.get(f"{b_col}_B")
        if b_series_dt is None:
            b_series_dt = pd.Series(index=df.index, dtype="datetime64[ns]")

        a_dt = pd.to_datetime(a_series_dt, errors="coerce")
        b_dt = pd.to_datetime(b_series_dt, errors="coerce")
        df["date_diff_days"] = (a_dt - b_dt).abs().dt.days
        if date_tolerance_days is not None:
            df["date_within_tol"] = df["date_diff_days"] <= int(date_tolerance_days)

    return df


def to_excel_bytes(sheets: Dict[str, pd.DataFrame]) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
        for name, table in sheets.items():
            # Limit sheet names to 31 chars for Excel
            safe_name = name[:31]
            table.to_excel(writer, sheet_name=safe_name, index=False)
    buf.seek(0)
    return buf.getvalue()
