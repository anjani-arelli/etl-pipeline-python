"""Generates a raw sales extract with realistic dirt baked in.

About 6% of rows carry exactly the kind of problems real extracts have:
negative quantities, impossible discounts, malformed dates, blank keys.
The pipeline's job is to catch all of them.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(7)
OUT = Path(__file__).parent / "raw_sales.csv"

SKUS = ["EL-1001", "EL-1002", "AP-2001", "AP-2003", "HM-3001", "SP-4001"]


def dirty(row):
    """Corrupt one row in a realistic way."""
    kind = random.choice(["qty", "discount", "date", "blank", "price"])
    row = dict(row)
    if kind == "qty":
        row["quantity"] = str(random.choice([-2, 0, "three"]))
    elif kind == "discount":
        row["discount"] = str(random.choice([1.5, -0.2, "N/A"]))
    elif kind == "date":
        row["order_date"] = random.choice(["2024-13-45", "not-a-date",
                                           "2031-06-01"])
    elif kind == "blank":
        row[random.choice(["customer_id", "sku"])] = ""
    else:
        row["unit_price"] = random.choice(["-12.5", "free"])
    return row


def main(n=1500, dirt_rate=0.06):
    start = date(2024, 1, 1)
    rows = []
    for i in range(1, n + 1):
        rows.append({
            "order_line_id": f"L{i:06d}",
            "order_id": f"O{(i // 3) + 1:06d}",
            "customer_id": f"C{random.randint(1, 400):05d}",
            "store_id": random.choice(["S01", "S02", "S03", "S04", "S05"]),
            "sku": random.choice(SKUS),
            "quantity": str(random.randint(1, 4)),
            "unit_price": f"{random.choice([24.99, 34.99, 59.99, 89.99, 129.99])}",
            "discount": str(random.choice([0, 0, 0, 0.1])),
            "order_date": (start + timedelta(days=random.randint(0, 729))).isoformat(),
        })
    n_dirty = int(n * dirt_rate)
    for idx in random.sample(range(n), n_dirty):
        rows[idx] = dirty(rows[idx])
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT} ({n} rows, {n_dirty} dirty)")


if __name__ == "__main__":
    main()
