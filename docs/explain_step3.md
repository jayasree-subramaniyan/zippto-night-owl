# Step 3 Explained: Formal Information Portal (`app.py`, `dashboard/metrics.py`, `dashboard/style.css`)

This guide explains the formal portal layout, how every number on each of the 8 tabs is computed, and 6 walkthrough questions.

---

## 1. Visual Design & CSS (`dashboard/style.css` & `.streamlit/config.toml`)
- **Palette**: Navy (`#0B3D6B`) header and headings, white (`#FFFFFF`) page, light grey (`#F4F6F8`) panels, `#D0D7DE` borders; green/amber/red reserved strictly for Keep/Probation/Pause and profit/loss; Night = navy (`#0B3D6B`), Day = amber (`#D97706`).
- **Header & Footer**: Computed data period (`2026-08-03 to 2026-11-22 (16 weeks)`) shown in both the navy header and footer, alongside repo/report links.
- **Sidebar**: Compact `All ...` checkboxes + conditional multiselects + week slider `(1–16)` defaulting to `W9–W16` (since launch), Reset button, and `Selected:` summary line.

---

## 2. How Each Tab Computes Its Numbers

1. **Summary (`load_decision_outputs`, `what_if_scenario`)**:
   - Recommendation box, 4 headline metrics, 4-city decision table (`Bengaluru: Keep`, `Mumbai: Probation (4w)` with red negative W5–8 `-₹2,862`, `Gurugram: Pause`, `Hyderabad: Pause`), 3 evidence charts, and risks. Ignores sidebar filters.
2. **Performance (`overview_kpis`, `weekly_trends`)**:
   - Night vs. Day KPI cards (orders, GMV, net GMV, AOV, margin/order, repeat rate within filtered rows, on-time %) and weekly trends. Shows `"No orders in this band..."` on pre-launch weeks (`W1–W8`) for Night.
3. **Night Economics (`night_pnl`)**:
   - Margin waterfall per night order (`net_revenue`, `rider_cost`, `packaging`, `margin before store cost`, `store_cost`, `net margin`) and horizontal City × Hour Band heatmap.
4. **Stores (`store_performance`, `fee_breakeven_by_city`)**:
   - Per night store volume vs. **both** break-even markers (`Current Break-Even` at `₹0` free-delivery mix and `With ₹25 Fee Break-Even` using control-group city average). Explains why Bengaluru passes only with the ₹25 fee.
5. **Scenario (`what_if_scenario`)**:
   - Interactive controls (default: all 16 stores, ₹25 fee, 93.1% retention, ₹2,300/night) + `"Apply recommended plan"` button. Finding sentence updates dynamically with open/paused cities.
6. **Experiment (`load_experiment_outputs`)**:
   - Pre-computed `N = 42,000` assigned-user table (friendly labels, `<0.0001` p-values, `"margin before store cost"`) and weekly lift chart. Ignores sidebar filters.
7. **Forecast (`forecast_city_summary`)**:
   - Compares **Full Demand (100%)** vs. **At 93.1% Retention** against `₹25 Fee Break-Even (~37)`—showing Mumbai drops from `39.4` (Pass) to `36.7` (Fail) at 93.1% retention.
8. **Records (`drilldown_summary`)**:
   - Cascading `City -> Store -> Date -> Order list` with `Download Orders CSV`.

---

## 3. Six Likely Walkthrough Questions & Short Answers

1. **Why is business logic in `dashboard/metrics.py` instead of `app.py`?**
   So all calculations are pure pandas functions tested by `pytest` without needing a browser.

2. **Why is `dashboard/style.css` kept in one small commented file?**
   So every visual rule (navy header, panel borders, footer) is easy to inspect and explain in a walkthrough.

3. **Why does Mumbai show `39.4` at 100% demand but `Fail` at `93.1%` retention in Forecast?**
   The 8-week history had free delivery active; scaling Mumbai's 39.4 orders/store/night by `0.931` gives `36.7`, just below its `37.1` ₹25-fee break-even—supporting 4-week probation.

4. **Why show both break-even markers on the Stores tab?**
   At current pricing (with free delivery), only `SBEN01` passes (`~46` orders/night). With the ₹25 fee, margin before store cost rises, lowering break-even to `~37` so all 4 Bengaluru stores pass.

5. **Why do Summary, Scenario, Experiment, and Forecast ignore sidebar filters?**
   Summary/Scenario model the full 56-night network, Experiment requires all 42,000 randomized users, and Forecast uses the full 8-week post-launch time series.

6. **How is `fmt_inr` standardized across the portal?**
   Uses `₹` with leading minus (`-₹3.70 L`), lakhs (`L`) for `>= ₹1,00,000`, and whole rupees with commas (no paise) below `₹1,00,000`.
