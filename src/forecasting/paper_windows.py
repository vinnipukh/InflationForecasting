"""
paper_windows.py — inflation over the ASYU 2026 paper's monthly windows (and the later months)
from the daily division indices, next to TÜİK and the paper's own numbers.

    uv run python -m src.forecasting.paper_windows

Window m = index on the 1st of the next month / index on the 1st of month m − 1, as in the paper
(endpoint snapshots 2026-03-01 → 2026-04-01 etc.).

Per division:
  obs      the daily index with gaps left as they are (no imputation)
  imp      mean of the 20 imputed draws, with the 5–95 % band
  status   measured  = scraped stores on both endpoints and < 50 % backcast weight in the window
           backcast  = mostly TÜİK-driven (scraping had not started); comparing it with TÜİK is
                       circular, so these rows are left out of the "measured" aggregate
Aggregates (TÜİK 2026 basket weights, renormalised over the divisions included):
  measured_agg   measured divisions only (closest to the paper's method: observed categories)
  all13_imp      all 13 divisions from the imputed series (backcast ones copy TÜİK)
Writes reports/index/paper_windows.csv and prints the tables.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.forecasting import build_index as B
from src.forecasting.impute import TUIK
from src.store_weighted import prototype_store_weighted as proto

MONTHS = pd.period_range("2026-03", "2026-10", freq="M")
PAPER_MONTHS = ["2026-03", "2026-04", "2026-05"]
# ASYU 2026, Table 6 / Table 3 (rental housing reported separately, not in the paper aggregate;
# the paper's "Cosmetics 06" is COICOP 2018 group 13)
PAPER = {"01": [2.22, 1.84, 1.26], "03": [np.nan, -1.34, -0.42], "05": [np.nan, 1.95, 0.42],
         "13": [np.nan, np.nan, -0.69], "04": [-1.59, 1.62, 2.06], "00": [2.00, 1.16, 0.62]}


def _at(s: pd.Series, day: pd.Timestamp) -> float:
    return float(s.get(day, np.nan))


def division_rows() -> pd.DataFrame:
    tuik = pd.read_csv(TUIK, comment="#", dtype={"division": str}).set_index(["month", "division"])["mom_pct"]
    rows = []
    for code in sorted(B.DIVISIONS):
        dv = B.division(code)
        d = pd.read_csv(dv.out / f"{dv.prefix}index_daily_imputed.csv", index_col=0, parse_dates=True)
        draws = pd.read_parquet(dv.out / f"{dv.prefix}imputed_draws.parquet")
        lvl = np.exp(draws.fillna(0).cumsum() / 100)
        first_obs = d.index[d["n_stores_obs"] > 0].min()
        for m in MONTHS:
            t0, t1 = m.start_time, (m + 1).start_time
            if t0 not in d.index or t1 not in d.index:
                continue
            w = d.loc[t0 + pd.Timedelta(days=1):t1]
            r = (lvl.loc[t1] / lvl.loc[t0] - 1) * 100
            obs = (_at(d["index_obs"], t1) / _at(d["index_obs"], t0) - 1) * 100 if t0 >= first_obs else np.nan
            bc = float(w["backcast_share"].fillna(0).mean() + w["agg_fill"].mean())
            ms = m.strftime("%Y-%m")
            rows.append({
                "month": ms, "division": code, "folder": B.DIVISIONS[code],
                "obs": obs, "imp": float(r.mean()), "imp_p05": float(r.quantile(.05)),
                "imp_p95": float(r.quantile(.95)), "tuik": tuik.get((ms, code), np.nan),
                "paper": PAPER.get(code, [np.nan] * 3)[PAPER_MONTHS.index(ms)] if ms in PAPER_MONTHS else np.nan,
                "backcast_share": min(bc, 1.0),
                "status": "measured" if (np.isfinite(obs) and bc < 0.5) else "backcast",
            })
    return pd.DataFrame(rows)


def aggregates(div: pd.DataFrame) -> pd.DataFrame:
    w = pd.Series(proto.SUBCLASS_W)
    w = w.groupby(w.index.str[:2]).sum()
    tuik = pd.read_csv(TUIK, comment="#", dtype={"division": str}).query("division == '00'").set_index("month")["mom_pct"]
    out = []
    for m, g in div.groupby("month"):
        g = g.set_index("division")
        meas = g[g.status == "measured"]
        wm, wa = w.reindex(meas.index), w.reindex(g.index)
        out.append({
            "month": m,
            "measured_agg": float((meas.imp * wm).sum() / wm.sum()) if len(meas) else np.nan,
            "measured_divisions": ",".join(meas.index),
            "measured_weight_%": float(wm.sum() / w.sum() * 100),
            "tuik_same_divisions": float((meas.tuik * wm).sum() / wm.sum()) if len(meas) else np.nan,
            "all13_imp": float((g.imp * wa).sum() / wa.sum()),
            "tuik_headline": tuik.get(m, np.nan),
            "paper": PAPER["00"][PAPER_MONTHS.index(m)] if m in PAPER_MONTHS else np.nan,
        })
    return pd.DataFrame(out)


def main():
    div = division_rows()
    agg = aggregates(div)
    out = Path("reports/index")
    div.to_csv(out / "paper_windows.csv", index=False, float_format="%.3f")
    agg.to_csv(out / "paper_windows_aggregate.csv", index=False, float_format="%.3f")
    pd.set_option("display.width", 200)
    print(agg.round(2).to_string(index=False))
    for m in PAPER_MONTHS:
        print(f"\n== {m}")
        print(div[div.month == m].drop(columns=["month"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
