"""Load the cleaned data into SQLite and run the project's SQL scripts."""
import re
import sqlite3
from pathlib import Path

import pandas as pd

from src import config

_NAME_RE = re.compile(r"^--\s*name:\s*(\w+)\s*$")


def build_database(clean_df: pd.DataFrame, db_path=None) -> Path:
    """(Re)create the SQLite database with one table, `orders`, from the cleaned data.

    Dates are stored as ISO text (YYYY-MM-DD) and booleans as 0/1.
    """
    db_path = Path(db_path) if db_path else config.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    out = clean_df.copy()
    for col in ("order_date", "ship_date"):
        out[col] = pd.to_datetime(out[col]).dt.strftime("%Y-%m-%d")
    for col in ("is_exact_duplicate", "is_loss_row"):
        out[col] = out[col].astype(int)
    with sqlite3.connect(db_path) as conn:
        out.to_sql(config.DB_TABLE, conn, index=False, if_exists="replace")
        for col in ("order_id", "customer_id", "year_month", "category", "region", "product_name"):
            conn.execute(f"CREATE INDEX idx_{config.DB_TABLE}_{col} ON {config.DB_TABLE}({col})")
    return db_path


def parse_sql_file(text: str) -> dict:
    """Split a .sql file into {query_name: sql} using `-- name: xxx` marker comments."""
    queries, current, buf = {}, None, []
    for line in text.splitlines():
        m = _NAME_RE.match(line.strip())
        if m:
            if current:
                queries[current] = "\n".join(buf).strip()
            current, buf = m.group(1), []
        elif current:
            buf.append(line)
    if current:
        queries[current] = "\n".join(buf).strip()
    return queries


def run_sql_scripts(db_path=None, sql_dir=None) -> dict:
    """Execute every named query in sql/*.sql. Returns {(file_stem, query_name): DataFrame}."""
    db_path = Path(db_path) if db_path else config.DB_PATH
    sql_dir = Path(sql_dir) if sql_dir else config.SQL_DIR
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")
    results = {}
    with sqlite3.connect(db_path) as conn:
        for sql_file in sorted(sql_dir.glob("*.sql")):
            for name, sql in parse_sql_file(sql_file.read_text(encoding="utf-8")).items():
                results[(sql_file.stem, name)] = pd.read_sql_query(sql, conn)
    return results
