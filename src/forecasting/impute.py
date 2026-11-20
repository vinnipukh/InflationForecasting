"""
impute.py — fill scraping gaps in the daily store indices (any COICOP division) with M random draws.

    uv run python -m src.forecasting.impute --division 01        # needs build_index outputs
    uv run python -m src.forecasting.impute --division all

Method (store level, then the usual store weighting)
----------------------------------------------------
For every store and every gap between two observed dates in the same segment (i.e. the
level on both sides is linked, so the total change Δ across the gap is known):

    r_t = f_t + c + u_t          t = d0+1 … d1

  f_t  official TÜİK m/m of the division (tuik_cpi_division_mom.csv), spread evenly over the
       days of its month as a log rate; 0 for months not in the table
  u_t  the store's own observed day-on-day log changes (demeaned), resampled from the same
       weekday — keeps the size and weekday timing of real price changes
  c    constant so that Σ r_t = Δ exactly (Denton-style additive benchmark)

Gaps of 1 day are observed returns and are left alone; every longer gap (the old linear fill
and the long Jun–Jul gaps the builder leaves NaN) is drawn. Stores are never extended before
their first or after their last observation, and a broken link (new segment) is not bridged.

Days from START (1 Mar 2026, the start of the ASYU paper's windows) on which no store is
observed after that are filled at the aggregate level with f_t + u_t (u from the aggregate's
own returns, same weekday). This covers holes with no linked level on either side (e.g. health
Jun–Sep) and, for divisions whose scraping began after START (alcohol, transport, education…),
a backcast from START to the first scraped day. There is no level constraint on those days:
they copy TÜİK's monthly path, are flagged (agg_fill / backcast) and confidence=low, and must
never be used to evaluate the index or forecasts.

Outputs (reports/forecasting/food_* for 01, reports/index/<dd>/ otherwise):
  imputed_draws.parquet       ret_branch (% log-return) per draw, columns d00..d{M-1}
  index_daily_imputed.csv     n_stores_obs, n_stores_imp, imputed_share, agg_fill, backcast,
                              ret_mean, index_mean, index_p05, index_p95, index_obs
  imputation_summary.json     gap days, bridged stores, confidence
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecasting import build_index as B

M = 20
SEED = 20261120
TUIK = Path(__file__).with_name("tuik_cpi_division_mom.csv")
START = pd.Timestamp("2026-03-01")   # first day of the ASYU 2026 paper's windows: every division is
                                     # filled from here on (backcast where scraping started later)


def tuik_daily(code: str, days: pd.DatetimeIndex) -> pd.Series:
    """TÜİK m/m of the division as a daily log rate (in log units, not %); 0 where unknown."""
    t = pd.read_csv(TUIK, comment="#", dtype={"division": str})
    t = t[t.division == code].set_index("month")["mom_pct"]
    month = days.strftime("%Y-%m")
    rate = np.log1p(month.map(t).astype(float) / 100) / days.days_in_month
    return pd.Series(np.nan_to_num(rate.to_numpy(), nan=0.0), index=days)


def residual_pool(levels: pd.DataFrame) -> pd.DataFrame:
    """Observed 1-day log changes of a store (same segment), demeaned, with weekday."""
    lv = levels.sort_values("date")
    d = pd.to_datetime(lv["date"]).to_numpy()
    v, sg = lv["log_level"].to_numpy(), lv["seg"].to_numpy()
    one = (np.diff(d) == np.timedelta64(1, "D")) & (sg[1:] == sg[:-1])
    r = np.diff(v)[one]
    dates = pd.DatetimeIndex(d[1:][one])
    return pd.DataFrame({"u": r - r.mean() if len(r) else r, "wd": dates.weekday})


def draw_store(levels: pd.DataFrame, days: pd.DatetimeIndex, f: pd.Series,
               rng: np.random.Generator) -> tuple[pd.Series, pd.Series]:
    """One draw of a store's daily log-returns (log units) and a mask of filled days."""
    out = pd.Series(np.nan, index=days)
    filled = pd.Series(False, index=days)
    pool = residual_pool(levels)
    by_wd = {w: g["u"].to_numpy() for w, g in pool.groupby("wd")}
    allu = pool["u"].to_numpy()
    lv = levels.sort_values("date")
    for _, g in lv.groupby("seg"):
        dts, vals = pd.to_datetime(g["date"]).tolist(), g["log_level"].tolist()
        for (d0, v0), (d1, v1) in zip(zip(dts[:-1], vals[:-1]), zip(dts[1:], vals[1:])):
            n = (d1 - d0).days
            span = pd.date_range(d0 + pd.Timedelta(days=1), d1)
            if n == 1:
                out[span] = v1 - v0
                continue
            u = np.zeros(n)
            if len(allu):
                for i, t in enumerate(span):
                    src = by_wd.get(t.weekday())
                    src = src if src is not None and len(src) >= 5 else allu
                    u[i] = rng.choice(src)
            ft = f[span].to_numpy()
            c = ((v1 - v0) - ft.sum() - u.sum()) / n
            out[span] = ft + c + u
            filled[span] = True
    return out, filled


@lru_cache(maxsize=4096)
def _weights(code: str, present: tuple[str, ...]) -> pd.Series:
    return B.store_weights(code, list(present), "branch")


def aggregate_branch(store_ret: pd.DataFrame, code: str) -> pd.Series:
    out = pd.Series(np.nan, index=store_ret.index)
    vals, cols = store_ret.to_numpy(), np.array(store_ret.columns)
    for i, t in enumerate(store_ret.index):
        ok = ~np.isnan(vals[i])
        if ok.any():
            w = _weights(code, tuple(cols[ok]))
            out[t] = float(w.to_numpy() @ vals[i][ok])
    return out


AUDIT = B.upstream.UPSTREAM / "InflationItems" / "Logs" / "Audit" / "daily_audit_history.csv"
ROSTER_DAYS = 14   # a store is "collected daily" if the audit saw a successful file in the last 14 days


def roster(code: str) -> tuple[set[str], pd.DataFrame]:
    """Stores the upstream daily audit (read-only) currently tracks for this division, as build_index
    store ids, plus the audit rows (for reporting stores we could not match)."""
    a = pd.read_csv(AUDIT, encoding="utf-8-sig", dtype=str)
    a = a[a["category"].str[:2] == code]
    if a.empty:
        return set(), a
    recent = a[pd.to_datetime(a["date"]) > pd.to_datetime(a["date"]).max() - pd.Timedelta(days=ROSTER_DAYS)]
    ok = recent[recent["status"] == "SUCCESS"].drop_duplicates(["subcategory", "store"])
    rel = ok["subcategory"].fillna("").str.cat(ok["store"], sep="/").str.strip("/")
    ids = rel.map(lambda r: B.store_of(Path(r) / "x.csv"))
    ok = ok.assign(rel=rel, store_id=ids)
    return set(ids.dropna()), ok


def extend_store(levels: pd.DataFrame, core: pd.Series, days: pd.DatetimeIndex,
                 rng: np.random.Generator) -> pd.Series:
    """Backcast (START → first obs) and tail (last obs → last day) for a roster store:
    r_t = core_t + u_t, core = division return from the other stores (or TÜİK where none),
    u = the store's own demeaned same-weekday 1-day changes. No level constraint → flagged."""
    # no level constraint here, so the noise must not drift: clip the 1 % tails and demean each
    # weekday pool (in-gap fills keep the raw pools; their constant c absorbs any drift)
    pool = residual_pool(levels)
    if len(pool) >= 20:
        lo, hi = pool["u"].quantile([0.01, 0.99])
        pool = pool.assign(u=pool["u"].clip(lo, hi))
    by_wd = {w: (g["u"] - g["u"].mean()).to_numpy() for w, g in pool.groupby("wd")}
    allu = (pool["u"] - pool["u"].mean()).to_numpy()
    d = pd.to_datetime(levels["date"])
    span = days[(days >= START) & ((days <= d.min()) | (days > d.max()))]
    out = pd.Series(np.nan, index=days)
    for t in span:
        src = by_wd.get(t.weekday())
        src = src if src is not None and len(src) >= 5 else allu
        out[t] = core[t] + (rng.choice(src) if len(src) else 0.0)
    return out


def _share(sr: pd.DataFrame, mask: pd.DataFrame, code: str) -> pd.Series:
    """Branch-weight share of the stores flagged in `mask` among the stores present each day."""
    vals = []
    for t in sr.index:
        present = sr.columns[sr.loc[t].notna()]
        if not len(present):
            vals.append(np.nan)
            continue
        w = _weights(code, tuple(present))
        vals.append(float(w[mask.loc[t, present].to_numpy()].sum()))
    return pd.Series(vals, index=sr.index)


def impute(code: str, m: int = M, seed: int = SEED) -> dict:
    dv = B.division(code)
    p = dv.prefix
    agg_obs = pd.read_csv(dv.out / f"{p}index_daily.csv", index_col=0, parse_dates=True)
    levels = pd.read_csv(dv.out / f"{p}store_levels.csv")
    days = pd.date_range(min(agg_obs.index[0], START), agg_obs.index[-1], freq="D", name="date")
    agg_obs = agg_obs.reindex(days)
    agg_obs["n_stores"] = agg_obs["n_stores"].fillna(0).astype(int)
    f = tuik_daily(code, days)
    rng = np.random.default_rng(seed)
    first_day = pd.to_datetime(levels["date"]).min()
    daily, audit_rows = roster(code)
    in_index = set(levels["store"])
    roster_ids = sorted(daily & in_index)

    draws, share, n_imp, share_bc, n_bc = {}, None, None, None, None
    agg_fill_days = pd.Series(False, index=days)
    obs_r = agg_obs["ret_branch"] / 100
    agg_pool = obs_r.dropna()
    if len(agg_pool) >= 20:
        agg_pool = agg_pool.clip(*agg_pool.quantile([0.01, 0.99]))
    agg_u = {w: (g - g.mean()).to_numpy() for w, g in agg_pool.groupby(agg_pool.index.weekday)}
    by_store = dict(tuple(levels.groupby("store")))
    for k in range(m):
        # 1) every store between its own first and last observation (level-constrained)
        cols, masks = {}, {}
        for store, lv in by_store.items():
            r, filled = draw_store(lv, days, f, rng)
            if r.notna().any():
                cols[store], masks[store] = r, filled
        sr = pd.DataFrame(cols, index=days)
        core = aggregate_branch(sr, code)
        # 2) days from START with no store at all: TÜİK + aggregate noise (no constraint)
        hole = core.isna() & (days >= START)
        if hole.any():
            u = np.array([rng.choice(agg_u[t.weekday()]) if len(agg_u.get(t.weekday(), [])) >= 5
                          else 0.0 for t in days[hole]])
            core[hole] = f[hole].to_numpy() + u
            agg_fill_days |= hole
        # 3) roster stores (collected daily per the audit) extended to the whole window from START
        for store in roster_ids:   # a store with a single linked date has no returns yet
            if store not in sr:
                sr[store] = np.nan
        bc = pd.DataFrame(False, index=days, columns=sr.columns)
        for store in roster_ids:
            ext = extend_store(by_store[store], core, days, rng)
            new = ext.notna() & sr[store].isna()
            sr.loc[new, store] = ext[new]
            bc.loc[new, store] = True
        ret = aggregate_branch(sr, code)
        ret[ret.isna() & hole] = core[ret.isna() & hole]
        draws[f"d{k:02d}"] = ret * 100
        if k == 0:
            fm = pd.DataFrame(masks, index=days).reindex(columns=sr.columns, fill_value=False).fillna(False)
            n_imp = sr.notna().sum(axis=1)
            n_bc = bc.sum(axis=1)
            share = _share(sr, fm | bc, code)
            share_bc = _share(sr, bc, code)

    D = pd.DataFrame(draws, index=days)
    D.index.name = "date"
    idx = 100 * np.exp(D.fillna(0).cumsum() / 100)
    out = pd.DataFrame({
        "n_stores_obs": agg_obs["n_stores"], "n_stores_imp": n_imp, "n_stores_backcast": n_bc,
        "imputed_share": share, "backcast_share": share_bc,
        "agg_fill": agg_fill_days, "backcast": (n_bc > 0) | (agg_fill_days & (days < first_day)),
        "ret_mean": D.mean(axis=1),
        "index_mean": idx.mean(axis=1), "index_p05": idx.quantile(0.05, axis=1),
        "index_p95": idx.quantile(0.95, axis=1), "index_obs": agg_obs["index_branch"],
    }, index=days)
    out.index.name = "date"
    D.to_parquet(dv.out / f"{p}imputed_draws.parquet")
    out.to_csv(dv.out / f"{p}index_daily_imputed.csv", float_format="%.6f")

    win = days >= START
    low_cov = int((agg_obs["n_stores"][win] < 3).sum())
    unmatched = sorted(audit_rows.loc[~audit_rows["store_id"].isin(in_index), "rel"]) if len(audit_rows) else []
    summary = {
        "division": code, "folder": B.DIVISIONS[code], "draws": m, "seed": seed,
        "first_day": str(first_day.date()), "last_day": str(days[-1].date()), "fill_from": str(START.date()),
        "days": len(days), "days_lt3_stores_observed": low_cov,
        "days_lt3_stores_after_imputation": int((n_imp[win] < 3).sum()),
        "days_aggregate_fill": int(agg_fill_days.sum()),
        "days_with_backcast": int(out["backcast"].sum()),
        "audit_stores_daily": len(daily), "audit_stores_in_index": len(roster_ids),
        "audit_stores_not_in_index": unmatched,
        "stores_in_index_not_in_audit": sorted(in_index - daily),
        "mean_imputed_weight_share": float(share[win].mean()),
        "mean_backcast_weight_share": float(share_bc[win].mean()),
        "confidence": "low" if agg_fill_days.any() else ("not_needed" if low_cov == 0 else "normal"),
        "cum_change_pct_obs": float(agg_obs["index_branch"].dropna().iloc[-1] - 100),
        "cum_change_pct_imputed_mean": float(idx.iloc[-1].mean() - 100),
    }
    (dv.out / f"{p}imputation_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main(argv: list[str] | None = None):
    argv = sys.argv[1:] if argv is None else argv
    arg = argv[argv.index("--division") + 1] if "--division" in argv else "01"
    m = int(argv[argv.index("--draws") + 1]) if "--draws" in argv else M
    codes = sorted(B.DIVISIONS) if arg == "all" else [c.strip().zfill(2) for c in arg.split(",")]
    rows = []
    for code in codes:
        dv = B.division(code)
        if not (dv.out / f"{dv.prefix}store_levels.csv").exists():
            print(f"[{code}] no build_index output (run build_index --division {code} first); skipped")
            continue
        s = impute(code, m)
        rows.append(s)
        print(json.dumps(s))
    if rows:
        print(pd.DataFrame(rows)[["division", "folder", "first_day", "audit_stores_daily", "audit_stores_in_index", "days_with_backcast",
                                  "days_lt3_stores_observed", "days_lt3_stores_after_imputation",
                                  "days_aggregate_fill", "confidence", "cum_change_pct_obs",
                                  "cum_change_pct_imputed_mean"]].to_string(index=False))


if __name__ == "__main__":
    main()
