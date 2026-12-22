-- ============================================================
-- 01_clean.sql  (DuckDB)  Zippto Night Owl: cleaning pipeline
-- Every step logs rows before/after in dq_log.
-- ============================================================
CREATE OR REPLACE TABLE dq_log (step INT, issue VARCHAR, rows_affected BIGINT, rows_after BIGINT, fix VARCHAR);

-- Step 0: raw load. UTC rows are the ones stamped with a trailing 'Z' (all source_system='legacy_pos').
-- Convert everything to IST (UTC+05:30) BEFORE any night/day classification.
CREATE OR REPLACE TABLE raw AS
SELECT *,
  created_at LIKE '%Z' AS is_utc,
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(replace(replace(created_at,'T',' '),'Z',''),'%Y-%m-%d %H:%M:%S') + INTERVAL 330 MINUTE
       ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts_ist
FROM read_csv('data/orders.csv', header=true, all_varchar=false,
              types={'promo_code':'VARCHAR','created_at':'VARCHAR','is_test':'BOOLEAN'});

INSERT INTO dq_log SELECT 0,'Raw rows loaded',count(*),count(*),'-' FROM raw;
INSERT INTO dq_log SELECT 1,'Timestamps stamped in UTC (ISO "T...Z", legacy_pos) -> +05:30',
  count(*) FILTER (WHERE is_utc), count(*), 'Parsed and shifted +330 min to IST; app rows already IST' FROM raw;
INSERT INTO dq_log SELECT 2,'City spelling variants (13 raw spellings, 4 true cities)',
  count(*) FILTER (WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')), count(*),
  'City taken from stores.csv via store_id (store is the source of truth)' FROM raw;

-- Step 3: duplicates. Same order_id appears twice (often once as UTC legacy_pos row, once as IST app row),
-- so they only match AFTER timezone normalisation (all duplicate pairs have identical ts_ist and values).
CREATE OR REPLACE TABLE dedup AS
SELECT * EXCLUDE (rn) FROM (
  SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY (source_system='app') DESC, created_at) rn FROM raw
) WHERE rn=1;
INSERT INTO dq_log SELECT 3,'Duplicate order rows (same order_id)',(SELECT count(*) FROM raw)-count(*),count(*),
  'Kept one row per order_id (prefer app row)' FROM dedup;

-- Step 4: test orders
CREATE OR REPLACE TABLE notest AS SELECT * FROM dedup WHERE NOT is_test;
INSERT INTO dq_log SELECT 4,'Test orders (is_test, customer C_TEST_QA, gmv=1, ids T...)',
  (SELECT count(*) FROM dedup)-count(*),count(*),'Removed' FROM notest;

-- Step 5: refunds are separate negative rows with id "<order>-R"
CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id,'-R','') AS order_id, -gmv AS refund_gmv FROM notest WHERE order_id LIKE '%-R';
INSERT INTO dq_log SELECT 5,'Refund rows stored as negative-GMV rows (status REFUNDED, id ends -R)',count(*),
  (SELECT count(*) FROM notest)-count(*),'Moved to refunds table, linked to original order_id; not counted as orders' FROM refunds;

-- Step 6: cancelled orders
INSERT INTO dq_log SELECT 6,'CANCELLED orders',count(*) FILTER (WHERE status='CANCELLED' AND order_id NOT LIKE '%-R'),
  count(*) FILTER (WHERE status='DELIVERED'),'Excluded (analysis on delivered orders only)' FROM notest;

-- Clean order table
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/stores.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv('data/experiment_assignment.csv');

CREATE OR REPLACE TABLE orders_clean AS
SELECT n.order_id, n.customer_id, n.store_id, s.city, s.night_enabled, n.ts_ist,
  CAST(n.ts_ist AS DATE) AS d, hour(n.ts_ist) AS hr,
  CASE WHEN hour(n.ts_ist)<4 THEN 'Night 00-04'
       WHEN hour(n.ts_ist)<6 THEN 'Early 04-06'
       WHEN hour(n.ts_ist)<22 THEN 'Day 06-22' ELSE 'Late 22-24' END AS hour_band,
  hour(n.ts_ist)<4 AS is_night,
  n.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  CAST(floor(datediff('day', DATE '2026-08-03', CAST(n.ts_ist AS DATE))/7)+1 AS INT) AS week_no,
  n.source_system, n.gmv, n.discount, n.delivery_fee, n.promo_code,
  n.promised_minutes, n.delivered_minutes,
  (n.delivered_minutes <= n.promised_minutes) AS on_time,
  coalesce(r.refund_gmv,0) AS refund_gmv,
  0.22*(n.gmv-n.discount)+n.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost, 7.0 AS packaging_cost,
  e.experiment_group
FROM notest n
JOIN stores s USING (store_id)
LEFT JOIN refunds r USING (order_id)
LEFT JOIN rider_cost rc ON rc.hour = hour(n.ts_ist)
LEFT JOIN exp e USING (customer_id)
WHERE n.status='DELIVERED';

-- Store cost: 2,300 INR per night-enabled store per night since launch, allocated to that store-week's night orders.
-- (Allocating per store-week keeps store-nights with zero orders in the cost base.)
CREATE OR REPLACE TABLE store_cost AS
SELECT s.store_id, s.city, w.week_no, 7*2300.0 AS cost
FROM stores s CROSS JOIN (SELECT unnest(range(9,17)) AS week_no) w WHERE s.night_enabled;

CREATE OR REPLACE TABLE orders_final AS
SELECT o.*,
  CASE WHEN o.is_night AND o.since_launch
       THEN sc.cost / count(*) OVER (PARTITION BY o.store_id, o.week_no, o.is_night) ELSE 0 END AS night_store_cost
FROM orders_clean o
LEFT JOIN store_cost sc ON sc.store_id=o.store_id AND sc.week_no=o.week_no AND o.is_night AND o.since_launch;

ALTER TABLE orders_final ADD COLUMN contribution DOUBLE;
UPDATE orders_final SET contribution = net_revenue - rider_cost - packaging_cost - night_store_cost;

INSERT INTO dq_log SELECT 7,'Final clean delivered orders',count(*),count(*),'orders_final' FROM orders_final;
