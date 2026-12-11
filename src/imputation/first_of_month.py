"""First-of-month price panel: scraped/Wayback, else adjacent day, else regression.

For every product and for the 1st day of each month (Jan..Nov 2026):
  1. observed on that day (scraped, or Wayback)                    -> flag 0 / 4
  2. else observed (scraped/Wayback) on the day before (last day of the previous month)
     or the day after (the 2nd); the day before wins if both exist -> flag 5
  3. else the per-product linear-regression value (fitted on all observed days of the
     product, as in impute.py)                                     -> flag 1/2/3
Outputs
  data/processed/first_of_month.parquet
  reports/imputation/first_of_month_share.png            (unweighted, 2 panels)
  reports/imputation/first_of_month_weighted.png         (COICOP-weighted)
  reports/imputation/first_of_month_*.csv
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .impute import BLOCK, DAYS, PROC, START, T, impute_block

ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "reports" / "imputation"
FIRST = [int(DAYS.get_loc(pd.Timestamp(2026, m, 1))) for m in range(1, 12)]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]
CLASSES = {"obs": "Observed (scraped + Wayback)", "adj": "Imputed: adjacent day (day before / day after)",
           "reg": "Imputed: linear regression"}
COLORS = {"obs": "#2a9d8f", "adj": "#e9c46a", "reg": "#e76f51"}


def build() -> pd.DataFrame:
    panel = pd.read_parquet(PROC / "panel.parquet")
    panel["w"] = False
    w = pd.read_parquet(PROC / "wayback_prices.parquet")
    w["w"] = True
    panel = pd.concat([panel, w[panel.columns]], ignore_index=True)
    panel = panel.sort_values("w").drop_duplicates(["category", "source", "product_key", "date"])
    panel["day"] = (panel["date"] - START).dt.days.astype(np.int16)
    panel["category"] = panel["category"].astype(str)
    panel["source"] = panel["source"].astype(str)
    panel["product_key"] = panel["product_key"].astype(str)
    out = []
    for (cat, src), g in panel.groupby(["category", "source"], sort=True):
        keys, inv = np.unique(g["product_key"].to_numpy(), return_inverse=True)
        day, price, wb = g["day"].to_numpy(), g["price"].to_numpy(), g["w"].to_numpy()
        for s in range(0, len(keys), BLOCK):
            e = min(s + BLOCK, len(keys))
            sel = (inv >= s) & (inv < e)
            P = np.full((e - s, T), np.nan, dtype=np.float32)
            W = np.zeros((e - s, T), dtype=bool)
            r = inv[sel] - s
            P[r, day[sel]] = price[sel]
            W[r, day[sel]] = wb[sel]
            fill, flag, cnt = impute_block(P, W)
            M = ~np.isnan(P)
            for mi, d in enumerate(FIRST):
                prev = M[:, d - 1] if d > 0 else np.zeros(e - s, dtype=bool)
                nxt = M[:, d + 1]
                adj = ~M[:, d] & (prev | nxt)
                f = np.where(adj, 5, flag[:, d]).astype(np.uint8)
                pr = np.where(adj, np.where(prev, P[:, d - 1 if d > 0 else 0], P[:, d + 1]), fill[:, d])
                out.append(pd.DataFrame({"category": cat, "source": src, "product_key": keys[s:e], "month": mi + 1,
                                         "flag": f, "price": pr.astype(np.float32), "nobs": cnt.astype(np.int16)}))
        print(cat, src, len(keys), flush=True)
    df = pd.concat(out, ignore_index=True)
    for c in ("category", "source", "product_key"):
        df[c] = df[c].astype("category")
    df.to_parquet(PROC / "first_of_month.parquet", index=False)
    return df


def klass(flag: pd.Series) -> pd.Series:
    return pd.Series(np.select([flag.isin([0, 4]), flag == 5], ["obs", "adj"], "reg"), index=flag.index)


def bars(ax, shares: pd.DataFrame, ylabel: str, title: str) -> None:
    bottom = np.zeros(len(shares))
    for k in CLASSES:
        ax.bar(MONTHS, shares[k], bottom=bottom, color=COLORS[k], label=CLASSES[k], width=0.75)
        bottom += shares[k].to_numpy()
    for i, v in enumerate(100 - shares["obs"]):
        ax.text(i, 101, f"{v:.0f}%", ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, 110)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=10)


def plots(df: pd.DataFrame) -> None:
    REP.mkdir(parents=True, exist_ok=True)
    df["k"] = klass(df["flag"]).to_numpy()
    detail = df.groupby(["month", "flag"], observed=True).size().unstack(fill_value=0)
    (detail.div(detail.sum(1), axis=0) * 100).round(2).to_csv(REP / "first_of_month_flags_all.csv")

    def share(d: pd.DataFrame) -> pd.DataFrame:
        s = d.groupby(["month", "k"], observed=True).size().unstack(fill_value=0).reindex(range(1, 12), fill_value=0)
        for k in CLASSES:
            if k not in s:
                s[k] = 0
        s = s[list(CLASSES)]
        return s.div(s.sum(1), axis=0) * 100

    s_all, s_5 = share(df), share(df[df.nobs >= 5])
    s_all.round(2).to_csv(REP / "first_of_month_share_all.csv")
    s_5.round(2).to_csv(REP / "first_of_month_share_5plus.csv")
    fig, axes = plt.subplots(2, 1, figsize=(10, 9), sharex=True)
    bars(axes[0], s_all, "% of products", "All products")
    bars(axes[1], s_5, "% of products", "Products with at least 5 observed days")
    axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1, frameon=False, fontsize=8)
    fig.suptitle("Observed vs imputed prices on the 1st day of each month, 2026", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(REP / "first_of_month_share.png", dpi=160)
    plt.close(fig)
    print(s_all.round(1).to_string())

    # COICOP-weighted
    wts = pd.read_csv(PROC / "coicop_weights.csv", dtype={"code": str})
    w4 = wts[wts.code.str.len() == 4].set_index("code")["w"]
    sub = pd.read_parquet(PROC / "product_subcat.parquet")
    dg = sub.sub_code.str.replace(r"\D", "", regex=True)
    dg = dg.where(dg.str.len() != 6, dg.str.zfill(7))
    dg = dg.where(dg.str.len() != 3, dg.str.zfill(4))
    sub["sub4"] = dg.str[:4]
    sub = sub[sub.sub4.isin(w4.index)][["category", "source", "product_key", "sub4"]]
    for c in ("category", "source", "product_key"):
        sub[c] = sub[c].astype(str)
    d = df[["category", "source", "product_key", "month", "k"]].copy()
    for c in ("category", "source", "product_key"):
        d[c] = d[c].astype(str)
    d = d.merge(sub, on=["category", "source", "product_key"], how="inner")
    print("share of first-of-month rows with weighted sub-category:", round(len(d) / len(df), 3))
    for k in CLASSES:
        d[k] = (d.k == k).astype(np.float32)
    cols = list(CLASSES)
    per = d.groupby(["sub4", "source", "month"])[cols].mean().reset_index()
    ret = per.groupby(["sub4", "month"])[cols].mean()          # retailer-equal inside sub-category
    prod = d.groupby(["sub4", "month"])[cols].mean()           # product-equal
    covered = w4.reindex(ret.index.get_level_values(0).unique()).sum()

    def weighted(t: pd.DataFrame) -> pd.DataFrame:
        ww = pd.Series(t.index.get_level_values(0).map(w4).to_numpy(), index=t.index)
        num = t.mul(ww, axis=0).groupby(level=1).sum()
        return num.div(ww.groupby(level=1).sum(), axis=0) * 100

    wr, wp = weighted(ret), weighted(prod)
    out = pd.concat({"retailer_equal": wr.round(2), "product_equal": wp.round(2)}, axis=1)
    out.index = MONTHS
    out.to_csv(REP / "first_of_month_weighted.csv")
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars(ax, wr, "% of basket weight", f"COICOP-weighted (2026 TUFE basket; {covered:.0f}% of weight has data)")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=1, fontsize=8)
    fig.suptitle("Observed vs imputed prices on the 1st day of each month, 2026", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(REP / "first_of_month_weighted.png", dpi=160)
    print(out.to_string())


if __name__ == "__main__":
    plots(build())
