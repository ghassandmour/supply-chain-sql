-- Olist supply chain warehouse — star schema
--
-- Design notes that matter:
--
-- 1. dim_customer keys on customer_unique_id, NOT customer_id. Olist mints a new
--    customer_id for every order placed, so keying on it would make every order
--    look like a first-time buyer and report a 0% repeat rate. customer_id is
--    kept on the order fact as an attribute, where it belongs.
--
-- 2. fact_order and fact_order_item sit at different grains — one row per order
--    vs one row per item line. They are kept as separate tables so that joining
--    them cannot silently multiply order-level measures by line count.
--
-- 3. Delivery measures are computed once at load and stored, rather than
--    recalculated in every query. Timestamps are stored as ISO text, which
--    SQLite compares and sorts correctly.

DROP TABLE IF EXISTS fact_review;
DROP TABLE IF EXISTS fact_payment;
DROP TABLE IF EXISTS fact_order_item;
DROP TABLE IF EXISTS fact_order;
DROP TABLE IF EXISTS dim_seller;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_customer;

-- ── dimensions ──────────────────────────────────────────────────────────────

CREATE TABLE dim_customer (
    customer_unique_id  TEXT PRIMARY KEY,
    customer_city       TEXT,
    customer_state      TEXT,
    order_count         INTEGER,          -- orders this person placed
    is_repeat           INTEGER           -- 1 if they ordered more than once
);

CREATE TABLE dim_product (
    product_id          TEXT PRIMARY KEY,
    category            TEXT,             -- English, via the translation table
    weight_g            REAL,
    length_cm           REAL,
    height_cm           REAL,
    width_cm            REAL,
    photos_qty          REAL
);

CREATE TABLE dim_seller (
    seller_id           TEXT PRIMARY KEY,
    seller_city         TEXT,
    seller_state        TEXT
);

-- ── facts ───────────────────────────────────────────────────────────────────

CREATE TABLE fact_order (
    order_id                TEXT PRIMARY KEY,
    customer_unique_id      TEXT REFERENCES dim_customer,
    customer_id             TEXT,         -- per-order id, kept as an attribute
    order_status            TEXT,
    purchased_at            TEXT,
    approved_at             TEXT,
    delivered_carrier_at    TEXT,
    delivered_customer_at   TEXT,
    estimated_delivery_at   TEXT,
    -- stored measures
    delivery_days           REAL,         -- purchase -> customer delivery
    approval_hours          REAL,         -- purchase -> approval
    handover_days           REAL,         -- approval -> handed to carrier
    estimate_variance_days  REAL,         -- estimate - actual; positive = early
    is_late                 INTEGER,      -- 1 if delivered after the estimate
    purchase_year           INTEGER,
    purchase_month          TEXT          -- YYYY-MM
);

CREATE TABLE fact_order_item (
    order_id            TEXT REFERENCES fact_order,
    order_item_id       INTEGER,          -- line number within the order
    product_id          TEXT REFERENCES dim_product,
    seller_id           TEXT REFERENCES dim_seller,
    shipping_limit_at   TEXT,
    price               REAL,
    freight_value       REAL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE fact_payment (
    order_id            TEXT REFERENCES fact_order,
    payment_sequential  INTEGER,
    payment_type        TEXT,
    payment_installments INTEGER,
    payment_value       REAL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE fact_review (
    review_id           TEXT,
    order_id            TEXT REFERENCES fact_order,
    review_score        INTEGER,
    created_at          TEXT,
    answered_at         TEXT
);

-- ── indexes on the join and filter paths ────────────────────────────────────

CREATE INDEX idx_order_customer   ON fact_order (customer_unique_id);
CREATE INDEX idx_order_status     ON fact_order (order_status);
CREATE INDEX idx_order_month      ON fact_order (purchase_month);
CREATE INDEX idx_item_product     ON fact_order_item (product_id);
CREATE INDEX idx_item_seller      ON fact_order_item (seller_id);
CREATE INDEX idx_review_order     ON fact_review (order_id);
CREATE INDEX idx_payment_order    ON fact_payment (order_id);
