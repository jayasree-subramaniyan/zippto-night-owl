# Zippto Night Owl: Standalone Analysis Report

- **Live Dashboard:** [https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/](https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/)
- **Repository:** [https://github.com/jayasree-subramaniyan/zippto-night-owl](https://github.com/jayasree-subramaniyan/zippto-night-owl)

## Executive Summary
- **Question:** Are late-night orders (00:00–04:00 IST) making or losing money?
- **Answer:** **Positive before store cost** (Rs 48.71/order), **negative after store cost** (-Rs 21.52/order vs. Rs 97.17/order by day). Only 1 of 16 night stores (`SBEN01`) is profitable.
- **Decision:** Charge **Rs 25**; **KEEP Bengaluru**; keep **Mumbai ON PROBATION for 4 weeks**; **PAUSE Gurugram and Hyderabad**.

---

## M1. Data Quality
# Data Quality Report

Generated directly from the cleaned SQLite pipeline (`sql/01_clean.sql`).

## Cleaning Ledger

| Stage | Table | Row Count | Change |
|---|---|---:|---:|
| Raw input | `raw_orders` | 340,249 | — |
| Standardized types, cities, IST | `std` | 340,249 | 0 |
| Deduplicated by `order_id` | `dedup` | 336,547 | -3,702 |
| Removed test orders | `no_test` | 335,647 | -900 |
| Merged refund rows onto parent order | `orders_clean` | 325,642 | -10,005 |
| Delivered orders only (unit economics) | `econ` | 316,981 | -8,661 |

## Data Quality Issues & Fixes

### 1. Duplicate Rows
- **What it is**: Duplicate rows sharing the same `order_id` across order and refund records—1,133 exact raw copies and 2,569 non-exact copies differing in timestamp timezone (775), city spelling (1,022), or both (772).
- **Rows affected**: 3,702 duplicate rows (3,579 order rows and 123 refund rows).
- **Fix**: `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_ist)` keeping `rn = 1` in `dedup`.
- **Why that fix**: Deduplication runs *after* timezone and city standardization so UTC and IST copies of the same order match identically (0 conflicting duplicates remain).
- **Row counts**: 340,249 before -> 336,547 after.

### 2. Inconsistent City Spellings
- **What it is**: 13 raw city variants (mixed case, trailing spaces, and aliases such as `Bombay`, `Bangalore`, `BLR`, `Gurgaon`, `Hyd`) representing 4 cities.
- **Rows affected**: 102,359 raw rows with non-canonical city strings.
- **Fix**: `CASE LOWER(TRIM(city))` mapping all 13 variants to `Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad`.
- **Why that fix**: Prevents splitting GMV, order counts, and night store cost allocation across spelling variants (0 unmapped rows remain: `unmapped_city = 0`).
- **Row counts**: 340,249 before (13 variants) -> 340,249 after (4 canonical cities).

### 3. Mixed UTC and IST Timestamps
- **What it is**: `legacy_pos` orders are stamped in UTC (ending with `Z`), while app orders are stamped in IST.
- **Rows affected**: 102,224 raw rows in UTC. Converting UTC to IST (+330 minutes) changes the day/night band for 17,710 rows and changes the calendar date for 10,423 rows.
- **Fix**: Convert `created_at LIKE '%Z'` timestamps with `datetime(..., '+330 minutes')` into `created_ist`.
- **Why that fix**: Night band (`00:00–03:59 IST`), launch cutoff (`2026-09-28 00:00:00 IST`), and deduplication all require a single consistent IST timeline.
- **Row counts**: 340,249 before -> 340,249 after (all rows in IST).

### 4. Test Orders
- **What it is**: Internal/QA test orders flagged with `is_test != 'False'`.
- **Rows affected**: 900 deduplicated rows.
- **Fix**: Filter `WHERE is_test = 'False'` in `no_test`.
- **Why that fix**: Test orders are not real customer demand and would distort GMV, repeat rate, and unit economics.
- **Row counts**: 336,547 before -> 335,647 after.

### 5. Refunds as Separate Negative Rows
- **What it is**: Refunds are recorded as separate rows with `status = 'REFUNDED'`, negative `gmv`, and an `-R` suffix on `order_id`.
- **Rows affected**: 10,005 refund rows.
- **Fix**: Aggregate `-SUM(gmv)` by `REPLACE(order_id, '-R', '')`, left-join onto parent orders, and exclude `status = 'REFUNDED'` rows in `orders_clean`.
- **Why that fix**: Produces one row per order and ensures every refund inherits its parent order's city, date, and day/night band.
- **Row counts**: 335,647 before -> 325,642 after.

## Scope & Interpretation Caveats

- **Cancelled orders excluded**: 8,661 cancelled orders in `orders_clean` are excluded from `econ` (325,642 -> 316,981 delivered orders) because all business answers are defined on delivered orders only.
- **On-time % is not like-for-like**: Night orders are promised **15 minutes** (80.31% on-time) whereas day orders are promised **10 minutes** (66.58% on-time).


---

## M2. Unit Economics
Are night orders margin-positive? **Yes before fixed store cost (`CM0 = Rs 48.71/order`), no after fixed store cost (`CM = -Rs 21.52/order`).**

---

## M3. The 12 Business Answers & SQL Queries
# Answer table

Tables are built by `sql/01_clean.sql`. Run `python run.py <data folder>` to reproduce.

## Q1
Delivered orders after cleaning: **316,981**

```sql
SELECT COUNT(*) AS delivered_orders FROM econ;
```

## Q2
Net GMV since launch: Bengaluru ₹3,21,23,772 > Mumbai ₹2,91,64,027 > Gurugram ₹1,70,17,373 > Hyderabad ₹1,68,15,853

```sql
SELECT city, ROUND(SUM(gmv-refund),2) AS net_gmv FROM econ WHERE since_launch=1 GROUP BY city ORDER BY net_gmv DESC;
```

## Q3
Night share of orders: **16.89%**

```sql
SELECT ROUND(100.0*SUM(band='night')/COUNT(*),2) AS night_share_pct FROM econ WHERE since_launch=1;
```

## Q4
AOV: night **₹475.08**, day **₹575.30**

```sql
SELECT band, ROUND(AVG(gmv),2) AS aov FROM econ WHERE since_launch=1 GROUP BY band;
```

## Q5
On-time: night **80.31%** (15 min promise), day **66.58%** (10 min promise)

```sql
SELECT band, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) AS on_time_pct FROM econ WHERE since_launch=1 GROUP BY band;
```

## Q6
Contribution margin per order: night **−₹21.52**, day **+₹97.17**

```sql
SELECT band, ROUND(AVG(net_revenue-rider_cost-packaging-store_cost),2) AS cm_per_order FROM econ WHERE since_launch=1 GROUP BY band;
```

## Q7
Most negative night margin per order: **Hyderabad (−₹52.14)**

```sql
SELECT city, ROUND(AVG(net_revenue-rider_cost-packaging-store_cost),2) AS night_cm_per_order FROM econ WHERE since_launch=1 AND band='night' GROUP BY city ORDER BY night_cm_per_order;
```

## Q8
Night repeat rate: **85.72%** of 8,968 night customers

```sql
SELECT ROUND(100.0*AVG(n>=2),2) AS night_repeat_pct, COUNT(*) AS night_customers FROM (SELECT customer_id, COUNT(*) n FROM econ WHERE since_launch=1 AND band='night' GROUP BY customer_id);
```

## Q9
Refund rate: night **2.72%**, day **1.81%**

```sql
SELECT band, ROUND(100.0*SUM(refund)/SUM(gmv),3) AS refund_rate_pct FROM econ WHERE since_launch=1 GROUP BY band;
```

## Q10
Duplicate rows removed: **3,702** (3,579 order rows + 123 refund rows)

```sql
SELECT (SELECT COUNT(*) FROM std) - (SELECT COUNT(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11
Raw rows stamped in UTC: **102,224**

```sql
SELECT COUNT(*) AS utc_raw_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12
Night orders per assigned user: free **0.7467**, control **0.6501**, lift **+14.85%**

```sql
WITH users AS (SELECT experiment_group g, COUNT(*) u FROM experiment GROUP BY 1),
nights AS (SELECT experiment_group g, COUNT(*) n FROM econ WHERE since_launch=1 AND band='night' GROUP BY 1),
r AS (SELECT g, u, n, 1.0*n/u AS per_user FROM users JOIN nights USING(g))
SELECT g, u AS assigned_users, n AS night_orders, ROUND(per_user,4) AS per_user,
  ROUND(100.0*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_pct FROM r;
```

## Assumption (Q6, Q7)
Margin follows the cost sheet formula, which does not deduct refunds. If the full refund is deducted: night −₹34.44, day +₹86.76.


---

## M4. Free-Delivery Experiment Readout
- **Randomisation check:** Free `21,098` vs Control `20,902` (`SRM p = 0.339`); pre-launch orders balance `3.408` vs `3.414` (`p = 0.826`).
- **Primary metric (`all_cm0` per user):** `-7.47` (`p = 0.0204`).
- **Novelty fade:** Weeks 1–4 `+22.4%` -> Weeks 5–8 `+7.5%`.

---

## M5. Interactive Dashboard
Live URL: [https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/](https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/)

---

## M6. CFO Decision Memo
# CFO Decision Memo: Night Owl (00:00-04:00 IST)

**Decision**: Charge the **Rs 25 night delivery fee** to all users, **keep Bengaluru open**, **put Mumbai on 4-week probation** (pause if orders per store per night stay below its fee break-even, ~37, for 2 consecutive weeks), and **pause night delivery in Gurugram and Hyderabad**.

## Why (3 Evidence Points)
1. **Night loses money today**: Night orders lose **Rs 21.52/order** (day earns **Rs 97.17**). Only **1 of 16** night stores is profitable over 8 weeks because fixed store cost is **Rs 70.23/order** against **Rs 48.71** margin before store cost.
2. **Free delivery lowers profit and its lift is fading**: Night-order lift fell from **37%** in Week 1 to **0%** in Week 8, and free delivery lowered total margin before store cost per assigned user by **Rs 7.47** (`p-value = 0.020`, meaning this drop is unlikely to be random chance).
3. **No daytime habit spillover**: Night adopters did not increase daytime orders relative to non-adopters (`diff = -0.053` orders/user, `p-value = 0.089`).

## Counter-Argument: Does 85.7% Night Repeat Prove a Habit?
No. Conditioning on users who placed at least one night order selects heavy users rather than proving causality. Randomized free-delivery lift faded to near zero by Week 8, and night adopters showed no daytime order lift.

## Key Risks & Mumbai Probation
- **Mumbai is near break-even**: At 93.1% volume retention with the Rs 25 fee, Bengaluru earns **Rs 64,473** in Weeks 1-8 (**Rs 21,242** in Weeks 5-8), while Mumbai earns only **Rs 2,174** in Weeks 1-8 and **-Rs 2,862** in Weeks 5-8. Combined BLR+MUM breaks even near **87.4%** retention.
- **Unobserved churn & experiment scope**: Closing Gurugram/Hyderabad may lose multi-band customers (untested), and the A/B test compared free delivery vs. Rs 25 fee rather than removing night service.
- **Refund sensitivity**: Baseline margin excludes refunds; deducting full refunds yields **-Rs 34.44/order** at night.

## 4-Week Probation Trigger (Mumbai)
Pause any Mumbai night store whose volume stays below its **Rs 25-fee break-even (~37 orders/store/night, the volume needed to cover the Rs 2,300 nightly store cost)** for **2 consecutive weeks**.


---

## M7. AI Judgment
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


---

## Bonus Analyses & Limitations
- **Day behaviour (DiD):** Adopters (`8,968`) vs non-adopters (`33,032`): change `-0.053` (`p = 0.089`), not causal proof.
- **4-week forecast:** `weekday_avg_4w` (`MAE = 9.95`, `MAPE = 8.23%`).
