"""Zippto Night Owl — Streamlit Dashboard (UI only)."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import metrics as m

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl: Late-Night Delivery & Experiment Dashboard")
fmt_inr = m.fmt_inr


@st.cache_data
def get_data():
    """Load pre-exported dashboard datasets from app_data/ and outputs/."""
    orders = m.load_orders("app_data")
    stores = m.load_stores("app_data")
    exp_summary, exp_weekly = m.load_experiment_outputs("outputs")
    fc_backtest, fc_28d = m.load_forecast_outputs("outputs")
    return orders, stores, exp_summary, exp_weekly, fc_backtest, fc_28d


orders_all, stores_all, exp_summary, exp_weekly, fc_backtest, fc_28d = get_data()

ALL_CITIES = m.CITY_ORDER
ALL_BANDS = m.BAND_ORDER
ALL_WEEKS = list(range(1, 17))
DEFAULT_WEEKS = list(range(9, 17))  # Since launch (2026-09-28 onwards)
ALL_GROUPS = sorted(orders_all["experiment_group"].dropna().unique().tolist())


def reset_filters():
    """Restore sidebar filters to their default since-launch state."""
    st.session_state["f_cities"] = ALL_CITIES
    st.session_state["f_bands"] = ALL_BANDS
    st.session_state["f_weeks"] = DEFAULT_WEEKS
    st.session_state["f_groups"] = ALL_GROUPS


if "f_cities" not in st.session_state:
    reset_filters()

with st.sidebar:
    st.header("Global Filters")
    st.button("Reset Filters", on_click=reset_filters, width="stretch")
    sel_cities = st.multiselect("City", ALL_CITIES, key="f_cities")
    sel_bands = st.multiselect("Hour Band (IST)", ALL_BANDS, key="f_bands")
    sel_weeks = st.multiselect(
        "Week (start date)",
        ALL_WEEKS,
        format_func=m.week_label_for,
        key="f_weeks",
    )
    sel_groups = st.multiselect("Experiment Group", ALL_GROUPS, key="f_groups")

filtered = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, sel_groups)

tabs = st.tabs(["Overview", "Night P&L", "Stores", "What-if", "Experiment", "Forecast", "Drill-down"])

# --- TAB 1: OVERVIEW ---
with tabs[0]:
    if filtered.empty:
        st.warning("No orders match the current global filters.")
    else:
        kpis = m.overview_kpis(filtered)
        st.caption(
            "Note: Night orders (00:00–03:59 IST) have a **15-minute** delivery promise, "
            "whereas day orders have a **10-minute** promise, so on-time % is not like-for-like."
        )
        col_n, col_d = st.columns(2)
        for col, band_key, title in [
            (col_n, "night", "Night (00:00–03:59 IST)"),
            (col_d, "day", "Day (04:00–23:59 IST)"),
        ]:
            k = kpis[band_key]
            with col:
                st.subheader(title)
                if k is None:
                    msg = (
                        "No night orders in selection (night delivery launched in Week 9, 2026-09-28)."
                        if band_key == "night"
                        else "No day orders in selection."
                    )
                    st.info(msg)
                    continue
                r1 = st.columns(2)
                r1[0].metric("Orders", f"{k['orders']:,}")
                r1[1].metric("AOV", fmt_inr(k["aov"]))
                r2 = st.columns(2)
                r2[0].metric("GMV", fmt_inr(k["gmv"]))
                r2[1].metric("Net GMV", fmt_inr(k["net_gmv"]))
                r3 = st.columns(3)
                r3[0].metric("Margin / Order", fmt_inr(k["margin_per_order"]))
                r3[1].metric("Repeat Rate (2+)", f"{k['repeat_rate']:.2f}%")
                r3[2].metric("On-time %", f"{k['on_time_pct']:.2f}%")

        trends = m.weekly_trends(filtered)
        if not trends.empty:
            st.subheader("Weekly Trends (Night vs. Day)")
            trend_metric = st.selectbox(
                "Trend metric",
                [
                    ("orders", "Orders"),
                    ("gmv", "GMV (₹)"),
                    ("net_gmv", "Net GMV (₹)"),
                    ("aov", "AOV (₹)"),
                    ("margin_per_order", "Margin per Order (₹)"),
                    ("repeat_rate", "Repeat Rate (%)"),
                    ("on_time_pct", "On-time %"),
                ],
                format_func=lambda x: x[1],
            )
            fig = px.line(
                trends,
                x="week_label",
                y=trend_metric[0],
                color="band",
                markers=True,
                labels={"week_label": "Week", trend_metric[0]: trend_metric[1], "band": "Band"},
            )
            st.plotly_chart(fig, width="stretch")

# --- TAB 2: NIGHT P&L ---
with tabs[1]:
    if filtered.empty:
        st.warning("No orders match the current global filters.")
    else:
        waterfall, heatmap, verdict = m.night_pnl(filtered)
        st.info(verdict)
        c1, c2 = st.columns(2)
        with c1:
            if waterfall:
                fig_wf = go.Figure(
                    go.Waterfall(
                        x=["Net Revenue", "Rider Cost", "Packaging", "CM0", "Store Cost", "Net Margin (CM)"],
                        measure=["absolute", "relative", "relative", "total", "relative", "total"],
                        y=[
                            waterfall["net_revenue"],
                            -waterfall["rider_cost"],
                            -waterfall["packaging"],
                            0,
                            -waterfall["store_cost"],
                            0,
                        ],
                        text=[
                            f"₹{waterfall['net_revenue']:.2f}",
                            f"-₹{waterfall['rider_cost']:.2f}",
                            f"-₹{waterfall['packaging']:.2f}",
                            f"₹{waterfall['cm0']:.2f}",
                            f"-₹{waterfall['store_cost']:.2f}",
                            f"₹{waterfall['cm']:.2f}",
                        ],
                        textposition="outside",
                    )
                )
                fig_wf.update_layout(title="Night Order Margin Waterfall (₹ / order)", yaxis_title="INR (₹)")
                st.plotly_chart(fig_wf, width="stretch")
            else:
                st.warning("No night orders in the current selection.")
        with c2:
            if not heatmap.empty:
                fig_hm = px.imshow(
                    heatmap,
                    text_auto=".2f",
                    color_continuous_scale="RdYlGn",
                    color_continuous_midpoint=0,
                    labels={"x": "Hour Band", "y": "City", "color": "CM (₹)"},
                    title="Contribution Margin per Order: City × Hour Band",
                )
                st.plotly_chart(fig_hm, width="stretch")

# --- TAB 3: STORES ---
with tabs[2]:
    if filtered.empty:
        st.warning("No orders match the current global filters.")
    else:
        st.caption("Store cost uses actual night store cost (`nights × ₹2,300` per night-enabled store), not per-order allocation.")
        st_df = m.store_performance(filtered, stores_all)
        if st_df.empty:
            st.info("No night-store data in the current selection (night delivery launched in Week 9, 2026-09-28).")
        else:
            fig_st = go.Figure()
            fig_st.add_bar(
                y=st_df["store_id"],
                x=st_df["orders_per_night"],
                orientation="h",
                name="Orders / Night",
            )
            fig_st.add_scatter(
                y=st_df["store_id"],
                x=st_df["breakeven_per_night"],
                mode="markers",
                marker=dict(size=10, color="crimson"),
                name="Break-even Orders / Night",
            )
            fig_st.update_layout(
                title="Night Store Volume vs. Break-Even Orders / Night",
                xaxis_title="Orders per Night",
                yaxis_title="Store ID",
                height=520,
            )
            st.plotly_chart(fig_st, width="stretch")
            st.dataframe(
                st_df[["store_id", "city", "orders", "nights", "orders_per_night", "breakeven_per_night", "avg_cm0", "actual_store_cost", "profit"]].round(2),
                width="stretch",
            )

# --- TAB 4: WHAT-IF ---
with tabs[3]:
    st.info(
        "Note: This tab uses its own scenario controls below on **since-launch night orders** (56 nights) "
        "and **ignores the global sidebar filters**. "
        "**Default**: all 16 night stores open, ₹25 night fee (control-group CM0), 93% demand retained (`f = 0.931`), ₹2,300/night store cost."
    )
    night_store_ids = sorted(stores_all.loc[stores_all["night_enabled"].astype(str) == "True", "store_id"].tolist())
    rec_params = m.recommended_what_if_params(stores_all)

    def apply_recommended_plan():
        st.session_state["wi_stores"] = rec_params["open_stores"]
        st.session_state["wi_fee"] = rec_params["night_fee"]
        st.session_state["wi_retention"] = rec_params["retention_pct"]
        st.session_state["wi_cost"] = rec_params["store_cost_per_night"]

    if "wi_stores" not in st.session_state:
        st.session_state["wi_stores"] = night_store_ids
        st.session_state["wi_fee"] = 25
        st.session_state["wi_retention"] = 93.0
        st.session_state["wi_cost"] = 2300

    st.button("Apply recommended plan (BLR keep, MUM 4w probation, ₹25)", on_click=apply_recommended_plan)
    wc1, wc2, wc3, wc4 = st.columns(4)
    open_stores = wc1.multiselect("Open Night Stores", night_store_ids, key="wi_stores")
    night_fee = wc2.radio("Night Delivery Fee (₹)", [25, 0], horizontal=True, key="wi_fee")
    retention = wc3.slider("Demand Retained (%)", 50.0, 110.0, step=0.1, key="wi_retention")
    store_cost_night = wc4.number_input("Store Cost / Night (₹)", min_value=0, max_value=10000, step=100, key="wi_cost")

    if not open_stores:
        st.warning("Select at least one open night store to run the What-if scenario.")
    else:
        wi = m.what_if_scenario(orders_all, stores_all, open_stores, night_fee, retention, store_cost_night)
        m1, m2, m3 = st.columns(3)
        m1.metric("What-if 8-Week Profit", fmt_inr(wi["projected_profit"]), delta=f"{fmt_inr(wi['projected_profit'] - wi['actual_profit'])} vs actual")
        m2.metric("Actual 8-Week Night Profit", fmt_inr(wi["actual_profit"]))
        m3.metric("Projected Night Orders", f"{wi['projected_orders']:,.0f}", help=f"{wi['open_store_count']} open stores")

        st.caption(
            "Assumptions: ₹25 fee uses the control group's average night CM0 per city; ₹0 fee uses the free-delivery group's average night CM0. "
            "Assumes store fixed cost is fully avoidable when closed and no demand shifts to/from day or other stores."
        )
        if not wi["by_store"].empty:
            st.dataframe(wi["by_store"].round(2), width="stretch")

# --- TAB 5: EXPERIMENT ---
with tabs[4]:
    st.info("Note: This tab reads pre-computed user-level results from `outputs/` (`N = 42,000` assigned users) and ignores the global sidebar filters.")
    st.dataframe(exp_summary[exp_summary["metric"] != "srm"].round(4), width="stretch")

    w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
    w_only["err_high"] = w_only["lift_ci_high"] - w_only["lift_pct"]
    w_only["err_low"] = w_only["lift_pct"] - w_only["lift_ci_low"]
    fig_exp = go.Figure()
    fig_exp.add_scatter(
        x=w_only["period"],
        y=w_only["lift_pct"],
        error_y=dict(type="data", symmetric=False, array=w_only["err_high"], arrayminus=w_only["err_low"]),
        mode="lines+markers",
        name="Night Orders Lift (%)",
    )
    fig_exp.add_hline(y=0, line_dash="dash", line_color="gray")
    fig_exp.update_layout(title="Weekly Free-Delivery Lift in Night Orders / User (95% CI)", yaxis_title="Lift (%)", xaxis_title="Week")
    st.plotly_chart(fig_exp, width="stretch")

    st.markdown(
        "**Conclusion**: Free night delivery lifted night orders by **+14.85%** overall, but the novelty lift faded from "
        "**+22.4%** (Weeks 1–4) to **+7.5%** (Weeks 5–8), and **primary total CM0 per user fell by -₹7.47** (`p = 0.020`)."
    )

# --- TAB 6: FORECAST ---
with tabs[5]:
    st.info(
        "Note: This tab reads the 4-week night demand forecast from `outputs/` and ignores global sidebar filters. "
        "Assumes **equal split across each city's 4 night stores**. "
        "**Caveat**: free delivery was active in this 8-week history, so demand after adding a ₹25 fee may be lower."
    )
    be_map = m.fee_breakeven_by_city(orders_all)
    fc_city = (
        fc_28d.groupby("city", as_index=False)
        .agg(
            forecast_orders_per_day=("forecast_orders", "mean"),
            per_store_per_night=("per_store_per_night", "mean"),
        )
    )
    fc_city["fee_breakeven_per_store"] = fc_city["city"].map(be_map)
    fc_city["passes_fee_breakeven"] = fc_city["per_store_per_night"] >= fc_city["fee_breakeven_per_store"]

    fig_fc = go.Figure()
    fig_fc.add_bar(
        x=fc_city["city"],
        y=fc_city["per_store_per_night"],
        name="Forecast Orders / Store / Night",
    )
    fig_fc.add_scatter(
        x=fc_city["city"],
        y=fc_city["fee_breakeven_per_store"],
        mode="markers",
        marker=dict(size=12, color="crimson"),
        name="₹25 Fee Break-Even / Store / Night",
    )
    fig_fc.update_layout(
        title="4-Week Forecast: Orders per Store per Night vs. ₹25 Fee Break-Even",
        yaxis_title="Orders / Store / Night",
        xaxis_title="City",
    )
    st.plotly_chart(fig_fc, width="stretch")
    st.dataframe(fc_city.round(2), width="stretch")
    st.subheader("Rolling Weekly Backtest (4 Origins)")
    st.dataframe(fc_backtest.round(2), width="stretch")

# --- TAB 7: DRILL-DOWN ---
with tabs[6]:
    if filtered.empty:
        st.warning("No orders match the current global filters.")
    else:
        st.subheader("1. City Summary")
        city_sum = m.drilldown_summary(filtered, "city")
        st.dataframe(city_sum.round(2), width="stretch")
        dd_city = st.selectbox("Select City", city_sum["city"].tolist())

        city_df = filtered[filtered["city"] == dd_city]
        st.subheader(f"2. Store Summary ({dd_city})")
        store_sum = m.drilldown_summary(city_df, "store_id")
        st.dataframe(store_sum.round(2), width="stretch")
        dd_store = st.selectbox("Select Store", store_sum["store_id"].tolist())

        store_df = city_df[city_df["store_id"] == dd_store]
        st.subheader(f"3. Date Summary ({dd_store})")
        date_sum = m.drilldown_summary(store_df, "date").sort_values("date", ascending=False)
        st.dataframe(date_sum.round(2), width="stretch")
        dd_date = st.selectbox("Select Date", date_sum["date"].tolist())

        order_list = store_df[store_df["date"] == dd_date][
            [
                "order_id", "customer_id", "created_ist", "hour_band", "experiment_group",
                "gmv", "discount", "delivery_fee", "refund", "net_revenue",
                "rider_cost", "packaging", "store_cost", "cm0", "cm",
                "promised_minutes", "delivered_minutes",
            ]
        ].sort_values("created_ist")
        st.subheader(f"4. Orders ({dd_store} on {dd_date}) — {len(order_list)} orders")
        st.dataframe(order_list.round(2), width="stretch")
        st.download_button(
            "Download Orders CSV",
            order_list.to_csv(index=False).encode("utf-8"),
            file_name=f"orders_{dd_store}_{dd_date}.csv",
            mime="text/csv",
        )
