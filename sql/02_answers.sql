-- Q1
-- Q1: delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS delivered_orders FROM orders_final;
-- Q2
-- Q2: net GMV (GMV - refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv-refund_gmv) DESC) AS rnk, city, round(sum(gmv),2) AS gmv, round(sum(refund_gmv),2) AS refunds, round(sum(gmv-refund_gmv),2) AS net_gmv
FROM orders_final WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- Q3
-- Q3: night share of orders since launch
SELECT round(100.0*count(*) FILTER (WHERE is_night)/count(*),2) AS night_share_pct, count(*) FILTER (WHERE is_night) AS night_orders, count(*) AS orders FROM orders_final WHERE since_launch;
-- Q4
-- Q4: AOV (GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(gmv),2) AS aov, count(*) AS orders FROM orders_final WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
-- Q5: on-time % (delivered_minutes <= promised_minutes)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(100.0*avg(on_time::INT),2) AS on_time_pct FROM orders_final WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
-- Q6: contribution margin per order (store cost for night includes store-nights with zero orders)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(net_revenue),2) AS net_rev, round(avg(rider_cost),2) AS rider, round(avg(packaging_cost),2) AS packaging, round(avg(night_store_cost),2) AS night_store, round(avg(contribution),2) AS cm_per_order, round(sum(contribution),0) AS total_cm
FROM orders_final WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q7
-- Q7: city with most negative CM per night order
SELECT city, round(avg(contribution),2) AS cm_per_night_order, count(*) AS night_orders FROM orders_final WHERE since_launch AND is_night GROUP BY city ORDER BY cm_per_night_order;
-- Q8
-- Q8: night repeat rate (customers with >=1 night order since launch who placed >=2)
WITH c AS (SELECT customer_id, count(*) n FROM orders_final WHERE since_launch AND is_night GROUP BY 1)
SELECT round(100.0*count(*) FILTER (WHERE n>=2)/count(*),2) AS night_repeat_pct, count(*) FILTER (WHERE n>=2) AS repeaters, count(*) AS night_customers FROM c;
-- Q9
-- Q9: refund rate = refunded GMV / GMV (refund attributed to the original order's band)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(100.0*sum(refund_gmv)/sum(gmv),2) AS refund_rate_pct, round(sum(refund_gmv),0) AS refund_gmv FROM orders_final WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
-- Q10: duplicate rows removed
SELECT rows_affected AS duplicate_rows_removed FROM dq_log WHERE step=3;
-- Q11
-- Q11: raw rows with UTC timestamps
SELECT count(*) AS utc_rows FROM raw WHERE is_utc;
-- Q12
-- Q12: night orders per assigned user, since launch
WITH u AS (SELECT experiment_group g, count(*) users FROM exp GROUP BY 1),
     n AS (SELECT experiment_group g, count(*) night_orders FROM orders_final WHERE since_launch AND is_night GROUP BY 1)
SELECT u.g, u.users, n.night_orders, round(n.night_orders::DOUBLE/u.users,4) AS night_orders_per_user FROM u JOIN n USING (g) ORDER BY g;
