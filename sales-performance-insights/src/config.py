"""Project-wide paths and constants. All paths are relative to the project root."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
TABLES_DIR = OUTPUTS_DIR / "tables"
REPORTS_DIR = OUTPUTS_DIR / "reports"

DEFAULT_RAW_FILE = RAW_DIR / "Superstore.xls"
ORDERS_SHEET = "Orders"
RETURNS_SHEET = "Returns"
CLEAN_CSV = PROCESSED_DIR / "superstore_clean.csv"
DB_PATH = PROCESSED_DIR / "superstore.db"
DB_TABLE = "orders"

# Raw column name -> clean (snake_case) name. Also the list of required fields.
COLUMN_MAP = {
    "Row ID": "row_id",
    "Order ID": "order_id",
    "Order Date": "order_date",
    "Ship Date": "ship_date",
    "Ship Mode": "ship_mode",
    "Customer ID": "customer_id",
    "Customer Name": "customer_name",
    "Segment": "segment",
    "Country": "country",
    "City": "city",
    "State": "state",
    "Postal Code": "postal_code",
    "Region": "region",
    "Product ID": "product_id",
    "Category": "category",
    "Sub-Category": "sub_category",
    "Product Name": "product_name",
    "Sales": "sales",
    "Quantity": "quantity",
    "Discount": "discount",
    "Profit": "profit",
}
REQUIRED_COLUMNS = list(COLUMN_MAP)

STRING_COLUMNS = [
    "Order ID", "Ship Mode", "Customer ID", "Customer Name", "Segment",
    "Country", "City", "State", "Region", "Product ID", "Category",
    "Sub-Category", "Product Name",
]
DATE_COLUMNS = ["Order Date", "Ship Date"]
NUMERIC_COLUMNS = ["Sales", "Quantity", "Discount", "Profit"]

# Discount bands on whole-number discount percent (see src/metrics.assign_discount_band
# and the CASE WHEN in sql/06_discount_analysis.sql, which must stay identical).
DISCOUNT_BAND_ORDER = ["0%", "1-19%", "20%", "21-40%", "41-60%", "61-80%", "81-100%"]

# "High sales" products = top 1/TOP_SALES_DIVISOR of products by sales (top 10%).
TOP_SALES_DIVISOR = 10
# "Weak profit" = aggregate profit margin below this percentage.
WEAK_MARGIN_PCT = 5.0
# Number of largest single-row losses removed in the discount outlier sensitivity check.
OUTLIER_LOSS_ROWS = 10

# SQL vs pandas comparison tolerances.
ABS_TOL = 1e-6
REL_TOL = 1e-9
