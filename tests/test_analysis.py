"""Tests for Step 2: unit economics (Part A) and experiment readout (Part B)."""

import pathlib
import pytest

from analysis.unit_economics import run_unit_economics
from analysis.experiment import run_experiment

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
pytestmark = pytest.mark.skipif(
    not DATA_DIR.exists(), reason="data/ folder not present"
)


@pytest.fixture(scope="module")
def ue():
    return run_unit_economics(DATA_DIR)


@pytest.fixture(scope="module")
def exp():
    return run_experiment(DATA_DIR)


def test_unit_economics_by_band(ue):
    by_band = ue["by_band"].set_index("hour_band")
    n = by_band.loc["night"]
    assert n["net_revenue"] == pytest.approx(113.71, abs=0.01)
    assert n["rider_cost"] == pytest.approx(58.0, abs=0.01)
    assert n["packaging"] == pytest.approx(7.0, abs=0.01)
    assert n["store_cost"] == pytest.approx(70.23, abs=0.01)
    assert n["cm0"] == pytest.approx(48.71, abs=0.01)
    assert n["cm"] == pytest.approx(-21.52, abs=0.01)

    assert by_band.loc["morning", "cm"] == pytest.approx(97.61, abs=0.01)
    assert by_band.loc["afternoon", "cm"] == pytest.approx(98.88, abs=0.01)
    assert by_band.loc["evening", "cm"] == pytest.approx(97.58, abs=0.01)
    assert by_band.loc["late", "cm"] == pytest.approx(90.02, abs=0.01)

    assert ue["total_night_cm"] == pytest.approx(-631513.0, abs=5.0)


def test_store_economics_and_stability(ue):
    s8 = ue["stores_8w"]
    profitable_8w = s8.loc[s8["pass_actual"], "store_id"].tolist()
    assert profitable_8w == ["SBEN01"]

    # With Rs 25 fee (control cm0), BLR + MUM (8 stores) pass and GUR + HYD (8 stores) fail
    for df_period in [
        s8,
        ue["stability"][ue["stability"]["period"] == "weeks_1_4"],
        ue["stability"][ue["stability"]["period"] == "weeks_5_8"],
    ]:
        passed = set(df_period.loc[df_period["pass_fee"], "city"])
        failed = set(df_period.loc[~df_period["pass_fee"], "city"])
        assert len(df_period[df_period["pass_fee"]]) == 8
        assert len(df_period[~df_period["pass_fee"]]) == 8
        assert passed == {"Bengaluru", "Mumbai"}
        assert failed == {"Gurugram", "Hyderabad"}


def test_fee_scenarios(ue):
    sc = ue["scenarios"]
    all_931 = sc[(sc["scope"] == "All 4 cities") & (sc["volume_factor"] == 0.931)].iloc[0]
    bm_931 = sc[(sc["scope"] == "BLR + MUM") & (sc["volume_factor"] == 0.931)].iloc[0]
    bm_838 = sc[(sc["scope"] == "BLR + MUM") & (sc["volume_factor"] == 0.838)].iloc[0]

    assert all_931["profit"] == pytest.approx(-368500.0, abs=1500.0)
    assert bm_931["profit"] == pytest.approx(66100.0, abs=1000.0)
    assert bm_838["profit"] == pytest.approx(-43500.0, abs=1000.0)

    cs = ue["city_split"].set_index(["period", "city"])
    assert cs.loc[("weeks_1_8", "Bengaluru"), "profit"] == pytest.approx(64500.0, abs=1000.0)
    assert cs.loc[("weeks_1_8", "Mumbai"), "profit"] == pytest.approx(2200.0, abs=1000.0)
    assert cs.loc[("weeks_5_8", "Bengaluru"), "profit"] == pytest.approx(21200.0, abs=1000.0)
    assert cs.loc[("weeks_5_8", "Mumbai"), "profit"] == pytest.approx(-2900.0, abs=1000.0)


def test_experiment_metrics_and_cuped(exp):
    assert exp["n_free"] == 21098
    assert exp["n_ctrl"] == 20902
    assert exp["srm_p"] == pytest.approx(0.339, abs=0.005)

    m = exp["summary"].set_index("metric")
    assert m.loc["pre_orders", "free_mean"] == pytest.approx(3.408, abs=0.002)
    assert m.loc["pre_orders", "control_mean"] == pytest.approx(3.414, abs=0.002)
    assert m.loc["pre_orders", "p_value"] == pytest.approx(0.83, abs=0.02)

    assert m.loc["night_conv", "free_mean"] == pytest.approx(0.2153, abs=0.0005)
    assert m.loc["night_conv", "control_mean"] == pytest.approx(0.2118, abs=0.0005)
    assert m.loc["night_conv", "p_value"] == pytest.approx(0.38, abs=0.02)

    assert m.loc["night_orders", "free_mean"] == pytest.approx(0.7467, abs=0.0005)
    assert m.loc["night_orders", "control_mean"] == pytest.approx(0.6501, abs=0.0005)
    assert m.loc["night_orders", "ci_low"] == pytest.approx(0.067, abs=0.002)
    assert m.loc["night_orders", "ci_high"] == pytest.approx(0.126, abs=0.002)

    assert m.loc["day_orders", "diff"] == pytest.approx(0.0326, abs=0.001)
    assert m.loc["day_orders", "p_value"] == pytest.approx(0.28, abs=0.02)

    assert m.loc["all_orders", "diff"] == pytest.approx(0.1292, abs=0.001)
    assert m.loc["all_orders", "p_value"] == pytest.approx(0.0001, abs=0.0001)

    assert m.loc["night_aov", "free_mean"] == pytest.approx(475.54, abs=0.05)
    assert m.loc["night_aov", "control_mean"] == pytest.approx(474.54, abs=0.05)
    assert m.loc["night_aov", "p_value"] == pytest.approx(0.71, abs=0.02)

    assert m.loc["night_cm0", "diff"] == pytest.approx(-12.48, abs=0.05)
    assert m.loc["all_cm0", "diff"] == pytest.approx(-7.47, abs=0.05)
    assert m.loc["all_cm0", "p_value"] == pytest.approx(0.02, abs=0.005)

    assert m.loc["all_orders_cuped", "var_reduction"] == pytest.approx(0.32, abs=0.02)
    assert m.loc["all_cm0_cuped", "var_reduction"] == pytest.approx(0.29, abs=0.02)


def test_experiment_novelty_and_fade(exp):
    w = exp["weekly"].set_index("period")
    expected_weekly = [36.6, 27.2, 12.0, 14.4, 10.2, 12.5, 7.5, 0.0]
    for i, exp_lift in enumerate(expected_weekly, start=1):
        assert w.loc[f"week_{i}", "lift_pct"] == pytest.approx(exp_lift, abs=0.15)

    assert w.loc["weeks_1_4", "lift_pct"] == pytest.approx(22.4, abs=0.15)
    assert w.loc["weeks_5_8", "lift_pct"] == pytest.approx(7.5, abs=0.15)
    assert exp["fade"]["p_value"] < 0.001
