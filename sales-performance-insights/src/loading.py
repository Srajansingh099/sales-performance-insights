"""Load the raw Superstore data and validate its schema."""
from pathlib import Path

import pandas as pd

from src import config


class SchemaError(ValueError):
    """Raised when required columns (or the Orders sheet) are missing."""


def validate_schema(df: pd.DataFrame) -> None:
    """Fail clearly if any required raw column is missing."""
    missing = [c for c in config.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(
            f"Input data is missing required column(s): {missing}. "
            f"Columns found: {list(df.columns)}"
        )


def load_raw_orders(path=None) -> pd.DataFrame:
    """Read the raw orders table from .xls/.xlsx (sheet 'Orders') or .csv.

    The raw file is only ever read, never modified.
    """
    path = Path(path) if path else config.DEFAULT_RAW_FILE
    if not path.exists():
        raise FileNotFoundError(
            f"Raw data file not found: {path}\n"
            "Download it as described in data/raw/README.md and rerun."
        )
    suffix = path.suffix.lower()
    if suffix in (".xls", ".xlsx"):
        try:
            df = pd.read_excel(path, sheet_name=config.ORDERS_SHEET, engine="calamine")
        except ValueError as exc:  # unknown sheet name
            raise SchemaError(
                f"Sheet '{config.ORDERS_SHEET}' not found in {path.name}: {exc}"
            ) from exc
    elif suffix == ".csv":
        try:
            df = pd.read_csv(path, encoding="utf-8")
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="cp1252")
    else:
        raise ValueError(f"Unsupported file type '{suffix}'. Use .xls, .xlsx or .csv.")
    validate_schema(df)
    return df


def load_returned_order_ids(path=None) -> set:
    """Return the set of returned Order IDs from the 'Returns' sheet, or an empty
    set when the input has no such sheet (e.g. a CSV export)."""
    path = Path(path) if path else config.DEFAULT_RAW_FILE
    if path.suffix.lower() not in (".xls", ".xlsx") or not path.exists():
        return set()
    try:
        returns = pd.read_excel(path, sheet_name=config.RETURNS_SHEET, engine="calamine")
    except ValueError:
        return set()
    if "Order ID" not in returns.columns:
        return set()
    return set(returns["Order ID"].astype(str).str.strip())


def load_clean_csv(path=None) -> pd.DataFrame:
    """Read the cleaned CSV back with explicit dtypes (round-trip safe)."""
    path = Path(path) if path else config.CLEAN_CSV
    if not path.exists():
        raise FileNotFoundError(f"Cleaned data not found: {path}. Run run_analysis.py first.")
    df = pd.read_csv(
        path,
        dtype={"postal_code": str},
        parse_dates=["order_date", "ship_date"],
    )
    df["is_loss_row"] = df["is_loss_row"].astype(bool)
    df["is_exact_duplicate"] = df["is_exact_duplicate"].astype(bool)
    return df
