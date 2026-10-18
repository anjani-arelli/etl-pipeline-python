"""Config-driven ETL: raw sales CSV -> validated, transformed -> SQLite.

Pipeline stages:
    extract   read the raw CSV exactly as it landed
    validate  run every data-quality check; bad rows go to quarantine,
              they never silently disappear and never pollute the load
    transform standardize types, derive line_total, add load metadata
    load      write to SQLite (fact table), idempotent on order_line_id

Run:  python -m src.etl --config config.yaml
"""
import argparse
import csv
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from src.data_quality import run_checks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
)
log = logging.getLogger("etl")

REQUIRED_COLUMNS = [
    "order_line_id", "order_id", "customer_id", "store_id", "sku",
    "quantity", "unit_price", "discount", "order_date",
]


def extract(raw_path):
    with open(raw_path, newline="") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in REQUIRED_COLUMNS if c not in rows[0].keys()] \
        if rows else REQUIRED_COLUMNS
    if missing:
        raise ValueError(f"raw file is missing columns: {missing}")
    log.info("extracted %d rows from %s", len(rows), raw_path)
    return rows


def transform(rows):
    """Type coercion + derived fields. Assumes rows already passed validation."""
    out = []
    loaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for r in rows:
        qty = int(r["quantity"])
        price = float(r["unit_price"])
        disc = float(r["discount"])
        out.append({
            "order_line_id": r["order_line_id"].strip(),
            "order_id": r["order_id"].strip(),
            "customer_id": r["customer_id"].strip(),
            "store_id": r["store_id"].strip(),
            "sku": r["sku"].strip(),
            "quantity": qty,
            "unit_price": round(price, 2),
            "discount": round(disc, 2),
            "order_date": r["order_date"].strip(),
            "line_total": round(qty * price * (1 - disc), 2),
            "loaded_at": loaded_at,
        })
    log.info("transformed %d rows", len(out))
    return out


DDL = """
CREATE TABLE IF NOT EXISTS fact_sales (
    order_line_id TEXT PRIMARY KEY,
    order_id      TEXT NOT NULL,
    customer_id   TEXT NOT NULL,
    store_id      TEXT NOT NULL,
    sku           TEXT NOT NULL,
    quantity      INTEGER NOT NULL,
    unit_price    REAL NOT NULL,
    discount      REAL NOT NULL,
    order_date    TEXT NOT NULL,
    line_total    REAL NOT NULL,
    loaded_at     TEXT NOT NULL
);
"""


def load(rows, db_path):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute(DDL)
    # idempotent: re-running the same file replaces, never duplicates
    con.executemany(
        """INSERT OR REPLACE INTO fact_sales
           (order_line_id, order_id, customer_id, store_id, sku, quantity,
            unit_price, discount, order_date, line_total, loaded_at)
           VALUES (:order_line_id, :order_id, :customer_id, :store_id, :sku,
                   :quantity, :unit_price, :discount, :order_date,
                   :line_total, :loaded_at)""",
        rows,
    )
    con.commit()
    count = con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    con.close()
    log.info("loaded %d rows into %s (%d total in table)", len(rows), db_path, count)


def write_quarantine(bad_rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not bad_rows:
        log.info("quarantine empty - every row passed validation")
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bad_rows[0].keys()))
        w.writeheader()
        w.writerows(bad_rows)
    log.warning("quarantined %d bad rows -> %s", len(bad_rows), path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    base = Path(args.config).parent

    raw = extract(base / cfg["extract"]["raw_file"])
    good, bad = run_checks(raw)
    log.info("validation: %d passed, %d quarantined", len(good), len(bad))
    write_quarantine(bad, base / cfg["validate"]["quarantine_file"])
    if not good:
        log.error("no valid rows to load - aborting")
        sys.exit(1)
    transformed = transform(good)
    load(transformed, base / cfg["load"]["db_file"])
    log.info("pipeline finished OK")


if __name__ == "__main__":
    main()
