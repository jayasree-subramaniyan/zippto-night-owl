"""Night Owl — Clean, minimal warm web-app UI (UI only)."""

import base64
import importlib
import pathlib

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import metrics as m
from dashboard import theme as th

# Reload local modules so Streamlit Cloud hot-reloads never use stale sys.modules.
importlib.reload(m)
importlib.reload(th)

HERE = pathlib.Path(__file__).resolve().parent
LOGO_PATH = HERE / "assets" / "logo_owl.png"
CSS_PATH = HERE / "dashboard" / "style.css"

st.set_page_config(
    page_title="Night Owl",
    page_icon=str(LOGO_PATH),
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "dark_mode" not in st.session_state:
    st.session_state["dark_mode"] = False
if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home"

dark_mode = st.session_state["dark_mode"]
t = th.get_theme(dark_mode)
st.markdown(th.css_vars_block(dark_mode), unsafe_allow_html=True)
st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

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

ALL_CITIES = m.CITY_ORDER
ALL_BANDS = m.BAND_ORDER
ALL_GROUPS = sorted(orders_all["experiment_group"].dropna().unique().tolist())


def reset_filters():
    """Restore right-card filters to default since-launch state."""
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

NAV_ITEMS = [
    ("Home", ":material/home:"),
    ("Performance", ":material/monitoring:"),
    ("Economics", ":material/payments:"),
    ("Planner", ":material/tune:"),
    ("Experiment", ":material/science:"),
    ("Records", ":material/table_view:"),
]
PAGE_TO_LABEL = {name: f"{icon} {name}" for name, icon in NAV_ITEMS}

# Detect phone browser from User-Agent header to collapse Filters by default on mobile.
_ua = ""
try:
    _ua = (st.context.headers.get("User-Agent") or "").lower()
except Exception:
    _ua = ""
IS_PHONE = any(k in _ua for k in ("iphone", "android", "mobile"))

# --- TOP NAVIGATION BAR ---
with st.container(key="topnav"):
    bar_l, bar_r, bar_t = st.columns([1.3, 7.5, 1.2], vertical_alignment="center")
    with bar_l:
        st.markdown(
            f'<div class="owl-brand"><img src="data:image/png;base64,{LOGO_B64}" width="28" height="28" alt="Night Owl" />'
            f'<span class="owl-brand-name">Night Owl</span></div>',
            unsafe_allow_html=True,
        )
    with bar_r:
        st.radio(
            "Navigation",
            [name for name, _ in NAV_ITEMS],
            format_func=lambda p: PAGE_TO_LABEL[p],
            horizontal=True,
            label_visibility="collapsed",
            key="nav_page",
        )
    with bar_t:
        st.toggle("Dark mode", key="dark_mode")

page = st.session_state["nav_page"]
filter_active_page = page in ("Performance", "Economics", "Records")

# --- 75% MAIN CONTENT / 25% RIGHT PANEL ---
main_col, right_col = st.columns([3, 1], gap="large")

with right_col:
    with st.container(key="filters"):
        if filter_active_page:
            with st.expander(":material/filter_alt: Filters", expanded=not IS_PHONE):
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
        else:
            sel_cities = st.session_state.get("sel_cities", ALL_CITIES)
            sel_bands = st.session_state.get("sel_bands", ALL_BANDS)
            w_start, w_end = st.session_state.get("week_range", (9, 16))
            sel_weeks = list(range(w_start, w_end + 1))
            sel_groups = st.session_state.get("sel_groups", ALL_GROUPS)
            with st.container(border=True):
                st.markdown("**:material/info: Key facts**")
                st.write(f"Filters do not apply on **{page}**.")
                st.caption(f"**Period:** {DATA_PERIOD}")
                st.caption("**Night band:** 00:00–03:59 IST")
                st.caption("**Store cost:** ₹2,300 / night store")

filtered = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, sel_groups)

# --- MAIN PAGE CONTENT ---
with main_col:
    st.caption(f"You are here: {page}")
    if page == "Home":
        st.title("Home")
        st.subheader("Is night delivery making money?")
        cs = dec["city_split"]
        st_all = dec["stores"]
        night_band = dec["by_band"].loc["night"]
        exp_m = exp_summary.set_index("metric")
        rec_wi = m.what_if_scenario(orders_all, stores_all, **m.recommended_what_if_params(stores_all))
        city_actual = st_all.groupby("city", as_index=False).agg(ord_night=("orders_per_night", "mean"), be_fee=("fee_breakeven_orders_per_night", "mean")).set_index("city")

        st.write(
            f"No: night orders lose {fmt_inr(abs(night_band['cm']))}/order after fixed store cost, so Zippto should "
            f"charge ₹25, keep Bengaluru, put Mumbai on 4-week probation, and pause Gurugram & Hyderabad."
        )

        def _city_card(city, badge, bcls, prof, w58, on, be):
            return (
                f'<div class="owl-card"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
                f'<strong>{city}</strong><span class="owl-badge {bcls}">{badge}</span></div>'
                f'<div style="font-size:1.1rem;font-weight:700;margin-bottom:4px;">{prof}</div>'
                f'<div style="font-size:0.82rem;color:var(--muted);">W5–8: {w58} | {on:.1f} vs {be:.1f} BE</div></div>'
            )

        c1, c2 = st.columns(2)
        c1.markdown(_city_card("Bengaluru", "Keep", "owl-badge-keep", fmt_inr(cs.loc[("weeks_1_8", "Bengaluru"), "profit"]), fmt_inr(cs.loc[("weeks_5_8", "Bengaluru"), "profit"]), city_actual.loc["Bengaluru", "ord_night"], city_actual.loc["Bengaluru", "be_fee"]), unsafe_allow_html=True)
        c2.markdown(_city_card("Mumbai", "Probation (4w)", "owl-badge-prob", fmt_inr(cs.loc[("weeks_1_8", "Mumbai"), "profit"]), fmt_inr(cs.loc[("weeks_5_8", "Mumbai"), "profit"]), city_actual.loc["Mumbai", "ord_night"], city_actual.loc["Mumbai", "be_fee"]), unsafe_allow_html=True)
        c3, c4 = st.columns(2)
        c3.markdown(_city_card("Gurugram", "Pause", "owl-badge-pause", "4 / 4 stores fail", "Negative", city_actual.loc["Gurugram", "ord_night"], city_actual.loc["Gurugram", "be_fee"]), unsafe_allow_html=True)
        c4.markdown(_city_card("Hyderabad", "Pause", "owl-badge-pause", "4 / 4 stores fail", "Negative", city_actual.loc["Hyderabad", "ord_night"], city_actual.loc["Hyderabad", "be_fee"]), unsafe_allow_html=True)

        k1, k2 = st.columns(2)
        k1.metric(":material/dark_mode: Night Margin / Order", fmt_inr(night_band["cm"]), border=True)
        k2.metric(":material/store: Profitable Stores", f"{int(st_all['pass_actual'].sum())} / {len(st_all)}", border=True)
        k3, k4 = st.columns(2)
        k3.metric(":material/person: Free Delivery: Margin / User", fmt_inr(exp_m.loc["all_cm0", "diff"]), border=True)
        k4.metric(":material/savings: Recommended Plan (8w)", fmt_inr(rec_wi["projected_profit"]), border=True)

        def _go_to(target):
            st.session_state["nav_page"] = target

        q1, q2, q3 = st.columns(3)
        q1.button(":material/payments: Open Economics", width="stretch", on_click=_go_to, args=("Economics",))
        q2.button(":material/tune: Open Planner", width="stretch", on_click=_go_to, args=("Planner",))
        q3.button(":material/science: Open Experiment", width="stretch", on_click=_go_to, args=("Experiment",))

        e1, e2, e3 = st.columns(3)
        with e1:
            st.markdown("**1. Store cost flips night negative**")
            fig_e1 = go.Figure(go.Bar(x=["Pre-Store", "Store Cost", "Net Margin"], y=[night_band["cm0"], -night_band["store_cost"], night_band["cm"]], marker_color=[t["green"], t["red"], t["red"]], text=[fmt_inr(night_band["cm0"]), fmt_inr(-night_band["store_cost"]), fmt_inr(night_band["cm"])], textposition="outside"))
            fig_e1.update_layout(height=220, margin=dict(t=24, b=28, l=50, r=12), yaxis_title="₹ / order", yaxis_range=[-95, 78])
            st.plotly_chart(th.apply_plotly_theme(fig_e1, dark_mode), width="stretch", theme=None)
        with e2:
            st.markdown("**2. Free-delivery lift faded to 0%**")
            w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
            fig_e2 = go.Figure(go.Scatter(x=[f"W{i}" for i in range(1, 9)], y=w_only["lift_pct"], mode="lines+markers", line=dict(color=t["night"], width=2.5)))
            fig_e2.add_hline(y=0, line_dash="dash", line_color=t["muted"])
            fig_e2.update_layout(height=220, margin=dict(t=24, b=28, l=50, r=12), yaxis_title="Lift (%)")
            st.plotly_chart(th.apply_plotly_theme(fig_e2, dark_mode), width="stretch", theme=None)
        with e3:
            st.markdown("**3. No daytime habit spillover**")
            db_chg = dec["day_beh"].iloc[2]
            fig_e3 = go.Figure(go.Bar(x=["Night Adopters", "Non-Adopters"], y=[db_chg["adopters_mean"], db_chg["others_mean"]], marker_color=[t["night"], t["day"]], text=[f"{db_chg['adopters_mean']:+.3f}", f"{db_chg['others_mean']:+.3f}"], textposition="outside"))
            fig_e3.update_layout(height=220, margin=dict(t=24, b=28, l=54, r=12), yaxis_title="Day order change", yaxis_range=[-0.05, 0.07])
            st.plotly_chart(th.apply_plotly_theme(fig_e3, dark_mode), width="stretch", theme=None)

        st.caption("Main risk: Mumbai lost -₹2,862.48 in W5–8 at 93.1% retention; pausing Gurugram/Hyderabad could affect multi-band users (untested).")
        with st.expander("How calculated"):
            st.write("City profits use `orders * 0.931 * control_margin_before_store_cost - (4 * nights * 2300)`.")

    elif page == "Performance":
        st.title("Performance")
        if filtered.empty:
            st.warning("No orders match the current filters.")
        else:
            kpis = m.overview_kpis(filtered)
            n_k, d_k = kpis["night"], kpis["day"]
            if n_k and d_k:
                st.write(f"Night orders average {fmt_inr(n_k['aov'])} AOV and {fmt_inr(n_k['margin_per_order'])} margin/order, while day orders earn {fmt_inr(d_k['margin_per_order'])}/order.")
            elif n_k:
                st.write(f"Selected night orders ({n_k['orders']:,}) average {fmt_inr(n_k['aov'])} AOV and {fmt_inr(n_k['margin_per_order'])} margin/order.")
            else:
                st.write(f"Selected day orders ({d_k['orders']:,}) average {fmt_inr(d_k['aov'])} AOV and {fmt_inr(d_k['margin_per_order'])} margin/order.")
            st.caption("Night promise is 15 min vs. 10 min for day. Store cost is allocated at the city's 8-week average per night order.")

            col_n, col_d = st.columns(2)
            for col, band_key, title in [(col_n, "night", ":material/dark_mode: Night (00:00–03:59)"), (col_d, "day", ":material/wb_sunny: Day (04:00–23:59)")]:
                k = kpis[band_key]
                with col:
                    st.markdown(f"**{title}**")
                    if k is None:
                        st.info("No night orders in selection (launched Week 9)." if band_key == "night" else "No day orders in selection.")
                        continue
                    r1 = st.columns(2)
                    r1[0].metric(":material/shopping_bag: Orders", f"{k['orders']:,}", border=True)
                    r1[1].metric(":material/receipt_long: AOV", fmt_inr(k["aov"]), border=True)
                    st.metric(":material/currency_rupee: GMV", fmt_inr(k["gmv"]), border=True)
                    st.metric(":material/account_balance_wallet: Net GMV", fmt_inr(k["net_gmv"]), border=True)
                    r3 = st.columns(2)
                    r3[0].metric(":material/trending_up: Margin / Order", fmt_inr(k["margin_per_order"]), border=True)
                    r3[1].metric(":material/repeat: Repeat (2+)", f"{k['repeat_rate']:.2f}%", border=True)
                    st.metric(":material/schedule: On-time %", f"{k['on_time_pct']:.2f}%", border=True)

            trends = m.weekly_trends(filtered)
            if not trends.empty:
                tm = st.selectbox("Weekly Trend Metric", [("orders", "Orders"), ("gmv", "GMV (₹)"), ("net_gmv", "Net GMV (₹)"), ("aov", "AOV (₹)"), ("margin_per_order", "Margin per Order (₹)"), ("repeat_rate", "Repeat Rate (%)"), ("on_time_pct", "On-time %")], format_func=lambda x: x[1])
                fig = px.line(trends, x="week_label", y=tm[0], color="band", color_discrete_map={"night": t["night"], "day": t["day"]}, markers=True, title=f"Weekly {tm[1]}: Night vs. Day", labels={"week_label": "Week", tm[0]: tm[1], "band": "Band"})
                st.plotly_chart(th.apply_plotly_theme(fig, dark_mode), width="stretch", theme=None)
            with st.expander("How calculated"):
                st.write("Computed on delivered orders matching the right-panel filters.")

    elif page == "Economics":
        st.title("Economics")
        sub = st.tabs([":material/payments: Night Economics", ":material/storefront: Stores"])
        with sub[0]:
            if filtered.empty:
                st.warning("No orders match the current filters.")
            else:
                wf, hm, verdict = m.night_pnl(filtered)
                st.write(verdict)
                c1, c2 = st.columns(2)
                with c1:
                    if wf:
                        fig_wf = go.Figure(go.Waterfall(
                            x=["Net Rev", "Rider", "Pack", "Pre-Store", "Store", "Margin"],
                            measure=["absolute", "relative", "relative", "total", "relative", "total"],
                            y=[wf["net_revenue"], -wf["rider_cost"], -wf["packaging"], 0, -wf["store_cost"], 0],
                            increasing=dict(marker_color=t["green"]), decreasing=dict(marker_color=t["red"]), totals=dict(marker_color=t["night"]),
                            text=[fmt_inr(wf["net_revenue"]), fmt_inr(-wf["rider_cost"]), fmt_inr(-wf["packaging"]), fmt_inr(wf["cm0"]), fmt_inr(-wf["store_cost"]), fmt_inr(wf["cm"])],
                            textposition="outside",
                        ))
                        fig_wf.update_layout(title="Night Order Margin Waterfall (₹ / order)", yaxis_title="INR (₹)", margin=dict(t=45, b=36, l=64, r=16))
                        fig_wf.update_xaxes(tickangle=0, tickfont=dict(size=10))
                        st.plotly_chart(th.apply_plotly_theme(fig_wf, dark_mode), width="stretch", theme=None, config={"displayModeBar": False})
                    else:
                        st.warning("No night orders in selection.")
                with c2:
                    if not hm.empty:
                        fig_hm = px.imshow(hm, text_auto=".2f", color_continuous_scale=[t["red"], "#FEF3C7", t["green"]], color_continuous_midpoint=0, labels={"x": "Hour Band", "y": "City", "color": "Margin (₹)"}, title="Margin / Order (₹): City × Band")
                        fig_hm.update_layout(coloraxis_colorbar=dict(thickness=10, len=0.75), margin=dict(t=45, b=36, l=64, r=4))
                        fig_hm.update_xaxes(tickangle=0, tickfont=dict(size=9), tickmode="array", tickvals=list(hm.columns), ticktext=["Night", "Morn", "Aftn", "Eve", "Late"][: len(hm.columns)])
                        st.plotly_chart(th.apply_plotly_theme(fig_hm, dark_mode), width="stretch", theme=None, config={"displayModeBar": False})
                st.caption("Store cost is allocated at the city's 8-week average per night order.")
                with st.expander("How calculated"):
                    st.write("`Net revenue = 0.22*(GMV - discount) + delivery_fee`. `Net margin = net_revenue - rider - packaging - store_cost`.")
        with sub[1]:
            st.caption("Store cost applies to the whole store, so the experiment-group filter does not apply here.")
            sf = m.filter_orders(orders_all, sel_cities, sel_bands, sel_weeks, ALL_GROUPS)
            if sf.empty:
                st.warning("No orders match the current filters.")
            else:
                st_df = m.store_performance(sf, stores_all)
                if st_df.empty:
                    st.info("No night-store data in selection (night launched Week 9).")
                else:
                    n_pass, n_tot = int((st_df["profit"] > 0).sum()), len(st_df)
                    active_c = sorted(st_df["city"].unique().tolist())
                    cnote = "Bengaluru stores pass only when the ₹25 fee raises margin before store cost." if "Bengaluru" in active_c else f"Selected scope ({', '.join(active_c)}) is below current break-even."
                    st.write(f"{n_pass} of {n_tot} night stores in {', '.join(active_c)} are profitable under current pricing; {cnote}")
                    be_map = m.fee_breakeven_by_city(orders_all)
                    st_df["fee_be"] = st_df["city"].map(be_map)
                    prof_df, loss_df = st_df[st_df["profit"] > 0], st_df[st_df["profit"] <= 0]
                    fig_st = go.Figure()
                    if not loss_df.empty:
                        fig_st.add_bar(y=loss_df["store_id"], x=loss_df["orders_per_night"], orientation="h", marker_color=t["red"], name="Loss now")
                    if not prof_df.empty:
                        fig_st.add_bar(y=prof_df["store_id"], x=prof_df["orders_per_night"], orientation="h", marker_color=t["green"], name="Profitable now")
                    fig_st.add_scatter(y=st_df["store_id"], x=st_df["breakeven_per_night"], mode="markers", marker=dict(size=10, color=t["day"], symbol="circle"), name="Current BE / Night")
                    fig_st.add_scatter(y=st_df["store_id"], x=st_df["fee_be"], mode="markers", marker=dict(size=10, color=t["night"], symbol="diamond"), name="With ₹25 Fee BE / Night")
                    fig_st.update_layout(title="Night Store Volume vs. Break-Even", xaxis_title="Orders / Night", yaxis_title="Store", yaxis=dict(categoryorder="array", categoryarray=st_df["store_id"].tolist()[::-1]), height=500, legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5), margin=dict(t=45, b=60, l=72, r=16))
                    st.plotly_chart(th.apply_plotly_theme(fig_st, dark_mode), width="stretch", theme=None)

                    s_disp = st_df[["store_id", "city", "orders", "orders_per_night", "breakeven_per_night", "fee_be", "avg_cm0", "actual_store_cost", "profit"]].copy()
                    s_disp["orders"] = s_disp["orders"].map(lambda x: f"{x:,}")
                    for c in ("orders_per_night", "breakeven_per_night", "fee_be"):
                        s_disp[c] = s_disp[c].map(lambda x: f"{x:.1f}")
                    for c in ("avg_cm0", "actual_store_cost", "profit"):
                        s_disp[c] = s_disp[c].map(fmt_inr)
                    s_disp.columns = ["Store", "City", "Orders", "Ord/Night", "BE (Now)", "BE (₹25)", "Margin Before Store Cost", "Store Cost", "Profit"]
                    st.markdown(th.render_html_table(s_disp, status_cols=("Profit",)), unsafe_allow_html=True)
                with st.expander("How calculated"):
                    st.write("Actual fixed cost = `nights × ₹2,300` per night store.")

    elif page == "Planner":
        st.title("Planner")
        sub = st.tabs([":material/tune: Scenario", ":material/show_chart: Break-even explorer", ":material/trending_up: Forecast"])
        night_store_ids = sorted(stores_all.loc[stores_all["night_enabled"].astype(str) == "True", "store_id"].tolist())
        rec_params = m.recommended_what_if_params(stores_all)

        def apply_rec():
            st.session_state["wi_stores"] = rec_params["open_stores"]
            st.session_state["wi_fee"] = rec_params["night_fee"]
            st.session_state["wi_retention"] = rec_params["retention_pct"]
            st.session_state["wi_cost"] = rec_params["store_cost_per_night"]

        if "wi_stores" not in st.session_state:
            st.session_state["wi_stores"] = night_store_ids
        if "wi_fee" not in st.session_state:
            st.session_state["wi_fee"] = 25
        if "wi_retention" not in st.session_state:
            st.session_state["wi_retention"] = 93.1
        if "wi_cost" not in st.session_state:
            st.session_state["wi_cost"] = 2300

        with sub[0]:
            st.button("Apply recommended plan (Keep BLR, Mumbai 4w probation, ₹25)", on_click=apply_rec)
            wc1, wc2 = st.columns(2)
            open_stores = wc1.multiselect("Open Night Stores", night_store_ids, key="wi_stores")
            night_fee = wc2.radio("Night Fee (₹)", [25, 0], horizontal=True, key="wi_fee")
            wc3, wc4 = st.columns(2)
            retention = wc3.slider("Demand Retained (%)", 50.0, 110.0, step=0.1, key="wi_retention")
            store_cost_night = wc4.number_input("Store Cost / Night (₹)", min_value=0, max_value=10000, step=100, key="wi_cost")

            if not open_stores:
                st.warning("Select at least one open night store.")
            else:
                wi = m.what_if_scenario(orders_all, stores_all, open_stores, night_fee, retention, store_cost_night)
                open_c = set(stores_all.loc[stores_all["store_id"].isin(open_stores), "city"])
                paused_c = [c for c in ALL_CITIES if c not in open_c]
                paused_txt = f" ({', '.join(paused_c)} paused)" if paused_c else ""
                st.write(f"With {wi['open_store_count']} open stores{paused_txt} at ₹{night_fee} and {retention:.1f}% retention, projected 8-week profit is {fmt_inr(wi['projected_profit'])}.")
                m1, m2, m3 = st.columns(3)
                m1.metric(":material/calculate: Scenario 8w Profit", fmt_inr(wi["projected_profit"]), delta=f"{fmt_inr(wi['projected_profit'] - wi['actual_profit'])} vs actual", border=True)
                m2.metric(":material/history: Actual 8w Profit", fmt_inr(wi["actual_profit"]), border=True)
                m3.metric(":material/shopping_cart: Projected Orders", f"{wi['projected_orders']:,.0f}", border=True)
                bs = wi["by_store"].copy()
                bs["actual_orders"] = bs["actual_orders"].map(lambda x: f"{int(x):,}")
                bs["city_cm0"] = bs["city_cm0"].map(fmt_inr)
                bs["projected_orders"] = bs["projected_orders"].map(lambda x: f"{x:,.0f}")
                bs["projected_profit"] = bs["projected_profit"].map(fmt_inr)
                bs.columns = ["Store", "City", "Actual Orders", "Margin Before Store Cost", "Projected Orders", "Projected Profit"]
                st.markdown(th.render_html_table(bs, status_cols=("Projected Profit",)), unsafe_allow_html=True)
            with st.expander("How calculated"):
                st.write("`profit = sum(store_orders * retention * city_margin_before_store_cost - 56 * store_cost)`.")

        with sub[1]:
            curves, be_df = m.breakeven_explorer(orders_all, store_cost_night)
            cur_ret = retention
            st.write(
                f"Bengaluru breaks even near {be_df.loc['Bengaluru', 'breakeven_retention_pct']:.1f}% retention and Mumbai near "
                f"{be_df.loc['Mumbai', 'breakeven_retention_pct']:.1f}%; Gurugram ({be_df.loc['Gurugram', 'breakeven_retention_pct']:.0f}%) "
                f"and Hyderabad ({be_df.loc['Hyderabad', 'breakeven_retention_pct']:.0f}%) exceed 160% and do not break even in this range."
            )
            fig_be = px.line(curves, x="retention_pct", y="profit", color="city", color_discrete_map={"Bengaluru": t["green"], "Mumbai": t["day"], "Gurugram": t["accent"], "Hyderabad": t["red"]}, markers=True, title="8-Week City Profit vs. Demand Retained (50%–110%)", labels={"retention_pct": "Demand Retained (%)", "profit": "8-Week Profit (₹)", "city": "City"})
            fig_be.add_hline(y=0, line_dash="dash", line_color=t["muted"])
            fig_be.add_vline(x=cur_ret, line_dash="dot", line_color=t["night"], annotation_text=f"Slider: {cur_ret:.1f}%")
            st.plotly_chart(th.apply_plotly_theme(fig_be, dark_mode), width="stretch", theme=None)
            with st.expander("How calculated"):
                st.write("Solves `orders * retention * control_margin_before_store_cost - (4 * 56 * store_cost) = 0` per city.")

        with sub[2]:
            fc_city = m.forecast_city_summary(fc_28d, orders_all, retention_pct=93.1)
            mum_r = fc_city[fc_city["city"] == "Mumbai"].iloc[0]
            st.write(f"Mumbai reaches {mum_r['full_per_store']:.1f} orders/store/night at full demand, but drops to {mum_r['retained_per_store']:.1f} at 93.1% retention (below {mum_r['fee_breakeven']:.1f} break-even).")
            fig_fc = go.Figure()
            fig_fc.add_bar(x=fc_city["city"], y=fc_city["full_per_store"], marker_color=t["night"], name="Full Demand (100%)")
            fig_fc.add_bar(x=fc_city["city"], y=fc_city["retained_per_store"], marker_color=t["day"], name="At 93.1% Retention")
            fig_fc.add_scatter(x=fc_city["city"], y=fc_city["fee_be"] if "fee_be" in fc_city else fc_city["fee_breakeven"], mode="markers", marker=dict(size=12, color=t["red"], symbol="diamond"), name="₹25 Fee Break-Even")
            fig_fc.update_layout(barmode="group", title="4-Week Forecast vs. ₹25 Break-Even", yaxis_title="Orders / Store / Night", xaxis_title="City", legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5), margin=dict(t=45, b=64, l=56, r=16))
            st.plotly_chart(th.apply_plotly_theme(fig_fc, dark_mode), width="stretch", theme=None)

            fc_disp = fc_city[["city", "full_orders_per_day", "full_per_store", "retained_per_store", "fee_breakeven", "full_status", "retained_status"]].copy()
            for c in ("full_orders_per_day", "full_per_store", "retained_per_store", "fee_breakeven"):
                fc_disp[c] = fc_disp[c].map(lambda x: f"{x:.1f}")
            fc_disp.columns = ["City", "Forecast / Day", "Per Store (100%)", "Per Store (93.1%)", "₹25 Break-Even", "Status (100%)", "Status (93.1%)"]
            st.markdown(th.render_html_table(fc_disp, status_cols=("Status (100%)", "Status (93.1%)")), unsafe_allow_html=True)
            with st.expander("How calculated"):
                st.write("Rolling weekly backtest (weeks 1–k for k = 4..7 predicting weeks 5–8) selects 4-week weekday average (`MAE = 9.95`), scaled by 93.1%.")

    elif page == "Experiment":
        st.title("Experiment")
        exp_m_tab = exp_summary.set_index("metric")
        exp_lift_pct = 100.0 * exp_m_tab.loc["night_orders", "diff"] / exp_m_tab.loc["night_orders", "control_mean"]
        w8_lift_val = exp_weekly.loc[exp_weekly["period"] == "week_8", "lift_pct"].iloc[0]
        cm0_drop = abs(exp_m_tab.loc["all_cm0", "diff"])
        st.write(f"Free delivery lifted night orders by +{exp_lift_pct:.2f}%, faded to {abs(w8_lift_val):.1f}% by Week 8, and lowered total margin before store cost by {fmt_inr(cm0_drop)} per user.")
        st.caption(f"SRM p = {fmt_p(exp_m_tab.loc['srm', 'p_value'])}; pre-orders balance p = {fmt_p(exp_m_tab.loc['pre_orders', 'p_value'])}.")

        name_map = {
            "pre_orders": "Pre-launch orders / user", "pre_gmv": "Pre-launch GMV / user",
            "night_conv": "Night conversion", "night_orders": "Night orders / user",
            "day_orders": "Day orders / user", "all_orders": "All orders / user",
            "night_aov": "Night AOV (delta)", "all_aov": "All AOV (delta)",
            "night_cm0": "Night margin before store cost / user",
            "all_cm0": "Total margin before store cost / user (Primary)",
            "all_orders_cuped": "All orders / user (CUPED)",
            "all_cm0_cuped": "Total margin before store cost / user (CUPED)",
        }
        disp = exp_summary[exp_summary["metric"] != "srm"].copy()
        disp["Metric"] = disp["metric"].map(lambda x: name_map.get(x, x))
        disp["Free"] = disp["free_mean"].map(lambda x: f"{x:.4f}")
        disp["Control"] = disp["control_mean"].map(lambda x: f"{x:.4f}")
        disp["Diff"] = disp["diff"].map(lambda x: f"{x:+.4f}")
        disp["95% CI"] = disp.apply(lambda r: f"[{r['ci_low']:+.3f}, {r['ci_high']:+.3f}]", axis=1)
        disp["p-value"] = disp["p_value"].map(fmt_p)
        disp["Var. Red."] = disp["var_reduction"].map(lambda v: "—" if str(v) == "nan" else f"{100*v:.1f}%")
        st.markdown(th.render_html_table(disp[["Metric", "Free", "Control", "Diff", "95% CI", "p-value", "Var. Red."]]), unsafe_allow_html=True)

        w_only = exp_weekly[exp_weekly["period"].str.startswith("week_")].copy()
        fig_exp = go.Figure(go.Scatter(x=[f"W{i}" for i in range(1, 9)], y=w_only["lift_pct"], error_y=dict(type="data", symmetric=False, array=w_only["lift_ci_high"] - w_only["lift_pct"], arrayminus=w_only["lift_pct"] - w_only["lift_ci_low"]), mode="lines+markers", line=dict(color=t["night"], width=2.5)))
        fig_exp.add_hline(y=0, line_dash="dash", line_color=t["muted"])
        fig_exp.update_layout(title="Weekly Free-Delivery Lift in Night Orders / User (95% CI)", yaxis_title="Lift (%)", xaxis_title="Week")
        st.plotly_chart(th.apply_plotly_theme(fig_exp, dark_mode), width="stretch", theme=None)
        with st.expander("How calculated"):
            st.write("Welch t-test on assigned users (`N = 42,000`), delta-method CI for AOV, and CUPED using pre-launch baselines.")

    elif page == "Records":
        st.title("Records")
        if filtered.empty:
            st.warning("No orders match the current filters.")
        else:
            city_sum = m.drilldown_summary(filtered, "city")
            st.write(f"Filtered selection contains {city_sum['orders'].sum():,} delivered orders across {len(city_sum)} cities.")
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
            total_pages = max(1, (total_rows + 49) // 50)
            page_num = st.number_input(f"Page (1–{total_pages}, {total_rows} orders, 50/page)", min_value=1, max_value=total_pages, value=1, step=1, key="rec_page")
            start_idx = (int(page_num) - 1) * 50
            page_df = order_list.iloc[start_idx : start_idx + 50].copy()
            for col in ("gmv", "discount", "delivery_fee", "refund", "net_revenue", "rider_cost", "packaging", "store_cost", "cm0", "cm"):
                page_df[col] = page_df[col].map(fmt_inr)
            page_df.columns = ["Order ID", "Customer ID", "Timestamp (IST)", "Hour Band", "Group", "GMV", "Discount", "Fee", "Refund", "Net Rev", "Rider", "Pack", "Store Cost", "Margin Before Store Cost", "Net Margin", "Promised (m)", "Delivered (m)"]
            st.markdown(th.render_html_table(page_df, status_cols=("Net Margin",)), unsafe_allow_html=True)
            st.download_button("Download Orders CSV", order_list.to_csv(index=False).encode("utf-8"), file_name=f"orders_{dd_store}_{dd_date}.csv", mime="text/csv")
            st.caption("Store cost is allocated at the city's 8-week average per night order.")
            with st.expander("How calculated"):
                st.write("Aggregates cleaned, delivered orders from `app_data/orders.csv.gz` matching the active filters.")
