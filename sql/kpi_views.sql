-- KPI layer over the Olist warehouse.
--
-- Every view below is restricted to delivered orders unless stated otherwise.
-- Cancelled and in-flight orders have no delivery date by definition, so
-- including them would understate performance rather than measure it.

DROP VIEW IF EXISTS vw_delivery_performance;
DROP VIEW IF EXISTS vw_monthly_kpis;
DROP VIEW IF EXISTS vw_order_value;
DROP VIEW IF EXISTS vw_freight_by_state;
DROP VIEW IF EXISTS vw_seller_scorecard;
DROP VIEW IF EXISTS vw_review_vs_delivery;

-- ── order-level delivery performance ────────────────────────────────────────
CREATE VIEW vw_delivery_performance AS
SELECT
    o.order_id,
    o.customer_unique_id,
    c.customer_state,
    o.purchase_month,
    o.delivery_days,
    o.estimate_variance_days,
    o.is_late,
    CASE
        WHEN o.estimate_variance_days <  0 THEN 'late'
        WHEN o.estimate_variance_days < 10 THEN 'on time (within 10 days)'
        ELSE                                    'very early (10+ days)'
    END AS promise_bucket
FROM fact_order o
JOIN dim_customer c ON c.customer_unique_id = o.customer_unique_id
WHERE o.order_status = 'delivered'
  AND o.delivery_days IS NOT NULL;

-- ── order value, rolled up from the item grain ──────────────────────────────
-- Aggregating items to one row per order BEFORE joining anything order-level
-- is what stops the line count multiplying order measures.
CREATE VIEW vw_order_value AS
SELECT
    order_id,
    COUNT(*)            AS line_count,
    SUM(price)          AS item_value,
    SUM(freight_value)  AS freight_cost,
    SUM(price) + SUM(freight_value) AS order_value,
    ROUND(100.0 * SUM(freight_value) / NULLIF(SUM(price), 0), 2) AS freight_pct_of_value
FROM fact_order_item
GROUP BY order_id;

-- ── monthly operating KPIs ──────────────────────────────────────────────────
CREATE VIEW vw_monthly_kpis AS
SELECT
    o.purchase_month,
    COUNT(*)                                        AS orders_delivered,
    ROUND(AVG(o.delivery_days), 2)                  AS avg_delivery_days,
    ROUND(AVG(o.estimate_variance_days), 2)         AS avg_days_early,
    ROUND(100.0 * AVG(o.is_late), 2)                AS late_pct,
    ROUND(SUM(v.order_value), 2)                    AS revenue,
    ROUND(100.0 * SUM(v.freight_cost)
                / NULLIF(SUM(v.item_value), 0), 2)  AS freight_pct_of_value
FROM fact_order o
JOIN vw_order_value v ON v.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.delivery_days IS NOT NULL
GROUP BY o.purchase_month;

-- ── freight economics by destination state ──────────────────────────────────
CREATE VIEW vw_freight_by_state AS
SELECT
    c.customer_state,
    COUNT(*)                                        AS orders,
    ROUND(AVG(v.freight_cost), 2)                   AS avg_freight,
    ROUND(AVG(v.item_value), 2)                     AS avg_item_value,
    ROUND(100.0 * SUM(v.freight_cost)
                / NULLIF(SUM(v.item_value), 0), 2)  AS freight_pct_of_value,
    ROUND(AVG(o.delivery_days), 2)                  AS avg_delivery_days
FROM fact_order o
JOIN dim_customer c   ON c.customer_unique_id = o.customer_unique_id
JOIN vw_order_value v ON v.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
HAVING COUNT(*) >= 100;

-- ── seller scorecard ────────────────────────────────────────────────────────
CREATE VIEW vw_seller_scorecard AS
SELECT
    s.seller_id,
    s.seller_state,
    COUNT(DISTINCT i.order_id)                      AS orders,
    ROUND(SUM(i.price), 2)                          AS revenue,
    ROUND(AVG(o.delivery_days), 2)                  AS avg_delivery_days,
    ROUND(100.0 * AVG(o.is_late), 2)                AS late_pct,
    ROUND(AVG(r.review_score), 2)                   AS avg_review
FROM fact_order_item i
JOIN dim_seller s  ON s.seller_id = i.seller_id
JOIN fact_order o  ON o.order_id  = i.order_id
LEFT JOIN fact_review r ON r.order_id = i.order_id
WHERE o.order_status = 'delivered'
GROUP BY s.seller_id, s.seller_state
HAVING COUNT(DISTINCT i.order_id) >= 30;

-- ── does delivery performance move review scores? ───────────────────────────
CREATE VIEW vw_review_vs_delivery AS
SELECT
    d.promise_bucket,
    COUNT(*)                                        AS orders,
    ROUND(AVG(r.review_score), 3)                   AS avg_review_score,
    ROUND(100.0 * AVG(CASE WHEN r.review_score <= 2 THEN 1.0 ELSE 0 END), 2) AS pct_1_or_2_star,
    ROUND(100.0 * AVG(CASE WHEN r.review_score  = 5 THEN 1.0 ELSE 0 END), 2) AS pct_5_star,
    ROUND(AVG(d.delivery_days), 2)                  AS avg_delivery_days
FROM vw_delivery_performance d
JOIN fact_review r ON r.order_id = d.order_id
GROUP BY d.promise_bucket;
