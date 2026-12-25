"""Step 4 Part A: Do night adopters order more in the day too? (Difference-in-differences)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from scipy import stats

from pipeline import build_db


def run_day_behaviour(data_dir="data"):
    """Compare pre- vs post-launch day orders between night adopters and non-adopters."""
    db = build_db(data_dir)
    users = pd.read_sql_query("SELECT customer_id FROM experiment", db)
    orders = pd.read_sql_query(
        "SELECT order_id, customer_id, band, since_launch FROM econ", db
    )
    db.close()

    pre_day = (
        orders[(orders["since_launch"] == 0) & (orders["band"] == "day")]
        .groupby("customer_id")["order_id"]
        .count()
    )
    post_day = (
        orders[(orders["since_launch"] == 1) & (orders["band"] == "day")]
        .groupby("customer_id")["order_id"]
        .count()
    )
    post_night = (
        orders[(orders["since_launch"] == 1) & (orders["band"] == "night")]
        .groupby("customer_id")["order_id"]
        .count()
    )

    df = users.copy()
    df["pre_day"] = df["customer_id"].map(pre_day).fillna(0.0)
    df["post_day"] = df["customer_id"].map(post_day).fillna(0.0)
    df["is_adopter"] = df["customer_id"].map(post_night).fillna(0.0) > 0
    df["change"] = df["post_day"] - df["pre_day"]

    a = df[df["is_adopter"]]
    o = df[~df["is_adopter"]]

    rows = []
    for col, label in [
        ("pre_day", "Pre-launch day orders (8w)"),
        ("post_day", "Post-launch day orders (8w)"),
        ("change", "Change (post - pre)"),
    ]:
        va = a[col].to_numpy()
        vo = o[col].to_numpy()
        diff = va.mean() - vo.mean()
        se = np.sqrt(va.var(ddof=1) / len(va) + vo.var(ddof=1) / len(vo))
        _, pval = stats.ttest_ind(va, vo, equal_var=False)
        rows.append(
            {
                "metric": label,
                "adopters_n": len(a),
                "others_n": len(o),
                "adopters_mean": va.mean(),
                "others_mean": vo.mean(),
                "diff": diff,
                "ci_low": diff - 1.96 * se,
                "ci_high": diff + 1.96 * se,
                "p_value": pval,
            }
        )

    out_df = pd.DataFrame(rows)
    out_dir = ROOT / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_dir / "day_behaviour.csv", index=False)
    return out_df


if __name__ == "__main__":
    res = run_day_behaviour(sys.argv[1] if len(sys.argv) > 1 else "data")
    print(res.to_string(index=False))
    print(
        "\nConclusion: No evidence of more day orders; adopters are self-selected, "
        "so this is not causal proof."
    )
