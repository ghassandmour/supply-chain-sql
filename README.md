# Olist Supply Chain Warehouse

**8% of orders arrive late. They generate 34% of all one- and two-star reviews — and the damage threshold is four days.**

A relational supply chain warehouse and SQL KPI layer built from nine raw operational extracts: 99,441 orders, 1.55 million rows, Brazilian e-commerce, 2016–2018.

![Bad reviews by delivery lateness](charts/lateness_threshold.png)

---

## The finding

A late delivery is not a linear problem. Being slightly late costs almost nothing. Crossing four days destroys the order.

| Delivery vs promise | Orders | Avg review | 1–2 star rate |
|---|---|---|---|
| On time | 88,653 | 4.29 | 9.2% |
| 1–3 days late | 2,651 | 3.77 | 19.1% |
| **4–7 days late** | 1,777 | **2.32** | **61.3%** |
| 8–14 days late | 1,758 | 1.75 | 78.0% |
| 15+ days late | 1,514 | 1.71 | 78.7% |

Between the 1–3 day band and the 4–7 day band, the bad-review rate triples. Past that point it barely moves — an order that is two weeks late scores about the same as one that is a month late. **The customer has already written it off.**

Overall, a late order is **5.85x** more likely to draw a one- or two-star review. Late orders are 8% of volume and 34% of all bad reviews.

**Why this is actionable:** expediting is expensive, so it has to be targeted. This result says where to spend it — on orders drifting toward day four, not on orders already two weeks gone. Recovering an order that is 12 days late buys almost nothing. Preventing one from reaching day four buys most of the review.

---

## The promise is padded, and it isn't protecting them

![Delivery promise against actual delivery](charts/promise_vs_actual.png)

Average delivery takes **12.6 days**. The average promise is **23.7 days** — nearly double. The on-time rate is not measuring punctuality so much as the size of the buffer.

That padding is what produces the flattering 92% on-time rate. But the data shows it buys very little: orders arriving 10+ days early score 4.32, against 4.24 for orders landing within 10 days of the promise. **An 11-day buffer is worth 0.08 review points.**

Meanwhile the 8% that still miss cost 1.73 points each. The buffer is being spent where it does not matter and is absent where it does.

---

## Failures are seasonal, not structural

![Share of orders delivered late by month](charts/late_rate_by_month.png)

The late rate sits between 3% and 5% for most of 2017, then spikes to 14.3% in November 2017 and 21.4% in March 2018. Those two episodes account for most of the lateness in the dataset.

November fits an obvious explanation: peak season volume against fixed capacity. The February–March 2018 episode is larger and does not, which is worth being straightforward about — it would need either an operations team or carrier-level data to explain. A network delivering 96% on time in June is not structurally incapable, so the question is what changed in those specific months rather than whether the process works.

---

## Freight burden falls unevenly

![Freight burden by customer state](charts/freight_by_state.png)

| State | Freight as % of item value | Avg delivery |
|---|---|---|
| MA | 26.4% | 21.6 days |
| RO | 24.7% | 19.4 days |
| AM | 24.5% | 26.4 days |
| … | | |
| RJ | 16.8% | 15.3 days |
| SP | **13.9%** | **8.8 days** |

Customers in Maranhão pay nearly twice the freight share of customers in São Paulo and wait two and a half times as long. The same orders, a worse deal on both dimensions.

---

## Schema

Star schema, loaded into SQLite.

**Dimensions** — `dim_customer`, `dim_product`, `dim_seller`
**Facts** — `fact_order`, `fact_order_item`, `fact_payment`, `fact_review`

Three design decisions carry the model:

1. **`dim_customer` keys on `customer_unique_id`, not `customer_id`.** Olist issues a fresh `customer_id` for every order placed, so it has exactly 99,441 distinct values — identical to the order count. Keying the customer dimension on it would report a 0% repeat rate and show every order as a first-time buyer. The real figure is **3.12%**. `customer_id` is kept on the order fact as an attribute, which is what it actually is.

2. **`fact_order` and `fact_order_item` are kept at their own grains** — one row per order, one row per item line (112,650 lines across 98,666 orders, 1.14 per order). Joining them directly would multiply every order-level measure by its line count. The `vw_order_value` view aggregates items to order level *before* anything order-level joins to it.

3. **Delivery measures are computed once at load**, not recalculated per query — delivery days, approval hours, handover days, variance against the promise, and the late flag.

Referential integrity is asserted after load: zero orphan item lines.

## KPI layer

| View | Answers |
|---|---|
| `vw_delivery_performance` | order-level delivery time, variance against promise, late flag |
| `vw_order_value` | order totals rolled up from the item grain, freight as % of value |
| `vw_monthly_kpis` | monthly delivery time, late rate, revenue, freight share |
| `vw_freight_by_state` | freight burden and delivery time by destination |
| `vw_seller_scorecard` | per-seller volume, delivery, late rate, review score |
| `vw_review_vs_delivery` | review outcome by delivery-promise bucket |

All views restrict to delivered orders. Cancelled and in-flight orders have no delivery date by definition, so including them would understate performance rather than measure it.

## Data quality

Handled at load, documented in the exploration notebook:

| Issue | Treatment |
|---|---|
| 2,965 orders with no delivery date | Not errors — cancelled, unavailable, or still in transit. Kept, and excluded by status in the KPI views rather than dropped |
| All timestamps load as text | Parsed to datetime at load; no date arithmetic is possible otherwise |
| 623 products with no category translation | Filled as `unknown` rather than dropped — they still carry orders and freight |
| `customer_id` vs `customer_unique_id` | See schema note 1 |

## Running it

```bash
pip install -r requirements.txt
python src/build_warehouse.py     # builds data/olist.db
python src/charts.py              # regenerates the four charts
```

The raw CSVs are not committed. Download the
[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
and unzip into `data/raw/`.

`notebooks/01_explore.ipynb` holds the exploration the schema decisions came from.

## Stack

SQL (SQLite) · Python · pandas · plotnine

---

**Ghassan Al-Dmour** — M.S. Supply Chain Analytics, CSU San Marcos
[LinkedIn](https://www.linkedin.com/in/ghassan-al-dmour-97b096315) · ghassandmour@gmail.com
