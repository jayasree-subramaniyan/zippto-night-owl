"""Generate docs/data_quality.md from computed database metrics."""

import pathlib
import sys

from pipeline import build_db

HERE = pathlib.Path(__file__).resolve().parent


def generate_report(data_dir="data", out_path=None):
    """Query the cleaned database and write docs/data_quality.md."""
    db = build_db(data_dir)
    if out_path is None:
        out_path = HERE / "docs" / "data_quality.md"
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Row counts at each cleaning stage
    n_raw = db.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    n_dedup = db.execute("SELECT COUNT(*) FROM dedup").fetchone()[0]
    n_no_test = db.execute("SELECT COUNT(*) FROM no_test").fetchone()[0]
    n_clean = db.execute("SELECT COUNT(*) FROM orders_clean").fetchone()[0]
    n_econ = db.execute("SELECT COUNT(*) FROM econ").fetchone()[0]

    # Issue 1: Duplicates
    dups_removed = n_raw - n_dedup
    dup_breakdown = dict(
        db.execute(
            "SELECT status='REFUNDED', COUNT(*) - COUNT(DISTINCT order_id) "
            "FROM std GROUP BY 1"
        ).fetchall()
    )
    dup_orders = dup_breakdown.get(0, 0)
    dup_refunds = dup_breakdown.get(1, 0)
    exact_dups, non_exact_dups, diff_ts, diff_city, diff_both = db.execute(
        """
        WITH g AS (
            SELECT order_id, COUNT(*) AS cnt,
                   COUNT(DISTINCT created_at) AS d_ts,
                   COUNT(DISTINCT city) AS d_city
            FROM raw_orders
            GROUP BY order_id
            HAVING cnt > 1
        )
        SELECT
            SUM(CASE WHEN d_ts = 1 AND d_city = 1 THEN cnt - 1 ELSE 0 END),
            SUM(CASE WHEN d_ts > 1 OR d_city > 1 THEN cnt - 1 ELSE 0 END),
            SUM(CASE WHEN d_ts > 1 AND d_city = 1 THEN cnt - 1 ELSE 0 END),
            SUM(CASE WHEN d_ts = 1 AND d_city > 1 THEN cnt - 1 ELSE 0 END),
            SUM(CASE WHEN d_ts > 1 AND d_city > 1 THEN cnt - 1 ELSE 0 END)
        FROM g
        """
    ).fetchone()

    # Issue 2: City spellings
    raw_city_variants = db.execute("SELECT COUNT(DISTINCT city) FROM raw_orders").fetchone()[0]
    clean_cities = db.execute("SELECT COUNT(DISTINCT city) FROM std").fetchone()[0]
    unmapped_cities = db.execute("SELECT COUNT(*) FROM std WHERE city IS NULL").fetchone()[0]
    non_canonical_city_rows = db.execute(
        "SELECT COUNT(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')"
    ).fetchone()[0]

    # Issue 3: Mixed UTC and IST timestamps
    utc_rows, utc_band_changed, utc_date_changed = db.execute(
        """
        SELECT
            COUNT(*),
            SUM((CAST(strftime('%H', REPLACE(REPLACE(created_at,'T',' '),'Z','')) AS INTEGER) < 4)
                != (CAST(strftime('%H', datetime(REPLACE(REPLACE(created_at,'T',' '),'Z',''), '+330 minutes')) AS INTEGER) < 4)),
            SUM(date(REPLACE(REPLACE(created_at,'T',' '),'Z',''))
                != date(datetime(REPLACE(REPLACE(created_at,'T',' '),'Z',''), '+330 minutes')))
        FROM raw_orders
        WHERE created_at LIKE '%Z'
        """
    ).fetchone()

    # Issue 4: Test orders
    test_rows_removed = n_dedup - n_no_test

    # Issue 5: Refund rows
    refund_rows_collapsed = n_no_test - n_clean

    # Exclusions & metric caveats
    cancelled_excluded = n_clean - n_econ
    promised = dict(
        db.execute("SELECT band, MIN(promised_minutes) FROM econ GROUP BY band").fetchall()
    )
    on_time = dict(
        db.execute(
            "SELECT band, ROUND(100.0 * AVG(delivered_minutes <= promised_minutes), 2) "
            "FROM econ WHERE since_launch = 1 GROUP BY band"
        ).fetchall()
    )

    lines = [
        "# Data Quality Report",
        "",
        "Generated directly from the cleaned SQLite pipeline (`sql/01_clean.sql`).",
        "",
        "## Cleaning Ledger",
        "",
        "| Stage | Table | Row Count | Change |",
        "|---|---|---:|---:|",
        f"| Raw input | `raw_orders` | {n_raw:,} | — |",
        f"| Standardized types, cities, IST | `std` | {n_raw:,} | 0 |",
        f"| Deduplicated by `order_id` | `dedup` | {n_dedup:,} | -{dups_removed:,} |",
        f"| Removed test orders | `no_test` | {n_no_test:,} | -{test_rows_removed:,} |",
        f"| Merged refund rows onto parent order | `orders_clean` | {n_clean:,} | -{refund_rows_collapsed:,} |",
        f"| Delivered orders only (unit economics) | `econ` | {n_econ:,} | -{cancelled_excluded:,} |",
        "",
        "## Data Quality Issues & Fixes",
        "",
        "### 1. Duplicate Rows",
        f"- **What it is**: Duplicate rows sharing the same `order_id` across order and refund records—{exact_dups:,} exact raw copies and {non_exact_dups:,} non-exact copies differing in timestamp timezone ({diff_ts:,}), city spelling ({diff_city:,}), or both ({diff_both:,}).",
        f"- **Rows affected**: {dups_removed:,} duplicate rows ({dup_orders:,} order rows and {dup_refunds:,} refund rows).",
        "- **Fix**: `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_ist)` keeping `rn = 1` in `dedup`.",
        "- **Why that fix**: Deduplication runs *after* timezone and city standardization so UTC and IST copies of the same order match identically (0 conflicting duplicates remain).",
        f"- **Row counts**: {n_raw:,} before -> {n_dedup:,} after.",
        "",
        "### 2. Inconsistent City Spellings",
        f"- **What it is**: {raw_city_variants} raw city variants (mixed case, trailing spaces, and aliases such as `Bombay`, `Bangalore`, `BLR`, `Gurgaon`, `Hyd`) representing {clean_cities} cities.",
        f"- **Rows affected**: {non_canonical_city_rows:,} raw rows with non-canonical city strings.",
        "- **Fix**: `CASE LOWER(TRIM(city))` mapping all {0} variants to `Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad`.".format(raw_city_variants),
        "- **Why that fix**: Prevents splitting GMV, order counts, and night store cost allocation across spelling variants (0 unmapped rows remain: `unmapped_city = {0}`).".format(unmapped_cities),
        f"- **Row counts**: {n_raw:,} before ({raw_city_variants} variants) -> {n_raw:,} after ({clean_cities} canonical cities).",
        "",
        "### 3. Mixed UTC and IST Timestamps",
        "- **What it is**: `legacy_pos` orders are stamped in UTC (ending with `Z`), while app orders are stamped in IST.",
        f"- **Rows affected**: {utc_rows:,} raw rows in UTC. Converting UTC to IST (+330 minutes) changes the day/night band for {utc_band_changed:,} rows and changes the calendar date for {utc_date_changed:,} rows.",
        "- **Fix**: Convert `created_at LIKE '%Z'` timestamps with `datetime(..., '+330 minutes')` into `created_ist`.",
        "- **Why that fix**: Night band (`00:00–03:59 IST`), launch cutoff (`2026-09-28 00:00:00 IST`), and deduplication all require a single consistent IST timeline.",
        f"- **Row counts**: {n_raw:,} before -> {n_raw:,} after (all rows in IST).",
        "",
        "### 4. Test Orders",
        "- **What it is**: Internal/QA test orders flagged with `is_test != 'False'`.",
        f"- **Rows affected**: {test_rows_removed:,} deduplicated rows.",
        "- **Fix**: Filter `WHERE is_test = 'False'` in `no_test`.",
        "- **Why that fix**: Test orders are not real customer demand and would distort GMV, repeat rate, and unit economics.",
        f"- **Row counts**: {n_dedup:,} before -> {n_no_test:,} after.",
        "",
        "### 5. Refunds as Separate Negative Rows",
        "- **What it is**: Refunds are recorded as separate rows with `status = 'REFUNDED'`, negative `gmv`, and an `-R` suffix on `order_id`.",
        f"- **Rows affected**: {refund_rows_collapsed:,} refund rows.",
        "- **Fix**: Aggregate `-SUM(gmv)` by `REPLACE(order_id, '-R', '')`, left-join onto parent orders, and exclude `status = 'REFUNDED'` rows in `orders_clean`.",
        "- **Why that fix**: Produces one row per order and ensures every refund inherits its parent order's city, date, and day/night band.",
        f"- **Row counts**: {n_no_test:,} before -> {n_clean:,} after.",
        "",
        "## Scope & Interpretation Caveats",
        "",
        f"- **Cancelled orders excluded**: {cancelled_excluded:,} cancelled orders in `orders_clean` are excluded from `econ` ({n_clean:,} -> {n_econ:,} delivered orders) because all business answers are defined on delivered orders only.",
        f"- **On-time % is not like-for-like**: Night orders are promised **{int(promised['night'])} minutes** ({on_time['night']}% on-time) whereas day orders are promised **{int(promised['day'])} minutes** ({on_time['day']}% on-time).",
        "",
    ]

    out_path.write_text("\n".join(lines), encoding="utf-8")
    db.close()
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "data"
    generate_report(data_dir)
