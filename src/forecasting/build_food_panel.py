"""Build the Category-1 (01_Food) daily modelling table.

Products: imputed 01_Food panel, restricted to products with a real (flag 0/4)
observation in the Feb-Aug window (products first seen later are dropped) and
to COICOP-01 sub-categories (4-digit code in the TUFE weights).
Series: per sub-category, mean log price relative (price / price on 2026-02-01)
over products, averaged equally over retailers -> index (Feb 1 = 100).

Output: data/processed/food_model_table.parquet
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
CAT = "01_Food"
BASE = pd.Timestamp("2026-02-01")
FIRST_OK = pd.Timestamp("2026-02-28")  # first real observation must be by here
LAST = pd.Timestamp("2026-11-15")


def sub4_map() -> pd.DataFrame:
    w = pd.read_csv(PROC / "coicop_weights.csv", dtype={"code": str})
    w4 = set(w[w.code.str.len() == 4].code)
    s = pd.read_parquet(PROC / "product_subcat.parquet")
    s = s[s.category == CAT].copy()
    d = s.sub_code.str.replace(r"\D", "", regex=True)
    d = d.where(d.str.len() != 6, d.str.zfill(7))
    d = d.where(d.str.len() != 3, d.str.zfill(4))
    d = d.where(d != "0", "0119")  # products without a code go to 01199 (other food n.e.c.)
    s["sub4"] = d.str[:4]
    s = s[s.sub4.isin(w4) & s.sub4.str.startswith("01")]
    return s[["source", "product_key", "sub4"]].drop_duplicates(["source", "product_key"])


def main() -> None:
    sm = sub4_map()
    rows, stats = [], []
    for f in sorted((PROC / "imputed" / CAT).glob("*.parquet")):
        src = f.stem.replace("__", "/")
        d = pd.read_parquet(f)
        d = d[(d.date >= BASE) & (d.date <= LAST)]
        d["product_key"] = d["product_key"].astype(str)
        real = d[d.flag.isin([0, 4])]
        first = real.groupby("product_key").date.min()
        n0 = d.product_key.nunique()
        keep = first[first <= FIRST_OK].index
        m = sm[sm.source == src].set_index("product_key").sub4
        keep = keep.intersection(m.index)
        stats.append((src, n0, len(first), int((first <= FIRST_OK).sum()), len(keep)))
        d = d[d.product_key.isin(keep)]
        base = d[d.date == BASE].set_index("product_key").price
        d = d.join(base.rename("p0"), on="product_key")
        d = d[d.p0 > 0]
        d["lr"] = np.log(d.price / d.p0)
        d["sub4"] = d.product_key.map(m)
        d["real"] = d.flag.isin([0, 4])
        g = d.groupby(["sub4", "date"], observed=True).agg(lr=("lr", "mean"), n=("lr", "size"), real=("real", "mean"))
        g["source"] = src
        rows.append(g.reset_index())
    st = pd.DataFrame(stats, columns=["source", "products", "with_real_obs", "first_real<=Feb28", "kept"])
    print(st.to_string(index=False))
    print("TOTAL kept products:", st.kept.sum())
    r = pd.concat(rows, ignore_index=True)
    # equal weight over retailers within sub-category
    a = r.groupby(["date", "sub4"]).agg(lr=("lr", "mean"), n_products=("n", "sum"), real_share=("real", "mean"))
    idx = (100 * np.exp(a.lr)).unstack("sub4")
    idx.columns = [f"idx_{c}" for c in idx.columns]
    out = idx.copy()
    out["n_products"] = a.n_products.groupby("date").sum()
    out["real_share"] = a.real_share.groupby("date").mean()
    w = pd.read_csv(PROC / "coicop_weights.csv", dtype={"code": str}).set_index("code").w
    cols = [c for c in idx.columns]
    ww = pd.Series({c: w[c[4:]] for c in cols})
    out["idx_food"] = (idx[cols].mul(ww, axis=1).sum(axis=1)) / ww.sum()
    # calendar exogenous variables (for SARIMAX)
    di = out.index
    out["dow"] = di.dayofweek
    out["dom"] = di.day
    out["is_first_of_month"] = (di.day == 1).astype(int)
    out["is_weekend"] = (di.dayofweek >= 5).astype(int)
    out["month"] = di.month
    bounds = [("2026-02-01", "2026-04-30", "train1"), ("2026-05-01", "2026-06-30", "test1"),
              ("2026-07-01", "2026-08-31", "train2"), ("2026-09-01", "2026-10-31", "test2"),
              ("2026-11-01", "2026-11-15", "validation")]
    out["split"] = ""
    for a_, b_, n_ in bounds:
        out.loc[a_:b_, "split"] = n_
    out.to_parquet(PROC / "food_model_table.parquet")
    print(out.shape)


if __name__ == "__main__":
    sys.exit(main())
