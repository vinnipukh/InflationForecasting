"""Per-product coverage stats for Category 1 (01_Food), scraped data only (flag 0).

Product set: first scraped observation <= 2026-08-31 (products added later are ignored).
Missing share = 1 - n_obs / (days the product's market scraped anything in 2026-02-01..2026-11-15).

Output: data/processed/food_product_stats.parquet
        one row per (source, product_key): sub4, first, last, n_obs, market_days, miss,
        and n_obs per split window (train1, test1, train2, test2, val).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from .build_food_panel import CAT, PROC, sub4_map

S, E, AUG = pd.Timestamp("2026-02-01"), pd.Timestamp("2026-11-15"), pd.Timestamp("2026-08-31")
WINDOWS = {
    "train1": ("2026-02-01", "2026-04-30"),
    "test1": ("2026-05-01", "2026-06-30"),
    "train2": ("2026-07-01", "2026-08-31"),
    "test2": ("2026-09-01", "2026-10-31"),
    "val": ("2026-11-01", "2026-11-15"),
}
THRESHOLDS = (0.90, 0.80, 0.75, 0.70)


def main() -> None:
    sm = sub4_map().set_index(["source", "product_key"]).sub4
    parts = []
    for f in sorted((PROC / "imputed" / CAT).glob("*.parquet")):
        src = f.stem.replace("__", "/")
        d = pd.read_parquet(f, columns=["product_key", "date", "flag"])
        d = d[(d.flag == 0) & (d.date >= S) & (d.date <= E)]
        d["product_key"] = d["product_key"].astype(str)
        d = d.drop_duplicates(["product_key", "date"])
        market_days = d.date.nunique()
        g = d.groupby("product_key").date.agg(first="min", last="max", n_obs="size")
        for k, (a, b) in WINDOWS.items():
            g[f"n_{k}"] = d[(d.date >= a) & (d.date <= b)].groupby("product_key").size().reindex(g.index).fillna(0).astype(int)
        g = g[g["first"] <= AUG].copy()
        g["source"], g["market_days"] = src, market_days
        g["miss"] = 1 - g.n_obs / g.market_days
        parts.append(g.reset_index())
    t = pd.concat(parts, ignore_index=True)
    t["sub4"] = [sm.get((s, p)) for s, p in zip(t.source, t.product_key)]
    t.to_parquet(PROC / "food_product_stats.parquet", index=False)

    print("Feb-Aug product set:", len(t), "| with COICOP-01 sub4:", int(t.sub4.notna().sum()))
    for th in THRESHOLDS:
        k = t[(t.miss <= th) & t.sub4.notna()]
        print(f"miss <= {th:.0%}: {len(k):>7} products | >=10 obs in train1: {(k.n_train1 >= 10).sum():>6} "
              f"| >=10 in train1+train2: {((k.n_train1 + k.n_test1 + k.n_train2) >= 10).sum():>6}")
    k = t[t.sub4.notna()]
    print(f"no drop     : {len(k):>7} products | >=10 obs in train1: {(k.n_train1 >= 10).sum():>6}")
    print("\nmiss <= 70% by market:\n", k[k.miss <= 0.70].groupby("source").size().to_string())
    print("\nmiss <= 70% by sub4:\n", k[k.miss <= 0.70].groupby("sub4").size().to_string())


if __name__ == "__main__":
    sys.exit(main())
