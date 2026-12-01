"""
Build the Olist supply chain warehouse.

Reads nine raw CSV extracts, applies the cleaning decisions documented in the
exploration notebook, and loads a star schema into SQLite.

    python src/build_warehouse.py
"""
import sqlite3
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
DB = Path("data/olist.db")
SCHEMA = Path("sql/schema.sql")
VIEWS = Path("sql/kpi_views.sql")

log = []
def note(msg):
    log.append(msg); print(msg)


# ── load ────────────────────────────────────────────────────────────────────
orders     = pd.read_csv(RAW / "olist_orders_dataset.csv")
items      = pd.read_csv(RAW / "olist_order_items_dataset.csv")
payments   = pd.read_csv(RAW / "olist_order_payments_dataset.csv")
reviews    = pd.read_csv(RAW / "olist_order_reviews_dataset.csv")
customers  = pd.read_csv(RAW / "olist_customers_dataset.csv")
products   = pd.read_csv(RAW / "olist_products_dataset.csv")
sellers    = pd.read_csv(RAW / "olist_sellers_dataset.csv")
categories = pd.read_csv(RAW / "product_category_name_translation.csv")

note(f"loaded {len(orders):,} orders, {len(items):,} item lines, "
     f"{len(customers):,} customer rows")


# ── dim_customer ────────────────────────────────────────────────────────────
# Key on customer_unique_id, not customer_id. Olist issues a fresh customer_id
# per order, so customer_id has exactly as many distinct values as there are
# orders and would report a 0% repeat rate.
note(f"customer_id distinct values       : {customers.customer_id.nunique():,}")
note(f"customer_unique_id distinct values: {customers.customer_unique_id.nunique():,}")

order_counts = customers.customer_unique_id.value_counts()

dim_customer = (customers
    .sort_values("customer_id")
    .groupby("customer_unique_id", as_index=False)
    .agg(customer_city=("customer_city", "first"),
         customer_state=("customer_state", "first")))
dim_customer["order_count"] = dim_customer.customer_unique_id.map(order_counts)
dim_customer["is_repeat"] = (dim_customer.order_count > 1).astype(int)

repeat_n = int(dim_customer.is_repeat.sum())
note(f"dim_customer: {len(dim_customer):,} people, {repeat_n:,} of them repeat buyers "
     f"({repeat_n/len(dim_customer):.2%})")


# ── dim_product ─────────────────────────────────────────────────────────────
products = products.merge(categories, on="product_category_name", how="left")
dim_product = pd.DataFrame({
    "product_id":  products.product_id,
    "category":    products.product_category_name_english.fillna("unknown"),
    "weight_g":    products.product_weight_g,
    "length_cm":   products.product_length_cm,
    "height_cm":   products.product_height_cm,
    "width_cm":    products.product_width_cm,
    "photos_qty":  products.product_photos_qty,
})
note(f"dim_product: {len(dim_product):,} products, "
     f"{(dim_product.category == 'unknown').sum():,} without a category translation")


# ── dim_seller ──────────────────────────────────────────────────────────────
dim_seller = sellers.rename(columns={"seller_zip_code_prefix": "zip"})[
    ["seller_id", "seller_city", "seller_state"]]


# ── fact_order ──────────────────────────────────────────────────────────────
date_cols = ["order_purchase_timestamp", "order_approved_at",
             "order_delivered_carrier_date", "order_delivered_customer_date",
             "order_estimated_delivery_date"]
orders[date_cols] = orders[date_cols].apply(pd.to_datetime)

# attach the real customer key
orders = orders.merge(customers[["customer_id", "customer_unique_id"]],
                      on="customer_id", how="left")

day = lambda td: td.dt.total_seconds() / 86400

fact_order = pd.DataFrame({
    "order_id":              orders.order_id,
    "customer_unique_id":    orders.customer_unique_id,
    "customer_id":           orders.customer_id,
    "order_status":          orders.order_status,
    "purchased_at":          orders.order_purchase_timestamp,
    "approved_at":           orders.order_approved_at,
    "delivered_carrier_at":  orders.order_delivered_carrier_date,
    "delivered_customer_at": orders.order_delivered_customer_date,
    "estimated_delivery_at": orders.order_estimated_delivery_date,
})

fact_order["delivery_days"] = day(
    orders.order_delivered_customer_date - orders.order_purchase_timestamp)
fact_order["approval_hours"] = (
    orders.order_approved_at - orders.order_purchase_timestamp
).dt.total_seconds() / 3600
fact_order["handover_days"] = day(
    orders.order_delivered_carrier_date - orders.order_approved_at)

# positive = arrived before the date the customer was promised
fact_order["estimate_variance_days"] = day(
    orders.order_estimated_delivery_date - orders.order_delivered_customer_date)
fact_order["is_late"] = (fact_order.estimate_variance_days < 0).astype("Int64")
fact_order.loc[fact_order.estimate_variance_days.isna(), "is_late"] = None

fact_order["purchase_year"] = orders.order_purchase_timestamp.dt.year
fact_order["purchase_month"] = orders.order_purchase_timestamp.dt.strftime("%Y-%m")

delivered = fact_order[fact_order.order_status == "delivered"]
note(f"fact_order: {len(fact_order):,} orders, {len(delivered):,} delivered")
note(f"  median delivery time        : {delivered.delivery_days.median():.1f} days")
note(f"  median estimate variance    : {delivered.estimate_variance_days.median():.1f} days early")
note(f"  late against the estimate   : {delivered.is_late.sum():,} "
     f"({delivered.is_late.mean():.2%})")

# timestamps go to SQLite as ISO text
for c in ["purchased_at", "approved_at", "delivered_carrier_at",
          "delivered_customer_at", "estimated_delivery_at"]:
    fact_order[c] = fact_order[c].dt.strftime("%Y-%m-%d %H:%M:%S")


# ── fact_order_item ─────────────────────────────────────────────────────────
fact_order_item = items.rename(columns={"shipping_limit_date": "shipping_limit_at"})
note(f"fact_order_item: {len(fact_order_item):,} lines across "
     f"{fact_order_item.order_id.nunique():,} orders "
     f"({len(fact_order_item)/fact_order_item.order_id.nunique():.2f} lines per order)")


# ── fact_payment / fact_review ──────────────────────────────────────────────
fact_payment = payments.copy()

fact_review = reviews.rename(columns={
    "review_creation_date": "created_at",
    "review_answer_timestamp": "answered_at"})[
    ["review_id", "order_id", "review_score", "created_at", "answered_at"]]
note(f"fact_review: {len(fact_review):,} reviews, "
     f"mean score {fact_review.review_score.mean():.2f}")


# ── write ───────────────────────────────────────────────────────────────────
DB.parent.mkdir(parents=True, exist_ok=True)
if DB.exists():
    DB.unlink()

con = sqlite3.connect(DB)
con.executescript(SCHEMA.read_text())

for name, frame in [
    ("dim_customer", dim_customer),
    ("dim_product", dim_product),
    ("dim_seller", dim_seller),
    ("fact_order", fact_order),
    ("fact_order_item", fact_order_item),
    ("fact_payment", fact_payment),
    ("fact_review", fact_review),
]:
    frame.to_sql(name, con, if_exists="append", index=False)
    note(f"  loaded {name:<18} {len(frame):>9,} rows")

con.commit()

# referential integrity check — a join that silently drops rows is a bug
orphans = con.execute("""
    SELECT COUNT(*) FROM fact_order_item i
    LEFT JOIN fact_order o ON o.order_id = i.order_id
    WHERE o.order_id IS NULL""").fetchone()[0]
note(f"orphan item lines (no parent order): {orphans}")

# the KPI layer sits on top of the loaded tables, so it is created last
con.executescript(VIEWS.read_text())
con.commit()

views = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name")]
note(f"KPI views created: {', '.join(views)}")

con.close()
note(f"warehouse written to {DB} ({DB.stat().st_size/1e6:.1f} MB)")

Path("outputs").mkdir(exist_ok=True)
Path("outputs/build_log.txt").write_text("\n".join(log))
