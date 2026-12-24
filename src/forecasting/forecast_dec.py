"""
forecast_dec.py — December 2026 m/m forecast for all 13 COICOP divisions and the headline,
trained on October + November 2026 only (the months with full store coverage).

    uv run python -m src.forecasting.build_index --division all   # refresh indices first
    uv run python -m src.forecasting.forecast_dec

Per division
  stores    the upstream daily-audit roster (impute.roster, plus city subfolders of stores the audit
            lists by top folder, e.g. Hepsiemlak rent — see audit_folder_stores) ∩ stores in the index,
            kept if they have a return on >= 80 % of the training days. Their branch weights
            are fixed over the whole window, so a store leaving (A101, Macrocenter on 2 Nov)
            cannot put a level break in the series.
  training  daily % log-returns dated 2 Oct … 1 Dec = the level from 1 Oct to 1 Dec (61 days),
            i.e. exactly the Oct and Nov windows of paper_windows.py.
  model     ARIMA chosen by BIC (p, q <= 2, weekly AR term only if the lag-7 ACF is significant);
            step-like divisions (> 80 % zero-return days: tariffs, tuition, fees) use an iid
            bootstrap of the training returns instead. Ljung–Box and ARCH-LM on the residuals;
            GARCH is fitted only if ARCH-LM rejects at 5 %.
  target    PRIMARY (TÜİK-style): mean level over 1–31 Dec / mean level over 1–30 Nov − 1, as TÜİK
            compares monthly average prices. SECONDARY (paper-style, paper_windows.py):
            I(1 Jan) / I(1 Dec) − 1. Both from the same 2,000 simulated daily paths
            (returns dated 2 Dec … 1 Jan) → mean, 80 % and 95 % bands.
  check     observed change 1 Dec → last scraped day vs the forecast for the same days.
Headline: division paths weighted with the TÜİK 2026 basket weights (draw by draw).
Food (01) also gets a VAR / VARMA cross-check on its roster stores.
Writes reports/forecast_dec/.
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.diagnostic import het_arch  # noqa: E402

from src.forecasting import build_index as B  # noqa: E402
from src.forecasting import models as M  # noqa: E402
from src.forecasting.impute import AUDIT, ROSTER_DAYS, TUIK, roster  # noqa: E402
from src.store_weighted import prototype_store_weighted as proto  # noqa: E402

warnings.filterwarnings("ignore")
OUT = Path("reports/forecast_dec")
TRAIN = (pd.Timestamp("2026-10-02"), pd.Timestamp("2026-12-01"))   # returns → level 1 Oct … 1 Dec
DEC0, JAN1 = pd.Timestamp("2026-12-01"), pd.Timestamp("2027-01-01")
H = (JAN1 - DEC0).days                                               # 31
MIN_COVER = 0.5   # services (fees, tuition) are scraped every few days; gaps <= 45 d are interpolated
MIN_DAYS = 0.9    # share of days a division needs for an observed monthly average
STEP_ZERO = 0.8
MATCH_RATIO = 0.5      # scraper break = matched SKUs in a month < 50 % of the month before (or after) …
BREAK_PP = 10.0        # … together with a |change| > 10 % in that month (a big move resting on broken data)
NSIM = 2000
SEED = 20261217
C = {"s1": "#2a78d6", "s2": "#eb6834", "s3": "#1baf7a", "ink": "#0b0b0b", "ink2": "#52514e",
     "grid": "#e4e3df", "surface": "#fcfcfb"}
plt.rcParams.update({
    "figure.facecolor": C["surface"], "axes.facecolor": C["surface"], "axes.edgecolor": C["grid"],
    "axes.labelcolor": C["ink2"], "xtick.color": C["ink2"], "ytick.color": C["ink2"],
    "axes.grid": True, "grid.color": C["grid"], "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "bold",
    "legend.frameon": False, "figure.dpi": 130,
})


def pct(logsum):
    """% log-change (sum of % log-returns) → % change."""
    return (np.exp(np.asarray(logsum) / 100) - 1) * 100


def avg_mom(r: pd.Series, month: str) -> float:
    """Observed TÜİK-style m/m: mean level of `month` / mean level of the month before − 1.
    NaN unless both months have data on >= MIN_DAYS of their days: days without data are not "no change"."""
    m = pd.Period(month, "M")
    need = pd.date_range(max((m - 1).start_time, r.index[0]), m.end_time.normalize())
    if r.reindex(need).notna().mean() < MIN_DAYS:
        return np.nan
    c = r.fillna(0).cumsum()
    c = pd.concat([pd.Series([0.0], index=[c.index[0] - pd.Timedelta(days=1)]), c])   # base day level
    lvl = np.exp(c / 100)
    a1 = lvl.loc[m.start_time:m.end_time]
    a0 = lvl.loc[(m - 1).start_time:(m - 1).end_time]
    if len(a1) < m.days_in_month or len(a0) < (m - 1).days_in_month:
        return np.nan
    return float((a1.mean() / a0.mean() - 1) * 100)


def month_avg_draws(r: pd.Series, sims: np.ndarray, t0: str) -> np.ndarray:
    """TÜİK-style m/m per draw for the month starting at t0 (= last training day): observed levels of
    the previous month, simulated levels of the target month, both relative to t0."""
    t0 = pd.Timestamp(t0)
    prev = pd.Period(t0, "M") - 1
    n_cur = pd.Period(t0, "M").days_in_month
    obs = r.loc[prev.start_time + pd.Timedelta(days=1):t0]
    lprev = -obs.fillna(0)[::-1].cumsum()[::-1]   # value at date s = log level on s−1 (previous month) rel. to t0
    prev_avg = np.exp(lprev[obs.notna()].to_numpy() / 100).mean()   # days before a division's first data are left out
    cum = np.vstack([np.zeros(sims.shape[1]), np.cumsum(sims[:n_cur - 1], axis=0)])
    return (np.exp(cum / 100).mean(axis=0) / prev_avg - 1) * 100


def dec_avg_draws(r: pd.Series, sims: np.ndarray) -> np.ndarray:
    """TÜİK-style December m/m per draw: observed Nov levels, simulated Dec levels (rel. to 1 Dec)."""
    return month_avg_draws(r, sims, "2026-12-01")


def scraper_breaks(dv, sr: pd.DataFrame, stores: list[str]) -> dict[str, str]:
    """Stores whose Oct or Nov change rests on a scraper break: the median number of matched SKUs
    falls below half of the neighbouring month's while the store moves > 10 % that month.
    Cases: Tarım Kredi (tkkoop_ → tarimkredi_ on 4 Nov: 2,648 → 92 SKUs, Nov −18 %) and Watsons
    (frozen file from 2 Oct: 7,625 → 3,145 SKUs, +37.94 % every day of Oct). Real repricings with
    a stable product list (EPDK LPG, Kablonet, the clothing season) are kept."""
    f = dv.out / "links.csv"
    if not f.exists():
        return {}
    L = pd.read_csv(f, usecols=["store", "d1", "n_matched"])
    L = L[L.store.isin(stores)]
    med = L.assign(m=L.d1.str[:7]).groupby(["store", "m"]).n_matched.median().unstack()
    win = {"2026-10": ("2026-10-02", "2026-11-01"), "2026-11": ("2026-11-02", "2026-12-01")}
    prev = {"2026-10": "2026-09", "2026-11": "2026-10"}
    out = {}
    for st in med.index:
        for m, (a, b) in win.items():
            n1, n0 = med.at[st, m] if m in med else np.nan, med.at[st, prev[m]] if prev[m] in med else np.nan
            ch = float(pct(sr.loc[a:b, st].sum()))
            if np.isfinite(n0) and np.isfinite(n1) and min(n0, n1) < MATCH_RATIO * max(n0, n1) \
                    and abs(ch) > BREAK_PP:
                out[st] = f"{m}: matched SKUs {n0:.0f} → {n1:.0f}, change {ch:+.1f} %"
    return out


def audit_folder_stores(code: str, sr: pd.DataFrame) -> set[str]:
    """Index stores that live in city subfolders of a store the audit lists by its top folder.
    The audit looks for files directly in e.g. 04_Housing/Hepsiemlak/ and reports MISSING, while the
    files are in Hepsiemlak/<city>/ and arrive daily (rent: 73 cities, 59 % of housing). Such a store
    counts as collected daily if it has index data in the last ROSTER_DAYS days."""
    a = pd.read_csv(AUDIT, encoding="utf-8-sig", dtype=str)
    a = a[a["category"].str[:2] == code]
    tops = set(a["subcategory"].fillna("").str.cat(a["store"], sep="/").str.strip("/"))
    recent = sr.loc[sr.index[-1] - pd.Timedelta(days=ROSTER_DAYS - 1):].notna().any()
    return {c for c in sr.columns if "/" in c and c.rsplit("/", 1)[0] in tops and recent[c]}


def division_series(code: str) -> tuple[pd.Series, dict]:
    """Fixed-weight daily % log-return of the roster stores, plus bookkeeping."""
    dv = B.division(code)
    sr = pd.read_csv(dv.out / f"{dv.prefix}returns_by_store.csv", index_col=0, parse_dates=True)
    daily, _ = roster(code)
    daily = daily | audit_folder_stores(code, sr)
    tr = sr.loc[TRAIN[0]:TRAIN[1]]
    cover = tr.notna().mean()
    on_roster = [s for s in sr.columns if s in daily]
    keep = [s for s in on_roster if cover.get(s, 0) >= MIN_COVER]
    bad = scraper_breaks(dv, sr, keep)
    keep = [s for s in keep if s not in bad]
    info = {"stores_in_index": len(sr.columns), "roster_in_index": len(on_roster), "stores": keep,
            "last_day": str(sr.index[-1].date()), "dropped_scraper_break": bad}
    # weight share of the stores the index used in Oct-Nov but which are left out now
    active = [s for s in sr.columns if cover.get(s, 0) > 0]
    if active:
        w_all = B.store_weights(code, active, "branch")
        info["dropped"] = {s: round(float(w_all[s]), 4) for s in active if s not in keep}
        info["kept_weight_share"] = float(w_all.reindex(keep).fillna(0).sum())
    if not keep:
        return pd.Series(dtype=float), info
    w = B.store_weights(code, keep, "branch")
    X = sr[keep]
    # fixed weights; renormalised only on a day where a kept store has no return
    num = (X * w).sum(axis=1, min_count=1)
    den = X.notna().mul(w).sum(axis=1)
    r = (num / den.replace(0, np.nan)).loc["2026-09-02":]   # Sep only for the Oct avg-based check
    info["weights"] = w.round(4).to_dict()
    return r, info


def fit_division(r: pd.Series, rng: np.random.Generator, train=TRAIN, h: int = H) -> tuple[np.ndarray, dict]:
    """Simulated paths after the training window (h × NSIM, % log-returns) and model info."""
    tr = r.loc[train[0]:train[1]].copy()
    tr.index.freq = "D"
    info = {"n_train": int(tr.notna().sum()), "zero_share": float((tr.abs() < 1e-9).mean()),
            "drift_pct_day": float(tr.mean()), "sd_pct_day": float(tr.std())}
    if info["zero_share"] > STEP_ZERO or tr.std() < 1e-6:
        x = tr.dropna().to_numpy()
        info["model"] = "bootstrap (step-like)"
        return rng.choice(x, size=(h, NSIM), replace=True), info
    acf7, band = M.weekly_effect(tr)
    grid = M.arima_grid(tr, pmax=2, qmax=2, seasonal=abs(acf7) > band)
    grid = grid[grid.d == 0]   # returns are I(0) (ADF); d = 1 would make the inflation rate a random walk
    best = grid.sort_values("bic").iloc[0]
    order, P7 = (int(best.p), int(best.d), int(best.q)), int(best.P7)
    ar = M.fit_arima(tr, order, P7)
    lb = M.ljung_box(ar.resid, lags=(7, 14))
    lm_p = float(het_arch(ar.resid.dropna(), nlags=7)[1])
    info.update({"model": f"ARIMA{order}" + (f"(1,0,0)7" if P7 else ""), "bic": float(ar.bic),
                 "acf7": acf7, "acf_band": band, "ljungbox_min_p": float(lb.lb_pvalue.min()),
                 "arch_lm_p": lm_p})
    try:
        st = M.stationarity({"returns": tr})
        info["adf_p"], info["kpss_p"] = float(st.adf_p[0]), float(st.kpss_p[0])
    except Exception:
        pass
    if lm_p < 0.05:
        tab, _ = M.fit_garch(ar.resid)
        info["garch"] = tab.iloc[0][["model", "alpha", "beta", "persistence"]].to_dict()
    sims = np.asarray(ar.simulate(nsimulations=h, repetitions=NSIM, anchor="end",
                                  rng=np.random.default_rng(int(rng.integers(1 << 31))))).reshape(h, -1)
    return sims, info


def food_var(code="01") -> dict:
    """VAR / VARMA cross-check on the food roster stores (complete training rows)."""
    dv = B.division(code)
    sr = pd.read_csv(dv.out / f"{dv.prefix}returns_by_store.csv", index_col=0, parse_dates=True)
    _, info = division_series(code)
    w = pd.Series(info["weights"]).sort_values(ascending=False)
    stores = list(w.index[:4])
    Y = sr.loc[TRAIN[0]:TRAIN[1], stores].dropna()
    Y.index.freq = "D" if len(Y) == (TRAIN[1] - TRAIN[0]).days + 1 else None
    wv = (w[stores] / w[stores].sum()).to_numpy()
    sel = M.var_select(Y, maxlags=3)
    p = max(1, int(sel["bic"].iloc[0]))
    var = M.fit_var(Y, p)
    vf = var.forecast(Y.values[-p:], H) @ wv
    out = {"stores": stores, "weights": dict(zip(stores, wv.round(4))), "nobs": len(Y),
           "selected": sel.iloc[0].to_dict(), "p": p, "stable": bool(var.is_stable()),
           "var_dec_mom": float(pct(vf.sum()))}
    try:
        gr = M.granger_table(var, stores)
        out["granger_min_p"] = float(gr.p.min())
        vm = M.fit_varma(Y.reset_index(drop=True), p=1, q=1)
        out["varma_dec_mom"] = float(pct((vm.forecast(H).to_numpy() @ wv).sum()))
    except Exception as e:  # VARMA can fail to converge on 61 rows
        out["varma_error"] = str(e)[:120]
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    tuik = pd.read_csv(TUIK, comment="#", dtype={"division": str}).set_index(["month", "division"])["mom_pct"]
    wdiv = pd.Series(proto.SUBCLASS_W)
    wdiv = wdiv.groupby(wdiv.index.str[:2]).sum()

    rows, paths, paths_avg, reh, actual, meta = [], {}, {}, {}, {}, {}
    for code in sorted(B.DIVISIONS):
        r, sinfo = division_series(code)
        row = {"division": code, "folder": B.DIVISIONS[code], "n_stores": len(sinfo["stores"]),
               "kept_weight_share": sinfo.get("kept_weight_share", np.nan),
               "tuik_oct": tuik.get(("2026-10", code), np.nan), "tuik_nov": tuik.get(("2026-11", code), np.nan)}
        if r.dropna().loc[TRAIN[0]:TRAIN[1]].size < MIN_COVER * (TRAIN[1] - TRAIN[0]).days:
            row["model"] = "no roster data"
            rows.append(row)
            meta[code] = sinfo
            print(f"[{code}] no usable roster series ({len(sinfo['stores'])} stores)")
            continue
        sims, minfo = fit_division(r, rng)
        paths[code] = sims
        dec_p2p = pct(sims.sum(axis=0))
        dec = dec_avg_draws(r, sims)
        last = r.loc[DEC0 + pd.Timedelta(days=1):].dropna()
        k = len(last)
        fc_k = pct(sims[:k].sum(axis=0)) if k else np.array([np.nan])
        act_k = float(pct(last.sum())) if k else np.nan
        actual[code] = r.loc[DEC0 + pd.Timedelta(days=1):]
        row.update({
            "scraped_oct": float(pct(r.loc["2026-10-02":"2026-11-01"].sum())),
            "scraped_nov": float(pct(r.loc["2026-11-02":"2026-12-01"].sum())),
            "model": minfo["model"],
            "dec_mean": float(dec.mean()), "dec_lo95": float(np.percentile(dec, 2.5)),
            "dec_lo80": float(np.percentile(dec, 10)), "dec_hi80": float(np.percentile(dec, 90)),
            "dec_hi95": float(np.percentile(dec, 97.5)),
            "dec_p2p_mean": float(dec_p2p.mean()), "dec_p2p_lo95": float(np.percentile(dec_p2p, 2.5)),
            "dec_p2p_hi95": float(np.percentile(dec_p2p, 97.5)),
            "dec_drift": float(dec_avg_draws(r, np.full((H, 1), r.loc[TRAIN[0]:TRAIN[1]].mean()))[0]),
            "check_fc_drift": float(pct(r.loc[TRAIN[0]:TRAIN[1]].mean() * k)) if k else np.nan,
            "scraped_oct_avg": avg_mom(r, "2026-10"), "scraped_nov_avg": avg_mom(r, "2026-11"),
            "oct_nov_avg_scraped": np.nan,
            "check_days": k, "check_to": str(last.index[-1].date()) if k else "",
            "check_actual": act_k, "check_fc_mean": float(np.nanmean(fc_k)),
            "check_lo95": float(np.nanpercentile(fc_k, 2.5)), "check_hi95": float(np.nanpercentile(fc_k, 97.5)),
            "ljungbox_min_p": minfo.get("ljungbox_min_p", np.nan), "arch_lm_p": minfo.get("arch_lm_p", np.nan),
        })
        row["oct_nov_avg_scraped"] = (row["scraped_oct"] + row["scraped_nov"]) / 2
        paths_avg[code] = dec
        # rehearsal: same procedure trained on October only, forecasting November (TÜİK-style)
        sims_n, minfo_n = fit_division(r, rng, train=(TRAIN[0], pd.Timestamp("2026-11-01")), h=30)
        nov_fc = month_avg_draws(r, sims_n, "2026-11-01")
        oct_tr = r.loc[TRAIN[0]:"2026-11-01"]
        reh[code] = nov_fc
        row.update({
            "reh_model": minfo_n["model"], "reh_nov_fc": float(nov_fc.mean()),
            "reh_nov_lo95": float(np.percentile(nov_fc, 2.5)), "reh_nov_hi95": float(np.percentile(nov_fc, 97.5)),
            "reh_nov_drift": float(month_avg_draws(r, np.full((30, 1), oct_tr.mean()), "2026-11-01")[0]),
            "reh_nov_naive": row["scraped_oct_avg"] if np.isfinite(row["scraped_oct_avg"]) else row["scraped_oct"],
        })
        row["check_in_95"] = bool(row["check_lo95"] <= act_k <= row["check_hi95"]) if k else None
        rows.append(row)
        meta[code] = {**sinfo, **minfo}
        print(f"[{code}] {minfo['model']:<24} stores={len(sinfo['stores']):>2}  Dec {row['dec_mean']:+.2f} "
              f"[{row['dec_lo95']:+.2f}, {row['dec_hi95']:+.2f}]  Oct avg {row['scraped_oct_avg']:+.2f} (TÜİK {row['tuik_oct']}) "
              f"Nov avg {row['scraped_nov_avg']:+.2f} (TÜİK {row['tuik_nov']})  Dec1–{row['check_to'][-2:]} "
              f"{act_k:+.2f} vs {row['check_fc_mean']:+.2f}")

    div = pd.DataFrame(rows)
    div.to_csv(OUT / "division_forecast.csv", index=False, float_format="%.3f")

    # ── headline: TÜİK weights, draw by draw (divisions independent) ────────────
    have = sorted(paths)
    w = wdiv.reindex(have)
    w = w / w.sum()
    perm = {c: rng.permutation(NSIM) for c in have}
    hsim = sum(w[c] * paths[c][:, perm[c]] for c in have)               # H × NSIM (daily, p2p)
    hdec_p2p = pct(hsim.sum(axis=0))
    hdec = sum(w[c] * paths_avg[c][perm[c]] for c in have)            # TÜİK-style, same draws
    hreh = sum(w[c] * reh[c][perm[c]] for c in have)
    act = pd.DataFrame(actual).reindex(columns=have)
    kk = int(act.notna().all(axis=1).cumprod().sum())                     # common scraped days
    h_act = float(pct((act.iloc[:kk] * w).sum(axis=1).sum())) if kk else np.nan
    h_fck = pct(hsim[:kk].sum(axis=0)) if kk else np.array([np.nan])

    def wavg(col, only=None):
        """TÜİK-weighted mean over the divisions that have a value (in `only` too, if given). Weights are
        renormalised, so a division without a value is left out instead of counting as 0 %."""
        d = div.set_index("division").reindex(have)
        ok = d[col].notna() & (d[only].notna() if only else True)
        return float((d[col] * w)[ok].sum() / w[ok].sum()) if ok.any() else np.nan

    headline = {
        "divisions": have, "weights": w.round(4).to_dict(),
        "weight_covered_of_basket": float(wdiv.reindex(have).sum() / wdiv.sum()),
        "dec_mean": float(hdec.mean()), "dec_lo80": float(np.percentile(hdec, 10)),
        "dec_hi80": float(np.percentile(hdec, 90)), "dec_lo95": float(np.percentile(hdec, 2.5)),
        "dec_hi95": float(np.percentile(hdec, 97.5)),
        "dec_p2p_mean": float(hdec_p2p.mean()), "dec_p2p_lo95": float(np.percentile(hdec_p2p, 2.5)),
        "dec_p2p_hi95": float(np.percentile(hdec_p2p, 97.5)),
        "dec_drift": wavg("dec_drift"),
        "reh_nov_fc": float(hreh.mean()), "reh_nov_lo95": float(np.percentile(hreh, 2.5)),
        "reh_nov_hi95": float(np.percentile(hreh, 97.5)), "reh_nov_drift": wavg("reh_nov_drift"),
        "reh_nov_naive": wavg("reh_nov_naive"),
        "scraped_oct": wavg("scraped_oct"), "scraped_nov": wavg("scraped_nov"),
        "scraped_oct_avg": wavg("scraped_oct_avg"), "scraped_nov_avg": wavg("scraped_nov_avg"),
        "tuik_oct_same_div": wavg("tuik_oct", only="scraped_oct_avg"),
        "tuik_nov_same_div": wavg("tuik_nov", only="scraped_nov_avg"),
        "tuik_headline_oct": tuik.get(("2026-10", "00")), "tuik_headline_nov": tuik.get(("2026-11", "00")),
        "check_days": kk, "check_to": str(act.index[kk - 1].date()) if kk else "",
        "check_actual": h_act, "check_fc_mean": float(np.mean(h_fck)),
        "check_lo95": float(np.percentile(h_fck, 2.5)), "check_hi95": float(np.percentile(h_fck, 97.5)),
    }
    pd.DataFrame([headline]).drop(columns=["divisions", "weights"]).to_csv(OUT / "headline.csv", index=False,
                                                                           float_format="%.3f")
    var = food_var() if "01" in paths else {}
    summary = {"train": [str(TRAIN[0].date()), str(TRAIN[1].date())],
               "target": {"primary": "mean level Dec / mean level Nov - 1 (TÜİK-style)",
                          "secondary_p2p": "I(2027-01-01)/I(2026-12-01) - 1 (paper-style)"},
               "nsim": NSIM, "headline": headline, "food_var": var, "divisions": meta}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    plots(div, hsim, act.iloc[:kk], w, headline)

    rc = ["division", "reh_model", "reh_nov_fc", "reh_nov_lo95", "reh_nov_hi95", "reh_nov_drift", "reh_nov_naive",
          "scraped_nov_avg", "tuik_nov"]
    print("\nREHEARSAL (train Oct only → forecast Nov):")
    print(div[[c for c in rc if c in div]].round(2).to_string(index=False))
    cols = ["division", "n_stores", "kept_weight_share", "model", "scraped_oct_avg", "scraped_oct", "tuik_oct",
            "scraped_nov_avg", "scraped_nov", "tuik_nov", "dec_mean", "dec_lo95", "dec_hi95", "dec_drift", "dec_p2p_mean", "check_to", "check_actual", "check_fc_mean",
            "check_fc_drift", "check_in_95", "ljungbox_min_p", "arch_lm_p"]
    print(div[cols].round(2).to_string(index=False))
    print(json.dumps({k: v for k, v in headline.items() if k not in ("weights",)}, indent=1, default=str))
    print("food VAR:", json.dumps(var, default=str))


def plots(div, hsim, act, w, hd):
    d = div.dropna(subset=["dec_mean"]).reset_index(drop=True)
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.hlines(y, d.dec_lo95, d.dec_hi95, color=C["s1"], alpha=.35, lw=6, label="95 % band")
    ax.hlines(y, d.dec_lo80, d.dec_hi80, color=C["s1"], alpha=.8, lw=6, label="80 % band")
    ax.plot(d.dec_mean, y, "o", color=C["ink"], ms=5, label="forecast mean")
    ax.plot(d.tuik_nov, y, "D", color=C["s2"], ms=4, label="TÜİK Nov (reference)")
    ax.set_yticks(y, [f"{c} {f[3:]}" for c, f in zip(d.division, d.folder)])
    ax.invert_yaxis()
    ax.axvline(0, color=C["ink2"], lw=.8)
    ax.set_xlabel("December 2026 m/m, % (monthly average vs November average, as TÜİK)")
    ax.set_title("December 2026 forecast by division (trained on Oct–Nov)")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "division_forecast.png")
    plt.close(fig)

    days = pd.date_range(DEC0, periods=H + 1)
    cum = np.vstack([np.zeros(hsim.shape[1]), np.cumsum(hsim, axis=0)])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.fill_between(days, pct(np.percentile(cum, 2.5, 1)), pct(np.percentile(cum, 97.5, 1)),
                    color=C["s1"], alpha=.18, lw=0, label="95 % band")
    ax.fill_between(days, pct(np.percentile(cum, 10, 1)), pct(np.percentile(cum, 90, 1)),
                    color=C["s1"], alpha=.32, lw=0, label="80 % band")
    ax.plot(days, pct(cum.mean(1)), color=C["s1"], label="forecast mean")
    if len(act):
        a = (act * w).sum(axis=1).cumsum()
        ax.plot([DEC0, *a.index], [0, *pct(a.to_numpy())], color=C["s2"], lw=1.8, label="scraped (not used to fit)")
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.set_ylabel("% change since 1 Dec")
    ax.set_title(f"Headline path from 1 Dec (TÜİK weights). Dec m/m, avg-based: {hd['dec_mean']:+.2f} % "
                 f"[{hd['dec_lo95']:+.2f}, {hd['dec_hi95']:+.2f}]", fontsize=9.5)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "headline_path.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
