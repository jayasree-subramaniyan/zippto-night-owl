"""Pure pandas metric functions for the Zippto Night Owl dashboard."""

import pathlib
import pandas as pd

BAND_ORDER = ["night", "morning", "afternoon", "evening", "late"]
CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
LAUNCH_START = pd.Timestamp("2026-08-03")


def fmt_inr(val, decimals=2):
    """Format INR with Rs symbol, lakh (L) >= 1 lakh, and configurable decimals."""
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 100_000:
        return f"{sign}₹{av / 100_000:,.2f} L"
    return f"{sign}₹{av:,.{decimals}f}"


def fmt_p(p):
    """Format p-values, showing tiny values below 0.0001 as '<0.0001'."""
    if pd.isna(p):
        return "—"
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def load_decision_outputs(outputs_dir="outputs"):
    """Load summary tables needed by the Home page."""
    base = pathlib.Path(outputs_dir)
    return {
        "by_band": pd.read_csv(base / "margin_by_band.csv").set_index("hour_band"),
        "stores": pd.read_csv(base / "night_store_economics.csv"),
        "city_split": pd.read_csv(base / "city_fee_split.csv").set_index(["period", "city"]),
        "day_beh": pd.read_csv(base / "day_behaviour.csv"),
    }


def breakeven_explorer(df_all, store_cost_per_night=2300.0):
    """Compute 8-week profit curves (50%-110% retention) and break-even retention % by city at Rs 25 fee."""
    night_post = df_all[(df_all["since_launch"] == 1) & (df_all["band"] == "night")]
    city_orders = night_post.groupby("city")["order_id"].count()
    city_ctrl_cm0 = (
        night_post[night_post["experiment_group"] == "control"]
        .groupby("city")["cm0"]
        .mean()
    )
    fixed_cost = 4 * 56 * store_cost_per_night
    retentions = list(range(50, 115, 5))
    curve_rows = []
    be_rows = []
    for city in CITY_ORDER:
        max_cm0 = float(city_orders[city] * city_ctrl_cm0[city])
        be_pct = 100.0 * fixed_cost / max_cm0
        be_rows.append({"city": city, "breakeven_retention_pct": be_pct})
        for r in retentions:
            curve_rows.append({
                "city": city,
                "retention_pct": r,
                "profit": max_cm0 * (r / 100.0) - fixed_cost,
            })
    return pd.DataFrame(curve_rows), pd.DataFrame(be_rows).set_index("city")


def data_period_text(df):
    """Compute min and max dates from the orders DataFrame."""
    d_min = df["date"].min()
    d_max = df["date"].max()
    n_weeks = int(df["week"].nunique())
    return f"{d_min} to {d_max} ({n_weeks} weeks)"


def forecast_city_summary(fc_28d, df_all, retention_pct=93.1):
    """Compare full-demand and retained-demand forecast orders/store/night vs fee break-even."""
    be_map = fee_breakeven_by_city(df_all)
    fc = fc_28d.groupby("city", as_index=False).agg(
        full_orders_per_day=("forecast_orders", "mean"),
        full_per_store=("per_store_per_night", "mean"),
    )
    fc["retained_per_store"] = fc["full_per_store"] * (retention_pct / 100.0)
    fc["fee_breakeven"] = fc["city"].map(be_map)
    fc["full_status"] = fc.apply(lambda r: "Pass" if r["full_per_store"] >= r["fee_breakeven"] else "Fail", axis=1)
    fc["retained_status"] = fc.apply(lambda r: "Pass" if r["retained_per_store"] >= r["fee_breakeven"] else "Fail", axis=1)
    return fc


def fmt_p(p):
    """Format p-values, showing tiny values below 0.0001 as '<0.0001'."""
    if pd.isna(p):
        return "—"
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"


def load_decision_outputs(outputs_dir="outputs"):
    """Load summary tables needed by the Decision tab."""
    base = pathlib.Path(outputs_dir)
    return {
        "by_band": pd.read_csv(base / "margin_by_band.csv").set_index("hour_band"),
        "stores": pd.read_csv(base / "night_store_economics.csv"),
        "city_split": pd.read_csv(base / "city_fee_split.csv").set_index(["period", "city"]),
        "day_beh": pd.read_csv(base / "day_behaviour.csv"),
    }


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


def week_label_for(week_num):
    """Format week number (1..16) with its Monday start date."""
    start = LAUNCH_START + pd.Timedelta(days=int(week_num - 1) * 7)
    return f"W{int(week_num)} ({start.strftime('%Y-%m-%d')})"


def load_orders(app_data_dir="app_data"):
    """Load delivered orders from app_data/orders.csv.gz and add derived columns."""
    path = pathlib.Path(app_data_dir) / "orders.csv.gz"
    df = pd.read_csv(path)
    df["hour_band"] = df["hour"].map(assign_hour_band)
    df["date"] = df["created_ist"].str.slice(0, 10)
    days = (pd.to_datetime(df["date"]) - LAUNCH_START).dt.days
    df["week"] = (days // 7 + 1).astype(int)
    df["week_label"] = df["week"].map(week_label_for)
    df["net_gmv"] = df["gmv"] - df["refund"]
    df["cm0"] = df["net_revenue"] - df["rider_cost"] - df["packaging"]
    df["cm"] = df["cm0"] - df["store_cost"]
    df["on_time"] = df["delivered_minutes"] <= df["promised_minutes"]
    return df


def load_stores(app_data_dir="app_data"):
    """Load stores dimension from app_data/stores.csv."""
    return pd.read_csv(pathlib.Path(app_data_dir) / "stores.csv")


def load_experiment_outputs(outputs_dir="outputs"):
    """Load pre-computed experiment summary and weekly lift tables from outputs/."""
    base = pathlib.Path(outputs_dir)
    summary = pd.read_csv(base / "experiment_summary.csv")
    weekly = pd.read_csv(base / "experiment_weekly_lift.csv")
    return summary, weekly


def load_forecast_outputs(outputs_dir="outputs"):
    """Load pre-computed forecast and backtest tables from outputs/."""
    base = pathlib.Path(outputs_dir)
    backtest = pd.read_csv(base / "forecast_backtest.csv")
    forecast = pd.read_csv(base / "forecast_28d.csv")
    return backtest, forecast


def recommended_what_if_params(stores):
    """Return the recommended plan inputs for the What-if tab."""
    blr_mum = sorted(
        stores.loc[
            (stores["night_enabled"].astype(str) == "True")
            & (stores["city"].isin(["Bengaluru", "Mumbai"])),
            "store_id",
        ].tolist()
    )
    return {
        "open_stores": blr_mum,
        "night_fee": 25,
        "retention_pct": 93.1,
        "store_cost_per_night": 2300,
    }


def fee_breakeven_by_city(df_all, store_cost_per_night=2300.0):
    """Compute fee (control) break-even orders/store/night by city."""
    night_ctrl = df_all[
        (df_all["since_launch"] == 1)
        & (df_all["band"] == "night")
        & (df_all["experiment_group"] == "control")
    ]
    city_cm0 = night_ctrl.groupby("city")["cm0"].mean()
    return (store_cost_per_night / city_cm0).to_dict()


def filter_orders(df, cities, hour_bands, weeks, experiment_groups):
    """Filter orders by sidebar selections; returns empty DataFrame if any list is empty."""
    if not (cities and hour_bands and weeks and experiment_groups):
        return df.iloc[0:0].copy()
    mask = (
        df["city"].isin(cities)
        & df["hour_band"].isin(hour_bands)
        & df["week"].isin(weeks)
        & df["experiment_group"].isin(experiment_groups)
    )
    return df.loc[mask].copy()


def _band_kpis(sub):
    """Compute overview KPIs for a single band slice (None when empty)."""
    if sub.empty:
        return None
    cust_counts = sub.groupby("customer_id")["order_id"].count()
    return {
        "orders": int(len(sub)),
        "gmv": float(sub["gmv"].sum()),
        "net_gmv": float(sub["net_gmv"].sum()),
        "aov": float(sub["gmv"].mean()),
        "margin_per_order": float(sub["cm"].mean()),
        "repeat_rate": float(100.0 * (cust_counts >= 2).mean()),
        "on_time_pct": float(100.0 * sub["on_time"].mean()),
    }


def overview_kpis(df):
    """Return night and day KPI dicts side by side."""
    return {
        "night": _band_kpis(df[df["band"] == "night"]),
        "day": _band_kpis(df[df["band"] == "day"]),
    }


def weekly_trends(df):
    """Compute weekly night vs day trends for overview charts."""
    if df.empty:
        return pd.DataFrame()
    agg = (
        df.groupby(["week", "week_label", "band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            margin_per_order=("cm", "mean"),
            on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
        )
    )
    # Repeat rate within each (week, band)
    rep = (
        df.groupby(["week", "band", "customer_id"])["order_id"]
        .count()
        .groupby(level=[0, 1])
        .apply(lambda s: 100.0 * (s >= 2).mean())
        .reset_index(name="repeat_rate")
    )
    return agg.merge(rep, on=["week", "band"], how="left").sort_values(["week", "band"])


def night_pnl(df):
    """Compute night margin waterfall, city x hour_band heatmap, and verdict."""
    night = df[df["band"] == "night"]
    if night.empty:
        waterfall = {}
        verdict = "No night orders in the current selection."
    else:
        waterfall = {
            "net_revenue": float(night["net_revenue"].mean()),
            "rider_cost": float(night["rider_cost"].mean()),
            "packaging": float(night["packaging"].mean()),
            "cm0": float(night["cm0"].mean()),
            "store_cost": float(night["store_cost"].mean()),
            "cm": float(night["cm"].mean()),
            "total_cm": float(night["cm"].sum()),
        }
        status = "losing" if waterfall["cm"] < 0 else "making"
        city_cm = night.groupby("city")["cm"].mean()
        worst_city = city_cm.idxmin()
        verdict = (
            f"Late-night orders are **{status} money**: average margin is "
            f"**{fmt_inr(waterfall['cm'])}/order** (total **{fmt_inr(waterfall['total_cm'])}**), "
            f"with **{worst_city}** weakest at **{fmt_inr(city_cm[worst_city])}/order**."
        )

    if df.empty:
        heatmap = pd.DataFrame()
    else:
        heatmap = df.pivot_table(
            index="city", columns="hour_band", values="cm", aggfunc="mean"
        )
        cols = [c for c in BAND_ORDER if c in heatmap.columns]
        rows = [r for r in CITY_ORDER if r in heatmap.index]
        heatmap = heatmap.loc[rows, cols]
    return waterfall, heatmap, verdict


def store_performance(df, stores, store_cost_per_night=2300.0):
    """Per-night-store performance using actual store cost (nights * 2300)."""
    night_stores = stores[stores["night_enabled"].astype(str) == "True"][["store_id", "city"]].copy()
    night_df = df[df["band"] == "night"]
    n_nights = int(df.loc[df["since_launch"] == 1, "date"].nunique()) if not df.empty else 0
    if n_nights == 0 or night_df.empty:
        return pd.DataFrame()
    night_stores = night_stores[night_stores["city"].isin(df["city"].unique())].copy()

    agg = (
        night_df.groupby(["store_id", "city"], as_index=False)
        .agg(orders=("order_id", "count"), avg_cm0=("cm0", "mean"))
    )
    out = night_stores.merge(agg, on=["store_id", "city"], how="left")
    out["orders"] = out["orders"].fillna(0).astype(int)
    out["avg_cm0"] = out["avg_cm0"].fillna(0.0)
    out["orders_per_night"] = out["orders"] / n_nights
    out["breakeven_per_night"] = out["avg_cm0"].apply(
        lambda x: store_cost_per_night / x if x > 0 else float("nan")
    )
    out["actual_store_cost"] = n_nights * store_cost_per_night
    out["profit"] = out["orders"] * out["avg_cm0"] - out["actual_store_cost"]
    out["nights"] = n_nights
    return out.sort_values("profit", ascending=False).reset_index(drop=True)


def what_if_scenario(df_all, stores, open_stores, night_fee, retention_pct, store_cost_per_night=2300.0):
    """Compute What-if profit vs actual 8-week night result (since launch, ignores global filters)."""
    night_post = df_all[(df_all["since_launch"] == 1) & (df_all["band"] == "night")]
    night_stores = stores[stores["night_enabled"].astype(str) == "True"][["store_id", "city"]].copy()

    actual_store_orders = night_post.groupby("store_id")["order_id"].count()
    actual_profit = float(night_post["cm0"].sum() - len(night_stores) * 56 * store_cost_per_night)

    group_name = "control" if night_fee == 25 else "free_delivery"
    city_cm0 = (
        night_post[night_post["experiment_group"] == group_name]
        .groupby("city")["cm0"]
        .mean()
    )

    open_df = night_stores[night_stores["store_id"].isin(open_stores)].copy()
    retention = retention_pct / 100.0
    open_df["actual_orders"] = open_df["store_id"].map(actual_store_orders).fillna(0)
    open_df["city_cm0"] = open_df["city"].map(city_cm0).fillna(0.0)
    open_df["projected_orders"] = open_df["actual_orders"] * retention
    open_df["projected_profit"] = (
        open_df["projected_orders"] * open_df["city_cm0"] - 56 * store_cost_per_night
    )

    return {
        "projected_profit": float(open_df["projected_profit"].sum()),
        "actual_profit": actual_profit,
        "projected_orders": float(open_df["projected_orders"].sum()),
        "open_store_count": int(len(open_df)),
        "by_store": open_df.sort_values("projected_profit", ascending=False).reset_index(drop=True),
    }


def drilldown_summary(df, group_col):
    """Aggregate summary metrics for drill-down levels (city, store_id, date)."""
    if df.empty:
        return pd.DataFrame(columns=[group_col, "orders", "gmv", "net_gmv", "cm0", "cm"])
    return (
        df.groupby(group_col, as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            cm0=("cm0", "sum"),
            cm=("cm", "sum"),
        )
        .sort_values("orders", ascending=False)
        .reset_index(drop=True)
    )
