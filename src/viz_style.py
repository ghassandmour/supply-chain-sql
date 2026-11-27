"""
Shared chart style for the supply chain portfolio.

Reproduces the plotnine look used in the OM 621 transportation analysis so every
project in the portfolio renders identically: centred title, legend above the
plot, no gridlines, left and bottom spines only, source note bottom-right.

Import and call finish() as the last step before saving.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ── palette ──────────────────────────────────────────────────────────────────
# Sequential ramp, for ordered categories (years, price bands, tiers).
# Carried over unchanged from the OM 621 analysis; monotonic light -> dark.
SEQ = ["#6AAFE0", "#4b4de6", "#081468"]

# Categorical pair, for unordered comparisons (policy A vs policy B).
# Indigo is SEQ[1] so the two palettes share a family.
# Validated all-pairs: CVD dE 32.6, normal-vision dE 40.5 — both well clear.
CAT = ["#4b4de6", "#f47230"]

GRAY_RULE = "#7e7d7d"   # reference lines
GRAY_NOTE = "#9c9999"   # annotations
INK = "#000000"
INK_SOFT = "#4d4d4d"

_BASE = {
    "font.family": "DejaVu Sans",
    "font.size": 12,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": True,
    "axes.spines.bottom": True,
    "axes.edgecolor": INK,
    "axes.linewidth": 1.0,
    "axes.grid": False,
    "axes.labelcolor": INK,
    "axes.labelsize": 13,
    "xtick.color": INK_SOFT,
    "ytick.color": INK_SOFT,
    "xtick.labelsize": 11.5,
    "ytick.labelsize": 11.5,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "legend.frameon": False,
}


def apply():
    """Set the portfolio rcParams. Call once at the top of a chart script."""
    plt.rcParams.update(_BASE)


def finish(fig, ax, title, subtitle=None, source=None, legend_title=None):
    """Apply the portfolio furniture: centred title, legend above, source note.

    title      main headline, centred above the plot
    subtitle   second title line, same size, carries the finding
    source     short provenance string, bottom-right
    legend_title label shown inline before the legend keys, e.g. "Year"
    """
    heading = title if subtitle is None else f"{title}\n{subtitle}"
    ax.set_title(heading, fontsize=15, color=INK, pad=22, loc="center")

    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(handles, labels,
                  loc="lower center", bbox_to_anchor=(0.5, 1.005),
                  ncol=max(1, len(handles)), frameon=False,
                  title=legend_title, fontsize=11.5,
                  handlelength=1.6, columnspacing=1.6, borderpad=0)
        if legend_title:
            ax.get_legend().get_title().set_fontsize(11.5)
            ax.get_legend().get_title().set_color(INK)

    if source:
        fig.text(0.995, 0.012, source, ha="right", color=INK_SOFT, fontsize=10)

    fig.tight_layout(rect=[0, 0.045, 1, 1])
