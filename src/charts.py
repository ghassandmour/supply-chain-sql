import sys, os, sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

sys.path.insert(0, os.path.dirname(__file__))
from viz_style import apply, finish, SEQ, CAT, GRAY_RULE, GRAY_NOTE, INK

apply()
con = sqlite3.connect("data/olist.db")
q = lambda s: pd.read_sql_query(s, con)

# ── chart 1: the lateness threshold ─────────────────────────────────────────
d = q("""
SELECT CASE
         WHEN estimate_variance_days >= 0   THEN 'On time'
         WHEN estimate_variance_days >= -3  THEN '1-3 days'
         WHEN estimate_variance_days >= -7  THEN '4-7 days'
         WHEN estimate_variance_days >= -14 THEN '8-14 days'
         ELSE '15+ days' END AS lateness,
       COUNT(*) AS orders,
       100.0*AVG(CASE WHEN r.review_score<=2 THEN 1.0 ELSE 0 END) AS pct_bad,
       MIN(estimate_variance_days) AS srt
FROM vw_delivery_performance d JOIN fact_review r ON r.order_id = d.order_id
GROUP BY 1 ORDER BY srt DESC""")

fig, ax = plt.subplots(figsize=(10, 5.8))
colors = [SEQ[0]] + [SEQ[1]] + [CAT[1]] * 3
bars = ax.bar(d.lateness, d.pct_bad, width=.5, color=colors, zorder=3)
for b, v in zip(bars, d.pct_bad):
    ax.text(b.get_x() + b.get_width()/2, v + 1.8, f"{v:.0f}%",
            ha="center", color=INK, fontsize=13)

ax.axvline(1.5, color=GRAY_RULE, lw=1.6, ls="--", zorder=2)
ax.annotate("Past three days late,\nthe order is lost",
            xy=(1.52, 47), xytext=(0.12, 52), color=INK, fontsize=12,
            arrowprops=dict(arrowstyle="-", color=GRAY_NOTE, lw=1))

ax.set_ylim(0, 92)
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.0f}%"))
ax.set_ylabel("Orders Rated 1 or 2 Stars")
ax.set_xlabel("Delivery Against the Promised Date")
finish(fig, ax,
       "Bad Reviews by Delivery Lateness",
       "Three Days Late Is Survivable. Four Is Not.",
       source="Data : olist.db · 96,353 delivered orders with a review")
fig.savefig("charts/lateness_threshold.png", dpi=170)
plt.close(fig)

# ── chart 2: late rate over time ────────────────────────────────────────────
m = q("""SELECT purchase_month, orders_delivered, late_pct
         FROM vw_monthly_kpis
         WHERE orders_delivered >= 500 ORDER BY purchase_month""")
m["month_start"] = pd.to_datetime(m.purchase_month + "-01")

fig, ax = plt.subplots(figsize=(10, 5.6))
ax.plot(m.month_start, m.late_pct, color=SEQ[1], lw=2, zorder=3)
ax.scatter(m.month_start, m.late_pct, color=SEQ[1], s=28, zorder=4)

avg = m.late_pct.mean()
ax.axhline(avg, color=GRAY_RULE, lw=1.4, ls="--", zorder=2)
ax.text(m.month_start.iloc[0], 0.9, f"dashed line = period average, {avg:.1f}%",
        color=GRAY_NOTE, fontsize=11)

peak = m.loc[m.late_pct.idxmax()]
ax.annotate(f"{peak.late_pct:.0f}% in {peak.purchase_month}",
            xy=(peak["month_start"], peak.late_pct), xytext=(peak["month_start"], peak.late_pct + 4.5),
            ha="center", color=INK, fontsize=11.5,
            arrowprops=dict(arrowstyle="-", color=GRAY_NOTE, lw=1))

ax.set_ylim(0, 26)
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.0f}%"))
ax.set_ylabel("Orders Delivered Late")
ax.set_xlabel("Month of Purchase")
finish(fig, ax,
       "Late Deliveries by Month",
       "Failures Cluster in Peak Season, Not Across the Year",
       source="Data : olist.db · months with 500+ delivered orders")
fig.savefig("charts/late_rate_by_month.png", dpi=170)
plt.close(fig)

# ── chart 3: freight burden by state ────────────────────────────────────────
f = q("""SELECT customer_state, freight_pct_of_value, avg_delivery_days, orders
         FROM vw_freight_by_state ORDER BY freight_pct_of_value DESC""")

fig, ax = plt.subplots(figsize=(10, 5.8))
ax.scatter(f.avg_delivery_days, f.freight_pct_of_value,
           s=f.orders.clip(upper=12000) / 90 + 25,
           color=SEQ[1], alpha=.7, edgecolors="white", linewidths=.6, zorder=3)

for st in ["SP", "RJ", "MA", "AM", "RO"]:
    r = f[f.customer_state == st]
    if len(r):
        ax.annotate(st, xy=(r.avg_delivery_days.iloc[0], r.freight_pct_of_value.iloc[0]),
                    xytext=(6, 5), textcoords="offset points",
                    color=INK, fontsize=11.5)

ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.0f}%"))
ax.set_ylabel("Freight as a Share of Item Value")
ax.set_xlabel("Average Delivery Time (days)")
finish(fig, ax,
       "Freight Burden and Delivery Time by State",
       "Remote States Wait Longer and Pay Nearly Twice the Freight Share",
       source="Data : olist.db · states with 100+ delivered orders · bubble size = order volume")
fig.savefig("charts/freight_by_state.png", dpi=170)
plt.close(fig)

con.close()
print("3 charts written")
