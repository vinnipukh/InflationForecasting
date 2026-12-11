"""TUIK-method monthly sub-class inflation from our scraped food panel, raw vs forward-filled, vs official TUIK.

No model is trained. Per (market, product): daily price series Feb 1..Nov 15.
  raw   : monthly price = mean of the days with a real price (missing days ignored)
  ffill : missing days filled with the last real price (from the first observation; never backward), then monthly mean
Monthly relative = price(m) / price(m-1) - 1 per (market, product) present in both months, outlier band as in the
repo calculator; then repo `_tuik_cpi` (Jevons per 7-digit item, mean per 5-digit subclass, TUIK weights).
Official TUIK sub-class MoM (data/processed/tuik_subclass_mom.csv) is only the evaluation target.
Scenarios: product filter on missing share (none / <=90 / 80 / 75 / 70 %), as in scenarios.py.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .load_food import OUT as SCRAPED
from .load_food import ROOT  # noqa: F401  (also puts the repo calculator on sys.path)
from .scenarios import SCEN

sys.path.insert(0, "C:/hyperboria/InflationResearchStudy/Inflations/Codes")
from turkey_inflation import _tuik_cpi  # noqa: E402

DAYS = pd.date_range("2026-02-01", "2026-11-15")
MONTHS = [f"2026-{m:02d}" for m in range(2, 12)]
BAND = 1.0  # relatives outside [1/(1+T), 1+T] dropped (repo default is similar; T=1 -> ratio in [0.5, 2])
OFF = ROOT / "data" / "processed" / "tuik_subclass_mom.csv"


def monthly_prices(d: pd.DataFrame, mode: str) -> pd.DataFrame:
    """rows: (source, product_key, month, price)."""
    out = []
    mday = DAYS.to_series().dt.strftime("%Y-%m").to_numpy()
    for (src, key), g in d.groupby(["source", "product_key"], observed=True, sort=False):
        y = np.full(len(DAYS), np.nan)
        y[(g.date - DAYS[0]).dt.days.to_numpy()] = g.price.to_numpy()
        if mode == "ffill":
            first = np.flatnonzero(~np.isnan(y))[0]
            y[first:] = pd.Series(y[first:]).ffill().to_numpy()
        s = pd.Series(y).groupby(mday).mean().dropna()
        out.append(pd.DataFrame({"source": src, "product_key": key, "month": s.index, "price": s.to_numpy()}))
    return pd.concat(out, ignore_index=True)


def index_by_month(mp: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
    mp = mp.merge(meta, on=["source", "product_key"])
    rows = []
    for m_prev, m in zip(MONTHS[:-1], MONTHS[1:]):
        a = mp[mp.month == m_prev][["source", "product_key", "price", "code7"]].rename(columns={"price": "past"})
        b = mp[mp.month == m][["source", "product_key", "price"]]
        j = b.merge(a, on=["source", "product_key"])
        j["relative"] = (j.price / j.past - 1) * 100
        j = j[(j.price / j.past <= 1 + BAND) & (j.price / j.past >= 1 / (1 + BAND))]
        cpi = _tuik_cpi(j.rename(columns={"code7": "item_code"})[["item_code", "relative"]])
        for code, v in cpi["nodes"].items():
            if len(code) == 5 and code.startswith("01"):
                rows.append((m, code, v, len(j)))
    return pd.DataFrame(rows, columns=["month", "code", "web", "n_products"])


def score(idx: pd.DataFrame, off: pd.DataFrame) -> dict:
    m = idx.merge(off, on=["month", "code"])
    m = m[m.month >= "2026-03"]
    e = m.web - m.tuik
    return dict(n=len(m), mae=e.abs().mean(), median_abs=e.abs().median(), bias=e.mean(),
                corr=np.corrcoef(m.web, m.tuik)[0, 1], sign=(np.sign(m.web) == np.sign(m.tuik)).mean())


def main() -> None:
    d = pd.read_parquet(SCRAPED)
    d["source"] = d.source.astype(str)
    d = d[d.code7.notna()].copy()
    d["code7"] = d.code7.astype(str)
    sel = pd.read_parquet(ROOT / "data" / "processed" / "food_selection.parquet")  # miss share per product
    meta = d.drop_duplicates(["source", "product_key"])[["source", "product_key", "code7"]]
    n = d.groupby(["source", "product_key"], observed=True).size().rename("n_obs").reset_index()
    md = d.groupby("source").date.nunique().rename("market_days")
    n = n.join(md, on="source")
    n["miss"] = 1 - n.n_obs / n.market_days
    off = pd.read_csv(OFF, dtype={"code": str}).rename(columns={"mom_pct": "tuik"})
    off = off[off.code != "0"]
    res, by_month = [], []
    for mode in ("raw", "ffill"):
        for sname, th in SCEN.items():
            keep = n[n.miss <= th][["source", "product_key"]]
            dd = d.merge(keep, on=["source", "product_key"])
            mp = monthly_prices(dd, mode)
            idx = index_by_month(mp, meta)
            r = score(idx, off)
            res.append(dict(fill=mode, scenario=sname, products=len(keep), **r))
            by_month.append(idx.assign(fill=mode, scenario=sname))
            print(mode, sname, "done", flush=True)
    out = pd.DataFrame(res).round(3)
    print(out.to_string(index=False))
    pd.concat(by_month).to_parquet(ROOT / "data" / "processed" / "tuik_method_index.parquet", index=False)
    out.to_csv(ROOT / "reports" / "tuik_method_scores.csv", index=False)


if __name__ == "__main__":
    main()
