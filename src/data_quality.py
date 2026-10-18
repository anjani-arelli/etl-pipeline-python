"""Row-level data quality checks.

Each check returns the row unchanged on pass, or a (row, reason) pair on
fail. Failed rows are quarantined with the reason attached - nothing is
dropped silently, which is the whole point.
"""
from datetime import date


def _check(row, ok, reason):
    return (None, None) if ok else (row, reason)


def check_quantity(row):
    try:
        ok = int(row["quantity"]) > 0
    except (ValueError, TypeError):
        ok = False
    return _check(row, ok, "quantity must be a positive integer")


def check_price(row):
    try:
        ok = float(row["unit_price"]) >= 0
    except (ValueError, TypeError):
        ok = False
    return _check(row, ok, "unit_price must be a non-negative number")


def check_discount(row):
    try:
        ok = 0 <= float(row["discount"]) <= 0.9
    except (ValueError, TypeError):
        ok = False
    return _check(row, ok, "discount must be between 0 and 0.9")


def check_date(row):
    try:
        d = date.fromisoformat(row["order_date"].strip())
        ok = date(2020, 1, 1) <= d <= date.today()
    except (ValueError, AttributeError):
        ok = False
    return _check(row, ok, "order_date must be a valid date, 2020+ and not in the future")


def check_required(row):
    blanks = [k for k in ("order_line_id", "order_id", "customer_id",
                          "store_id", "sku")
              if not (row.get(k) or "").strip()]
    return _check(row, not blanks, f"blank required fields: {blanks}")


CHECKS = [check_required, check_quantity, check_price,
          check_discount, check_date]


def run_checks(rows):
    """Returns (good_rows, quarantined_rows). Quarantined rows carry a
    `_dq_reason` column explaining every failed check."""
    good, bad = [], []
    for row in rows:
        reasons = []
        for check in CHECKS:
            _, reason = check(row)
            if reason:
                reasons.append(reason)
        if reasons:
            row = dict(row)
            row["_dq_reason"] = " | ".join(reasons)
            bad.append(row)
        else:
            good.append(row)
    return good, bad
