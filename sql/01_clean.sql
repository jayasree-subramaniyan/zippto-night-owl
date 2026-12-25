-- Input tables (loaded as text): raw_orders, stores, experiment, cost_rider

-- Step 1: fix types, city spellings and timezone on EVERY raw row.
-- legacy_pos stamps UTC (ends with 'Z'); app stamps IST. UTC + 330 minutes = IST.
CREATE TABLE std AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE LOWER(TRIM(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
  END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN datetime(REPLACE(REPLACE(created_at,'T',' '),'Z',''), '+330 minutes')
       ELSE created_at END AS created_ist,
  status,
  CAST(gmv AS REAL) AS gmv, CAST(discount AS REAL) AS discount,
  CAST(delivery_fee AS REAL) AS delivery_fee, promo_code,
  CAST(promised_minutes AS REAL) AS promised_minutes,
  CAST(NULLIF(delivered_minutes,'') AS REAL) AS delivered_minutes,
  is_test
FROM raw_orders;

-- Step 2: remove duplicates (AFTER step 1, else UTC/IST copies do not match).
CREATE TABLE dedup AS
SELECT * FROM (
  SELECT std.*, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_ist) AS rn FROM std
) WHERE rn = 1;

-- Step 3: remove test orders.
CREATE TABLE no_test AS SELECT * FROM dedup WHERE is_test = 'False';

-- Step 4: one row per order. Refund rows (id ends '-R') are attached to the parent order,
-- so a refund takes the parent order's city, date and night/day flag.
CREATE TABLE orders_clean AS
WITH refunds AS (
  SELECT REPLACE(order_id,'-R','') AS order_id, -SUM(gmv) AS refund
  FROM no_test WHERE status = 'REFUNDED' GROUP BY 1
)
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.created_ist, o.status,
  o.gmv, o.discount, o.delivery_fee, o.promo_code, o.promised_minutes, o.delivered_minutes,
  COALESCE(r.refund,0) AS refund,
  CAST(strftime('%H', o.created_ist) AS INTEGER) AS hour,
  CASE WHEN CAST(strftime('%H', o.created_ist) AS INTEGER) < 4 THEN 'night' ELSE 'day' END AS band,
  CASE WHEN o.created_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
  e.experiment_group
FROM no_test o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN experiment e USING (customer_id)
WHERE o.status <> 'REFUNDED';

-- Step 5: unit economics for delivered orders.
-- Night store cost: every night-enabled store x every night since launch, even with no orders,
-- spread over that city's delivered night orders.
CREATE TABLE store_cost AS
SELECT city, COUNT(*) AS night_stores,
  COUNT(*) * (SELECT COUNT(DISTINCT date(created_ist)) FROM orders_clean
              WHERE since_launch=1 AND band='night') * 2300.0 AS cost
FROM stores WHERE night_enabled='True' GROUP BY city;

CREATE TABLE econ AS
WITH night_n AS (
  SELECT city, COUNT(*) AS n FROM orders_clean
  WHERE status='DELIVERED' AND since_launch=1 AND band='night' GROUP BY city
)
SELECT o.*,
  0.22*(o.gmv-o.discount) + o.delivery_fee AS net_revenue,
  c.rider_cost_per_order + 0.0 AS rider_cost,
  7.0 AS packaging,
  CASE WHEN o.band='night' AND o.since_launch=1 THEN s.cost / n.n ELSE 0 END AS store_cost
FROM orders_clean o
JOIN (SELECT CAST(hour AS INTEGER) h, CAST(rider_cost_per_order AS REAL) rider_cost_per_order FROM cost_rider) c ON c.h=o.hour
LEFT JOIN store_cost s USING (city)
LEFT JOIN night_n n USING (city)
WHERE o.status='DELIVERED';
