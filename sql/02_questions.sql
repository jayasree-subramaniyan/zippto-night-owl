-- Q1
SELECT COUNT(*) AS delivered_orders FROM econ;
-- Q2
SELECT city, ROUND(SUM(gmv-refund),2) AS net_gmv FROM econ WHERE since_launch=1 GROUP BY city ORDER BY net_gmv DESC;
-- Q3
SELECT ROUND(100.0*SUM(band='night')/COUNT(*),2) AS night_share_pct FROM econ WHERE since_launch=1;
-- Q4
SELECT band, ROUND(AVG(gmv),2) AS aov FROM econ WHERE since_launch=1 GROUP BY band;
-- Q5
SELECT band, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) AS on_time_pct FROM econ WHERE since_launch=1 GROUP BY band;
-- Q6
SELECT band, ROUND(AVG(net_revenue-rider_cost-packaging-store_cost),2) AS cm_per_order FROM econ WHERE since_launch=1 GROUP BY band;
-- Q7
SELECT city, ROUND(AVG(net_revenue-rider_cost-packaging-store_cost),2) AS night_cm_per_order FROM econ WHERE since_launch=1 AND band='night' GROUP BY city ORDER BY night_cm_per_order;
-- Q8
SELECT ROUND(100.0*AVG(n>=2),2) AS night_repeat_pct, COUNT(*) AS night_customers FROM (SELECT customer_id, COUNT(*) n FROM econ WHERE since_launch=1 AND band='night' GROUP BY customer_id);
-- Q9
SELECT band, ROUND(100.0*SUM(refund)/SUM(gmv),3) AS refund_rate_pct FROM econ WHERE since_launch=1 GROUP BY band;
-- Q10
SELECT (SELECT COUNT(*) FROM std) - (SELECT COUNT(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT COUNT(*) AS utc_raw_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- Q12
WITH users AS (SELECT experiment_group g, COUNT(*) u FROM experiment GROUP BY 1),
nights AS (SELECT experiment_group g, COUNT(*) n FROM econ WHERE since_launch=1 AND band='night' GROUP BY 1),
r AS (SELECT g, u, n, 1.0*n/u AS per_user FROM users JOIN nights USING(g))
SELECT g, u AS assigned_users, n AS night_orders, ROUND(per_user,4) AS per_user,
  ROUND(100.0*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_pct FROM r;
