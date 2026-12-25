"""Tests for Step 4: day behaviour, demand forecast, and PDF page counts."""

import pathlib
import pymupdf
import pytest

from analysis.day_behaviour import run_day_behaviour
from analysis.forecast import run_forecast

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


SKIP_NO_DATA = pytest.mark.skipif(
    not DATA_DIR.exists(), reason="data/ folder not present"
)


@SKIP_NO_DATA
def test_day_behaviour_expected_values():
    df = run_day_behaviour(DATA_DIR).set_index("metric")
    pre = df.loc["Pre-launch day orders (8w)"]
    post = df.loc["Post-launch day orders (8w)"]
    chg = df.loc["Change (post - pre)"]

    assert pre["adopters_n"] == 8968
    assert pre["others_n"] == 33032
    assert pre["adopters_mean"] == pytest.approx(3.454, abs=0.002)
    assert pre["others_mean"] == pytest.approx(3.399, abs=0.002)
    assert post["adopters_mean"] == pytest.approx(3.439, abs=0.002)
    assert post["others_mean"] == pytest.approx(3.437, abs=0.002)
    assert chg["diff"] == pytest.approx(-0.053, abs=0.002)
    assert chg["ci_low"] == pytest.approx(-0.114, abs=0.002)
    assert chg["ci_high"] == pytest.approx(0.008, abs=0.002)
    assert chg["p_value"] == pytest.approx(0.089, abs=0.002)


@SKIP_NO_DATA
def test_forecast_backtest_and_horizon():
    res = run_forecast(DATA_DIR)
    assert res["winner"] == "weekday_avg_4w"
    assert len(res["backtest"]) == 3
    assert len(res["forecast"]) == 4 * 28


def test_pdf_page_counts():
    memo = pymupdf.open(ROOT / "docs" / "cfo_memo.pdf")
    report = pymupdf.open(ROOT / "docs" / "report.pdf")
    assert len(memo) == 1
    assert 9 <= len(report) <= 14
    memo.close()
    report.close()
