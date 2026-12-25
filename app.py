"""Zippto Night Owl — Modernised Light/Dark Dashboard (UI only)."""

import base64
import pathlib

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import metrics as m
from dashboard import theme as th

HERE = pathlib.Path(__file__).resolve().parent
LOGO_PATH = HERE / "assets" / "logo.svg"
REPO_URL = "https://github.com/jayasree-subramaniyan/zippto-night-owl"
REPORT_URL = "https://github.com/jayasree-subramaniyan/zippto-night-owl/blob/main/docs/report.pdf"

st.set_page_config(page_title="Zippto Night Owl", page_icon=str(LOGO_PATH), layout="wide")

if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False

dark_mode = st.session_state["dark_mode"]
t = th.get_theme(dark_mode)
st.markdown(th.build_css(dark_mode), unsafe_allow_html=True)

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
DATA_PERIOD = m.data_period_text(orders_all)
LOGO_B64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")

st.markdown(
    f"""
    <div class="owl-header">
        <img src="data:image/svg+xml;base64,{LOGO_B64}" width="44" height="44" alt="Night Owl logo" />
        <div>
            <div class="owl-header-title">Zippto Night Owl</div>
            <div class="owl-header-sub">Late-Night Delivery Performance Dashboard &nbsp;|&nbsp; Data period: {DATA_PERIOD}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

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
    st.session_state["rec_page"] = 1


if "all_cities" not in st.session_state:
    reset_filters()

with st.sidebar:
    st.toggle("Dark mode", key="dark_mode")
    st.divider()
    st.header(":material/filter_alt: Filters")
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
    st.caption(f"Selected: {city_txt} | {band_txt} | W{w_start}–W{w_end} | {grp_txt}")

filtered = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, sel_groups)

tabs = st.tabs([
    ":material/fact_check: Summary",
    ":material/monitoring: Performance",
    ":material/payments: Night Economics",
    ":material/storefront: Stores",
    ":material/tune: Scenario",
    ":material/science: Experiment",
    ":material/trending_up: Forecast",
    ":material/table_view: Records",
])

# --- TAB 1: SUMMARY ---
with tabs[0]:
    st.caption("What this shows: Executive decision, city profitability, headline metrics, and core evidence (ignores sidebar filters).")
    cs = dec["city_split"]
    st_all = dec["stores"]
    night_band = dec["by_band"].loc["night"]
    exp_m = exp_summary.set_index("metric")
    rec_wi = m.what_if_scenario(orders_all, stores_all, **m.recommended_what_if_params(stores_all))
    city_actual = st_all.groupby("city", as_index=False).agg(ord_night=("orders_per_night", "mean"), be_fee=("fee_breakeven_orders_per_night", "mean")).set_index("city")

    st.subheader(":material/gavel: City Decision Cards (₹25 Fee, 93.1% Retention)")
    st.write("Finding: Charge the ₹25 night fee, KEEP Bengaluru, place Mumbai on 4-week probation, and PAUSE Gurugram and Hyderabad.")

    def _city_card_html(city, badge, badge_cls, profit_txt, w58_txt, ord_n, be_n):
        return (
            f'<div class="owl-city-card">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
            f'<strong>{city}</strong><span class="owl-badge {badge_cls}">{badge}</span></div>'
            f'<div style="font-size:1.15rem;font-weight:700;margin-bottom:4px;">{profit_txt}</div>'
            f'<div style="font-size:0.82rem;color:var(--muted);">W5–8: {w58_txt} &nbsp;|&nbsp; {ord_n:.1f} vs {be_n:.1f} BE/night</div>'
            f'</div>'
        )

    r1 = st.columns(2)
    r1[0].markdown(_city_card_html("Bengaluru", "Keep", "owl-badge-keep", fmt_inr(cs.loc[("weeks_1_8", "Bengaluru"), "profit"]), fmt_inr(cs.loc[("weeks_5_8", "Bengaluru"), "profit"]), city_actual.loc["Bengaluru", "ord_night"], city_actual.loc["Bengaluru", "be_fee"]), unsafe_allow_html=True)
    r1[1].markdown(_city_card_html("Mumbai", "Probation (4w)", "owl-badge-prob", fmt_inr(cs.loc[("weeks_1_8", "Mumbai"), "profit"]), fmt_inr(cs.loc[("weeks_5_8", "Mumbai"), "profit"]), city_actual.loc["Mumbai", "ord_night"], city_actual.loc["Mumbai", "be_fee"]), unsafe_allow_html=True)
    r2 = st.columns(2)
    r2[0].markdown(_city_card_html("Gurugram", "Pause", "owl-badge-pause", "4 / 4 stores fail", "Negative", city_actual.loc["Gurugram", "ord_night"], city_actual.loc["Gurugram", "be_fee"]), unsafe_allow_html=True)
    r2[1].markdown(_city_card_html("Hyderabad", "Pause", "owl-badge-pause", "4 / 4 stores fail", "Negative", city_actual.loc["Hyderabad", "ord_night"], city_actual.loc["Hyderabad", "be_fee"]), unsafe_allow_html=True)

    st.subheader(":material/analytics: Headline Numbers")
    h_r1 = st.columns(2)
    h_r1[0].metric(":material/dark_mode: Night Margin / Order", fmt_inr(night_band["cm"]), border=True, help="Net revenue minus rider, packaging, and allocated store cost.")
    h_r1[1].metric(":material/store: Profitable Night Stores", f"{int(st_all['pass_actual'].sum())} / {len(st_all)}", border=True, help="Stores with positive 8-week profit under actual pricing.")
    h_r2 = st.columns(2)
    h_r2[0].metric(":material/person: Free Delivery: Margin / User", fmt_inr(exp_m.loc["all_cm0", "diff"]), border=True, help=f"Total margin before store cost per user (p = {fmt_p(exp_m.loc['all_cm0', 'p_value'])}).")
    h_r2[1].metric(":material/savings: Recommended Plan (8w)", fmt_inr(rec_wi["projected_profit"]), border=True, help="Bengaluru + Mumbai at ₹25 fee and 93.1% volume retention.")

    st.subheader(":material/query_stats: 3 Evidence Points")
    e1, e2, e3 = st.columns(3)
    with e1:
        st.markdown("**1. Store cost flips night negative**")
        fig_e1 = go.Figure(go.Bar(
            x=["Before Store", "Store Cost", "Net Margin"],
            y=[night_band["cm0"], -night_band["store_cost"], night_band["cm"]],
            marker_color=[t["green"], t["red"], t["red"]],
            text=[fmt_inr(night_band["cm0"]), fmt_inr(-night_band["store_cost"]), fmt_inr(night_band["cm"])],
            textposition="outside",
            hovertemplate="%{x}: %{y:+.2f} ₹/order<extra></extra>",
        ))
        fig_e1.update_layout(height=210, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="₹ / order", yaxis_range=[-95, 78])
        st.plotly_chart(th.apply_plotly_theme(fig_e1, dark_mode), width="stretch")

    with e2:
        st.markdown("**2. Free-delivery lift faded to 0%**")
        w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
        fig_e2 = go.Figure(go.Scatter(
            x=[f"W{i}" for i in range(1, 9)],
            y=w_only["lift_pct"],
            mode="lines+markers",
            line=dict(color=t["night"], width=2.5),
            hovertemplate="%{x}: %{y:.1f}% lift<extra></extra>",
        ))
        fig_e2.add_hline(y=0, line_dash="dash", line_color=t["muted"])
        fig_e2.update_layout(height=210, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="Lift (%)")
        st.plotly_chart(th.apply_plotly_theme(fig_e2, dark_mode), width="stretch")

    with e3:
        st.markdown("**3. No daytime habit spillover**")
        db_chg = dec["day_beh"].iloc[2]
        fig_e3 = go.Figure(go.Bar(
            x=["Night Adopters", "Non-Adopters"],
            y=[db_chg["adopters_mean"], db_chg["others_mean"]],
            marker_color=[t["night"], t["day"]],
            text=[f"{db_chg['adopters_mean']:+.3f}", f"{db_chg['others_mean']:+.3f}"],
            textposition="outside",
            hovertemplate="%{x}: %{y:+.3f} day orders/user<extra></extra>",
        ))
        fig_e3.update_layout(height=210, margin=dict(t=20, b=20, l=10, r=10), yaxis_title="Day order change", yaxis_range=[-0.05, 0.07])
        st.plotly_chart(th.apply_plotly_theme(fig_e3, dark_mode), width="stretch")

    st.caption("Risks: Mumbai lost -₹2,862.48 in W5–8 at 93.1% retention; pausing Gurugram/Hyderabad could affect multi-band customers (untested).")
    with st.expander("How calculated"):
        st.write("City profits use `orders * 0.931 * control_margin_before_store_cost - (4 * nights * 2300)`. Night margin is `net_revenue - rider_cost - packaging - store_cost`.")

# --- TAB 2: PERFORMANCE ---
with tabs[1]:
    st.caption("What this shows: Night vs. Day KPIs and weekly trends for the selected filters.")
    st.subheader(":material/monitoring: Night vs. Day Performance")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        kpis = m.overview_kpis(filtered)
        n_k, d_k = kpis["night"], kpis["day"]
        if n_k and d_k:
            st.write(f"Finding: Night orders average {fmt_inr(n_k['aov'])} AOV and {fmt_inr(n_k['margin_per_order'])} margin/order, while day orders average {fmt_inr(d_k['aov'])} AOV and {fmt_inr(d_k['margin_per_order'])} margin/order.")
        elif n_k:
            st.write(f"Finding: Selected night orders ({n_k['orders']:,}) average {fmt_inr(n_k['aov'])} AOV and {fmt_inr(n_k['margin_per_order'])} margin/order.")
        else:
            st.write(f"Finding: Selected day orders ({d_k['orders']:,}) average {fmt_inr(d_k['aov'])} AOV and {fmt_inr(d_k['margin_per_order'])} margin/order.")
        st.caption("Night promise is 15 min vs. 10 min for day (on-time % is not like-for-like). Store cost is allocated at the city's 8-week average per night order.")

        col_n, col_d = st.columns(2)
        for col, band_key, title in [
            (col_n, "night", ":material/dark_mode: Night (00:00–03:59 IST)"),
            (col_d, "day", ":material/wb_sunny: Day (04:00–23:59 IST)"),
        ]:
            k = kpis[band_key]
            with col:
                st.markdown(f"**{title}**")
                if k is None:
                    st.info("No orders in this band for the selected filters (night launched Week 9)." if band_key == "night" else "No day orders in selection.")
                    continue
                r1 = st.columns(2)
                r1[0].metric(":material/shopping_bag: Orders", f"{k['orders']:,}", border=True, help="Delivered orders in selection.")
                r1[1].metric(":material/receipt_long: AOV", fmt_inr(k["aov"]), border=True, help="Average GMV per delivered order.")
                st.metric(":material/currency_rupee: GMV", fmt_inr(k["gmv"]), border=True, help="Gross Merchandise Value before refunds.")
                st.metric(":material/account_balance_wallet: Net GMV", fmt_inr(k["net_gmv"]), border=True, help="GMV minus refunds.")
                r3 = st.columns(2)
                r3[0].metric(":material/trending_up: Margin / Order", fmt_inr(k["margin_per_order"]), border=True, help="Net revenue minus rider, packaging, and store cost.")
                r3[1].metric(":material/repeat: Repeat (2+)", f"{k['repeat_rate']:.2f}%", border=True, help="% of customers with 2+ orders in selection.")
                st.metric(":material/schedule: On-time %", f"{k['on_time_pct']:.2f}%", border=True, help="Delivered within promised minutes.")

        trends = m.weekly_trends(filtered)
        if not trends.empty:
            trend_metric = st.selectbox(
                "Weekly Trend Metric",
                [("orders", "Orders"), ("gmv", "GMV (₹)"), ("net_gmv", "Net GMV (₹)"), ("aov", "AOV (₹)"), ("margin_per_order", "Margin per Order (₹)"), ("repeat_rate", "Repeat Rate (%)"), ("on_time_pct", "On-time %")],
                format_func=lambda x: x[1],
            )
            fig = px.line(
                trends, x="week_label", y=trend_metric[0], color="band",
                color_discrete_map={"night": t["night"], "day": t["day"]}, markers=True,
                title=f"Weekly {trend_metric[1]}: Night vs. Day",
                labels={"week_label": "Week", trend_metric[0]: trend_metric[1], "band": "Band"},
            )
            st.plotly_chart(th.apply_plotly_theme(fig, dark_mode), width="stretch")
        with st.expander("How calculated"):
            st.write("All KPIs are computed on delivered orders matching the sidebar filters. Repeat rate counts customers with 2+ orders within the filtered slice.")

# --- TAB 3: NIGHT ECONOMICS ---
with tabs[2]:
    st.caption("What this shows: Per-order margin build-up for night orders and a City × Hour Band margin heatmap.")
    st.subheader(":material/payments: Night Unit Economics & City Heatmap")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        waterfall, heatmap, verdict = m.night_pnl(filtered)
        st.write(f"Finding: {verdict}")
        c1, c2 = st.columns(2)
        with c1:
            if waterfall:
                fig_wf = go.Figure(go.Waterfall(
                    x=["Net Rev", "Rider", "Pack", "Pre-Store", "Store", "Net Margin"],
                    measure=["absolute", "relative", "relative", "total", "relative", "total"],
                    y=[waterfall["net_revenue"], -waterfall["rider_cost"], -waterfall["packaging"], 0, -waterfall["store_cost"], 0],
                    increasing=dict(marker_color=t["green"]),
                    decreasing=dict(marker_color=t["red"]),
                    totals=dict(marker_color=t["night"]),
                    text=[fmt_inr(waterfall["net_revenue"]), fmt_inr(-waterfall["rider_cost"]), fmt_inr(-waterfall["packaging"]), fmt_inr(waterfall["cm0"]), fmt_inr(-waterfall["store_cost"]), fmt_inr(waterfall["cm"])],
                    textposition="outside",
                    hovertemplate="%{x}: %{text}<extra></extra>",
                ))
                fig_wf.update_layout(title="Night Order Margin Waterfall (₹ / order)", yaxis_title="INR (₹)", margin=dict(t=40, b=30, l=20, r=20))
                fig_wf.update_xaxes(tickangle=0, tickfont=dict(size=11))
                st.plotly_chart(th.apply_plotly_theme(fig_wf, dark_mode), width="stretch")
            else:
                st.warning("No night orders in the current selection.")
        with c2:
            if not heatmap.empty:
                fig_hm = px.imshow(
                    heatmap, text_auto=".2f",
                    color_continuous_scale=[t["red"], "#FEF3C7", t["green"]],
                    color_continuous_midpoint=0,
                    labels={"x": "Hour Band", "y": "City", "color": "Margin (₹)"},
                    title="Margin per Order (₹): City × Hour Band",
                )
                fig_hm.update_xaxes(tickangle=0, tickmode="array", tickvals=list(heatmap.columns), ticktext=["Night", "Morn", "Aftn", "Eve", "Late"][: len(heatmap.columns)])
                st.plotly_chart(th.apply_plotly_theme(fig_hm, dark_mode), width="stretch")
        st.caption("Store cost is allocated at the city's 8-week average per night order.")
        with st.expander("How calculated"):
            st.write("`Net revenue = 0.22 * (GMV - discount) + delivery_fee`. `Margin before store cost = net_revenue - rider_cost - packaging`. `Net margin` subtracts the city's 8-week average night store cost per order.")

# --- TAB 4: STORES ---
with tabs[3]:
    st.caption("What this shows: Per-store night order volume against current and ₹25-fee break-even thresholds (ignores experiment-group filter).")
    st.subheader(":material/storefront: Night Store Volume vs. Break-Even")
    stores_filtered = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, ALL_GROUPS)
    if stores_filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        st_df = m.store_performance(stores_filtered, stores_all)
        if st_df.empty:
            st.info("No night-store data in the current selection (night launched Week 9).")
        else:
            n_pass = int((st_df["profit"] > 0).sum())
            n_tot = len(st_df)
            active_cities = sorted(st_df["city"].unique().tolist())
            city_note = "Bengaluru stores pass only when the ₹25 fee raises margin before store cost." if "Bengaluru" in active_cities else f"Selected city scope ({', '.join(active_cities)}) shows all stores below current break-even."
            st.write(f"Finding: {n_pass} of {n_tot} night stores in {', '.join(active_cities)} are profitable under current pricing; {city_note}")

            be_fee_map = m.fee_breakeven_by_city(orders_all)
            st_df["fee_breakeven_per_night"] = st_df["city"].map(be_fee_map)
            prof_df = st_df[st_df["profit"] > 0]
            loss_df = st_df[st_df["profit"] <= 0]
            fig_st = go.Figure()
            if not loss_df.empty:
                fig_st.add_bar(y=loss_df["store_id"], x=loss_df["orders_per_night"], orientation="h", marker_color=t["red"], name="Loss now", hovertemplate="%{y}: %{x:.1f} orders/night<extra></extra>")
            if not prof_df.empty:
                fig_st.add_bar(y=prof_df["store_id"], x=prof_df["orders_per_night"], orientation="h", marker_color=t["green"], name="Profitable now", hovertemplate="%{y}: %{x:.1f} orders/night<extra></extra>")
            fig_st.add_scatter(y=st_df["store_id"], x=st_df["breakeven_per_night"], mode="markers", marker=dict(size=10, color=t["day"], symbol="circle"), name="Current Break-Even / Night", hovertemplate="%{y} current BE: %{x:.1f} orders/night<extra></extra>")
            fig_st.add_scatter(y=st_df["store_id"], x=st_df["fee_breakeven_per_night"], mode="markers", marker=dict(size=10, color=t["night"], symbol="diamond"), name="With ₹25 Fee Break-Even / Night", hovertemplate="%{y} ₹25-fee BE: %{x:.1f} orders/night<extra></extra>")
            fig_st.update_layout(title="Night Store Volume vs. Current & ₹25-Fee Break-Even", xaxis_title="Orders per Night", yaxis_title="Store", yaxis=dict(categoryorder="array", categoryarray=st_df["store_id"].tolist()[::-1]), height=500)
            st.plotly_chart(th.apply_plotly_theme(fig_st, dark_mode), width="stretch")

            show_st = st_df[["store_id", "city", "orders", "orders_per_night", "breakeven_per_night", "fee_breakeven_per_night", "avg_cm0", "actual_store_cost", "profit"]].copy()
            show_st["orders"] = show_st["orders"].map(lambda x: f"{x:,}")
            show_st["orders_per_night"] = show_st["orders_per_night"].map(lambda x: f"{x:.1f}")
            show_st["breakeven_per_night"] = show_st["breakeven_per_night"].map(lambda x: f"{x:.1f}")
            show_st["fee_breakeven_per_night"] = show_st["fee_breakeven_per_night"].map(lambda x: f"{x:.1f}")
            show_st["avg_cm0"] = show_st["avg_cm0"].map(fmt_inr)
            show_st["actual_store_cost"] = show_st["actual_store_cost"].map(fmt_inr)
            show_st["profit"] = show_st["profit"].map(fmt_inr)
            show_st.columns = ["Store", "City", "Orders", "Ord/Night", "BE (Now)", "BE (₹25)", "Margin Before Store Cost", "Store Cost", "Profit"]
            st.markdown(th.render_html_table(show_st, status_cols=("Profit",)), unsafe_allow_html=True)
        with st.expander("How calculated"):
            st.write("Store cost uses actual fixed cost (`nights × ₹2,300`) across selected post-launch nights (ignores experiment-group filter). Current break-even is `2300 / avg_margin_before_store_cost`; ₹25-fee break-even uses the control group's 8-week city average.")

# --- TAB 5: SCENARIO ---
with tabs[4]:
    st.caption("What this shows: Interactive 8-week profit simulator and city break-even retention explorer (ignores sidebar filters).")
    st.subheader(":material/tune: Night Delivery What-If Scenario")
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
        st.session_state["wi_retention"] = 93.1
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
        open_cities = set(stores_all.loc[stores_all["store_id"].isin(open_stores), "city"])
        paused_cities = [c for c in ALL_CITIES if c not in open_cities]
        paused_txt = f" ({', '.join(paused_cities)} paused)" if paused_cities else ""
        st.write(f"Finding: With {wi['open_store_count']} open stores{paused_txt} at a ₹{night_fee} fee and {retention:.1f}% demand retained, projected 8-week profit is {fmt_inr(wi['projected_profit'])} (vs. actual {fmt_inr(wi['actual_profit'])}).")

        m1, m2, m3 = st.columns(3)
        m1.metric(":material/calculate: Scenario 8w Profit", fmt_inr(wi["projected_profit"]), delta=f"{fmt_inr(wi['projected_profit'] - wi['actual_profit'])} vs actual", border=True)
        m2.metric(":material/history: Actual 8w Profit", fmt_inr(wi["actual_profit"]), border=True)
        m3.metric(":material/shopping_cart: Projected Orders", f"{wi['projected_orders']:,.0f}", border=True)

        if not wi["by_store"].empty:
            bs = wi["by_store"].copy()
            bs["actual_orders"] = bs["actual_orders"].map(lambda x: f"{int(x):,}")
            bs["city_cm0"] = bs["city_cm0"].map(fmt_inr)
            bs["projected_orders"] = bs["projected_orders"].map(lambda x: f"{x:,.0f}")
            bs["projected_profit"] = bs["projected_profit"].map(fmt_inr)
            bs.columns = ["Store", "City", "Actual Orders", "Margin Before Store Cost", "Projected Orders", "Projected Profit"]
            st.markdown(th.render_html_table(bs, status_cols=("Projected Profit",)), unsafe_allow_html=True)

    st.subheader(":material/show_chart: Break-Even Explorer (₹25 Fee, ₹2,300/Night)")
    curves, be_df = m.breakeven_explorer(orders_all, store_cost_night)
    st.write(
        f"Finding: At ₹25 fee and ₹{store_cost_night:,}/night store cost, Bengaluru breaks even near {be_df.loc['Bengaluru', 'breakeven_retention_pct']:.1f}% retention "
        f"and Mumbai near {be_df.loc['Mumbai', 'breakeven_retention_pct']:.1f}%, while Gurugram ({be_df.loc['Gurugram', 'breakeven_retention_pct']:.0f}%) "
        f"and Hyderabad ({be_df.loc['Hyderabad', 'breakeven_retention_pct']:.0f}%) need over 160% and do not break even in the 50%–110% range."
    )
    fig_be = px.line(
        curves, x="retention_pct", y="profit", color="city",
        color_discrete_map={"Bengaluru": t["green"], "Mumbai": t["day"], "Gurugram": t["night"], "Hyderabad": t["red"]},
        markers=True,
        title="8-Week City Profit vs. Demand Retained (50%–110%)",
        labels={"retention_pct": "Demand Retained (%)", "profit": "8-Week Profit (₹)", "city": "City"},
    )
    fig_be.add_hline(y=0, line_dash="dash", line_color=t["muted"])
    fig_be.add_vline(x=retention, line_dash="dot", line_color=t["night"], annotation_text=f"Slider: {retention:.1f}%")
    st.plotly_chart(th.apply_plotly_theme(fig_be, dark_mode), width="stretch")
    with st.expander("How calculated"):
        st.write("`profit = sum(store_orders * retention * city_margin_before_store_cost - 56 * store_cost)`. Break-even retention solves `profit = 0` per city.")

# --- TAB 6: EXPERIMENT ---
with tabs[5]:
    st.caption("What this shows: Randomized free-delivery experiment metrics across all 42,000 assigned users (ignores sidebar filters).")
    st.subheader(":material/science: Free-Delivery Experiment Readout")
    exp_m_tab = exp_summary.set_index("metric")
    exp_lift_pct = 100.0 * exp_m_tab.loc["night_orders", "diff"] / exp_m_tab.loc["night_orders", "control_mean"]
    w8_lift_val = exp_weekly.loc[exp_weekly["period"] == "week_8", "lift_pct"].iloc[0]
    cm0_drop = abs(exp_m_tab.loc["all_cm0", "diff"])
    st.write(f"Finding: Free delivery lifted night orders by +{exp_lift_pct:.2f}%, but the lift faded to {abs(w8_lift_val):.1f}% by Week 8 and lowered total margin before store cost by {fmt_inr(cm0_drop)} per user.")
    st.caption(f"SRM p = {fmt_p(exp_m_tab.loc['srm', 'p_value'])}; pre-orders balance p = {fmt_p(exp_m_tab.loc['pre_orders', 'p_value'])}.")

    name_map = {
        "pre_orders": "Pre-launch orders / user", "pre_gmv": "Pre-launch GMV / user",
        "night_conv": "Night conversion", "night_orders": "Night orders / user",
        "day_orders": "Day orders / user", "all_orders": "All orders / user",
        "night_aov": "Night AOV (delta method)", "all_aov": "All AOV (delta method)",
        "night_cm0": "Night margin before store cost / user",
        "all_cm0": "Total margin before store cost / user (Primary)",
        "all_orders_cuped": "All orders / user (CUPED)",
        "all_cm0_cuped": "Total margin before store cost / user (CUPED)",
    }
    disp = exp_summary[exp_summary["metric"] != "srm"].copy()
    disp["Metric"] = disp["metric"].map(lambda x: name_map.get(x, x))
    disp["Free Delivery"] = disp["free_mean"].map(lambda x: f"{x:.4f}")
    disp["Control"] = disp["control_mean"].map(lambda x: f"{x:.4f}")
    disp["Difference"] = disp["diff"].map(lambda x: f"{x:+.4f}")
    disp["95% CI"] = disp.apply(lambda r: f"[{r['ci_low']:+.3f}, {r['ci_high']:+.3f}]", axis=1)
    disp["p-value"] = disp["p_value"].map(fmt_p)
    disp["Var. Reduction"] = disp["var_reduction"].map(lambda v: "—" if str(v) == "nan" else f"{100*v:.1f}%")
    st.markdown(th.render_html_table(disp[["Metric", "Free Delivery", "Control", "Difference", "95% CI", "p-value", "Var. Reduction"]]), unsafe_allow_html=True)

    w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
    fig_exp = go.Figure(go.Scatter(
        x=[f"W{i}" for i in range(1, 9)], y=w_only["lift_pct"],
        error_y=dict(type="data", symmetric=False, array=w_only["lift_ci_high"] - w_only["lift_pct"], arrayminus=w_only["lift_pct"] - w_only["lift_ci_low"]),
        mode="lines+markers", line=dict(color=t["night"], width=2.5), name="Night Orders Lift (%)",
        hovertemplate="%{x}: %{y:.1f}% lift<extra></extra>",
    ))
    fig_exp.add_hline(y=0, line_dash="dash", line_color=t["muted"])
    fig_exp.update_layout(title="Weekly Free-Delivery Lift in Night Orders / User (95% CI)", yaxis_title="Lift (%)", xaxis_title="Week")
    st.plotly_chart(th.apply_plotly_theme(fig_exp, dark_mode), width="stretch")
    with st.expander("How calculated"):
        st.write("Welch t-test on assigned users (`N = 42,000`), delta-method CI for AOV ratios, and CUPED variance reduction using pre-launch baselines.")

# --- TAB 7: FORECAST ---
with tabs[6]:
    st.caption("What this shows: 4-week night demand forecast assuming equal split across each city's 4 night stores (ignores sidebar filters).")
    st.subheader(":material/trending_up: 4-Week Night Demand Forecast")
    fc_city = m.forecast_city_summary(fc_28d, orders_all, retention_pct=93.1)
    mum_r = fc_city[fc_city["city"] == "Mumbai"].iloc[0]
    st.write(f"Finding: Mumbai reaches {mum_r['full_per_store']:.1f} orders/store/night only at full demand; at 93.1% retention it drops to {mum_r['retained_per_store']:.1f}, below its {mum_r['fee_breakeven']:.1f} break-even.")

    fig_fc = go.Figure()
    fig_fc.add_bar(x=fc_city["city"], y=fc_city["full_per_store"], marker_color=t["night"], name="Full Demand (100%)", hovertemplate="%{x} full: %{y:.1f} orders/store/night<extra></extra>")
    fig_fc.add_bar(x=fc_city["city"], y=fc_city["retained_per_store"], marker_color=t["day"], name="At 93.1% Retention", hovertemplate="%{x} 93.1%: %{y:.1f} orders/store/night<extra></extra>")
    fig_fc.add_scatter(x=fc_city["city"], y=fc_city["fee_breakeven"], mode="markers", marker=dict(size=12, color=t["red"], symbol="diamond"), name="₹25 Fee Break-Even (~37)", hovertemplate="%{x} BE: %{y:.1f} orders/store/night<extra></extra>")
    fig_fc.update_layout(barmode="group", title="4-Week Forecast: Full vs. 93.1% Retained Demand vs. ₹25 Break-Even", yaxis_title="Orders / Store / Night", xaxis_title="City")
    st.plotly_chart(th.apply_plotly_theme(fig_fc, dark_mode), width="stretch")

    fc_disp = fc_city[["city", "full_orders_per_day", "full_per_store", "retained_per_store", "fee_breakeven", "full_status", "retained_status"]].copy()
    for c in ("full_orders_per_day", "full_per_store", "retained_per_store", "fee_breakeven"):
        fc_disp[c] = fc_disp[c].map(lambda x: f"{x:.1f}")
    fc_disp.columns = ["City", "Forecast / Day (100%)", "Per Store (100%)", "Per Store (93.1%)", "₹25 Break-Even", "Status (100%)", "Status (93.1%)"]
    st.markdown(th.render_html_table(fc_disp, status_cols=("Status (100%)", "Status (93.1%)")), unsafe_allow_html=True)

    bt_disp = fc_backtest.copy()
    bt_disp["mae"] = bt_disp["mae"].map(lambda x: f"{x:.2f}")
    bt_disp["mape"] = bt_disp["mape"].map(lambda x: f"{x:.2f}%")
    bt_disp.columns = ["Forecast Method", "MAE (orders/day)", "MAPE"]
    st.markdown(th.render_html_table(bt_disp), unsafe_allow_html=True)
    with st.expander("How calculated"):
        st.write("Rolling weekly backtest (training on weeks 1–k for k = 4..7 to predict weeks 5–8) selects the 4-week weekday average (`MAE = 9.95`), then scales by 93.1% to reflect fee retention.")

# --- TAB 8: RECORDS ---
with tabs[7]:
    st.caption("What this shows: Drill-down from city to store, date, and paginated individual delivered orders (50 rows per page).")
    st.subheader(":material/table_view: Order Records & Drill-Down")
    if filtered.empty:
        st.warning("No orders match the current filters.")
    else:
        city_sum = m.drilldown_summary(filtered, "city")
        st.write(f"Finding: Filtered selection contains {city_sum['orders'].sum():,} delivered orders across {len(city_sum)} cities.")
        c_disp = city_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            c_disp[col] = c_disp[col].map(fmt_inr)
        c_disp["orders"] = c_disp["orders"].map(lambda x: f"{x:,}")
        c_disp.columns = ["City", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.markdown(th.render_html_table(c_disp, status_cols=("Net Margin",)), unsafe_allow_html=True)
        dd_city = st.selectbox("Select City", city_sum["city"].tolist())

        city_df = filtered[filtered["city"] == dd_city]
        store_sum = m.drilldown_summary(city_df, "store_id")
        s_disp = store_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            s_disp[col] = s_disp[col].map(fmt_inr)
        s_disp["orders"] = s_disp["orders"].map(lambda x: f"{x:,}")
        s_disp.columns = ["Store", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.markdown(th.render_html_table(s_disp, status_cols=("Net Margin",)), unsafe_allow_html=True)
        dd_store = st.selectbox("Select Store", store_sum["store_id"].tolist())

        store_df = city_df[city_df["store_id"] == dd_store]
        date_sum = m.drilldown_summary(store_df, "date").sort_values("date", ascending=False)
        d_disp = date_sum.copy()
        for col in ("gmv", "net_gmv", "cm0", "cm"):
            d_disp[col] = d_disp[col].map(fmt_inr)
        d_disp["orders"] = d_disp["orders"].map(lambda x: f"{x:,}")
        d_disp.columns = ["Date", "Orders", "GMV", "Net GMV", "Margin Before Store Cost", "Net Margin"]
        st.markdown(th.render_html_table(d_disp.head(20), status_cols=("Net Margin",)), unsafe_allow_html=True)
        dd_date = st.selectbox("Select Date", date_sum["date"].tolist())

        order_list = store_df[store_df["date"] == dd_date][
            ["order_id", "customer_id", "created_ist", "hour_band", "experiment_group", "gmv", "discount", "delivery_fee", "refund", "net_revenue", "rider_cost", "packaging", "store_cost", "cm0", "cm", "promised_minutes", "delivered_minutes"]
        ].sort_values("created_ist").reset_index(drop=True)

        total_rows = len(order_list)
        page_size = 50
        total_pages = max(1, (total_rows + page_size - 1) // page_size)
        page_num = st.number_input(f"Page (1–{total_pages}, {total_rows} orders total, 50/page)", min_value=1, max_value=total_pages, value=1, step=1, key="rec_page")
        start_idx = (int(page_num) - 1) * page_size
        page_df = order_list.iloc[start_idx : start_idx + page_size].copy()
        for col in ("gmv", "discount", "delivery_fee", "refund", "net_revenue", "rider_cost", "packaging", "store_cost", "cm0", "cm"):
            page_df[col] = page_df[col].map(fmt_inr)
        page_df.columns = ["Order ID", "Customer ID", "Timestamp (IST)", "Hour Band", "Group", "GMV", "Discount", "Fee", "Refund", "Net Rev", "Rider", "Pack", "Store Cost", "Margin Before Store Cost", "Net Margin", "Promised (m)", "Delivered (m)"]
        st.markdown(th.render_html_table(page_df, status_cols=("Net Margin",)), unsafe_allow_html=True)
        st.download_button("Download Orders CSV", order_list.to_csv(index=False).encode("utf-8"), file_name=f"orders_{dd_store}_{dd_date}.csv", mime="text/csv")
        st.caption("Store cost is allocated at the city's 8-week average per night order.")
        with st.expander("How calculated"):
            st.write("Aggregates cleaned, delivered orders from `app_data/orders.csv.gz` matching the active sidebar filters.")

st.markdown(
    f"""
    <div class="owl-footer">
        <strong>Source:</strong> Supplied Zippto dataset &nbsp;|&nbsp;
        <strong>Period:</strong> {DATA_PERIOD} &nbsp;|&nbsp;
        <a href="{REPO_URL}" target="_blank">GitHub Repository</a> &nbsp;|&nbsp;
        <a href="{REPORT_URL}" target="_blank">Full Report (PDF)</a> &nbsp;|&nbsp;
        Competition project on a supplied dataset
    </div>
    """,
    unsafe_allow_html=True,
)
