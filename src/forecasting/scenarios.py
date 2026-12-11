"""Product sets and per-scenario sampling for the Category-1 baseline.

Eligible product: sub4 food code known, first scraped observation <= 2026-08-31.
miss = 1 - n_obs / (days the product's market scraped anything, 2026-02-01..2026-11-15).
Scenarios (product filter): none, miss<=90%, <=80%, <=75%, <=70%.
Sampling: random key per product (seed 0); each scenario takes the N lowest keys per sub4
among its eligible products, so stricter sets overlap with looser ones.

Output: data/processed/food_selection.parquet (one row per selected product, one bool column per scenario)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .load_food import OUT as SCRAPED
from .load_food import ROOT

S, E, AUG = pd.Timestamp("2026-02-01"), pd.Timestamp("2026-11-15"), pd.Timestamp("2026-08-31")
SCEN = {"none": 1.0, "m90": 0.90, "m80": 0.80, "m75": 0.75, "m70": 0.70}
N_PER_SUB4 = 300
SEL = ROOT / "data" / "processed" / "food_selection.parquet"


def main() -> None:
    d = pd.read_parquet(SCRAPED, columns=["source", "product_key", "date", "sub4"])
    d["source"] = d.source.astype(str)
    mdays = d.groupby("source").date.nunique().rename("market_days")
    g = d.groupby(["source", "product_key"], observed=True).agg(first=("date", "min"), n_obs=("date", "size"), sub4=("sub4", "first"))
    g = g.reset_index().join(mdays, on="source")
    g = g[g.sub4.notna() & (g["first"] <= AUG)].copy()
    g["sub4"] = g.sub4.astype(str)
    g["miss"] = 1 - g.n_obs / g.market_days
    rng = np.random.default_rng(0)
    g["key"] = rng.random(len(g))
    print("eligible products (food sub4, first obs <= Aug 31):", len(g))
    for k, th in SCEN.items():
        g[k] = False
        el = g[g.miss <= th].sort_values("key")
        idx = el.groupby("sub4").head(N_PER_SUB4).index
        g.loc[idx, k] = True
        print(f"{k:5s} eligible {len(el):6d} | sampled {len(idx):4d} | sub4 groups {el.sub4.nunique()}")
    sel = g[g[list(SCEN)].any(axis=1)].reset_index(drop=True)
    sel.to_parquet(SEL, index=False)
    print("union of sampled products:", len(sel))
    print(sel.groupby("sub4").size().to_string())


if __name__ == "__main__":
    sys.exit(main())
