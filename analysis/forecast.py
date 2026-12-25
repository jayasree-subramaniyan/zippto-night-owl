"""Step 4 Part B: 4-week night demand forecast (orders per day per city)."""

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

from pipeline import build_db

CITY_ORDER = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def _predict_naive(history, horizon=7):
    """Last-week naive: repeat the last 7 days."""
    last7 = history[-7:]
    return np.array([last7[i % 7] for i in range(horizon)], dtype=float)


def _predict_weekday_avg(history, horizon=7):
    """4-week weekday average: mean of each weekday over the last 28 days."""
    recent = history[-28:]
    n = len(recent)
    preds = []
    for h in range(horizon):
        target_mod = (len(history) + h) % 7
        vals = [recent[i] for i in range(n) if (len(history) - n + i) % 7 == target_mod]
        preds.append(np.mean(vals))
    return np.array(preds, dtype=float)


def _predict_weekday_trend(history, horizon=7):
    """Linear trend on all history + 4-week weekday residual average."""
    x = np.arange(len(history), dtype=float)
    slope, intercept = np.polyfit(x, history, 1)
    resid = history - (slope * x + intercept)
    recent_resid = resid[-28:]
    n = len(recent_resid)
    preds = []
    for h in range(horizon):
        t = len(history) + h
        target_mod = t % 7
        r_vals = [
            recent_resid[i]
            for i in range(n)
            if (len(history) - n + i) % 7 == target_mod
        ]
        preds.append(max(0.0, slope * t + intercept + np.mean(r_vals)))
    return np.array(preds, dtype=float)


METHODS = {
    "last_week_naive": _predict_naive,
    "weekday_avg_4w": _predict_weekday_avg,
    "weekday_avg_trend": _predict_weekday_trend,
}


def run_forecast(data_dir="data"):
    """Backtest 3 methods on 8 weeks of night orders, pick winner by MAE, forecast 28 days."""
    db = build_db(data_dir)
    df = pd.read_sql_query(
        """
        SELECT city, date(created_ist) AS dt, COUNT(*) AS orders
        FROM econ
        WHERE since_launch = 1 AND band = 'night'
        GROUP BY city, dt
        """,
        db,
    )
    db.close()

    all_dates = pd.date_range("2026-09-28", periods=56, freq="D")
    daily = (
        df.assign(dt=pd.to_datetime(df["dt"]))
        .pivot(index="dt", columns="city", values="orders")
        .reindex(all_dates)
        .fillna(0.0)
    )

    # Rolling weekly origins: train on weeks 1..k (k=4,5,6,7), test on week k+1
    bt_rows = []
    errors_by_method = {m: [] for m in METHODS}
    for city in CITY_ORDER:
        series = daily[city].to_numpy(dtype=float)
        for k in (4, 5, 6, 7):
            train = series[: k * 7]
            actual = series[k * 7 : (k + 1) * 7]
            for name, fn in METHODS.items():
                pred = fn(train, horizon=7)
                err = actual - pred
                errors_by_method[name].extend(err.tolist())
                for d_idx, (a, p) in enumerate(zip(actual, pred)):
                    bt_rows.append(
                        {
                            "city": city,
                            "origin_week": k,
                            "day": d_idx + 1,
                            "method": name,
                            "actual": a,
                            "pred": p,
                            "abs_err": abs(a - p),
                            "ape": abs(a - p) / a * 100.0 if a > 0 else 0.0,
                        }
                    )

    bt_detail = pd.DataFrame(bt_rows)
    backtest_summary = (
        bt_detail.groupby("method", as_index=False)
        .agg(mae=("abs_err", "mean"), mape=("ape", "mean"))
        .sort_values("mae")
        .reset_index(drop=True)
    )
    winner = backtest_summary.iloc[0]["method"]
    winner_fn = METHODS[winner]
    err_std = float(np.std(errors_by_method[winner], ddof=1))

    # Forecast next 28 days (2026-11-23 to 2026-12-20)
    future_dates = pd.date_range("2026-11-23", periods=28, freq="D")
    fc_rows = []
    for city in CITY_ORDER:
        series = daily[city].to_numpy(dtype=float)
        preds = winner_fn(series, horizon=28)
        city_err_std = float(
            np.std(
                bt_detail.loc[
                    (bt_detail["method"] == winner) & (bt_detail["city"] == city),
                    "actual",
                ].to_numpy()
                - bt_detail.loc[
                    (bt_detail["method"] == winner) & (bt_detail["city"] == city),
                    "pred",
                ].to_numpy(),
                ddof=1,
            )
        )
        for dt, p in zip(future_dates, preds):
            fc_rows.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "city": city,
                    "method": winner,
                    "forecast_orders": p,
                    "ci_low": max(0.0, p - 1.96 * city_err_std),
                    "ci_high": p + 1.96 * city_err_std,
                    "per_store_per_night": p / 4.0,
                }
            )
    fc_df = pd.DataFrame(fc_rows)

    out_dir = ROOT / "outputs"
    chart_dir = ROOT / "docs" / "charts"
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_dir.mkdir(parents=True, exist_ok=True)

    backtest_summary.to_csv(out_dir / "forecast_backtest.csv", index=False)
    fc_df.to_csv(out_dir / "forecast_28d.csv", index=False)

    # Chart: 8-week history + 4-week forecast by city
    fig, ax = plt.subplots(figsize=(10, 5))
    for city in CITY_ORDER:
        sub_fc = fc_df[fc_df["city"] == city]
        ax.plot(all_dates, daily[city], label=f"{city} (actual)")
        ax.plot(
            pd.to_datetime(sub_fc["date"]),
            sub_fc["forecast_orders"],
            linestyle="--",
            label=f"{city} (forecast)",
        )
    ax.axvline(pd.Timestamp("2026-11-23"), color="black", linestyle=":", linewidth=1)
    ax.set_title(f"Night Orders per Day by City: 8-Week History & 4-Week Forecast ({winner})")
    ax.set_ylabel("Night Orders / Day")
    ax.set_xlabel("Date (free delivery was active in history)")
    ax.legend(ncol=2, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(chart_dir / "night_demand_forecast.png", dpi=150)
    plt.close(fig)

    return {
        "winner": winner,
        "backtest": backtest_summary,
        "forecast": fc_df,
        "err_std": err_std,
    }


if __name__ == "__main__":
    res = run_forecast(sys.argv[1] if len(sys.argv) > 1 else "data")
    print("Winner:", res["winner"])
    print("\nBacktest:\n", res["backtest"].to_string(index=False))
    print("\nForecast summary (mean orders/day and per store/night):")
    print(
        res["forecast"]
        .groupby("city", as_index=False)[["forecast_orders", "per_store_per_night"]]
        .mean()
        .round(2)
        .to_string(index=False)
    )
