"""Tests for dashboard/metrics.py pure pandas functions."""

import pytest
from dashboard import metrics as m


@pytest.fixture(scope="module")
def data():
    orders = m.load_orders("app_data")
    stores = m.load_stores("app_data")
    return orders, stores


def test_default_since_launch_overview_matches_answers(data):
    orders, _ = data
    filtered = m.filter_orders(
        orders,
        cities=m.CITY_ORDER,
        hour_bands=m.BAND_ORDER,
        weeks=list(range(9, 17)),
        experiment_groups=["free_delivery", "control"],
    )
    kpis = m.overview_kpis(filtered)
    assert kpis["night"]["orders"] == 29343
    assert kpis["night"]["aov"] == pytest.approx(475.08, abs=0.01)
    assert kpis["night"]["margin_per_order"] == pytest.approx(-21.52, abs=0.01)
    assert kpis["night"]["on_time_pct"] == pytest.approx(80.31, abs=0.01)
    assert kpis["day"]["aov"] == pytest.approx(575.30, abs=0.01)
    assert kpis["day"]["margin_per_order"] == pytest.approx(97.17, abs=0.01)
    assert kpis["day"]["on_time_pct"] == pytest.approx(66.58, abs=0.01)


def test_empty_filter_handling(data):
    orders, stores = data
    empty = m.filter_orders(orders, [], m.BAND_ORDER, [9], ["control"])
    assert empty.empty
    kpis = m.overview_kpis(empty)
    assert kpis["night"] is None
    assert kpis["day"] is None
    wf, hm, _ = m.night_pnl(empty)
    assert wf == {}
    assert hm.empty
    assert m.store_performance(empty, stores).empty
    dd = m.drilldown_summary(empty, "city")
    assert dd.empty


def test_prelaunch_only_has_no_night_metrics(data):
    orders, stores = data
    pre = m.filter_orders(orders, m.CITY_ORDER, m.BAND_ORDER, list(range(1, 9)), ["free_delivery", "control"])
    kpis = m.overview_kpis(pre)
    assert kpis["night"] is None
    assert kpis["day"]["orders"] > 0
    assert m.store_performance(pre, stores).empty


def test_single_city_store_performance_filters_stores(data):
    orders, stores = data
    blr = m.filter_orders(orders, ["Bengaluru"], m.BAND_ORDER, list(range(9, 17)), ["free_delivery", "control"])
    st_df = m.store_performance(blr, stores)
    assert len(st_df) == 4
    assert set(st_df["city"]) == {"Bengaluru"}


def test_apply_recommended_plan(data):
    orders, stores = data
    params = m.recommended_what_if_params(stores)
    assert len(params["open_stores"]) == 8
    wi = m.what_if_scenario(orders, stores, **params)
    assert wi["projected_profit"] == pytest.approx(66647.51, abs=600.0)


def test_decision_tab_loads_in_apptest():
    import pathlib
    from streamlit.testing.v1 import AppTest

    app_path = pathlib.Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path, default_timeout=30)
    at.run()
    assert not at.exception
    # Home page renders 4 KPI metrics and 6 top nav buttons + Reset/Quick buttons
    assert len(at.metric) == 4


def test_themes_and_breakeven_explorer(data):
    import pathlib
    import plotly.graph_objects as go
    from streamlit.testing.v1 import AppTest
    from dashboard import theme as th

    orders, _ = data
    curves, be_df = m.breakeven_explorer(orders)
    assert len(curves) == 4 * 13
    assert be_df.loc["Bengaluru", "breakeven_retention_pct"] == pytest.approx(82.7, abs=0.2)
    assert be_df.loc["Mumbai", "breakeven_retention_pct"] == pytest.approx(92.7, abs=0.2)
    assert be_df.loc["Gurugram", "breakeven_retention_pct"] > 160.0
    assert be_df.loc["Hyderabad", "breakeven_retention_pct"] > 160.0

    for dark in (False, True):
        t = th.get_theme(dark)
        assert th.contrast_ratio(t["text"], t["bg"]) >= 4.5
        assert th.contrast_ratio(t["text"], t["card"]) >= 4.5
        assert th.contrast_ratio(t["text"], t["card_alt"]) >= 4.5
        assert th.contrast_ratio(t["muted"], t["card"]) >= 4.5
        assert th.contrast_ratio(t["accent_text"], t["accent"]) >= 4.5
        css = th.css_vars_block(dark_mode=dark)
        assert "--bg:" in css
        fig = th.apply_plotly_theme(go.Figure(), dark_mode=dark)
        assert fig.layout.paper_bgcolor == t["card"]

    app_path = pathlib.Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path, default_timeout=30)
    at.session_state["dark_mode"] = True
    at.run()
    assert not at.exception


def test_planner_store_cost_matches_2300():
    import pathlib
    from streamlit.testing.v1 import AppTest

    app_path = pathlib.Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path, default_timeout=30)
    at.session_state["nav_page"] = "Planner"
    at.run()
    assert not at.exception
    assert at.number_input[0].value == 2300
    assert "₹2,300" in at.markdown[2].value or any("2,300" in el.value for el in at.caption)


def test_forecast_retained_mumbai_below_breakeven(data):
    import pandas as pd
    orders, _ = data
    fc_28d = pd.read_csv("outputs/forecast_28d.csv")
    fc = m.forecast_city_summary(fc_28d, orders, retention_pct=93.1).set_index("city")
    assert fc.loc["Mumbai", "full_per_store"] == pytest.approx(39.4, abs=0.2)
    assert fc.loc["Mumbai", "retained_per_store"] == pytest.approx(36.7, abs=0.2)
    assert fc.loc["Mumbai", "retained_per_store"] < fc.loc["Mumbai", "fee_breakeven"]
    assert fc.loc["Mumbai", "retained_status"] == "Fail"


def test_filter_combinations_and_stores_ignore_group(data):
    orders, stores = data
    # Mumbai only night margin = -9.41
    mum = m.filter_orders(orders, ["Mumbai"], ["night"], list(range(9, 17)), ["free_delivery", "control"])
    assert m.overview_kpis(mum)["night"]["margin_per_order"] == pytest.approx(-9.41, abs=0.01)

    # Control only night margin = -8.29
    ctrl = m.filter_orders(orders, m.CITY_ORDER, ["night"], list(range(9, 17)), ["control"])
    assert m.overview_kpis(ctrl)["night"]["margin_per_order"] == pytest.approx(-8.29, abs=0.01)

    # Stores tab ignores experiment_group (uses ALL_GROUPS), leaving 1 of 16 profitable
    st_all_groups = m.store_performance(
        m.filter_orders(orders, m.CITY_ORDER, m.BAND_ORDER, list(range(9, 17)), ["free_delivery", "control"]),
        stores,
    )
    assert int((st_all_groups["profit"] > 0).sum()) == 1


def test_store_performance_and_what_if(data):
    orders, stores = data
    post = m.filter_orders(orders, m.CITY_ORDER, m.BAND_ORDER, list(range(9, 17)), ["free_delivery", "control"])
    st_df = m.store_performance(post, stores)
    assert len(st_df) == 16
    assert st_df.loc[st_df["profit"] > 0, "store_id"].tolist() == ["SBEN01"]

    blr_mum = stores.loc[
        (stores["night_enabled"].astype(str) == "True") & (stores["city"].isin(["Bengaluru", "Mumbai"])),
        "store_id",
    ].tolist()
    wi = m.what_if_scenario(orders, stores, blr_mum, night_fee=25, retention_pct=93.1, store_cost_per_night=2300.0)
    assert wi["projected_profit"] == pytest.approx(66647.51, abs=500.0)
    assert wi["actual_profit"] == pytest.approx(-631513.43, abs=10.0)
