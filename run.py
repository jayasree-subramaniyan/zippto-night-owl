"""Usage: python run.py <folder with the dataset CSVs>"""
import pathlib
import sys

from pipeline import build_db

here = pathlib.Path(__file__).resolve().parent
db = build_db(sys.argv[1])

def show(sql):
    cur = db.execute(sql)
    print([c[0] for c in cur.description])
    for row in cur:
        print("  ", row)

for block in (here / "sql" / "02_questions.sql").read_text(encoding="utf-8").split(";"):
    if "SELECT" in block:
        print("\n" + block.strip().splitlines()[0])
        show(block)

print("\n-- cleaning ledger")
for t in ["raw_orders", "dedup", "no_test", "orders_clean", "econ"]:
    print(t, db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])

print("\n-- checks")
show("SELECT COUNT(*) unmapped_city FROM std WHERE city IS NULL")
show("""SELECT COUNT(*) conflicting_duplicates FROM (SELECT order_id FROM std GROUP BY order_id
        HAVING COUNT(DISTINCT created_ist)>1 OR COUNT(DISTINCT gmv)>1 OR COUNT(DISTINCT city)>1 OR COUNT(DISTINCT status)>1)""")
show("SELECT status='REFUNDED' is_refund, COUNT(*)-COUNT(DISTINCT order_id) dup_rows FROM std GROUP BY 1")
show("SELECT COUNT(*) delivered_without_time FROM econ WHERE delivered_minutes IS NULL")

print("\n-- sensitivity")
show("""SELECT band, ROUND(AVG(net_revenue-rider_cost-packaging-store_cost-refund),2) cm_if_full_refund_deducted
        FROM econ WHERE since_launch=1 GROUP BY band""")
show("""SELECT band, ROUND(AVG(net_revenue),2) net_rev, ROUND(AVG(rider_cost),2) rider,
        AVG(packaging) pack, ROUND(AVG(store_cost),2) store, ROUND(AVG(delivery_fee),2) fee, ROUND(AVG(discount),2) disc
        FROM econ WHERE since_launch=1 GROUP BY band""")
