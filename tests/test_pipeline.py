"""Tests for the Zippto Night Owl SQL cleaning and metrics pipeline."""

import pathlib
import pytest

from pipeline import build_db

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
pytestmark = pytest.mark.skipif(
    not DATA_DIR.exists(), reason="data/ folder not present"
)


@pytest.fixture(scope="module")
def db():
    """Build the in-memory database once for all tests in this module."""
    conn = build_db(DATA_DIR)
    yield conn
    conn.close()


def test_cleaning_ledger_counts(db):
    expected = {
        "raw_orders": 340249,
        "dedup": 336547,
        "no_test": 335647,
        "orders_clean": 325642,
        "econ": 316981,
    }
    for table, count in expected.items():
        actual = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert actual == count


def test_duplicates_and_utc_counts(db):
    total_dups = db.execute(
        "SELECT (SELECT COUNT(*) FROM std) - (SELECT COUNT(*) FROM dedup)"
    ).fetchone()[0]
    assert total_dups == 3702

    dup_by_type = dict(
        db.execute(
            "SELECT status='REFUNDED' AS is_refund, COUNT(*) - COUNT(DISTINCT order_id) "
            "FROM std GROUP BY 1"
        ).fetchall()
    )
    assert dup_by_type[0] == 3579  # order rows
    assert dup_by_type[1] == 123   # refund rows

    utc_rows = db.execute(
        "SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z'"
    ).fetchone()[0]
    assert utc_rows == 102224


def test_net_gmv_by_city(db):
    rows = db.execute(
        "SELECT city, ROUND(SUM(gmv - refund), 2) "
        "FROM econ WHERE since_launch = 1 GROUP BY city ORDER BY 2 DESC"
    ).fetchall()
    assert rows == [
        ("Bengaluru", 32123771.74),
        ("Mumbai", 29164027.49),
        ("Gurugram", 17017372.66),
        ("Hyderabad", 16815852.52),
    ]


def test_night_share_aov_and_on_time(db):
    night_share = db.execute(
        "SELECT ROUND(100.0 * SUM(band = 'night') / COUNT(*), 2) "
        "FROM econ WHERE since_launch = 1"
    ).fetchone()[0]
    assert night_share == 16.89

    aov = dict(
        db.execute(
            "SELECT band, ROUND(AVG(gmv), 2) FROM econ WHERE since_launch = 1 GROUP BY band"
        ).fetchall()
    )
    assert aov == {"night": 475.08, "day": 575.30}

    on_time = dict(
        db.execute(
            "SELECT band, ROUND(100.0 * AVG(delivered_minutes <= promised_minutes), 2) "
            "FROM econ WHERE since_launch = 1 GROUP BY band"
        ).fetchall()
    )
    assert on_time == {"night": 80.31, "day": 66.58}


def test_margin_and_city_night_margin(db):
    cm = dict(
        db.execute(
            "SELECT band, ROUND(AVG(net_revenue - rider_cost - packaging - store_cost), 2) "
            "FROM econ WHERE since_launch = 1 GROUP BY band"
        ).fetchall()
    )
    assert cm == {"night": -21.52, "day": 97.17}

    city_night_cm = db.execute(
        "SELECT city, ROUND(AVG(net_revenue - rider_cost - packaging - store_cost), 2) "
        "FROM econ WHERE since_launch = 1 AND band = 'night' GROUP BY city ORDER BY 2"
    ).fetchall()
    assert city_night_cm == [
        ("Hyderabad", -52.14),
        ("Gurugram", -50.65),
        ("Mumbai", -9.41),
        ("Bengaluru", -1.77),
    ]


def test_repeat_refund_and_experiment(db):
    repeat_pct, night_customers = db.execute(
        "SELECT ROUND(100.0 * AVG(n >= 2), 2), COUNT(*) "
        "FROM (SELECT customer_id, COUNT(*) AS n FROM econ "
        "WHERE since_launch = 1 AND band = 'night' GROUP BY customer_id)"
    ).fetchone()
    assert repeat_pct == 85.72
    assert night_customers == 8968

    refund_rate = dict(
        db.execute(
            "SELECT band, ROUND(100.0 * SUM(refund) / SUM(gmv), 3) "
            "FROM econ WHERE since_launch = 1 GROUP BY band"
        ).fetchall()
    )
    assert refund_rate["night"] == pytest.approx(2.719, abs=0.01)
    assert refund_rate["day"] == pytest.approx(1.811, abs=0.01)

    exp_rows = {
        row[0]: (row[1], row[2])
        for row in db.execute(
            """
            WITH users AS (SELECT experiment_group AS g, COUNT(*) AS u FROM experiment GROUP BY 1),
            nights AS (SELECT experiment_group AS g, COUNT(*) AS n FROM econ
                       WHERE since_launch = 1 AND band = 'night' GROUP BY 1),
            r AS (SELECT g, u, n, 1.0 * n / u AS per_user FROM users JOIN nights USING (g))
            SELECT g, ROUND(per_user, 4),
                   ROUND(100.0 * (per_user / (SELECT per_user FROM r WHERE g = 'control') - 1), 2)
            FROM r
            """
        ).fetchall()
    }
    assert exp_rows["free_delivery"] == (0.7467, 14.85)
    assert exp_rows["control"] == (0.6501, 0.0)


def test_data_integrity_invariants(db):
    # No unmapped city
    assert db.execute("SELECT COUNT(*) FROM std WHERE city IS NULL").fetchone()[0] == 0

    # No duplicate order_id after dedup
    dup_after_dedup = db.execute(
        "SELECT COUNT(*) FROM (SELECT order_id FROM dedup GROUP BY order_id HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    assert dup_after_dedup == 0

    # No conflicting duplicates in std
    conflicts = db.execute(
        "SELECT COUNT(*) FROM (SELECT order_id FROM std GROUP BY order_id "
        "HAVING COUNT(DISTINCT created_ist) > 1 OR COUNT(DISTINCT gmv) > 1 "
        "OR COUNT(DISTINCT city) > 1 OR COUNT(DISTINCT status) > 1)"
    ).fetchone()[0]
    assert conflicts == 0

    # No test orders left
    assert db.execute("SELECT COUNT(*) FROM no_test WHERE is_test != 'False'").fetchone()[0] == 0

    # No night delivered order before launch
    pre_launch_night = db.execute(
        "SELECT COUNT(*) FROM econ WHERE since_launch = 0 AND band = 'night'"
    ).fetchone()[0]
    assert pre_launch_night == 0

    # Total allocated night store cost = 16 stores x 56 nights x 2300
    total_store_cost = db.execute("SELECT ROUND(SUM(store_cost), 2) FROM econ").fetchone()[0]
    assert total_store_cost == 16 * 56 * 2300.0
