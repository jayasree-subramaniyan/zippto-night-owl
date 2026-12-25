# AI Judgment & Verification Notes (DRAFT)

> **DRAFT**: Rewrite in your own voice before final submission.

## Tools Used
- **Antigravity** and **Claude** were used to structure the Python pipeline, write unit tests, build the Streamlit dashboard, and draft documentation.

## Where AI Helped
- **Boilerplate & scaffolding**: Refactoring `run.py` into a reusable `pipeline.py`, generating `pytest` suites, and building the 7-tab Plotly/Streamlit dashboard (`app.py` + `dashboard/metrics.py`).
- **Statistical & scenario scripts**: Implementing Welch t-tests, delta-method ratio CIs, CUPED variance reduction, difference-in-differences (`analysis/day_behaviour.py`), and rolling weekly forecast backtests (`analysis/forecast.py`).

## How I Checked Every Output
1. **Reference-number automated tests (`pytest`)**: Asserted all 12 baseline SQL answers, cleaning ledger counts, unit economics, experiment metrics, and forecast/day-behaviour outputs against `sql/01_clean.sql` and `sql/02_questions.sql`.
2. **Independent pandas recomputation**: Recomputed night contribution margin per order (`-Rs 21.52`) directly from the exported `app_data/orders.csv.gz` in pandas to confirm it matched SQLite.
3. **Live browser QA**: Opened the running Streamlit app in a real browser across all tabs, tested edge-case filters (pre-launch weeks only, single city, single week, night-only, empty selection), and inspected rendered charts and PDF pages.

## Where AI Was Wrong (Real Examples from `docs/ai_log.md`)
1. **Pre-launch night metrics showing `0` and `nan`**: On pre-launch weeks (Weeks 1–8, before night delivery launched), `dashboard/metrics.py` initially returned `0.0` for night KPIs and `nan` break-even / `-Rs 2,300` store profit, even though earlier unit tests had passed. Caught during edge-case review and fixed to show a clear "no night orders" message.
2. **Dashboard UI & filter bugs caught only in browser QA**: At 1280×800, Overview's 4-column KPI cards truncated with ellipses (`29,...`), the Night P&L verdict mixed raw rupees with lakhs, and filtering City to `Bengaluru` still displayed all 16 night stores on the Stores tab.
3. **Chart & code-drafting slips**: Initial matplotlib charts had an overlapping legend on `store_orders_vs_breakeven.png` and `-0.0%` on `weekly_lift_ci.png`; an early `tests/test_pipeline.py` draft used `dict()` on a 3-column SQL result.
