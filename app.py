"""Zippto Night Owl — Streamlit Dashboard (UI only)."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import metrics as m

NIGHT_COLOR = "#4F46E5"   # indigo
DAY_COLOR = "#D97706"     # amber
PROFIT_COLOR = "#16A34A"  # green
LOSS_COLOR = "#DC2626"    # red

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl: Late-Night Delivery")
fmt_inr = m.fmt_inr
fmt_p = m.fmt_p


@st.cache_data
def get_data():
    """Load pre-exported dashboard datasets from app_data/ and outputs/."""
    orders = m.load_orders("app_data")
    stores = m.load_stores("app_data")
    exp_summary, exp_weekly = m.load_experiment_outputs("outputs")
    fc_backtest, fc_28d = m.load_forecast_outputs("outputs")
    dec = m.load_decision_outputs("outputs")
    return orders, stores, exp_summary, exp_weekly, fc_backtest, fc_28d, dec


orders_all, stores_all, exp_summary, exp_weekly, fc_backtest, fc_28d, dec = get_data()

ALL_CITIES = m.CITY_ORDER
ALL_BANDS = m.BAND_ORDER
ALL_GROUPS = sorted(orders_all["experiment_group"].dropna().unique().tolist())


def reset_filters():
    """Restore sidebar filters to their default since-launch state."""
    st.session_state["all_cities"] = True
    st.session_state["sel_cities"] = ALL_CITIES
    st.session_state["all_bands"] = True
    st.session_state["sel_bands"] = ALL_BANDS
    st.session_state["week_range"] = (9, 16)
    st.session_state["all_groups"] = True
    st.session_state["sel_groups"] = ALL_GROUPS


if "all_cities" not in st.session_state:
    reset_filters()

with st.sidebar:
    st.header("Filters")
    st.button("Reset Filters", on_click=reset_filters, width="stretch")

    if st.checkbox("All cities", key="all_cities"):
        sel_cities = ALL_CITIES
    else:
        sel_cities = st.multiselect("Pick cities", ALL_CITIES, key="sel_cities")

    if st.checkbox("All hour bands", key="all_bands"):
        sel_bands = ALL_BANDS
    else:
        sel_bands = st.multiselect("Pick hour bands", ALL_BANDS, key="sel_bands")

    w_start, w_end = st.slider("Weeks (1–16)", 1, 16, key="week_range")
    sel_weeks = list(range(w_start, w_end + 1))
    st.caption(f"{m.week_label_for(w_start)} to {m.week_label_for(w_end)}")

    if st.checkbox("All experiment groups", key="all_groups"):
        sel_groups = ALL_GROUPS
    else:
        sel_groups = st.multiselect("Pick groups", ALL_GROUPS, key="sel_groups")

    city_txt = "All cities" if len(sel_cities) == len(ALL_CITIES) else (", ".join(sel_cities) or "None")
    band_txt = "All bands" if len(sel_bands) == len(ALL_BANDS) else (", ".join(sel_bands) or "None")
    grp_txt = "All groups" if len(sel_groups) == len(ALL_GROUPS) else (", ".join(sel_groups) or "None")
    st.caption(f"**Selected:** {city_txt} | {band_txt} | W{w_start}–W{w_end} | {grp_txt}")

filtered = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, sel_groups)

tabs = st.tabs(["Decision", "Overview", "Night P&L", "Stores", "What-if", "Experiment", "Forecast", "Drill-down"])

# --- TAB 1: DECISION ---
with tabs[0]:
    st.markdown(
        "**Takeaway:** Late-night orders lose **-₹21.52/order** after fixed store cost, so Zippto should "
        "**charge ₹25**, **keep Bengaluru**, **put Mumbai on 4-week probation**, and **pause Gurugram & Hyderabad**."
    )
    st.caption("Uses full 8-week post-launch data and experiment outputs (ignores sidebar filters).")
    st.info(
        "**Business Question:** Zippto launched 00:00–04:00 IST delivery and ran a free-delivery experiment. "
        "Are late-night orders making or losing money?"
    )

    cs = dec["city_split"]
    st_all = dec["stores"]
    night_band = dec["by_band"].loc["night"]
    exp_m = exp_summary.set_index("metric")
    rec_wi = m.what_if_scenario(orders_all, stores_all, **m.recommended_what_if_params(stores_all))

    # 4 City Decision Cards (2x2 so no text truncates at 1366x768)
    st.subheader("City-by-City Decision (at ₹25 Night Fee, 93.1% Retention)")
    c_row1 = st.columns(2)
    c_row1[0].metric("Bengaluru — KEEP", fmt_inr(cs.loc[("weeks_1_8", "Bengaluru"), "profit"]), delta=f"W5–8: {fmt_inr(cs.loc[('weeks_5_8', 'Bengaluru'), 'profit'])}", border=True, help="All 4 stores pass break-even with the ₹25 fee.")
    c_row1[1].metric("Mumbai — PROBATION (4w)", fmt_inr(cs.loc[("weeks_1_8", "Mumbai"), "profit"]), delta=f"W5–8: {fmt_inr(cs.loc[('weeks_5_8', 'Mumbai'), 'profit'])}", border=True, help="Near break-even; pause any store below ~37 orders/night for 2 consecutive weeks.")
    c_row2 = st.columns(2)
    c_row2[0].metric("Gurugram — PAUSE", "4 / 4 fail", delta="Below break-even", delta_color="inverse", border=True, help="All 4 night stores fail break-even even with the ₹25 fee.")
    c_row2[1].metric("Hyderabad — PAUSE", "4 / 4 fail", delta="Below break-even", delta_color="inverse", border=True, help="All 4 night stores fail break-even even with the ₹25 fee.")

    # 4 Headline Numbers (2x2)
    st.subheader("4 Headline Numbers")
    h_row1 = st.columns(2)
    h_row1[0].metric("Night Margin / Order", fmt_inr(night_band["cm"]), border=True, help="Net revenue minus rider, packaging, and allocated store cost.")
    h_row1[1].metric("Profitable Night Stores", f"{int(st_all['pass_actual'].sum())} / {len(st_all)}", border=True, help="Only SBEN01 broke even over 8 weeks under actual pricing.")
    h_row2 = st.columns(2)
    h_row2[0].metric("Free-Delivery Impact / User", fmt_inr(exp_m.loc["all_cm0", "diff"]), border=True, help=f"Primary metric: total margin before store cost per assigned user (p = {fmt_p(exp_m.loc['all_cm0', 'p_value'])}).")
    h_row2[1].metric("Recommended Plan (8w)", fmt_inr(rec_wi["projected_profit"]), border=True, help="Bengaluru + Mumbai at ₹25 fee and 93.1% volume retention.")

    # 3 Evidence Points with 1 Small Chart Each
    st.subheader("3 Evidence Points")
    e1, e2, e3 = st.columns(3)
    with e1:
        st.markdown("**1. Store cost flips night negative**")
        fig_e1 = go.Figure(go.Bar(
            x=["Before Store", "Store Cost", "Net Margin"],
            y=[night_band["cm0"], -night_band["store_cost"], night_band["cm"]],
            marker_color=[PROFIT_COLOR, LOSS_COLOR, LOSS_COLOR],
            text=[fmt_inr(night_band["cm0"]), fmt_inr(-night_band["store_cost"]), fmt_inr(night_band["cm"])],
            textposition="outside",
        ))
        fig_e1.update_layout(height=250, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="₹ / order", yaxis_range=[-95, 75])
        st.plotly_chart(fig_e1, width="stretch")

    with e2:
        st.markdown("**2. Free-delivery lift faded to ~0%**")
        w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
        fig_e2 = go.Figure(go.Scatter(
            x=[f"W{i}" for i in range(1, 9)],
            y=w_only["lift_pct"],
            mode="lines+markers",
            line=dict(color=NIGHT_COLOR, width=2.5),
            hovertemplate="Week %{x}: %{y:.1f}% lift<extra></extra>",
        ))
        fig_e2.add_hline(y=0, line_dash="dash", line_color="gray")
        fig_e2.update_layout(height=250, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="Lift (%)")
        st.plotly_chart(fig_e2, width="stretch")

    with e3:
        st.markdown("**3. No daytime habit spillover**")
        db_chg = dec["day_beh"].iloc[2]
        fig_e3 = go.Figure(go.Bar(
            x=["Night Adopters", "Non-Adopters"],
            y=[db_chg["adopters_mean"], db_chg["others_mean"]],
            marker_color=[NIGHT_COLOR, DAY_COLOR],
            text=[f"{db_chg['adopters_mean']:+.3f}", f"{db_chg['others_mean']:+.3f}"],
            textposition="outside",
        ))
        fig_e3.update_layout(height=250, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="Day order change", yaxis_range=[-0.05, 0.07])
        st.plotly_chart(fig_e3, width="stretch")

    st.warning(
        "**Main Risk:** Even with the ₹25 fee, Mumbai is barely break-even (`-₹2,862` in Weeks 5–8 at 93.1% retention) "
        "and closing Gurugram/Hyderabad could affect multi-band customers (untested)."
    )

# --- TAB 2: OVERVIEW ---
with tabs[1]:
    st.markdown("**Takeaway:** Night orders have smaller baskets and lose money after fixed store cost, while day orders earn **₹97.17/order**.")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        kpis = m.overview_kpis(filtered)
        st.caption("Night promise is 15 min vs. 10 min for day, so on-time % is not like-for-like.")
        col_n, col_d = st.columns(2)
        for col, band_key, title in [
            (col_n, "night", "Night (00:00–03:59 IST)"),
            (col_d, "day", "Day (04:00–23:59 IST)"),
        ]:
            k = kpis[band_key]
            with col:
                st.subheader(title)
                if k is None:
                    st.info("No orders in this band for the selected filters (night launched Week 9)." if band_key == "night" else "No day orders in selection.")
                    continue
                r1 = st.columns(2)
                r1[0].metric("Orders", f"{k['orders']:,}", border=True, help="Delivered orders in selection.")
                r1[1].metric("AOV", fmt_inr(k["aov"]), border=True, help="Average GMV per delivered order.")
                r2 = st.columns(2)
                r2[0].metric("GMV", fmt_inr(k["gmv"]), border=True, help="Gross Merchandise Value before refunds.")
                r2[1].metric("Net GMV", fmt_inr(k["net_gmv"]), border=True, help="GMV minus refunds.")
                r3 = st.columns(2)
                r3[0].metric("Margin / Order", fmt_inr(k["margin_per_order"]), border=True, help="Net revenue minus rider, packaging, and store cost.")
                r3[1].metric("Repeat (2+)", f"{k['repeat_rate']:.2f}%", border=True, help="% of customers with 2+ orders in selection.")
                st.metric("On-time %", f"{k['on_time_pct']:.2f}%", border=True, help="Delivered within promised minutes.")

        trends = m.weekly_trends(filtered)
        if not trends.empty:
            trend_metric = st.selectbox(
                "Weekly Trend Metric",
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
                color_discrete_map={"night": NIGHT_COLOR, "day": DAY_COLOR},
                markers=True,
                title=f"Weekly {trend_metric[1]}: Night vs. Day",
                labels={"week_label": "Week", trend_metric[0]: trend_metric[1], "band": "Band"},
            )
            st.plotly_chart(fig, width="stretch")

# --- TAB 3: NIGHT P&L ---
with tabs[2]:
    st.markdown("**Takeaway:** Night orders earn **+₹48.71** before store cost, but **-₹70.23** in fixed store cost pulls net margin to **-₹21.52/order**.")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        waterfall, heatmap, verdict = m.night_pnl(filtered)
        st.info(verdict)
        c1, c2 = st.columns(2)
        with c1:
            if waterfall:
                fig_wf = go.Figure(go.Waterfall(
                    x=["Net Revenue", "Rider Cost", "Packaging", "Before Store", "Store Cost", "Net Margin"],
                    measure=["absolute", "relative", "relative", "total", "relative", "total"],
                    y=[waterfall["net_revenue"], -waterfall["rider_cost"], -waterfall["packaging"], 0, -waterfall["store_cost"], 0],
                    increasing=dict(marker_color=PROFIT_COLOR),
                    decreasing=dict(marker_color=LOSS_COLOR),
                    totals=dict(marker_color=NIGHT_COLOR),
                    text=[fmt_inr(waterfall["net_revenue"]), fmt_inr(-waterfall["rider_cost"]), fmt_inr(-waterfall["packaging"]), fmt_inr(waterfall["cm0"]), fmt_inr(-waterfall["store_cost"]), fmt_inr(waterfall["cm"])],
                    textposition="outside",
                ))
                fig_wf.update_layout(title="Night Order Margin Waterfall (₹ / order)", yaxis_title="INR (₹)")
                st.plotly_chart(fig_wf, width="stretch")
            else:
                st.warning("No night orders in the current selection.")
        with c2:
            if not heatmap.empty:
                fig_hm = px.imshow(
                    heatmap,
                    text_auto=".2f",
                    color_continuous_scale=[LOSS_COLOR, "#FEF3C7", PROFIT_COLOR],
                    color_continuous_midpoint=0,
                    labels={"x": "Hour Band", "y": "City", "color": "Margin (₹)"},
                    title="Margin per Order (₹): City × Hour Band",
                )
                st.plotly_chart(fig_hm, width="stretch")

# --- TAB 4: STORES ---
with tabs[3]:
    st.markdown("**Takeaway:** Only **1 of 16** night stores (`SBEN01`) broke even over 8 weeks; Gurugram and Hyderabad run at half the volume needed.")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        st.caption("Uses actual fixed store cost (nights × ₹2,300 per night store), not per-order allocation.")
        st_df = m.store_performance(filtered, stores_all)
        if st_df.empty:
            st.info("No night-store data in the current selection (night launched Week 9).")
        else:
            colors = [PROFIT_COLOR if p > 0 else LOSS_COLOR for p in st_df["profit"]]
            fig_st = go.Figure()
            fig_st.add_bar(y=st_df["store_id"], x=st_df["orders_per_night"], orientation="h", marker_color=colors, name="Orders / Night", hovertemplate="%{y}: %{x:.1f} orders/night<extra></extra>")
            fig_st.add_scatter(y=st_df["store_id"], x=st_df["breakeven_per_night"], mode="markers", marker=dict(size=10, color=NIGHT_COLOR, symbol="diamond"), name="Break-even / Night", hovertemplate="%{y} break-even: %{x:.1f} orders/night<extra></extra>")
            fig_st.update_layout(title="Night Store Volume vs. Break-Even (Orders / Night)", xaxis_title="Orders per Night", yaxis_title="Store", height=500)
            st.plotly_chart(fig_st, width="stretch")

            show_st = st_df[["store_id", "city", "orders", "orders_per_night", "breakeven_per_night", "avg_cm0", "actual_store_cost", "profit"]].copy()
            show_st["actual_store_cost"] = show_st["actual_store_cost"].map(fmt_inr)
            show_st["profit"] = show_st["profit"].map(fmt_inr)
            show_st.columns = ["Store", "City", "Orders", "Orders / Night", "Break-Even / Night", "Margin Before Store Cost (₹)", "Store Cost", "Profit"]
            st.dataframe(show_st.round(2), hide_index=True, width="stretch")

# --- TAB 5: WHAT-IF ---
with tabs[4]:
    st.markdown("**Takeaway:** Charging **₹25**, keeping **Bengaluru**, and putting **Mumbai on 4-week probation** turns night operations from **-₹6.32 L** to **+₹66,648**.")
    st.info("Ignores sidebar filters: models all 56 post-launch nights. Default: all 16 stores, ₹25 fee, 93% retention, ₹2,300/night.")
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

    st.button("Apply recommended plan (Keep BLR, Mumbai 4w probation, ₹25)", on_click=apply_recommended_plan)
    wc1, wc2, wc3, wc4 = st.columns(4)
    open_stores = wc1.multiselect("Open Night Stores", night_store_ids, key="wi_stores")
    night_fee = wc2.radio("Night Fee (₹)", [25, 0], horizontal=True, key="wi_fee")
    retention = wc3.slider("Demand Retained (%)", 50.0, 110.0, step=0.1, key="wi_retention")
    store_cost_night = wc4.number_input("Store Cost / Night (₹)", min_value=0, max_value=10000, step=100, key="wi_cost")

    if not open_stores:
        st.warning("Select at least one open night store.")
    else:
        wi = m.what_if_scenario(orders_all, stores_all, open_stores, night_fee, retention, store_cost_night)
        m1, m2, m3 = st.columns(3)
        m1.metric("What-if 8-Week Profit", fmt_inr(wi["projected_profit"]), delta=f"{fmt_inr(wi['projected_profit'] - wi['actual_profit'])} vs actual", border=True, help="Projected profit across selected open stores.")
        m2.metric("Actual 8-Week Profit", fmt_inr(wi["actual_profit"]), border=True, help="Actual 8-week profit across all 16 night stores.")
        m3.metric("Projected Orders", f"{wi['projected_orders']:,.0f}", border=True, help=f"{wi['open_store_count']} open night stores.")
        st.caption("Assumptions: ₹25 fee uses control-group margin before store cost; ₹0 uses free-delivery group; store fixed cost is fully avoidable when closed.")
        if not wi["by_store"].empty:
            bs = wi["by_store"].copy()
            bs["projected_profit"] = bs["projected_profit"].map(fmt_inr)
            bs.columns = ["Store", "City", "Actual Orders", "Margin Before Store Cost (₹)", "Projected Orders", "Projected Profit"]
            st.dataframe(bs.round(2), hide_index=True, width="stretch")

# --- TAB 6: EXPERIMENT ---
with tabs[5]:
    st.markdown("**Takeaway:** Free delivery lifted night orders by **+14.85%**, but the lift faded by Week 8 and lowered total margin before store cost by **-₹7.47/user**.")
    st.info("Ignores sidebar filters: covers all 42,000 randomized users (`SRM p = 0.339`, pre-orders balance `p = 0.8257`).")

    name_map = {
        "pre_orders": "Pre-launch orders / user",
        "pre_gmv": "Pre-launch GMV / user (₹)",
        "night_conv": "Night conversion",
        "night_orders": "Night orders / user",
        "day_orders": "Day orders / user",
        "all_orders": "All orders / user",
        "night_aov": "Night AOV (₹, delta)",
        "all_aov": "All AOV (₹, delta)",
        "night_cm0": "Night margin before store cost / user (₹)",
        "all_cm0": "Total margin before store cost / user (₹, Primary)",
        "all_orders_cuped": "All orders / user (CUPED)",
        "all_cm0_cuped": "Total margin before store cost / user (CUPED)",
    }
    disp = exp_summary[exp_summary["metric"] != "srm"].copy()
    disp["metric"] = disp["metric"].map(lambda x: name_map.get(x, x))
    disp["95% CI"] = disp.apply(lambda r: f"[{r['ci_low']:+.3f}, {r['ci_high']:+.3f}]", axis=1)
    disp["p-value"] = disp["p_value"].map(fmt_p)
    disp["Variance Reduction"] = disp["var_reduction"].map(lambda v: "—" if str(v) == "nan" else f"{100*v:.1f}%")
    disp = disp[["metric", "free_mean", "control_mean", "diff", "95% CI", "p-value", "Variance Reduction"]]
    disp.columns = ["Metric", "Free Delivery", "Control", "Difference", "95% CI", "p-value", "Variance Reduction"]
    st.dataframe(disp.round(3), hide_index=True, width="stretch")

    w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
    w_only["err_high"] = w_only["lift_ci_high"] - w_only["lift_pct"]
    w_only["err_low"] = w_only["lift_pct"] - w_only["lift_ci_low"]
    fig_exp = go.Figure(go.Scatter(
        x=[f"W{i}" for i in range(1, 9)],
        y=w_only["lift_pct"],
        error_y=dict(type="data", symmetric=False, array=w_only["err_high"], arrayminus=w_only["err_low"]),
        mode="lines+markers",
        line=dict(color=NIGHT_COLOR, width=2.5),
        name="Night Orders Lift (%)",
        hovertemplate="Week %{x}: %{y:.1f}% lift<extra></extra>",
    ))
    fig_exp.add_hline(y=0, line_dash="dash", line_color="gray")
    fig_exp.update_layout(title="Weekly Free-Delivery Lift in Night Orders / User (95% CI)", yaxis_title="Lift (%)", xaxis_title="Week")
    st.plotly_chart(fig_exp, width="stretch")

# --- TAB 7: FORECAST ---
with tabs[6]:
    st.markdown("**Takeaway:** 4-week weekday average forecast projects **Bengaluru (43.2)** and **Mumbai (39.4)** above the **~37 orders/store/night** ₹25-fee break-even.")
    st.info("Ignores sidebar filters: assumes equal split across each city's 4 night stores, trained on free-delivery history.")
    be_map = m.fee_breakeven_by_city(orders_all)
    fc_city = fc_28d.groupby("city", as_index=False).agg(forecast_orders=("forecast_orders", "mean"), per_store=("per_store_per_night", "mean"))
    fc_city["fee_be"] = fc_city["city"].map(be_map)
    fc_city["status"] = fc_city.apply(lambda r: "Pass" if r["per_store"] >= r["fee_be"] else "Fail", axis=1)

    bar_colors = [PROFIT_COLOR if s == "Pass" else LOSS_COLOR for s in fc_city["status"]]
    fig_fc = go.Figure()
    fig_fc.add_bar(x=fc_city["city"], y=fc_city["per_store"], marker_color=bar_colors, name="Forecast Orders / Store / Night", hovertemplate="%{x}: %{y:.1f} orders/store/night<extra></extra>")
    fig_fc.add_scatter(x=fc_city["city"], y=fc_city["fee_be"], mode="markers", marker=dict(size=12, color=NIGHT_COLOR, symbol="diamond"), name="₹25 Fee Break-Even (~37)", hovertemplate="%{x} break-even: %{y:.1f}<extra></extra>")
    fig_fc.update_layout(title="4-Week Forecast: Orders / Store / Night vs. ₹25 Fee Break-Even", yaxis_title="Orders / Store / Night", xaxis_title="City")
    st.plotly_chart(fig_fc, width="stretch")

    fc_disp = fc_city.copy()
    fc_disp.columns = ["City", "Forecast Orders / Day", "Per Store / Night", "₹25 Fee Break-Even", "Status"]
    st.dataframe(fc_disp.round(2), hide_index=True, width="stretch")

    bt_disp = fc_backtest.copy()
    bt_disp.columns = ["Forecast Method", "MAE (orders/day)", "MAPE (%)"]
    st.dataframe(bt_disp.round(2), hide_index=True, width="stretch")

# --- TAB 8: DRILL-DOWN ---
with tabs[7]:
    st.markdown("**Takeaway:** Inspect order-level revenue, costs, and net margin from city down to individual store-dates.")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        city_sum = m.drilldown_summary(filtered, "city")
        c_disp = city_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            c_disp[col] = c_disp[col].map(fmt_inr)
        c_disp.columns = ["City", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.dataframe(c_disp, hide_index=True, width="stretch")
        dd_city = st.selectbox("Select City", city_sum["city"].tolist())

        city_df = filtered[filtered["city"] == dd_city]
        store_sum = m.drilldown_summary(city_df, "store_id")
        s_disp = store_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            s_disp[col] = s_disp[col].map(fmt_inr)
        s_disp.columns = ["Store", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.dataframe(s_disp, hide_index=True, width="stretch")
        dd_store = st.selectbox("Select Store", store_sum["store_id"].tolist())

        store_df = city_df[city_df["store_id"] == dd_store]
        date_sum = m.drilldown_summary(store_df, "date").sort_values("date", ascending=False)
        d_disp = date_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            d_disp[col] = d_disp[col].map(fmt_inr)
        d_disp.columns = ["Date", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.dataframe(d_disp, hide_index=True, width="stretch")
        dd_date = st.selectbox("Select Date", date_sum["date"].tolist())

        order_list = store_df[store_df["date"] == dd_date][
            ["order_id", "customer_id", "created_ist", "hour_band", "experiment_group", "gmv", "discount", "delivery_fee", "refund", "net_revenue", "rider_cost", "packaging", "store_cost", "cm0", "cm", "promised_minutes", "delivered_minutes"]
        ].sort_values("created_ist")
        o_disp = order_list.copy()
        o_disp.columns = ["Order ID", "Customer ID", "Timestamp (IST)", "Hour Band", "Group", "GMV (₹)", "Discount (₹)", "Fee (₹)", "Refund (₹)", "Net Rev (₹)", "Rider (₹)", "Pack (₹)", "Store Cost (₹)", "Margin Before Store Cost (₹)", "Net Margin (₹)", "Promised (m)", "Delivered (m)"]
        st.dataframe(o_disp.round(2), hide_index=True, width="stretch")
        st.download_button("Download Orders CSV", order_list.to_csv(index=False).encode("utf-8"), file_name=f"orders_{dd_store}_{dd_date}.csv", mime="text/csv")
