"""Bar plot: share of product-days that are imputed, per month."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
OUTDIR = ROOT / "reports" / "imputation"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov*"]
LABELS = {0: "Observed (scraped)", 4: "Observed (Wayback)", 1: "Imputed: interpolated",
          2: "Imputed: extrapolated back", 3: "Imputed: extrapolated forward"}
COLORS = {0: "#2a9d8f", 4: "#264653", 1: "#e9c46a", 2: "#e76f51", 3: "#b5838d"}
ORDER = [0, 4, 1, 2, 3]


def shares(c: pd.DataFrame) -> pd.DataFrame:
    p = c.groupby(["month", "flag"]).n.sum().unstack(fill_value=0).reindex(range(1, 12), fill_value=0)
    for f in ORDER:
        if f not in p:
            p[f] = 0
    p = p[ORDER]
    return p.div(p.sum(1), axis=0) * 100, p


def draw(ax, c, title):
    s, raw = shares(c)
    bottom = pd.Series(0.0, index=s.index)
    for f in ORDER:
        ax.bar(MONTHS, s[f], bottom=bottom, color=COLORS[f], label=LABELS[f], width=0.75)
        bottom += s[f]
    imp = 100 - s[0] - s[4]
    for i, v in enumerate(imp):
        ax.text(i, 101, f"{v:.0f}%", ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, 110)
    ax.set_ylabel("% of product-days")
    ax.set_title(title, fontsize=10)
    return s


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    c = pd.read_csv(PROC / "imputation_counts.csv")
    fig, axes = plt.subplots(2, 1, figsize=(10, 9), sharex=True)
    s_all = draw(axes[0], c, "All products (incl. single-observation products, filled with a constant)")
    s_5 = draw(axes[1], c[c.nobs_bucket == "5+"], "Products with at least 5 observed days")
    axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False, fontsize=8)
    fig.suptitle("Share of imputed product-days by month, 2026-01-01 to 2026-11-15\n(*Nov = 1-15 only)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUTDIR / "imputed_share_by_month.png", dpi=160)
    s_all.round(2).to_csv(OUTDIR / "imputed_share_by_month_all.csv")
    s_5.round(2).to_csv(OUTDIR / "imputed_share_by_month_5plus.csv")
    # per category
    cat = c.groupby(["category", "flag"]).n.sum().unstack(fill_value=0)
    cat["imputed_pct"] = 100 * cat[[f for f in (1, 2, 3) if f in cat]].sum(1) / cat.sum(1)
    cat.round(2).to_csv(OUTDIR / "imputed_share_by_category.csv")
    print(s_all.round(1).to_string())
    print(s_5.round(1).to_string())
    print(cat["imputed_pct"].round(1).to_string())


if __name__ == "__main__":
    main()
