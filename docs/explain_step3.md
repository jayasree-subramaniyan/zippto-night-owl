# Step 3 Explained: Streamlit Dashboard (`app.py` & `dashboard/metrics.py`)

This guide explains how every number on each tab of `app.py` is computed from `app_data/` and `outputs/`, plus 6 walkthrough questions.

---

## 1. How Each Tab Computes Its Numbers

### Global Sidebar Filters
- Filters `app_data/orders.csv.gz` on `city`, `hour_band`, `week` (1–16 from `2026-08-03`), and `experiment_group`.
- **Default**: Weeks `9–16` (since launch, `2026-09-28` onwards), all 4 cities, all 5 hour bands, both experiment groups.
- If any filter is empty, `filter_orders()` returns an empty DataFrame and tabs display a clear "No orders match..." message instead of `NaN` or blank charts.

### Tab 1: Overview (`overview_kpis`, `weekly_trends`)
- Splits filtered orders into `night` (`00:00–03:59 IST`) and `day` (`04:00–23:59 IST`). If a band has 0 rows (e.g., pre-launch weeks 1–8 for night), it returns `None` and displays an info message rather than `0`.
- **Orders**: `len(sub)`
- **GMV**: `sum(gmv)` | **Net GMV**: `sum(gmv - refund)`
- **AOV**: `mean(gmv)` | **Margin / Order**: `mean(cm)` where `cm = net_revenue - rider_cost - packaging - store_cost`
- **Repeat Rate (2+)**: `100 * mean(customer_order_count >= 2)` within the filtered rows for that band.
- **On-time %**: `100 * mean(delivered_minutes <= promised_minutes)` (15 min for night, 10 min for day).

### Tab 2: Night P&L (`night_pnl`)
- **Waterfall**: Average per night order in the filtered selection for `net_revenue`, `-rider_cost`, `-packaging`, `cm0`, `-store_cost`, and `cm`.
- **City × Hour Band Heatmap**: Pivot of `mean(cm)` by `city` and `hour_band` across all filtered rows.
- **Verdict**: Computed dynamically from `mean(cm)`, `sum(cm)`, and the weakest city's `mean(cm)`.

### Tab 3: Stores (`store_performance`)
- Filters `stores.csv` to `night_enabled == True` and cities present in the filtered data.
- `nights` = distinct post-launch dates in the filtered selection (`56` for Weeks 9–16). If `nights == 0` (pre-launch only), displays a "No night-store data" message.
- **Orders / Night**: `orders / nights`
- **Break-even / Night**: `2300 / avg_cm0`
- **Actual Store Cost**: `nights * 2300` (not the per-order SQL allocation)
- **Profit**: `orders * avg_cm0 - nights * 2300`

### Tab 4: What-if (`what_if_scenario`)
- **Ignores global filters** and uses all since-launch night orders (56 nights).
- **Default**: all 16 night stores open, ₹25 fee, 93% demand retention, ₹2,300/night store cost.
- ₹25 fee uses the **control group's** average night `cm0` per city; ₹0 fee uses the **free-delivery group's** average night `cm0`.
- `profit = sum(store_orders * (retention / 100) * city_cm0 - 56 * store_cost)` across selected open stores, shown beside actual 8-week night profit (`-₹6.32 L`).

### Tab 5: Experiment
- **Ignores global filters** and reads `outputs/experiment_summary.csv` and `outputs/experiment_weekly_lift.csv` (all `N = 42,000` assigned users, including 0-order users).
- Displays per-user metrics with 95% CIs and the weekly night-orders lift chart with 95% CI error bars.

### Tab 6: Drill-down (`drilldown_summary`)
- Cascades `city -> store_id -> date -> order list`, computing `orders`, `gmv`, `net_gmv`, `cm0`, and `cm` at each level, with a CSV download button for the selected store-date order list.

---

## 2. Six Likely Walkthrough Questions & Short Answers

1. **Why is business logic in `dashboard/metrics.py` instead of `app.py`?**
   So all calculations are pure pandas functions that can be unit-tested with `pytest` without running a browser or Streamlit server.

2. **Why does the dashboard read `app_data/` and `outputs/` instead of `data/`?**
   `data/` is 37+ MB of raw messy CSVs. Reading the 7.3 MB cleaned `app_data/orders.csv.gz` keeps startup fast and lets the app deploy on Streamlit Community Cloud without `data/`.

3. **Why do Weeks 1–8 show an info message for Night instead of `₹0`?**
   Night delivery launched in Week 9 (`2026-09-28`), so there were no night orders before launch. Showing `₹0` AOV or `0%` on-time would falsely look like zero performance instead of "not launched yet."

4. **Why do Tabs 4 (What-if) and 5 (Experiment) ignore the global sidebar filters?**
   What-if models the 56-night post-launch store network, and Experiment requires all 42,000 randomized users (including 0-order users) to avoid selection bias.

5. **Why does Tab 3 (Stores) use `nights * 2300` instead of `sum(store_cost)`?**
   Both give the same total across a full city, but `nights * 2300` per store shows each store's actual fixed cost and true break-even threshold (`2300 / avg_cm0`).

6. **How is `repeat_rate` in Tab 1 defined when you filter to a single week vs. all 8 weeks?**
   It counts `% of customers with 2+ orders within the currently filtered rows`, so it stays consistent with any city, band, or week slice the user selects.
