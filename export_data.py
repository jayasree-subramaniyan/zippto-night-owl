"""Export compact dashboard datasets into app_data/ from the cleaned database."""

import csv
import gzip
import pathlib
import sys

from pipeline import build_db

HERE = pathlib.Path(__file__).resolve().parent

ORDER_COLS = [
    "order_id",
    "customer_id",
    "store_id",
    "city",
    "created_ist",
    "hour",
    "band",
    "since_launch",
    "experiment_group",
    "gmv",
    "discount",
    "delivery_fee",
    "refund",
    "net_revenue",
    "rider_cost",
    "packaging",
    "store_cost",
    "promised_minutes",
    "delivered_minutes",
]


def export_all(data_dir="data", out_dir=None):
    """Build DB and write app_data/orders.csv.gz, users.csv, and stores.csv."""
    db = build_db(data_dir)
    if out_dir is None:
        out_dir = HERE / "app_data"
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Delivered orders (gzipped CSV)
    orders_path = out_dir / "orders.csv.gz"
    cur = db.execute(f"SELECT {', '.join(ORDER_COLS)} FROM econ")
    with gzip.open(orders_path, "wt", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(ORDER_COLS)
        writer.writerows(cur)

    # 2. Every assigned customer and group (including users with no orders)
    users_path = out_dir / "users.csv"
    cur = db.execute("SELECT customer_id, experiment_group FROM experiment")
    with open(users_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["customer_id", "experiment_group"])
        writer.writerows(cur)

    # 3. Stores
    stores_path = out_dir / "stores.csv"
    cur = db.execute("SELECT * FROM stores")
    store_cols = [d[0] for d in cur.description]
    with open(stores_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(store_cols)
        writer.writerows(cur)

    db.close()

    for p in (orders_path, users_path, stores_path):
        size_mb = p.stat().st_size / (1024 * 1024)
        print(f"{p.name}: {size_mb:.2f} MB")
        assert size_mb < 25, f"{p.name} exceeds 25 MB ({size_mb:.2f} MB)"


if __name__ == "__main__":
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "data"
    export_all(data_dir)
