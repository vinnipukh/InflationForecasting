"""Masked-window backtest: regression-only backfill vs Wayback + regression.

The real gap is the weeks before each store's scraper started. To measure how
well each method would fill it, recreate the gap where the truth is known:
hide each store's first WINDOW days of scraped prices, fill them from what
would be available in the real gap, and compare with the hidden prices.

Available in the real gap: the store's prices *after* the gap, daily USD/TRY,
TÜİK's monthly CPI (data/raw/cpi/cpi_monthly_hmb.csv) and (method B) the
product pages Wayback captured inside the gap.

Methods (all work on log prices, backwards from each product's first price
after the window, its "anchor"):
  A0  carry back    every hidden day gets the anchor price
  A1  trend + FX    Δlog p = α·days + γ·Δlog USDTRY, fit per store on the known
                    period, run backwards from the anchor
  A2  food CPI      Δlog p = Δlog food CPI (pass-through 1, nothing fitted)
  A3  trend + CPI   Δlog p = α·days + β·Δlog food CPI, fit per store
  B   Wayback       on days Wayback captured the product page, the true price
                    (assumes the page is parsed correctly: an upper bound);
                    log-linear between captured days and the anchor; B_BASE
                    backwards from the earliest capture
  Bg  Wayback at    as B, but with as many captured products as Wayback holds
      gap coverage  in the store's *real* gap (Jan 1 -> scraper start): random
                    products, captures per product as in the real gap, random
                    hidden days. The practice window is captured less densely
                    than the real gap for several stores, so B alone understates

Monthly CPI changes are spread evenly over the days of each month.

Metrics, per store and pooled:
  coverage      share of products with >= 1 Wayback capture in the window
  gap_coverage  the same share in the store's real gap
  mape          mean absolute % error on the hidden product-days
  infl_err      window inflation of the store index (method − truth), % points
  change F1     price changes (|Δ| > 0.5 % between consecutive observations)
                that the method puts on the same observation

    uv run python -m src.backfill_test.backtest
Output: data/processed/backfill_test/{store_metrics.csv, pooled.json, real_gap_coverage.csv}
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

OUT = Path("data/processed/backfill_test")
CPI_CSV = Path("data/raw/cpi/cpi_monthly_hmb.csv")
WINDOW = 48          # days: same length as the real Jan 1 – Feb 17 gap
EDGE = 7             # days averaged at each end of the window for inflation
CHANGE = 0.005       # |Δlog p| that counts as a price change
MAX_H = 90           # longest horizon (days) used to fit the regressions
NEAREST = 2          # Wayback day without a scrape: use a scrape within ±2 days
MIN_WIN_DAYS, MIN_KNOWN_DAYS = 10, 30

# regression models: covariates and fixed coefficients (None = fit per store)
MODELS = {
    "A1": (["days", "fx"], None),
    "A2": (["cpi_food"], [1.0]),
    "A3": (["days", "cpi_food"], None),
}
B_BASE = "A2"        # the best regression-only method in the backtest
METHODS = ["A0", *MODELS, "B", "Bg"]


def usdtry() -> pd.Series:
    cache = OUT / "usdtry.csv"
    if not cache.exists():
        r = requests.get("https://api.frankfurter.dev/v1/2025-12-01..2026-11-20",
                         params={"from": "USD", "to": "TRY"}, timeout=60)
        rates = r.json()["rates"]
        pd.Series({k: v["TRY"] for k, v in rates.items()}, name="usdtry").to_csv(cache)
    s = pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0]
    s = s.reindex(pd.date_range(s.index.min(), s.index.max())).ffill()  # weekends
    return np.log(s)


def daily_log_cpi(col: str) -> pd.Series:
    """Monthly % changes -> daily log index, each month's change spread evenly over its days."""
    m = pd.read_csv(CPI_CSV)
    days = pd.date_range(m.month.min() + "-01", pd.Period(m.month.max()).end_time.normalize())
    step = pd.Series(0.0, index=days)
    for month, pct in zip(m.month, m[col]):
        idx = step.index[step.index.to_period("M") == pd.Period(month)]
        step[idx] = np.log1p(pct / 100) / len(idx)
    return step.cumsum()


def covariates() -> dict[str, pd.Series]:
    days = pd.date_range("2025-12-01", "2026-11-30")
    return {"days": pd.Series(np.arange(len(days), dtype=float), index=days),
            "fx": usdtry(), "cpi_food": daily_log_cpi("food_mom"), "cpi_all": daily_log_cpi("cpi_mom")}


def load_panel() -> pd.DataFrame:
    d = pd.read_parquet("data/processed/all_stores_regular.parquet",
                        columns=["store", "name", "date", "regular"])
    d = d[d.regular > 0].dropna()
    d = d.groupby(["store", "name", "date"], as_index=False).regular.median()
    d["lp"] = np.log(d.regular)
    return d


def delta(cov, feats, d_from, d_to) -> np.ndarray:
    """Covariate changes between two date arrays, one column per feature."""
    return np.column_stack([cov[f].reindex(d_from).values - cov[f].reindex(d_to).values for f in feats])


def fit(known: pd.DataFrame, cov, feats) -> np.ndarray:
    first = known.loc[known.groupby("name").date.idxmin(), ["name", "date", "lp"]]
    k = known.merge(first, on="name", suffixes=("", "_a"))
    k["h"] = (k.date - k.date_a).dt.days
    k = k[(k.h > 0) & (k.h <= MAX_H)]
    X = delta(cov, feats, k.date, k.date_a)
    y = (k.lp - k.lp_a).values
    ok = np.isfinite(X).all(1)
    coef, *_ = np.linalg.lstsq(X[ok], y[ok], rcond=None)
    return coef


def back(lp_from, d_from, d_to, cov, feats, coef) -> np.ndarray:
    """Run a model backwards from (d_from, lp_from) to the earlier days d_to."""
    return lp_from - delta(cov, feats, d_from, d_to) @ coef


def fill_b(hid, anchor, wb, cov, feats, coef):
    """Wayback points (true price on captured days) + log-linear interpolation."""
    pts = hid.merge(wb, on=["name", "date"])[["name", "date", "lp"]]
    # captured days the scraper missed: take a scrape within ±NEAREST days
    miss = wb.merge(hid[["name", "date"]], on=["name", "date"], how="left", indicator=True)
    miss = miss[miss._merge == "left_only"][["name", "date"]]
    if len(miss):
        near = pd.merge_asof(miss.sort_values("date"), hid.sort_values("date")[["name", "date", "lp"]]
                             .rename(columns={"date": "d_obs"}), left_on="date", right_on="d_obs",
                             by="name", direction="nearest", tolerance=pd.Timedelta(days=NEAREST))
        pts = pd.concat([pts, near.dropna()[["name", "date", "lp"]]])
    pts = pd.concat([pts, anchor.rename(columns={"date_a": "date", "lp_a": "lp"})[["name", "date", "lp"]]])
    pts = pts.drop_duplicates(["name", "date"]).sort_values(["name", "date"])

    out = []
    by_name = dict(tuple(pts.groupby("name")))
    for name, g in hid.groupby("name"):
        p = by_name[name]
        x = p.date.values.astype("datetime64[D]").astype(float)
        t = g.date.values.astype("datetime64[D]").astype(float)
        est = np.interp(t, x, p.lp.values)
        early = t < x[0]
        if early.any():
            d_to = g.date[early].reset_index(drop=True)
            d_from = pd.Series([p.date.iloc[0]] * len(d_to))
            est[early] = back(p.lp.values[0], d_from, d_to, cov, feats, coef)
        out.append(pd.Series(est, index=g.index))
    return pd.concat(out)


def change_f1(df: pd.DataFrame, col: str) -> tuple[float, float, float]:
    d = df.sort_values(["name", "date"])
    true = d.groupby("name").lp.diff().abs() > CHANGE
    pred = d.groupby("name")[col].diff().abs() > CHANGE
    tp = (true & pred).sum()
    prec = tp / pred.sum() if pred.sum() else np.nan
    rec = tp / true.sum() if true.sum() else np.nan
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else 0.0
    return prec, rec, f1


def index_inflation(df: pd.DataFrame, col: str, start, end) -> float:
    rel = df[col] - df.lp_a
    daily = rel.groupby(df.date).mean()
    first = daily[daily.index < start + pd.Timedelta(days=EDGE)].mean()
    last = daily[daily.index > end - pd.Timedelta(days=EDGE)].mean()
    return 100 * (last - first)


def simulate_wb(hid, coverage, per_product, seed=0):
    """Random Wayback captures at the real gap's density."""
    rng = np.random.default_rng(seed)
    names = hid.name.unique()
    pick = names[rng.random(len(names)) < coverage]
    k = max(1, round(per_product))
    rows = hid[hid.name.isin(pick)].sample(frac=1, random_state=seed).groupby("name").head(k)
    return rows[["name", "date"]]


def run_store(store, d, wb_all, cov, gap):
    start = d.date.min()
    end = start + pd.Timedelta(days=WINDOW - 1)
    hid, known = d[d.date <= end], d[d.date > end]
    if hid.date.nunique() < MIN_WIN_DAYS or known.date.nunique() < MIN_KNOWN_DAYS:
        return None
    anchor = known.loc[known.groupby("name").date.idxmin(), ["name", "date", "lp"]] \
        .rename(columns={"date": "date_a", "lp": "lp_a"})
    hid = hid.merge(anchor, on="name")            # products seen on both sides
    wb = wb_all[(wb_all.store == store) & wb_all.date.between(start, end)
                & wb_all.name.isin(hid.name.unique())][["name", "date"]].drop_duplicates()

    n_prod = hid.name.nunique()
    row = {
        "store": store, "window": f"{start:%Y-%m-%d}..{end:%Y-%m-%d}",
        "products": n_prod, "hidden_obs": len(hid), "scrape_days": hid.date.nunique(),
        "wb_products": wb.name.nunique(), "wb_product_days": len(wb),
        "coverage": wb.name.nunique() / n_prod, "gap_coverage": gap.coverage,
        "true_infl": index_inflation(hid, "lp", start, end),
        "food_cpi_window": 100 * (cov["cpi_food"][end] - cov["cpi_food"][start]),
    }
    hid["A0"] = hid.lp_a
    coefs = {}
    for name, (feats, fixed) in MODELS.items():
        coef = np.asarray(fixed) if fixed is not None else fit(known, cov, feats)
        coefs[name] = (feats, coef)
        hid[name] = back(hid.lp_a.values, hid.date_a, hid.date, cov, feats, coef)
        row.update({f"{name}_{f}": float(c) for f, c in zip(feats, coef)})
    anc = anchor[anchor.name.isin(hid.name)]
    hid["B"] = fill_b(hid, anc, wb, cov, *coefs[B_BASE])
    hid["Bg"] = fill_b(hid, anc, simulate_wb(hid, gap.coverage, gap.per_product), cov, *coefs[B_BASE])

    for m in METHODS:
        row[f"mape_{m}"] = 100 * np.mean(np.abs(np.exp(hid[m] - hid.lp) - 1))
        row[f"infl_err_{m}"] = index_inflation(hid, m, start, end) - row["true_infl"]
        row[f"prec_{m}"], row[f"rec_{m}"], row[f"f1_{m}"] = change_f1(hid, m)
    return row


def real_gap_coverage(panel, wb_all) -> pd.DataFrame:
    """In the actual gap (Jan 1 → scraper start): products with >= 1 Wayback capture."""
    rows = []
    for store, d in panel.groupby("store"):
        start = d.date.min()
        first2w = d[d.date < start + pd.Timedelta(days=14)].name.unique()
        wb = wb_all[(wb_all.store == store) & (wb_all.date >= "2026-01-01") & (wb_all.date < start)
                    & wb_all.name.isin(first2w)]
        n_days = len(wb.drop_duplicates(["name", "date"]))
        rows.append({"store": store, "gap": f"2026-01-01..{start - pd.Timedelta(days=1):%Y-%m-%d}",
                     "products": len(first2w), "wb_products": wb.name.nunique(), "wb_product_days": n_days,
                     "coverage": wb.name.nunique() / max(len(first2w), 1),
                     "per_product": n_days / max(wb.name.nunique(), 1)})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cov = covariates()
    panel = load_panel()
    wb_all = pd.read_parquet(OUT / "wayback_product_days.parquet")
    gap = real_gap_coverage(panel, wb_all)
    gap.to_csv(OUT / "real_gap_coverage.csv", index=False)
    g = gap.set_index("store")
    rows = [r for s, d in panel.groupby("store") if (r := run_store(s, d, wb_all, cov, g.loc[s]))]
    m = pd.DataFrame(rows)
    m.to_csv(OUT / "store_metrics.csv", index=False)

    w = m.products
    pooled = {"stores": len(m), "products": int(w.sum()),
              "coverage": float(np.average(m.coverage, weights=w)),
              "gap_coverage_all_stores": float(gap.wb_products.sum() / gap.products.sum())}
    for meth in METHODS:
        pooled[meth] = {
            "abs_infl_err": float(np.average(m[f"infl_err_{meth}"].abs(), weights=w)),
            "mape": float(np.average(m[f"mape_{meth}"], weights=w)),
            **{k: float(np.average(m[f"{k}_{meth}"].fillna(0), weights=w)) for k in ["f1", "prec", "rec"]},
        }
    (OUT / "pooled.json").write_text(json.dumps(pooled, indent=2))

    pd.set_option("display.width", 300, "display.max_columns", 60)
    cols = ["store", "products", "coverage", "gap_coverage", "true_infl", "food_cpi_window"] + \
        [f"infl_err_{x}" for x in METHODS] + [f"mape_{x}" for x in METHODS]
    print(m[cols].round(2).to_string(index=False))
    print(m[["store"] + [c for c in m if c.startswith(("A1_", "A3_"))]].round(4).to_string(index=False))
    print(pd.DataFrame({k: v for k, v in pooled.items() if isinstance(v, dict)}).round(3).to_string())
    print({k: v for k, v in pooled.items() if not isinstance(v, dict)})


if __name__ == "__main__":
    main()
