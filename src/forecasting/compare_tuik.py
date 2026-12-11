"""Compare the study repo's web-scraped monthly sub-class inflation with TUIK's official values.

Web: C:/hyperboria/InflationResearchStudy/Inflations/Datas/Final_Reports/turkey_cpi_monthly_<YYYY-MM>.csv
     (output of turkey_inflation.py --monthly: monthly mean price per (store, product), Jevons, TUIK weights)
Official: data/processed/tuik_subclass_mom.csv (written by tuik_official.py)
Compares COICOP 5-digit food/non-alcoholic-beverage sub-classes (codes 011xx, 012xx) month by month, Mar-Nov 2026.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .tuik_official import OUT as OFFICIAL

WEB = Path("C:/hyperboria/InflationResearchStudy/Inflations/Datas/Final_Reports")
MONTHS = [f"2026-{m:02d}" for m in range(3, 12)]


def load_web() -> pd.DataFrame:
    rows = []
    for m in MONTHS:
        f = WEB / f"turkey_cpi_monthly_{m}.csv"
        d = pd.read_csv(f, dtype={"code": str})
        d = d[d.code.str.len().eq(5) & d.code.str.startswith("01")]
        rows.append(d.assign(month=m)[["month", "code", "weight", "mom_pct"]])
    return pd.concat(rows, ignore_index=True)


def main() -> None:
    web = load_web()
    off = pd.read_csv(OFFICIAL, dtype={"code": str}).rename(columns={"mom_pct": "tuik"})
    m = off[off.code != "0"].merge(web, on=["month", "code"], how="inner").rename(columns={"mom_pct": "web"})
    m["has_web"] = m.web.notna()
    print("TUIK sub-classes:", off[off.code != "0"].code.nunique(), "| in web tree:", web.code.nunique())
    print("share of sub-class-months with a web value, per month:")
    print(m.groupby("month").has_web.mean().round(2).to_dict(), "\n")
    c = m[m.has_web].copy()
    c["err"] = c.web - c.tuik
    rows = []
    for mo, g in c.groupby("month"):
        rows.append(dict(month=mo, n=len(g), mae=g.err.abs().mean(), median_abs=g.err.abs().median(),
                         corr=np.corrcoef(g.web, g.tuik)[0, 1], sign_agree=(np.sign(g.web) == np.sign(g.tuik)).mean(),
                         bias=g.err.mean()))
    s = pd.DataFrame(rows).round(2)
    print("per month (percentage-point errors):")
    print(s.to_string(index=False))
    print("\npooled: n", len(c), "| MAE", round(c.err.abs().mean(), 2), "| median abs", round(c.err.abs().median(), 2),
          "| corr", round(np.corrcoef(c.web, c.tuik)[0, 1], 2), "| sign agreement", round((np.sign(c.web) == np.sign(c.tuik)).mean(), 2))
    # persistence-style benchmark: "no change" and "last month's official change"
    c = c.sort_values(["code", "month"])
    c["tuik_prev"] = c.groupby("code").tuik.shift(1)
    cc = c.dropna(subset=["tuik_prev"])
    print("benchmarks on same sub-class-months: MAE of web", round(cc.err.abs().mean(), 2),
          "| MAE of 'zero inflation'", round(cc.tuik.abs().mean(), 2),
          "| MAE of 'last month's official change'", round((cc.tuik - cc.tuik_prev).abs().mean(), 2))
    # weighted food total: official sub-class changes weighted by TUIK weights vs web group-01 headline
    w = web.dropna(subset=["weight"]).drop_duplicates("code").set_index("code").weight
    off_s = off[off.code != "0"].assign(w=lambda d: d.code.map(w)).dropna(subset=["w"])
    web_s = c.assign(w=lambda d: d.code.map(w)).dropna(subset=["w"])
    agg = pd.DataFrame({
        "tuik_weighted": off_s.groupby("month").apply(lambda g: np.average(g.tuik, weights=g.w)),
        "web_weighted (matched classes)": web_s.groupby("month").apply(lambda g: np.average(g.web, weights=g.w)),
    }).round(2)
    print("\nweighted average over sub-classes (same weights), %:")
    print(agg.loc[MONTHS].to_string())
    worst = c.assign(a=c.err.abs()).sort_values("a", ascending=False).head(8)[["month", "code", "web", "tuik", "err"]].round(2)
    print("\nlargest errors:"); print(worst.to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())
