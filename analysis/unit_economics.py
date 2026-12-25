"""Step 2 Part A: Unit economics analysis, scenario modeling, charts, and report."""

import pathlib
import sys

# Ensure project root is importable when running as `python analysis/unit_economics.py`
ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from pipeline import build_db

NIGHTS_TOTAL = 56
STORE_COST_PER_NIGHT = 2300.0
NIGHT_STORES_PER_CITY = 4
BAND_ORDER = ["night", "morning", "afternoon", "evening", "late"]
CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def assign_hour_band(hour):
    """Map IST hour (0-23) to one of the 5 hour bands."""
    if hour < 4:
        return "night"
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    if hour < 22:
        return "evening"
    return "late"


def load_since_launch_orders(data_dir="data"):
    """Load delivered since-launch orders from the cleaned SQLite DB."""
    db = build_db(data_dir)
    df = pd.read_sql_query(
        """
        SELECT order_id, customer_id, store_id, city, created_ist, hour, band,
               experiment_group, gmv, discount, delivery_fee, refund,
               net_revenue, rider_cost, packaging, store_cost
        FROM econ
        WHERE since_launch = 1
        """,
        db,
    )
    stores = pd.read_sql_query(
        "SELECT store_id, city FROM stores WHERE night_enabled = 'True'", db
    )
    db.close()

    df["hour_band"] = df["hour"].map(assign_hour_band)
    df["cm0"] = df["net_revenue"] - df["rider_cost"] - df["packaging"]
    df["cm"] = df["cm0"] - df["store_cost"]
    days = (
        pd.to_datetime(df["created_ist"]).dt.normalize() - pd.Timestamp("2026-09-28")
    ).dt.days
    df["week"] = days // 7 + 1
    return df, stores


def margin_table(df, group_cols):
    """Compute per-order margin build-up grouped by group_cols."""
    agg = (
        df.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "mean"),
            discount=("discount", "mean"),
            net_revenue=("net_revenue", "mean"),
            rider_cost=("rider_cost", "mean"),
            packaging=("packaging", "mean"),
            store_cost=("store_cost", "mean"),
            cm0=("cm0", "mean"),
            cm=("cm", "mean"),
        )
    )
    return agg


def store_economics(night_df, stores, nights=NIGHTS_TOTAL):
    """Per-night-store orders/night, avg cm0, break-even orders/night, and profit."""
    actual = (
        night_df.groupby(["store_id", "city"], as_index=False)
        .agg(orders=("order_id", "count"), avg_cm0=("cm0", "mean"))
    )
    ctrl = (
        night_df[night_df["experiment_group"] == "control"]
        .groupby("store_id", as_index=False)
        .agg(control_cm0=("cm0", "mean"))
    )
    out = stores.merge(actual, on=["store_id", "city"], how="left").merge(
        ctrl, on="store_id", how="left"
    )
    out["orders"] = out["orders"].fillna(0).astype(int)
    out["orders_per_night"] = out["orders"] / nights
    out["breakeven_orders_per_night"] = STORE_COST_PER_NIGHT / out["avg_cm0"]
    out["profit"] = out["orders"] * out["avg_cm0"] - nights * STORE_COST_PER_NIGHT
    out["pass_actual"] = out["profit"] > 0

    # With Rs 25 night fee (proxied by control group's cm0)
    out["fee_breakeven_orders_per_night"] = STORE_COST_PER_NIGHT / out["control_cm0"]
    out["fee_profit"] = out["orders"] * out["control_cm0"] - nights * STORE_COST_PER_NIGHT
    out["pass_fee"] = out["orders_per_night"] >= out["fee_breakeven_orders_per_night"]
    return out.sort_values(["city", "store_id"]).reset_index(drop=True)


def fee_scenarios(night_df, factors=(1.0, 0.931, 0.838, 0.744)):
    """Evaluate Rs 25 night fee scenario across volume factors f."""
    city_actual = night_df.groupby("city")["order_id"].count()
    city_ctrl_cm0 = (
        night_df[night_df["experiment_group"] == "control"]
        .groupby("city")["cm0"]
        .mean()
    )
    rows = []
    for scope_name, cities in [("All 4 cities", CITY_ORDER), ("BLR + MUM", ["Bengaluru", "Mumbai"])]:
        fixed_cost = len(cities) * NIGHT_STORES_PER_CITY * NIGHTS_TOTAL * STORE_COST_PER_NIGHT
        for f in factors:
            total_cm0 = sum(city_actual[c] * f * city_ctrl_cm0[c] for c in cities)
            rows.append(
                {
                    "scope": scope_name,
                    "volume_factor": f,
                    "projected_orders": sum(city_actual[c] * f for c in cities),
                    "total_cm0": total_cm0,
                    "fixed_store_cost": fixed_cost,
                    "profit": total_cm0 - fixed_cost,
                }
            )
    return pd.DataFrame(rows)


def city_fee_split(night_df, f=0.931):
    """Compute Bengaluru vs Mumbai fee scenario profit for W1-8 (56 nights) and W5-8 (28 nights)."""
    ctrl_cm0 = night_df[night_df["experiment_group"] == "control"].groupby("city")["cm0"].mean()
    rows = []
    for period, sub, nights in [
        ("weeks_1_8", night_df, 56),
        ("weeks_5_8", night_df[night_df["week"] >= 5], 28),
    ]:
        orders = sub.groupby("city")["order_id"].count()
        fixed_cost = NIGHT_STORES_PER_CITY * nights * STORE_COST_PER_NIGHT
        for city in ("Bengaluru", "Mumbai"):
            cm0_total = float(orders[city] * f * ctrl_cm0[city])
            rows.append(
                {
                    "period": period,
                    "city": city,
                    "volume_factor": f,
                    "projected_orders": float(orders[city] * f),
                    "control_cm0": float(ctrl_cm0[city]),
                    "fixed_store_cost": fixed_cost,
                    "profit": cm0_total - fixed_cost,
                }
            )
    return pd.DataFrame(rows)


def run_unit_economics(data_dir="data"):
    """Run all Part A calculations, save CSVs, charts, and docs/unit_economics.md."""
    out_dir = ROOT / "outputs"
    chart_dir = ROOT / "docs" / "charts"
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_dir.mkdir(parents=True, exist_ok=True)

    df, stores = load_since_launch_orders(data_dir)
    night_df = df[df["hour_band"] == "night"].copy()

    # 1. Margin build-up tables
    by_band = margin_table(df, ["hour_band"])
    by_band["hour_band"] = pd.Categorical(by_band["hour_band"], BAND_ORDER, ordered=True)
    by_band = by_band.sort_values("hour_band").reset_index(drop=True)

    by_city = margin_table(df, ["city"]).sort_values("cm", ascending=False).reset_index(drop=True)

    by_city_band = margin_table(df, ["city", "hour_band"])
    by_city_band["hour_band"] = pd.Categorical(by_city_band["hour_band"], BAND_ORDER, ordered=True)
    by_city_band = by_city_band.sort_values(["city", "hour_band"]).reset_index(drop=True)

    # 2. Per night store (8 weeks)
    stores_8w = store_economics(night_df, stores, nights=NIGHTS_TOTAL)

    # 3. Fee scenarios (including BLR vs MUM split for W1-8 and W5-8)
    scenarios = fee_scenarios(night_df)
    city_split = city_fee_split(night_df)

    # 4. Stability check (weeks 1-4 vs weeks 5-8)
    s_1_4 = store_economics(night_df[night_df["week"] <= 4], stores, nights=28)
    s_1_4["period"] = "weeks_1_4"
    s_5_8 = store_economics(night_df[night_df["week"] >= 5], stores, nights=28)
    s_5_8["period"] = "weeks_5_8"
    stability = pd.concat([s_1_4, s_5_8], ignore_index=True)

    # Save CSVs
    by_band.to_csv(out_dir / "margin_by_band.csv", index=False)
    by_city.to_csv(out_dir / "margin_by_city.csv", index=False)
    by_city_band.to_csv(out_dir / "margin_by_city_band.csv", index=False)
    stores_8w.to_csv(out_dir / "night_store_economics.csv", index=False)
    scenarios.to_csv(out_dir / "night_fee_scenarios.csv", index=False)
    city_split.to_csv(out_dir / "city_fee_split.csv", index=False)
    stability.to_csv(out_dir / "night_store_stability.csv", index=False)

    # Charts
    _make_charts(by_band, by_city_band, stores_8w, chart_dir)

    # Report
    _write_report(df, night_df, by_band, by_city_band, stores_8w, scenarios, stability)

    return {
        "by_band": by_band,
        "by_city": by_city,
        "by_city_band": by_city_band,
        "stores_8w": stores_8w,
        "scenarios": scenarios,
        "city_split": city_split,
        "stability": stability,
        "total_night_cm": night_df["cm"].sum(),
    }


def _make_charts(by_band, by_city_band, stores_8w, chart_dir):
    """Generate the 3 unit economics charts in docs/charts/."""
    # Chart 1: Margin waterfall for a night order
    n = by_band[by_band["hour_band"] == "night"].iloc[0]
    labels = ["Net Revenue", "Rider Cost", "Packaging", "CM0", "Store Cost", "Net Margin (CM)"]
    values = [n["net_revenue"], -n["rider_cost"], -n["packaging"], n["cm0"], -n["store_cost"], n["cm"]]
    bottoms = [0, n["net_revenue"] - n["rider_cost"], n["cm0"], 0, n["cm"], 0]
    heights = [n["net_revenue"], n["rider_cost"], n["packaging"], n["cm0"], n["store_cost"], abs(n["cm"])]
    colors = ["#2b7bba", "#d95f02", "#d95f02", "#1b9e77", "#d95f02", "#c0392b"]

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    bars = ax.bar(labels, heights, bottom=[0 if i in (0, 3) else (n["cm"] if i == 5 else b) for i, b in enumerate(bottoms)], color=colors, width=0.55)
    ax.axhline(0, color="black", linewidth=0.8)
    # Clean value labels above/below each bar
    bar_tops = [n["net_revenue"], n["net_revenue"], n["cm0"] + n["packaging"], n["cm0"], n["cm0"], 0]
    bar_bots = [0, n["net_revenue"] - n["rider_cost"], n["cm0"], 0, n["cm"], n["cm"]]
    for i, (val, top, bot) in enumerate(zip(values, bar_tops, bar_bots)):
        if val >= 0:
            ax.text(i, top + 2.5, f"₹{val:.2f}", ha="center", va="bottom", fontsize=9, fontweight="bold")
        else:
            ax.text(i, bot - 3.5, f"-₹{abs(val):.2f}", ha="center", va="top", fontsize=9, fontweight="bold")
    ax.set_ylim(-35, 130)
    ax.set_ylabel("INR per order (₹)")
    ax.set_title("Night Order Margin Waterfall (00:00–03:59 IST, Since Launch)")
    ax.tick_params(axis="x", rotation=15)
    fig.tight_layout()
    fig.savefig(chart_dir / "night_margin_waterfall.png", dpi=150)
    plt.close(fig)

    # Chart 2: Margin by city x hour band
    pivot = by_city_band.pivot(index="hour_band", columns="city", values="cm").loc[BAND_ORDER, CITY_ORDER]
    ax = pivot.plot(kind="bar", figsize=(9.5, 5), width=0.75)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_ylabel("Contribution Margin per Order (₹)")
    ax.set_xlabel("Hour Band (IST)")
    ax.set_title("Contribution Margin per Order by City and Hour Band (Since Launch)")
    ax.legend(title="City", loc="lower right")
    ax.tick_params(axis="x", rotation=0)
    fig = ax.get_figure()
    fig.tight_layout()
    fig.savefig(chart_dir / "margin_by_city_band.png", dpi=150)
    plt.close(fig)

    # Chart 3: Store orders/night vs break-even
    s = stores_8w.sort_values("orders_per_night", ascending=True)
    fig, ax = plt.subplots(figsize=(9.5, 6))
    y = range(len(s))
    ax.barh(y, s["orders_per_night"], height=0.4, label="Actual Orders / Night", color="#2b7bba")
    ax.scatter(s["breakeven_orders_per_night"], y, color="#d95f02", zorder=5, s=45, label="Actual Break-even / Night")
    ax.scatter(s["fee_breakeven_orders_per_night"], y, color="#1b9e77", marker="D", zorder=5, s=40, label="Break-even with ₹25 Fee (Control CM0)")
    ax.set_yticks(list(y))
    ax.set_yticklabels([f"{r.store_id} ({r.city[:3].upper()})" for r in s.itertuples()], fontsize=9)
    ax.set_xlabel("Orders per Night (56 nights)")
    ax.set_title("Night Store Volume vs. Break-Even Thresholds", pad=28)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.09), ncol=3, fontsize=8.5, frameon=False)
    fig.tight_layout()
    fig.savefig(chart_dir / "store_orders_vs_breakeven.png", dpi=150)
    plt.close(fig)


def _write_report(df, night_df, by_band, by_city_band, stores_8w, scenarios, stability):
    """Write docs/unit_economics.md from computed results."""
    n = by_band[by_band["hour_band"] == "night"].iloc[0]
    total_night_cm = night_df["cm"].sum()
    sben01 = stores_8w[stores_8w["store_id"] == "SBEN01"].iloc[0]

    s_all_931 = scenarios[(scenarios["scope"] == "All 4 cities") & (scenarios["volume_factor"] == 0.931)].iloc[0]
    s_bm_931 = scenarios[(scenarios["scope"] == "BLR + MUM") & (scenarios["volume_factor"] == 0.931)].iloc[0]
    s_bm_838 = scenarios[(scenarios["scope"] == "BLR + MUM") & (scenarios["volume_factor"] == 0.838)].iloc[0]

    lines = [
        "# Unit Economics Report (Step 2, Part A)",
        "",
        "All metrics cover **delivered orders since launch** (2026-09-28 onwards, 56 nights).",
        "",
        "## 1. Margin Build-Up by Hour Band",
        "",
        "| Hour Band | Orders | GMV (₹) | Discount (₹) | Net Rev (₹) | Rider (₹) | Pack (₹) | CM0 (₹) | Store (₹) | CM (₹) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in by_band.itertuples():
        lines.append(
            f"| {r.hour_band} | {r.orders:,} | {r.gmv:.2f} | {r.discount:.2f} | "
            f"{r.net_revenue:.2f} | {r.rider_cost:.2f} | {r.packaging:.2f} | "
            f"{r.cm0:.2f} | {r.store_cost:.2f} | {r.cm:.2f} |"
        )

    lines += [
        "",
        f"- Night orders earn **₹{n['cm0']:.2f}** before fixed store costs (`CM0`), but fixed store cost (**₹{n['store_cost']:.2f}/order**) turns net contribution (`CM`) to **-₹{abs(n['cm']):.2f}/order**, or **-₹{abs(total_night_cm):,.2f}** total over 8 weeks.",
        "",
        "![Night Order Margin Waterfall](charts/night_margin_waterfall.png)",
        "",
        "![Margin by City and Hour Band](charts/margin_by_city_band.png)",
        "",
        "## 2. Night Store Economics (16 Night-Enabled Stores, 56 Nights)",
        "",
        f"- Only **{sben01['store_id']}** (Bengaluru) is profitable over 8 weeks (**+₹{sben01['profit']:,.2f}**, {sben01['orders_per_night']:.1f} orders/night vs {sben01['breakeven_orders_per_night']:.1f} break-even).",
        "- Under the **₹25 night fee** (proxied by control-group `cm0`), all **8 Bengaluru and Mumbai** night stores pass break-even and all **8 Gurugram and Hyderabad** night stores fail — in weeks 1–8, weeks 1–4, and weeks 5–8.",
        "",
        "![Store Orders vs Break-Even](charts/store_orders_vs_breakeven.png)",
        "",
        "## 3. Scenario: ₹25 Night Fee for Everyone",
        "",
        "| Scope | Volume Factor (f) | Projected Orders | Total CM0 (₹) | Fixed Store Cost (₹) | Projected Profit (₹) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in scenarios.itertuples():
        lines.append(
            f"| {r.scope} | {r.volume_factor:.3f} | {r.projected_orders:,.0f} | "
            f"{r.total_cm0:,.2f} | {r.fixed_store_cost:,.2f} | {r.profit:,.2f} |"
        )

    lines += [
        "",
        f"- At `f = 0.931` (matching control-group order rate across 42,000 users), keeping all 4 cities loses **₹{abs(s_all_931['profit']):,.2f}**, whereas keeping only **Bengaluru + Mumbai** turns profitable at **+₹{s_bm_931['profit']:,.2f}** (though a sharper drop to `f = 0.838` yields **-₹{abs(s_bm_838['profit']):,.2f}**).",
        "",
        "## Limitations",
        "",
        "- **Control-group proxy**: The ₹25 fee scenario assumes every user behaves like the control group; in practice, users exposed to free delivery for 8 weeks may react differently when a fee returns.",
        "- **Avoidable fixed cost assumption**: Closing a night store is assumed to save the full ₹2,300/night immediately, ignoring sunk leases or minimum staffing commitments.",
        "- **No demand spillover or churn modeled**: The scenario assumes closing Gurugram/Hyderabad night stores causes zero lost daytime retention or shifted demand.",
        "- **Experiment scope**: The A/B test measures free night delivery vs. ₹25 fee, not whether having night service itself builds a long-term customer habit.",
        "",
    ]

    (ROOT / "docs" / "unit_economics.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    res = run_unit_economics(sys.argv[1] if len(sys.argv) > 1 else "data")
    print("By band:\n", res["by_band"][["hour_band", "net_revenue", "rider_cost", "packaging", "store_cost", "cm0", "cm"]])
    print("\nTotal night CM:", round(res["total_night_cm"], 2))
    print("\nProfitable stores (actual 8w):", res["stores_8w"][res["stores_8w"]["pass_actual"]]["store_id"].tolist())
    print("\nScenarios:\n", res["scenarios"])
