# Step 1 Explained: Cleaning & Unit Economics (`sql/01_clean.sql`)

This guide explains how `sql/01_clean.sql` turns raw order logs into clean unit economics, in plain English.

---

## 1. Each SQL Step & Why Order Matters

1. **`std` (Standardize types, cities, and timezones)**
   - **What it does**: Maps 13 messy city strings (`Bombay`, `BLR`, `Gurgaon`, `Hyd`, extra spaces, lowercase) to 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`), converts UTC timestamps (`...Z`) to IST by adding `330 minutes` (+5h30m), casts numeric columns to `REAL`, and turns blank `delivered_minutes` into `NULL`.
   - **Why first**: Deduplication in Step 2 compares `order_id` and timestamps. If a duplicate row was logged once in UTC and once in IST, standardizing first ensures both copies match.

2. **`dedup` (Remove duplicate rows)**
   - **What it does**: Uses `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_ist)` and keeps `rn = 1`.
   - **Why second**: Removes 3,702 duplicate rows (3,579 order rows and 123 refund rows; 1,133 exact raw copies and 2,569 differing in timezone or city spelling) before any filtering or aggregation so no order or refund is double-counted.

3. **`no_test` (Remove test orders)**
   - **What it does**: Filters `WHERE is_test = 'False'`.
   - **Why third**: Removes 900 internal/QA test orders after deduplication, leaving 335,647 real order and refund rows.

4. **`orders_clean` (One row per order, with refunds and flags)**
   - **What it does**: Aggregates refund rows (`status = 'REFUNDED'`, `order_id` ending in `-R`) by stripping `-R` and negating `gmv` (`-SUM(gmv)`), left-joins them onto the parent order, excludes the `REFUNDED` rows, joins `experiment` on `customer_id`, and computes `hour`, `band` (`night` if `hour < 4`, else `day`), and `since_launch` (`1` if `created_ist >= '2026-09-28 00:00:00'`).
   - **Why fourth**: A refund row must inherit its parent order's city, date, and day/night band. Merging refunds here gives 325,642 unique orders.

5. **`store_cost` and `econ` (Delivered orders & unit economics)**
   - **What it does**:
     - Computes total night store cost per city: `night_stores * 56 nights * ₹2,300` (all 16 night-enabled stores across all 56 nights since launch, even store-nights with zero orders).
     - Filters `orders_clean` to `status = 'DELIVERED'` (316,981 orders), joins hourly `cost_rider`, and attaches `net_revenue`, `rider_cost`, `packaging` (`₹7`), and allocated `store_cost` per delivered night order in that city.
   - **Why last**: Only delivered orders earn revenue or incur delivery/packaging costs, and night store cost is spread over delivered night orders in each city.

---

## 2. Margin Formula (With One Real Order Worked by Hand)

For each delivered order:

```
net_revenue = 0.22 * (gmv - discount) + delivery_fee
contribution_margin = net_revenue - rider_cost - packaging - store_cost
```

*(Note: Per `cost_sheet.json`, the baseline margin formula does not subtract `refund`. Subtracting full refunds is reported separately as a sensitivity check.)*

### Worked Example: Order `O0165460` (Night, Bengaluru, `2026-09-29 00:17:30 IST`)

From `econ`:
- `gmv` = ₹495.62
- `discount` = ₹74.34
- `delivery_fee` = ₹25.00
- `rider_cost` (hour 0) = ₹58.00
- `packaging` = ₹7.00
- `store_cost` (Bengaluru night allocation) = ₹51.16 (`5 stores * 56 nights * ₹2,300 / 12,588 night orders`)

Step-by-step calculation:
1. `gmv - discount` = `495.62 - 74.34` = **₹421.28**
2. `0.22 * 421.28` = **₹92.6816**
3. `net_revenue` = `92.6816 + 25.00` = **₹117.6816**
4. Total costs = `58.00 + 7.00 + 51.1619` = **₹116.1619**
5. `contribution_margin` = `117.6816 - 116.1619` = **+₹1.52**

---

## 3. Eight Likely Walkthrough Questions & Short Answers

1. **Why do you convert UTC to IST before deduplicating?**
   Because the same order can appear in UTC and IST; converting first ensures `created_ist` matches across copies so `ROW_NUMBER()` removes true duplicates cleanly.

2. **Why not just drop `REFUNDED` rows instead of joining them?**
   Dropping them would hide ₹ of refunded GMV and break net GMV and refund rate. Attaching `-SUM(gmv)` to the parent `order_id` keeps one row per order and gives the refund the parent's city and night/day band.

3. **Why is `store_cost` spread across city night orders instead of only store-nights that had orders?**
   A night-enabled dark store costs ₹2,300 every night since launch whether it gets 0 orders or 50. Dividing `night_stores * 56 * 2300` by delivered night orders in that city captures idle store-nights too.

4. **Why are cancelled orders (8,661 rows) kept in `orders_clean` but excluded from `econ`?**
   `orders_clean` preserves all unique orders for auditability, while `econ` restricts to `DELIVERED` orders because all 12 business questions are defined on delivered orders only.

5. **Why is night on-time % (80.31%) higher than day on-time % (66.58%)?**
   They are not like-for-like: night orders have a **15-minute** promise, while day orders have a **10-minute** promise.

6. **Are late-night orders making or losing money overall?**
   Losing money: **-₹21.52** contribution margin per order at night vs **+₹97.17** during the day.

7. **Why do Hyderabad (-₹52.14) and Gurugram (-₹50.65) lose much more per night order than Bengaluru (-₹1.77)?**
   Night store cost (₹2,300/store/night) is fixed regardless of volume, so lower night order density per store in Hyderabad and Gurugram drives up `store_cost` per order.

8. **Did the free-delivery experiment work, and what is the trade-off?**
   Yes on demand (+14.85% lift in night orders per assigned user: 0.7467 vs 0.6501), but it lowers `delivery_fee` revenue on orders that already lose money on average (-₹21.52/order).
