# Step 4 Explained: Day Behaviour, Forecast, CFO Memo & Report

## 1. Bonus Analyses
- **`analysis/day_behaviour.py`**: Splits all 42,000 assigned users into night adopters (`8,968` with >= 1 delivered night order since launch) and non-adopters (`33,032`), then compares pre-launch vs. post-launch daytime orders using difference-in-differences (`diff = -0.053`, `p = 0.089`). No evidence of daytime habit spillover; adopters are self-selected, so this is observational, not causal.
- **`analysis/forecast.py`**: Compares 3 methods (`last_week_naive`, `weekday_avg_4w`, `weekday_avg_trend`) across 4 rolling weekly origins (weeks 4–7 predicting week `k+1`). `weekday_avg_4w` wins on MAE (`9.95` orders/day) and forecasts 28 days per city (equal 4-store split, assuming free-delivery history).

## 2. Documents (`build_docs.py`)
- **`docs/cfo_memo.pdf`**: Strictly 1 A4 page, body >= 10pt, all numbers read from `outputs/` and `app_data/`.
- **`docs/report.pdf`**: 7-page A4 full report combining M1–M7, bonus analyses, charts, and dashboard screenshots.
- **`docs/ai_judgment.md`**: Marked **DRAFT** for personal rewriting; cites real verification methods and real AI errors from `docs/ai_log.md`.

## 3. Six Likely Walkthrough Questions & Short Answers

1. **Why is `day_behaviour.py` not causal proof?**
   Users chose whether to place a night order (`self-selection`), so adopters and non-adopters can differ in unobserved ways even after differencing pre-launch orders.

2. **Why did `weekday_avg_4w` beat `weekday_avg_trend` in the forecast backtest?**
   Over 8 weeks with fading novelty, adding a linear trend overfit short-term noise (`MAE 10.38` vs `9.95`).

3. **Why is the forecast an upper bound if Zippto adds the ₹25 night fee?**
   All 8 weeks of historical training data had free delivery active for half of users, so charging ₹25 to everyone will likely reduce demand.

4. **How is the 4-week review trigger (~37 orders/store/night) computed?**
   It is `2,300 / control_cm0` per city (~37 orders/store/night across Bengaluru and Mumbai), the minimum volume needed to cover the ₹2,300 nightly store cost.

5. **Why does the Bengaluru + Mumbai plan break even near 87.4% retention?**
   At 100% of current volume with ₹25 fee (`control_cm0`), BLR + MUM generates `Rs 1,178,354` in CM0 against `Rs 1,030,400` in fixed store costs (`1,030,400 / 1,178,354 = 87.4%`).

6. **How do you guarantee no typed/stale numbers in `cfo_memo.pdf` and `report.pdf`?**
   `build_docs.py` reads every figure directly from `outputs/*.csv` and `app_data/orders.csv.gz` at build time.
