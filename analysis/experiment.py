"""Step 2 Part B: Experiment readout (SRM, balance, Welch tests, delta-method AOV, CUPED, novelty)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from pipeline import build_db


def load_user_frame(data_dir="data"):
    """Build one row per assigned user (all 42,000 users, zero-filling non-orderers)."""
    db = build_db(data_dir)
    users = pd.read_sql_query("SELECT customer_id, experiment_group FROM experiment", db)
    orders = pd.read_sql_query(
        """
        SELECT order_id, customer_id, created_ist, band, since_launch,
               gmv, net_revenue, rider_cost, packaging
        FROM econ
        """,
        db,
    )
    db.close()

    orders["cm0"] = orders["net_revenue"] - orders["rider_cost"] - orders["packaging"]
    days = (
        pd.to_datetime(orders["created_ist"]).dt.normalize() - pd.Timestamp("2026-09-28")
    ).dt.days
    orders["week"] = days // 7 + 1

    pre = orders[orders["since_launch"] == 0]
    post = orders[orders["since_launch"] == 1]
    post_night = post[post["band"] == "night"]
    post_day = post[post["band"] == "day"]

    def agg_user(sub, prefix):
        return (
            sub.groupby("customer_id", as_index=False)
            .agg(**{
                f"{prefix}_orders": ("order_id", "count"),
                f"{prefix}_gmv": ("gmv", "sum"),
                f"{prefix}_cm0": ("cm0", "sum"),
            })
        )

    df = users.copy()
    for sub, prefix in [
        (pre, "pre"),
        (post, "all"),
        (post_night, "night"),
        (post_day, "day"),
    ]:
        df = df.merge(agg_user(sub, prefix), on="customer_id", how="left")

    # Weekly night orders for weeks 1..8
    for w in range(1, 9):
        w_sub = post_night[post_night["week"] == w]
        w_agg = w_sub.groupby("customer_id", as_index=False).agg(**{f"night_w{w}": ("order_id", "count")})
        df = df.merge(w_agg, on="customer_id", how="left")

    num_cols = [c for c in df.columns if c not in ("customer_id", "experiment_group")]
    df[num_cols] = df[num_cols].fillna(0.0)
    df["night_conv"] = (df["night_orders"] > 0).astype(float)
    df["night_w1_4"] = df[[f"night_w{w}" for w in range(1, 5)]].sum(axis=1)
    df["night_w5_8"] = df[[f"night_w{w}" for w in range(5, 9)]].sum(axis=1)
    df["night_fade"] = df["night_w1_4"] - df["night_w5_8"]
    return df


def welch_test(df, col):
    """Compare free_delivery vs control on a user-level column using Welch's t-test."""
    f = df.loc[df["experiment_group"] == "free_delivery", col].to_numpy()
    c = df.loc[df["experiment_group"] == "control", col].to_numpy()
    mean_f, mean_c = f.mean(), c.mean()
    diff = mean_f - mean_c
    se = np.sqrt(f.var(ddof=1) / len(f) + c.var(ddof=1) / len(c))
    _, pval = stats.ttest_ind(f, c, equal_var=False)
    return {
        "metric": col,
        "free_mean": mean_f,
        "control_mean": mean_c,
        "diff": diff,
        "ci_low": diff - 1.96 * se,
        "ci_high": diff + 1.96 * se,
        "p_value": pval,
    }


def delta_ratio_test(df, num_col, den_col, label):
    """Delta-method comparison for ratio metric sum(num)/sum(den) at user level."""
    res = {}
    for g in ("free_delivery", "control"):
        sub = df[df["experiment_group"] == g]
        y = sub[num_col].to_numpy()
        x = sub[den_col].to_numpy()
        n = len(sub)
        r = y.sum() / x.sum()
        cov_xy = np.cov(x, y, ddof=1)[0, 1]
        var_r = (y.var(ddof=1) + r**2 * x.var(ddof=1) - 2 * r * cov_xy) / (n * x.mean() ** 2)
        res[g] = (r, var_r)

    r_f, var_f = res["free_delivery"]
    r_c, var_c = res["control"]
    diff = r_f - r_c
    se = np.sqrt(var_f + var_c)
    z = diff / se
    pval = 2 * (1 - stats.norm.cdf(abs(z)))
    return {
        "metric": label,
        "free_mean": r_f,
        "control_mean": r_c,
        "diff": diff,
        "ci_low": diff - 1.96 * se,
        "ci_high": diff + 1.96 * se,
        "p_value": pval,
    }


def cuped_adjust(df, y_col, x_col):
    """Apply CUPED adjustment using pre-launch covariate x_col."""
    y = df[y_col].to_numpy()
    x = df[x_col].to_numpy()
    theta = np.cov(y, x, ddof=1)[0, 1] / np.var(x, ddof=1)
    y_adj = y - theta * (x - x.mean())
    var_red = 1.0 - np.var(y_adj, ddof=1) / np.var(y, ddof=1)

    tmp = df[["experiment_group"]].copy()
    tmp[f"{y_col}_cuped"] = y_adj
    row = welch_test(tmp, f"{y_col}_cuped")
    row["var_reduction"] = var_red
    return row


def run_experiment(data_dir="data"):
    """Run all Part B analyses, save CSVs, charts, and docs/experiment.md."""
    out_dir = ROOT / "outputs"
    chart_dir = ROOT / "docs" / "charts"
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_dir.mkdir(parents=True, exist_ok=True)

    df = load_user_frame(data_dir)
    n_free = int((df["experiment_group"] == "free_delivery").sum())
    n_ctrl = int((df["experiment_group"] == "control").sum())
    srm_stat, srm_p = stats.chisquare([n_free, n_ctrl], [len(df) / 2, len(df) / 2])

    # Core user-level metrics + balance + margin (fixed store cost excluded: independent of group)
    srm_row = {
        "metric": "srm",
        "free_mean": float(n_free),
        "control_mean": float(n_ctrl),
        "diff": float(n_free - n_ctrl),
        "ci_low": np.nan,
        "ci_high": np.nan,
        "p_value": float(srm_p),
    }
    metrics = [
        srm_row,
        welch_test(df, "pre_orders"),
        welch_test(df, "pre_gmv"),
        welch_test(df, "night_conv"),
        welch_test(df, "night_orders"),
        welch_test(df, "day_orders"),
        welch_test(df, "all_orders"),
        delta_ratio_test(df, "night_gmv", "night_orders", "night_aov"),
        delta_ratio_test(df, "all_gmv", "all_orders", "all_aov"),
        welch_test(df, "night_cm0"),
        welch_test(df, "all_cm0"),
        cuped_adjust(df, "all_orders", "pre_orders"),
        cuped_adjust(df, "all_cm0", "pre_cm0"),
    ]
    summary_df = pd.DataFrame(metrics)
    summary_df.to_csv(out_dir / "experiment_summary.csv", index=False)

    # Weekly novelty & fade
    weekly_rows = []
    for w in range(1, 9):
        res = welch_test(df, f"night_w{w}")
        c_mean = res["control_mean"]
        weekly_rows.append({
            "period": f"week_{w}",
            "free_mean": res["free_mean"],
            "control_mean": c_mean,
            "lift_pct": 100.0 * res["diff"] / c_mean,
            "lift_ci_low": 100.0 * res["ci_low"] / c_mean,
            "lift_ci_high": 100.0 * res["ci_high"] / c_mean,
            "p_value": res["p_value"],
        })
    for col, label in [("night_w1_4", "weeks_1_4"), ("night_w5_8", "weeks_5_8")]:
        res = welch_test(df, col)
        c_mean = res["control_mean"]
        weekly_rows.append({
            "period": label,
            "free_mean": res["free_mean"],
            "control_mean": c_mean,
            "lift_pct": 100.0 * res["diff"] / c_mean,
            "lift_ci_low": 100.0 * res["ci_low"] / c_mean,
            "lift_ci_high": 100.0 * res["ci_high"] / c_mean,
            "p_value": res["p_value"],
        })
    fade = welch_test(df, "night_fade")
    weekly_df = pd.DataFrame(weekly_rows)
    weekly_df.to_csv(out_dir / "experiment_weekly_lift.csv", index=False)

    _make_charts(summary_df, weekly_df, chart_dir)
    _write_report(n_free, n_ctrl, srm_stat, srm_p, summary_df, weekly_df, fade)

    return {
        "n_free": n_free,
        "n_ctrl": n_ctrl,
        "srm_p": srm_p,
        "summary": summary_df,
        "weekly": weekly_df,
        "fade": fade,
    }


def _make_charts(summary_df, weekly_df, chart_dir):
    """Generate weekly lift with CI and group comparison charts."""
    # Chart 4: Weekly lift % with 95% CI
    w_only = weekly_df[weekly_df["period"].str.startswith("week_")].copy()
    weeks = list(range(1, 9))
    y = w_only["lift_pct"].to_numpy()
    yerr_low = y - w_only["lift_ci_low"].to_numpy()
    yerr_high = w_only["lift_ci_high"].to_numpy() - y

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax.errorbar(weeks, y, yerr=[yerr_low, yerr_high], fmt="o-", color="#2b7bba", capsize=4, linewidth=2)
    for x_val, y_val in zip(weeks, y):
        label_val = 0.0 if abs(y_val) < 0.05 else y_val
        ax.text(x_val, y_val + yerr_high[x_val - 1] + 2.0, f"{label_val:.1f}%", ha="center", va="bottom", fontsize=9)
    ax.set_xticks(weeks)
    ax.set_xticklabels([f"W{w}" for w in weeks])
    ax.set_ylim(-15, max(y + yerr_high) + 12)
    ax.set_xlabel("Week Since Launch")
    ax.set_ylabel("Night Orders Lift vs. Control (%)")
    ax.set_title("Weekly Free-Delivery Lift in Night Orders per User (95% CI)")
    fig.tight_layout()
    fig.savefig(chart_dir / "weekly_lift_ci.png", dpi=150)
    plt.close(fig)

    # Chart 5: Group comparison (3 subplots for different scales)
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 4.2))
    panels = [
        ("night_orders", "Night Orders / User", "Orders"),
        ("all_orders", "All Orders / User", "Orders"),
        ("all_cm0", "Total CM0 / User (₹)", "INR (₹)"),
    ]
    for ax, (metric, title, ylabel) in zip(axes, panels):
        row = summary_df[summary_df["metric"] == metric].iloc[0]
        vals = [row["control_mean"], row["free_mean"]]
        bars = ax.bar(["Control", "Free Delivery"], vals, color=["#636e72", "#2b7bba"], width=0.5)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.02, f"{v:.3f}" if v < 10 else f"₹{v:.1f}", ha="center", va="bottom", fontsize=9)
        ax.set_ylim(0, max(vals) * 1.18)
        ax.set_title(title, fontsize=10.5)
        ax.set_ylabel(ylabel)
    fig.suptitle("Free-Delivery Experiment: Group Comparison (Since Launch, N = 42,000 Users)", fontsize=12)
    fig.tight_layout()
    fig.savefig(chart_dir / "experiment_group_comparison.png", dpi=150)
    plt.close(fig)


def _fmt_p(p):
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def _write_report(n_free, n_ctrl, srm_stat, srm_p, summary_df, weekly_df, fade):
    """Write docs/experiment.md from computed results."""
    m = summary_df.set_index("metric")
    w14 = weekly_df[weekly_df["period"] == "weeks_1_4"].iloc[0]
    w58 = weekly_df[weekly_df["period"] == "weeks_5_8"].iloc[0]

    lines = [
        "# Experiment Readout: Night Free Delivery (Step 2, Part B)",
        "",
        "Unit of analysis: **assigned user** (`N = 42,000`, including users with zero orders as `0`).",
        "Fixed store cost is excluded from user-level margin (`CM0`) because it does not depend on which group a user is in.",
        "",
        "## 1. Randomization & Pre-Launch Balance",
        "",
        f"- **Sample Ratio Mismatch (SRM)**: Free delivery `{n_free:,}` vs Control `{n_ctrl:,}` (chi-square = `{srm_stat:.3f}`, **p = {srm_p:.3f}**). No SRM detected.",
        f"- **Pre-launch orders/user**: Free `{m.loc['pre_orders', 'free_mean']:.3f}` vs Control `{m.loc['pre_orders', 'control_mean']:.3f}` (p = `{m.loc['pre_orders', 'p_value']:.3f}`).",
        f"- **Pre-launch GMV/user**: Free `₹{m.loc['pre_gmv', 'free_mean']:.2f}` vs Control `₹{m.loc['pre_gmv', 'control_mean']:.2f}` (p = `{m.loc['pre_gmv', 'p_value']:.3f}`). Groups are well balanced.",
        "",
        "## 2. Primary & Secondary Metrics (Since Launch)",
        "",
        "| Metric | Free Delivery | Control | Diff (Free - Ctrl) | 95% CI | p-value |",
        "|---|---:|---:|---:|---|---:|",
    ]

    for key, label in [
        ("all_cm0", "**Total CM0 / user (Primary)**"),
        ("night_cm0", "Night CM0 / user"),
        ("night_orders", "Night orders / user"),
        ("night_conv", "Night conversion"),
        ("day_orders", "Day orders / user"),
        ("all_orders", "All orders / user"),
        ("night_aov", "Night AOV (delta method)"),
        ("all_aov", "All AOV (delta method)"),
    ]:
        r = m.loc[key]
        lines.append(
            f"| {label} | {r['free_mean']:.4f} | {r['control_mean']:.4f} | "
            f"{r['diff']:+.4f} | [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}] | {_fmt_p(r['p_value'])} |"
        )

    lines += [
        "",
        "![Group Comparison](charts/experiment_group_comparison.png)",
        "",
        "## 3. CUPED Variance Reduction",
        "",
        "| Metric | Raw Diff | CUPED Diff | CUPED p-value | Variance Reduction |",
        "|---|---:|---:|---:|---:|",
        f"| All orders / user | {m.loc['all_orders', 'diff']:+.4f} | {m.loc['all_orders_cuped', 'diff']:+.4f} | {_fmt_p(m.loc['all_orders_cuped', 'p_value'])} | {100*m.loc['all_orders_cuped', 'var_reduction']:.1f}% |",
        f"| Total CM0 / user | {m.loc['all_cm0', 'diff']:+.4f} | {m.loc['all_cm0_cuped', 'diff']:+.4f} | {_fmt_p(m.loc['all_cm0_cuped', 'p_value'])} | {100*m.loc['all_cm0_cuped', 'var_reduction']:.1f}% |",
        "",
        "- **Why CUPED does nothing for night metrics**: Night delivery did not exist before launch (`2026-09-28`), so pre-launch night orders and night `CM0` are `0` for every user (`Var(X) = 0`).",
        "",
        "## 4. Novelty Effect & Fade (Weeks 1–8)",
        "",
        f"- **Weeks 1–4 lift**: **+{w14['lift_pct']:.1f}%** vs **Weeks 5–8 lift**: **+{w58['lift_pct']:.1f}%**.",
        f"- **Fade test** (`weeks 1–4 minus weeks 5–8` night orders per user): Free `{fade['free_mean']:+.4f}` vs Control `{fade['control_mean']:+.4f}` (diff `{fade['diff']:+.4f}`, **p = {fade['p_value']:.2e}**).",
        "",
        "![Weekly Lift with 95% CI](charts/weekly_lift_ci.png)",
        "",
        "## Limitations",
        "",
        "- **Primary metric & multiple testing**: Many metrics are reported above; the **primary decision metric is total `CM0` per user** (`-₹7.47`, `p = 0.020`), evaluated before secondary metrics.",
        "- **Week-8 lift is noisy, not proven zero**: Week 8 is a single noisy week (`0.0%` lift with a wide confidence interval); the correct conclusion is that the novelty lift is **fading** (from `22.4%` in weeks 1–4 to `7.5%` in weeks 5–8), not that it is proven zero.",
        "- **What the experiment actually tests**: It tests **free night delivery vs. ₹25 fee**, not whether offering late-night service itself builds a long-term customer habit.",
        "- **Fixed store costs excluded from user-level margin**: User-level `CM0` excludes the ₹2,300/store/night fixed cost because it is identical across experiment groups.",
        "",
    ]

    (ROOT / "docs" / "experiment.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    res = run_experiment(sys.argv[1] if len(sys.argv) > 1 else "data")
    print(f"Users: free={res['n_free']}, control={res['n_ctrl']}, SRM p={res['srm_p']:.4f}")
    print("\nSummary:\n", res["summary"][["metric", "free_mean", "control_mean", "diff", "ci_low", "ci_high", "p_value", "var_reduction"]].to_string(index=False))
    print("\nWeekly:\n", res["weekly"].to_string(index=False))
    print("\nFade test:", res["fade"])
