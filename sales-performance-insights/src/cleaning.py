"""Validate and clean the raw orders table.

Principles: never silently drop, impute or "fix" observations. Every material
issue is recorded in a data-quality log (issue, rows affected, impact, decision).
"""
import pandas as pd

from src import config
from src.loading import validate_schema
from src.metrics import assign_discount_band


class DataQualityError(ValueError):
    """Raised for problems that make the KPIs unreliable (missing/invalid values)."""


def _log(log, issue, rows, impact, decision):
    log.append({"issue": issue, "rows_affected": int(rows), "impact": impact, "decision": decision})


def _check_missing(df: pd.DataFrame) -> None:
    nulls = df[config.REQUIRED_COLUMNS].isna().sum()
    nulls = nulls[nulls > 0]
    if not nulls.empty:
        raise DataQualityError(
            "Missing values in required column(s): "
            + ", ".join(f"{c} ({n} rows)" for c, n in nulls.items())
            + ". Investigate these rows before analysis; this pipeline does not impute."
        )


def _to_datetime(series: pd.Series, col: str) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    try:
        return pd.to_datetime(series, format="%m/%d/%Y", errors="raise")
    except (ValueError, TypeError) as exc:
        raise DataQualityError(f"Column '{col}' has unparseable dates (expected m/d/YYYY): {exc}") from exc


def _to_numeric(series: pd.Series, col: str) -> pd.Series:
    try:
        return pd.to_numeric(series, errors="raise")
    except (ValueError, TypeError) as exc:
        raise DataQualityError(f"Column '{col}' contains non-numeric values: {exc}") from exc


def clean_orders(raw: pd.DataFrame, returned_order_ids=None):
    """Return (clean_df, data_quality_log). The input frame is not modified."""
    validate_schema(raw)
    _check_missing(raw)
    log = []
    df = raw[config.REQUIRED_COLUMNS].copy()

    # --- types -----------------------------------------------------------
    for col in config.DATE_COLUMNS:
        df[col] = _to_datetime(df[col], col)
    for col in config.NUMERIC_COLUMNS:
        df[col] = _to_numeric(df[col], col)
    df["Row ID"] = _to_numeric(df["Row ID"], "Row ID").astype("int64")

    # --- impossible values: fail loudly rather than guess -------------------
    if not df["Discount"].between(0, 1).all():
        raise DataQualityError("Discount values outside the 0-1 range found.")
    if (df["Quantity"] <= 0).any():
        raise DataQualityError("Non-positive Quantity values found.")
    if (df["Sales"] < 0).any():
        raise DataQualityError("Negative Sales values found.")
    if not df["Row ID"].is_unique:
        raise DataQualityError("Row ID is not unique.")

    # --- whitespace in text fields (changes grouping keys, so it is logged) ---
    trimmed_total = 0
    for col in config.STRING_COLUMNS:
        s = df[col].astype(str)
        stripped = s.str.strip()
        n = int((s != stripped).sum())
        if n:
            trimmed_total += n
            _log(log, f"Leading/trailing whitespace in '{col}'", n,
                 "Identical items could be grouped separately.",
                 "Trimmed whitespace; text otherwise unchanged.")
        df[col] = stripped

    # --- postal codes: numeric in the source, so leading zeros were lost ------
    short = int((df["Postal Code"] < 10000).sum())
    df["Postal Code"] = df["Postal Code"].astype("int64").astype(str).str.zfill(5)
    if short:
        _log(log, "Postal Code stored as a number (leading zeros lost)", short,
             "Postal codes are identifiers, not quantities; 4-digit codes are invalid ZIPs.",
             "Converted to 5-character text with leading zeros restored. Not used in KPIs.")

    # --- rename to snake_case ---------------------------------------------------
    df = df.rename(columns=config.COLUMN_MAP)

    # --- duplicates: flag, never drop ---------------------------------------------
    subset = [c for c in df.columns if c != "row_id"]
    df["is_exact_duplicate"] = df.duplicated(subset=subset, keep="first")
    n_dup = int(df["is_exact_duplicate"].sum())
    if n_dup:
        dup_sales = df.loc[df["is_exact_duplicate"], "sales"].sum()
        dup_profit = df.loc[df["is_exact_duplicate"], "profit"].sum()
        _log(log, "Exact duplicate rows (all fields identical except Row ID)", n_dup,
             f"Would remove {dup_sales:,.2f} sales and {dup_profit:,.2f} profit if dropped "
             f"({dup_sales / df['sales'].sum():.3%} of sales).",
             "KEPT and flagged (is_exact_duplicate). Other orders legitimately repeat a product "
             "on separate lines, so a repeated line is not proof of an entry error. "
             "KPI sensitivity without it is reported in outputs/tables/sensitivity_excluding_duplicates.csv.")

    # --- inconsistent keys ------------------------------------------------------------
    names_per_id = df.groupby("product_id")["product_name"].nunique()
    n_multi = int((names_per_id > 1).sum())
    if n_multi:
        _log(log, "Product ID maps to more than one Product Name", n_multi,
             "Product-level totals depend on whether you group by ID or by name.",
             "Left unchanged. Product analysis groups by Product Name (what a reader recognises); "
             f"{df['product_name'].nunique()} distinct names vs {df['product_id'].nunique()} distinct IDs.")
    order_attrs = df.groupby("order_id")[["customer_id", "order_date", "ship_mode", "state"]].nunique()
    inconsistent = int((order_attrs > 1).any(axis=1).sum())
    if inconsistent == 0:
        _log(log, "Check: each Order ID has a single customer, order date, ship mode and state", 0,
             "Confirms the grain (one row per order line; Order ID repeats across lines).",
             "No action needed (check passed).")
    else:
        _log(log, "Order IDs with conflicting customer/date/ship mode/state", inconsistent,
             "Distinct order counts may be unreliable.", "Investigate before use.")

    # --- unusual observations: keep, document -------------------------------------------
    n_neg = int((df["profit"] < 0).sum())
    _log(log, "Negative-profit rows", n_neg,
         f"{n_neg / len(df):.1%} of rows; they reduce total profit and are central to the analysis.",
         "KEPT. These are real loss-making lines, not errors (see discount analysis).")
    n_zero = int((df["profit"] == 0).sum())
    if n_zero:
        _log(log, "Zero-profit rows", n_zero, "Negligible effect on totals.", "KEPT.")
    q1, q3 = df["sales"].quantile([0.25, 0.75])
    n_big = int((df["sales"] > q3 + 3 * (q3 - q1)).sum())
    _log(log, "Extreme sales values (above Q3 + 3*IQR)", n_big,
         f"Max single-row sales is {df['sales'].max():,.2f}; a few large lines move totals and margins.",
         "KEPT. Outlier sensitivity is checked in the discount analysis.")
    n_ship = int((df["ship_date"] < df["order_date"]).sum())
    if n_ship:
        _log(log, "Ship date earlier than order date", n_ship, "Invalid timeline.", "KEPT; flagged for review.")

    # --- returns (cannot be netted out of the Orders sheet) -------------------------------
    if returned_order_ids:
        ret = df["order_id"].isin(returned_order_ids)
        n_ret_orders = df.loc[ret, "order_id"].nunique()
        _log(log, "Orders listed on the Returns sheet", n_ret_orders,
             f"These orders hold {df.loc[ret, 'sales'].sum() / df['sales'].sum():.1%} of sales. "
             "Sales and profit here are gross of returns.",
             "Not adjusted: the Returns sheet has no amounts, only order IDs. Listed as a limitation.")

    _log(log, "Currency not documented", 0,
         "The source documentation does not state a currency.",
         "Amounts are reported as plain numbers without a currency symbol.")

    # --- derived fields ------------------------------------------------------------------
    df["order_year"] = df["order_date"].dt.year.astype("int64")
    df["order_month"] = df["order_date"].dt.month.astype("int64")
    df["year_month"] = df["order_date"].dt.strftime("%Y-%m")
    df["ship_days"] = (df["ship_date"] - df["order_date"]).dt.days.astype("int64")
    df["discount_pct"] = (df["discount"] * 100).round().astype("int64")
    df["discount_band"] = assign_discount_band(df["discount_pct"]).astype(str)
    df["is_loss_row"] = df["profit"] < 0
    return df, log
