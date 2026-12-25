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
