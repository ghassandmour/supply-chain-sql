# Charts for the README. Same code and the same style as the notebook, so the two agree.
# Run from the repo root, after build_warehouse.py:  py -3.13 src/charts.py

import sqlite3

import pandas as pd
from plotnine import *

con = sqlite3.connect("data/olist.db")
q = lambda s: pd.read_sql_query(s, con)


# Chart 1 - the promise against what delivery actually takes
promise_rows = q(
    """
SELECT AVG(delivery_days) AS delivered,
       AVG(delivery_days + estimate_variance_days) AS promised
FROM vw_delivery_performance
"""
)

promise = pd.DataFrame(
    {
        "measure": ["What delivery actually takes", "What the customer is promised"],
        "days": [promise_rows["delivered"].iloc[0], promise_rows["promised"].iloc[0]],
    }
)
promise["day_label"] = promise["days"].round(1).astype(str) + " days"

p1 = (
    ggplot(promise, aes(x="measure", y="days"))
    + geom_col(fill="#4b4de6", width=0.5)
    + geom_text(aes(label="day_label"), nudge_y=0.7, size=11)
    + theme_tufte()
    + labs(
        title="Delivery Promise Against Actual Delivery \nThe Promise Is Roughly Double What Delivery Takes",
        x="",
        y="Days from Purchase",
        caption="Data :olist.db ",
    )
    + theme(figure_size=(12, 7))
)
p1.save("charts/promise_vs_actual.png", dpi=150, verbose=False)


# Chart 2 - the lateness threshold
lateness = q(
    """
SELECT CASE
         WHEN d.estimate_variance_days >= 0   THEN 'On time'
         WHEN d.estimate_variance_days >= -3  THEN '1-3 days late'
         WHEN d.estimate_variance_days >= -7  THEN '4-7 days late'
         WHEN d.estimate_variance_days >= -14 THEN '8-14 days late'
         ELSE '15+ days late' END AS lateness,
       COUNT(*) AS orders,
       100.0 * AVG(CASE WHEN r.review_score <= 2 THEN 1.0 ELSE 0 END) AS pct_bad,
       MIN(d.estimate_variance_days) AS sort_key
FROM vw_delivery_performance d
JOIN fact_review r ON r.order_id = d.order_id
GROUP BY 1
ORDER BY sort_key DESC
"""
)

lateness_order = [
    "On time",
    "1-3 days late",
    "4-7 days late",
    "8-14 days late",
    "15+ days late",
]
lateness["lateness"] = pd.Categorical(
    lateness["lateness"], categories=lateness_order, ordered=True
)
lateness["bad_label"] = lateness["pct_bad"].round(0).astype(int).astype(str) + "%"

p2 = (
    ggplot(lateness, aes(x="lateness", y="pct_bad"))
    + geom_col(fill="#4b4de6", width=0.6)
    + geom_vline(xintercept=2.5, linetype="dashed", color="#9c9999")
    + geom_text(aes(label="bad_label"), nudge_y=2.2, size=11)
    + theme_tufte()
    + labs(
        title="Bad Reviews by How Late the Order Was \nThree Days Late is Survivable, Four is Not",
        x="Delivery Against the Promised Date",
        y="Orders Rated 1 or 2 Stars",
        caption="Data :olist.db ",
    )
    + scale_y_continuous(labels=lambda l: [f"{x:.0f}%" for x in l])
    + theme(figure_size=(12, 7))
)
p2.save("charts/lateness_threshold.png", dpi=150, verbose=False)


# Chart 3 - when the failures happen
monthly = q(
    """
SELECT purchase_month, orders_delivered, late_pct
FROM vw_monthly_kpis
WHERE orders_delivered >= 500
ORDER BY purchase_month
"""
)
monthly["month_start"] = pd.to_datetime(monthly["purchase_month"] + "-01")
period_avg = monthly["late_pct"].mean()

p3 = (
    ggplot(monthly, aes(x="month_start", y="late_pct"))
    + geom_line(color="#4b4de6", size=1)
    + geom_point(color="#4b4de6", size=2.5)
    + geom_hline(yintercept=period_avg, linetype="dashed", color="#9c9999")
    + annotate(
        "text",
        x=monthly["month_start"].min(),
        y=period_avg + 0.9,
        label=f"period average {period_avg:.1f}%",
        ha="left",
        size=9,
        color="#7e7d7d",
    )
    + theme_tufte()
    + scale_x_date(date_labels="%b %Y", date_breaks="3 months")
    + labs(
        title="Share of Orders Delivered Late, by Month \nTwo Episodes Account for Most of the Damage",
        x="Month of Purchase",
        y="Orders Delivered Late",
        caption="Data :olist.db ",
    )
    + scale_y_continuous(labels=lambda l: [f"{x:.0f}%" for x in l])
    + theme(figure_size=(12, 7))
)
p3.save("charts/late_rate_by_month.png", dpi=150, verbose=False)


# Chart 4 - who absorbs the freight
states = q(
    """
SELECT customer_state, orders, avg_delivery_days, freight_pct_of_value
FROM vw_freight_by_state
ORDER BY freight_pct_of_value DESC
"""
)
states["state_label"] = (
    states["freight_pct_of_value"].round(1).astype(str)
    + "%   ·   "
    + states["avg_delivery_days"].round(0).astype(int).astype(str)
    + " days to arrive"
)

p4 = (
    ggplot(
        states,
        aes(x="reorder(customer_state, freight_pct_of_value)", y="freight_pct_of_value"),
    )
    + geom_col(fill="#4b4de6", width=0.65)
    + geom_text(aes(label="state_label"), nudge_y=5.2, size=9)
    + coord_flip()
    + theme_tufte()
    + labs(
        title="Freight Burden by Customer State \nRemote States Pay Nearly Twice the Freight Share and Wait Longer",
        x="Customer State",
        y="Freight as a Share of Item Value",
        caption="Data :olist.db ",
    )
    + scale_y_continuous(labels=lambda l: [f"{x:.0f}%" for x in l], limits=(0, 36))
    + theme(figure_size=(12, 10))
)
p4.save("charts/freight_by_state.png", dpi=150, verbose=False)

con.close()
print("wrote charts/promise_vs_actual.png")
print("wrote charts/lateness_threshold.png")
print("wrote charts/late_rate_by_month.png")
print("wrote charts/freight_by_state.png")
