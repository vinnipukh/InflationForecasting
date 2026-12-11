"""COICOP-weighted share of scraped vs imputed product-days, per month.

Weights: 2026 TUFE basket (data/processed/coicop_weights.csv, 4-digit level sums to 100).
Each product's sub_category_number is rolled up to its 4-digit COICOP code.
Within a sub-category every retailer gets equal weight (products equal inside a
retailer); sub-categories are then weighted by their basket weight.  Sub-categories
with no data are reported as uncovered weight, not silently redistributed.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
REP = ROOT / "reports" / "imputation"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov*"]


def counts_from_imputed(sub: pd.DataFrame) -> pd.DataFrame:
    sub = sub.set_index(["category", "source", "product_key"]).sub4
    rows = []
    for f in sorted((PROC / "imputed").glob("*/*.parquet")):
        cat = f.parent.name
        d = pd.read_parquet(f, columns=["product_key", "date", "flag"])
        d["month"] = d["date"].dt.month.astype(np.int8)
        d["scraped"] = d["flag"].isin([0, 4])
        g = d.groupby(["product_key", "month", "scraped"], observed=True).size().rename("n").reset_index()
        g["product_key"] = g["product_key"].astype(str)
        # source name from file name (path separators were replaced by __)
        src = f.stem.replace("__", "/")
        g["category"], g["source"] = cat, src
        rows.append(g)
    c = pd.concat(rows, ignore_index=True)
    c = c.merge(sub.reset_index(), on=["category", "source", "product_key"], how="left")
    return c


def main() -> None:
    REP.mkdir(parents=True, exist_ok=True)
    w = pd.read_csv(PROC / "coicop_weights.csv", dtype={"code": str})
    w4 = w[w.code.str.len() == 4].set_index("code")["w"]
    sub = pd.read_parquet(PROC / "product_subcat.parquet")
    digits = sub.sub_code.str.replace(r"\D", "", regex=True)
    # leading zero lost (e.g. Excel): 6-digit -> 7-digit, 3-digit -> 4-digit
    digits = digits.where(digits.str.len() != 6, digits.str.zfill(7))
    digits = digits.where(digits.str.len() != 3, digits.str.zfill(4))
    sub["sub4"] = digits.str[:4]
    print("sub-code lengths:", sub.sub_code.str.len().value_counts().to_dict())
    print("share of products whose 4-digit code is in the weights:", round(sub.sub4.isin(w4.index).mean(), 4))
    unk = sub[~sub.sub4.isin(w4.index)].groupby(["category", "sub4"]).size().sort_values(ascending=False)
    print("unmatched codes (top):\n", unk.head(15).to_string())
    sub = sub[sub.sub4.isin(w4.index)][["category", "source", "product_key", "sub4"]]

    c = counts_from_imputed(sub)
    total_days = c.n.sum()
    matched = c[c.sub4.notna()]
    print("product-days with a weighted sub-category:", round(matched.n.sum() / total_days, 4))
    # per (sub4, source, month): scraped share
    s = matched.groupby(["sub4", "source", "month", "scraped"]).n.sum().unstack(fill_value=0)
    s["tot"] = s.sum(axis=1)
    s["scr"] = s.get(True, 0) / s["tot"]
    s = s.reset_index()
    # retailer-equal within sub4
    r = s.groupby(["sub4", "month"]).scr.mean().unstack()
    # product-equal within sub4 (pooled)
    p = matched.groupby(["sub4", "month", "scraped"]).n.sum().unstack(fill_value=0)
    p = (p[True] / p.sum(axis=1)).unstack() if True in p else None

    def weighted(tab: pd.DataFrame) -> pd.Series:
        ww = w4.reindex(tab.index)
        return (tab.mul(ww, axis=0).sum() / ww.sum()) * 100

    scr_r, scr_p = weighted(r), weighted(p)
    covered = w4.reindex(r.index).sum()
    out = pd.DataFrame(
        {
            "scraped_pct_retailer_equal": scr_r,
            "imputed_pct_retailer_equal": 100 - scr_r,
            "scraped_pct_product_equal": scr_p,
            "imputed_pct_product_equal": 100 - scr_p,
        }
    ).round(2)
    out.index = MONTHS
    out.to_csv(REP / "weighted_share_by_month.csv")
    print(f"basket weight covered by data: {covered:.2f}% of 100")
    print(out.to_string())

    # per main category (2-digit): weight, covered weight, scraped %, whole period
    main = w[w.code.str.len() == 2].set_index("code")["w"]
    rows = []
    for code, wt in main.items():
        codes = [x for x in w4.index if x.startswith(code)]
        have = [x for x in codes if x in r.index]
        cov = w4[have].sum()
        if have:
            ww = w4[have]
            mean_scr = (r.loc[have].mean(axis=1).mul(ww).sum() / ww.sum()) * 100
        else:
            mean_scr = np.nan
        rows.append((code, wt, w4[codes].sum(), cov, mean_scr))
    cat = pd.DataFrame(rows, columns=["coicop2", "weight_pct", "weight_4digit_sum", "weight_with_data", "scraped_pct_period"])
    cat["imputed_pct_period"] = 100 - cat.scraped_pct_period
    cat.round(2).to_csv(REP / "weighted_share_by_category.csv", index=False)
    print(cat.round(1).to_string())

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(MONTHS, scr_r, color="#2a9d8f", label="Scraped", width=0.75)
    ax.bar(MONTHS, 100 - scr_r, bottom=scr_r, color="#e76f51", label="Imputed", width=0.75)
    for i, v in enumerate(100 - scr_r):
        ax.text(i, 101, f"{v:.0f}%", ha="center", fontsize=9)
    ax.set_ylim(0, 110)
    ax.set_ylabel("% of basket weight")
    ax.set_title(
        "COICOP-weighted share of scraped vs imputed prices, 2026 (Nov = 1-15)\n"
        f"weights: 2026 TUFE basket; {covered:.0f}% of basket weight has data",
        fontsize=10,
    )
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2)
    fig.tight_layout()
    fig.savefig(REP / "weighted_share_by_month.png", dpi=160)


if __name__ == "__main__":
    main()
