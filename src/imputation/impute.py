"""Per-product linear-regression imputation over 2026-01-01 .. 2026-11-15.

For every product (source, product_key) fit  price = a + b * t  (OLS) on its
observed days (panel + optional Wayback recoveries) and fill every missing day
of the window.  Fills are bounded to [0.5*min_obs, 2*max_obs] as a sanity guard
(an unbounded line extrapolated months backwards can go negative).
Products with a single observation get a constant fill.

Flags per product-day:
  0 observed (scraped)      1 interpolated (between first and last obs)
  2 extrapolated backwards  3 extrapolated forwards      4 observed (Wayback)

Outputs
  data/processed/imputed/<category>/<source>.parquet   (completed series)
  data/processed/imputation_counts.csv  (category, month, flag, nobs_bucket, n)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
START, END = pd.Timestamp("2026-01-01"), pd.Timestamp("2026-11-15")
DAYS = pd.date_range(START, END)
T = len(DAYS)
MONTH_OF_DAY = np.asarray(DAYS.month)  # 1..11
BLOCK = 20000


def impute_block(P: np.ndarray, W: np.ndarray):
    """P: (n,T) float32 prices (nan = missing); W: (n,T) bool Wayback-origin.
    Returns filled prices, flags."""
    n = P.shape[0]
    M = ~np.isnan(P)
    t = np.arange(T, dtype=np.float64)[None, :]
    Pz = np.where(M, P, 0.0).astype(np.float64)
    cnt = M.sum(1).astype(np.float64)
    st = (M * t).sum(1)
    stt = (M * t * t).sum(1)
    sp = Pz.sum(1)
    stp = (Pz * t).sum(1)
    den = cnt * stt - st * st
    with np.errstate(divide="ignore", invalid="ignore"):
        b = np.where(den > 1e-9, (cnt * stp - st * sp) / den, 0.0)
        a = (sp - b * st) / np.maximum(cnt, 1)
    fit = a[:, None] + b[:, None] * t
    mn = np.where(M, P, np.inf).min(1)
    mx = np.where(M, P, -np.inf).max(1)
    fit = np.clip(fit, (0.5 * mn)[:, None], (2.0 * mx)[:, None])
    first = np.where(M, np.arange(T)[None, :], T).min(1)
    last = np.where(M, np.arange(T)[None, :], -1).max(1)
    idx = np.arange(T)[None, :]
    flag = np.full((n, T), 1, dtype=np.uint8)
    flag[idx < first[:, None]] = 2
    flag[idx > last[:, None]] = 3
    flag[M] = 0
    flag[M & W] = 4
    out = np.where(M, P, fit).astype(np.float32)
    return out, flag, cnt


def main() -> None:
    panel = pd.read_parquet(PROC / "panel.parquet")
    panel["w"] = False
    wb = PROC / "wayback_prices.parquet"
    if wb.exists():
        w = pd.read_parquet(wb)
        w["w"] = True
        # real scrape wins over Wayback on the same day
        panel = pd.concat([panel, w[panel.columns]], ignore_index=True)
        panel = panel.sort_values("w").drop_duplicates(["category", "source", "product_key", "date"])
        print("wayback rows added:", int(panel.w.sum()))
    panel["day"] = (panel["date"] - START).dt.days.astype(np.int16)
    panel["product_key"] = panel["product_key"].astype("category")

    counts = []
    outdir = PROC / "imputed"
    for (cat, src), g in panel.groupby(["category", "source"], sort=True, observed=True):
        g = g.assign(product_key=g["product_key"].astype(str))
        d = outdir / cat
        d.mkdir(parents=True, exist_ok=True)
        keys, inv = np.unique(g["product_key"].to_numpy(), return_inverse=True)
        n_all = len(keys)
        parts = []
        for s in range(0, n_all, BLOCK):
            e = min(s + BLOCK, n_all)
            sel = (inv >= s) & (inv < e)
            P = np.full((e - s, T), np.nan, dtype=np.float32)
            W = np.zeros((e - s, T), dtype=bool)
            r = inv[sel] - s
            dd = g["day"].to_numpy()[sel]
            P[r, dd] = g["price"].to_numpy()[sel]
            W[r, dd] = g["w"].to_numpy()[sel]
            out, flag, cnt = impute_block(P, W)
            bucket = np.where(cnt >= 5, "5+", np.where(cnt >= 2, "2-4", "1"))
            for m in range(1, 12):
                cols = MONTH_OF_DAY == m
                for f in range(5):
                    c = (flag[:, cols] == f).sum(1)
                    if c.sum():
                        for bk in ("1", "2-4", "5+"):
                            k = bucket == bk
                            tot = int(c[k].sum())
                            if tot:
                                counts.append((cat, src, m, f, bk, tot))
            parts.append(
                pd.DataFrame(
                    {
                        "product_key": np.repeat(keys[s:e], T),
                        "date": np.tile(DAYS.values, e - s),
                        "price": out.ravel(),
                        "flag": flag.ravel(),
                    }
                )
            )
        df = pd.concat(parts, ignore_index=True)
        df["product_key"] = df["product_key"].astype("category")
        df.to_parquet(d / (src.replace("/", "__") + ".parquet"), index=False)
        print(cat, src, n_all, "products", flush=True)
    pd.DataFrame(counts, columns=["category", "source", "month", "flag", "nobs_bucket", "n"]).to_csv(
        PROC / "imputation_counts.csv", index=False
    )


if __name__ == "__main__":
    sys.exit(main())
