"""
run.py — fit ARIMA / VARIMA / GARCH on the daily food index and write reports/forecasting/.

    uv run python -m src.forecasting.run [--rebuild]
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf  # noqa: E402
from statsmodels.stats.diagnostic import het_arch  # noqa: E402

OUT = Path("reports/forecasting")
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
warnings.filterwarnings("ignore")

from src import upstream  # noqa: E402
from src.forecasting import models as M  # noqa: E402

MIN_STORES = 3
SEG_A = ("2026-02-22", "2026-06-02")
SEG_B = ("2026-08-12", "2026-11-05")
VAR_STORES = ["A101", "Migros", "Macrocenter", "Gurmar"]
VAR_END = "2026-11-04"
H = 30

# reference palette (dataviz skill, light mode)
C = {"s1": "#2a78d6", "s2": "#eb6834", "s3": "#1baf7a", "s4": "#eda100",
     "ink": "#0b0b0b", "ink2": "#52514e", "grid": "#e4e3df", "surface": "#fcfcfb"}
plt.rcParams.update({
    "figure.facecolor": C["surface"], "axes.facecolor": C["surface"], "axes.edgecolor": C["grid"],
    "axes.labelcolor": C["ink2"], "xtick.color": C["ink2"], "ytick.color": C["ink2"],
    "axes.grid": True, "grid.color": C["grid"], "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "lines.linewidth": 1.6, "font.size": 9.5, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlecolor": C["ink"], "legend.frameon": False,
    "figure.dpi": 130,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name)
    plt.close(fig)


def main():
    if "--rebuild" in sys.argv or not (OUT / "food_index_daily.csv").exists():
        from src.forecasting import build_index
        build_index.main()

    agg = pd.read_csv(OUT / "food_index_daily.csv", index_col=0, parse_dates=True)
    agg.index.freq = "D"
    store_ret = pd.read_csv(OUT / "food_returns_by_store.csv", index_col=0, parse_dates=True)
    r_all = agg["ret_branch"].iloc[1:]
    r = r_all.where(agg["n_stores"].iloc[1:] >= MIN_STORES)      # low-coverage days → NaN
    r.index.freq = "D"
    logI = 100 * np.log(agg["index_branch"])
    rA, rB = r.loc[slice(*SEG_A)], r.loc[slice(*SEG_B)]
    summary: dict = {"n_days": int(len(r)), "n_valid": int(r.notna().sum()),
                     "n_masked": int(r.isna().sum()), "start": str(r.index[0].date()),
                     "end": str(r.index[-1].date())}

    # ── 1. Stationarity ───────────────────────────────────────────────────────
    st = M.stationarity({"log index, segment A": logI.loc[slice(*SEG_A)],
                         "log index, segment B": logI.loc[slice(*SEG_B)],
                         "returns, segment A": rA, "returns, segment B": rB})
    st.to_csv(OUT / "stationarity.csv", index=False, float_format="%.4f")
    acf7, band = M.weekly_effect(rB)
    summary["acf_lag7_segB"], summary["acf_band"] = acf7, band
    seasonal = abs(acf7) > band

    # ── 2. ARIMA ──────────────────────────────────────────────────────────────
    grid = M.arima_grid(r, seasonal=seasonal)
    grid.to_csv(OUT / "arima_grid.csv", index=False, float_format="%.3f")
    # BIC is used for selection: n≈187 and the AIC winner (3,0,3) has near-cancelling AR/MA roots.
    best = grid.sort_values("bic").iloc[0]
    order, P7 = (int(best.p), int(best.d), int(best.q)), int(best.P7)
    aic_best = grid.iloc[0]
    order_aic, P7_aic = (int(aic_best.p), int(aic_best.d), int(aic_best.q)), int(aic_best.P7)
    ar_aic = M.fit_arima(r, order_aic, P7_aic)
    roots = {"ar_roots_abs": np.abs(ar_aic.arroots).round(3).tolist(),
             "ma_roots_abs": np.abs(ar_aic.maroots).round(3).tolist()}
    ar = M.fit_arima(r, order, P7)
    coefs = pd.DataFrame({"coef": ar.params, "se": ar.bse, "p": ar.pvalues})
    coefs.to_csv(OUT / "arima_coefficients.csv", float_format="%.5f")
    lb = M.ljung_box(ar.resid[r.notna()])
    lb.to_csv(OUT / "arima_ljungbox.csv", index=False, float_format="%.4f")
    summary["arima"] = {"order": order, "seasonal_P7": P7, "aic": ar.aic, "bic": ar.bic,
                        "criterion": "BIC", "aic_choice": order_aic, "aic_choice_P7": P7_aic,
                        "aic_choice_roots": roots,
                        "ljungbox_min_p": float(lb.lb_pvalue.min())}

    # forecast (simulated cumulative paths for honest intervals on the level)
    fc = ar.get_forecast(H)
    mean = fc.predicted_mean
    sims = np.asarray(ar.simulate(nsimulations=H, repetitions=2000, anchor="end")).reshape(H, -1)
    cum = np.cumsum(sims, axis=0)
    last_I = agg["index_branch"].iloc[-1]
    fdates = pd.date_range(r.index[-1] + pd.Timedelta(days=1), periods=H)
    fcast = pd.DataFrame({
        "ret_mean": mean.to_numpy(),
        "index_mean": last_I * np.exp(np.cumsum(mean.to_numpy()) / 100),
        "index_lo80": last_I * np.exp(np.percentile(cum, 10, axis=1) / 100),
        "index_hi80": last_I * np.exp(np.percentile(cum, 90, axis=1) / 100),
        "index_lo95": last_I * np.exp(np.percentile(cum, 2.5, axis=1) / 100),
        "index_hi95": last_I * np.exp(np.percentile(cum, 97.5, axis=1) / 100),
    }, index=pd.Index(fdates, name="date"))

    # ── 3. GARCH on ARIMA residuals (contiguous segment B; A for robustness) ─
    gsum = {}
    for seg, (a, b) in {"B": SEG_B, "A": SEG_A}.items():
        e = ar.resid.loc[a:b][r.loc[a:b].notna()]
        lm = het_arch(e.dropna(), nlags=7)
        tab, fits = M.fit_garch(e)
        tab.insert(0, "segment", seg)
        gsum[seg] = {"tab": tab, "fits": fits, "arch_lm_p": float(lm[1]), "e": e}
    gtab = pd.concat([g["tab"] for g in gsum.values()])
    gtab.to_csv(OUT / "garch_models.csv", index=False, float_format="%.4f")
    gB = gsum["B"]
    gbest_name = gB["tab"].iloc[0]["model"]
    gbest = gB["fits"][gbest_name]
    vol = pd.DataFrame({"cond_vol": gbest.conditional_volatility / 10,
                        "abs_resid": gB["e"].abs()})
    vol.index.name = "date"
    vol.to_csv(OUT / "garch_volatility.csv", float_format="%.5f")
    vf = np.sqrt(gbest.forecast(horizon=H).variance.to_numpy()[-1]) / 10
    sigma_arima = float(np.sqrt(ar.params["sigma2"]))
    # GARCH-adjusted 95 % band (scale the ARIMA cumulative sd by vol-forecast ratio)
    ratio = np.sqrt(np.cumsum(vf ** 2) / (np.arange(1, H + 1) * sigma_arima ** 2))
    cum_sd = cum.std(axis=1)
    fcast["garch_vol_fc"] = vf
    fcast["index_lo95_garch"] = last_I * np.exp((np.cumsum(mean.to_numpy()) - 1.96 * cum_sd * ratio) / 100)
    fcast["index_hi95_garch"] = last_I * np.exp((np.cumsum(mean.to_numpy()) + 1.96 * cum_sd * ratio) / 100)
    fcast.to_csv(OUT / "forecasts.csv", float_format="%.4f")
    summary["garch"] = {"best_segB": gbest_name, "arch_lm_p_segB": gsum["B"]["arch_lm_p"],
                        "arch_lm_p_segA": gsum["A"]["arch_lm_p"],
                        "sigma_arima_daily": sigma_arima,
                        "vol_fc_day1": float(vf[0]), "vol_fc_day30": float(vf[-1]),
                        "last_cond_vol": float(vol.cond_vol.iloc[-1])}

    # ── 4. VAR / VARMA on stores (segment B, complete rows) ──────────────────
    Y = store_ret.loc[SEG_B[0]:VAR_END, VAR_STORES].dropna()
    Y.index.freq = "D"
    sel = M.var_select(Y, maxlags=7)
    p = max(1, int(sel["aic"].iloc[0]))
    p_bic = int(sel["bic"].iloc[0])
    var = M.fit_var(Y, p)
    gr = M.granger_table(var, VAR_STORES)
    gr.to_csv(OUT / "var_granger.csv", index=False, float_format="%.4f")
    irf = var.irf(10)
    varma = M.fit_varma(Y, p=1, q=1)
    nobs = len(Y)
    from statsmodels.tsa.statespace.varmax import VARMAX
    var_ss = VARMAX(Y, order=(1, 0), trend="c").fit(disp=False, maxiter=500)
    var0 = VARMAX(Y, order=(0, 1), trend="c").fit(disp=False, maxiter=500)
    var_cmp = pd.DataFrame([
        {"model": "VARMA(1,0) = VAR(1)", "aic": var_ss.aic, "bic": var_ss.bic, "llf": var_ss.llf},
        {"model": "VARMA(0,1) = VMA(1)", "aic": var0.aic, "bic": var0.bic, "llf": var0.llf},
        {"model": "VARMA(1,1)", "aic": varma.aic, "bic": varma.bic, "llf": varma.llf},
    ])
    var_coef = pd.DataFrame(var.params).round(4)
    var_coef.to_csv(OUT / "var_coefficients.csv")
    var_cmp.to_csv(OUT / "var_model_comparison.csv", index=False, float_format="%.4f")
    wts = M_market_weights(VAR_STORES)
    vf_mean = var.forecast(Y.values[-p:], H) @ wts.values
    vm_mean = varma.forecast(H).to_numpy() @ wts.values
    fcast_var = pd.DataFrame({"VAR_agg_ret": vf_mean, "VARMA_agg_ret": vm_mean},
                             index=pd.date_range(Y.index[-1] + pd.Timedelta(days=1), periods=H))
    fcast_var.index.name = "date"
    fcast_var.to_csv(OUT / "forecasts_var.csv", float_format="%.5f")
    summary["var"] = {"stores": VAR_STORES, "nobs": nobs, "window": [str(Y.index[0].date()), str(Y.index[-1].date())],
                      "selected": sel.iloc[0].to_dict(), "p_used": p, "p_bic": p_bic,
                      "weights": wts.round(4).to_dict(),
                      "var_30d_cum_pct": float(vf_mean.sum()), "varma_30d_cum_pct": float(vm_mean.sum()),
                      "stable": bool(var.is_stable())}

    # ── 5. Backtest ───────────────────────────────────────────────────────────
    garch_spec = M.GARCH_SPECS[gbest_name]
    metrics, cov = M.backtest(r, order, P7, garch_spec)
    m2, c2 = M.backtest(r, order_aic, P7_aic, garch_spec)
    tag = f"ARIMA{order_aic} (AIC)"
    m2 = m2[m2.model == "ARIMA"].assign(model=tag)
    c2 = c2.assign(model=c2.model.str.replace("ARIMA", tag, regex=False))
    lbl = f"ARIMA{order} (BIC)"
    metrics["model"] = metrics.model.replace({"ARIMA": lbl})
    cov["model"] = cov.model.str.replace("ARIMA", lbl, regex=False)
    metrics = pd.concat([metrics, m2]).sort_values(["h", "RMSE"]).reset_index(drop=True)
    cov = pd.concat([cov, c2]).sort_values(["h", "model"]).reset_index(drop=True)
    metrics.to_csv(OUT / "backtest_metrics.csv", index=False, float_format="%.4f")
    cov.to_csv(OUT / "backtest_coverage.csv", index=False, float_format="%.1f")

    # ── 6. Monthly translation & comparison ──────────────────────────────────
    path = pd.concat([agg["index_branch"], fcast["index_mean"]])
    lo = pd.concat([agg["index_branch"], fcast["index_lo95"]])
    hi = pd.concat([agg["index_branch"], fcast["index_hi95"]])
    nov = {k: float((s.loc["2026-12-01"] / s.loc["2026-11-01"] - 1) * 100)
           for k, s in {"mean": path, "lo95": lo, "hi95": hi}.items()}
    summary["forecast"] = {
        "last_index": float(last_I),
        "cum_7d_pct": float((fcast.index_mean.iloc[6] / last_I - 1) * 100),
        "cum_30d_pct": float((fcast.index_mean.iloc[-1] / last_I - 1) * 100),
        "cum_30d_lo95": float((fcast.index_lo95.iloc[-1] / last_I - 1) * 100),
        "cum_30d_hi95": float((fcast.index_hi95.iloc[-1] / last_I - 1) * 100),
        "cum_30d_lo95_garch": float((fcast.index_lo95_garch.iloc[-1] / last_I - 1) * 100),
        "cum_30d_hi95_garch": float((fcast.index_hi95_garch.iloc[-1] / last_I - 1) * 100),
        "nov_mom_pct": nov,
    }
    mom = agg[["index_branch", "index_equal"]].resample("MS").first()
    mom = (mom.shift(-1) / mom - 1).mul(100).dropna()
    mom.index = mom.index.strftime("%Y-%m")
    mom["min_stores"] = agg["n_stores"].resample("MS").min().reindex(pd.to_datetime(mom.index)).to_numpy()
    ref = pd.read_csv(upstream.FINAL_REPORTS / "turkey_inflation_summary.csv")
    ref["month"] = pd.to_datetime(ref["compare_date"]).dt.strftime("%Y-%m")
    ref = ref.set_index("month")[["avg_inflation_01_compare", "basic_index_01_compare"]]
    mom = mom.join(ref)
    mom.index.name = "month"
    mom.to_csv(OUT / "monthly_comparison.csv", float_format="%.3f")

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    # ── 7. Figures ────────────────────────────────────────────────────────────
    plots(agg, r, r_all, fcast, vol, irf, metrics, Y, gsum)
    print(json.dumps(summary, indent=2, default=str))
    print(metrics.round(3).to_string())
    print(cov.to_string())


def M_market_weights(stores):
    from src.store_weighted import prototype_store_weighted as proto
    return proto.market_weights("01", stores, "branch").reindex(stores)


def plots(agg, r, r_all, fcast, vol, irf, metrics, Y, gsum):
    # index + forecast fan
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(agg.index, agg.index_branch, color=C["s1"], label="Food index (branch-weighted)")
    ax.plot(agg.index, agg.index_equal, color=C["s2"], lw=1.2, label="Food index (equal-weighted)")
    ax.fill_between(fcast.index, fcast.index_lo95, fcast.index_hi95, color=C["s1"], alpha=0.12, lw=0,
                    label="ARIMA 95 % band")
    ax.fill_between(fcast.index, fcast.index_lo80, fcast.index_hi80, color=C["s1"], alpha=0.22, lw=0,
                    label="ARIMA 80 % band")
    ax.plot(fcast.index, fcast.index_mean, color=C["s1"], ls="--", lw=1.4, label="ARIMA forecast")
    low = agg.n_stores < MIN_STORES
    for k, g in low.groupby((low != low.shift()).cumsum()):
        if g.iloc[0] and len(g) > 3:
            ax.axvspan(g.index[0], g.index[-1], color=C["grid"], alpha=0.6, lw=0)
    ax.text(pd.Timestamp("2026-06-20"), ax.get_ylim()[1] - 0.6, "< 3 stores\n(masked)", color=C["ink2"],
            fontsize=8, va="top")
    ax.set_title("Daily food price index, Feb 20 = 100, with 30-day forecast")
    ax.set_ylabel("Index")
    ax.legend(loc="upper left", fontsize=8)
    save(fig, "index_forecast.png")

    # returns
    fig, ax = plt.subplots(figsize=(9, 3))
    ax.plot(r_all.index, r_all, color=C["grid"], lw=1, label="All days")
    ax.plot(r.index, r, color=C["s1"], lw=1.1, label=f"Used (≥ {MIN_STORES} stores)")
    ax.axhline(0, color=C["ink2"], lw=0.6)
    ax.set_title("Daily log-return of the food index (%)")
    ax.set_ylabel("% per day")
    ax.legend(loc="upper left", fontsize=8)
    save(fig, "returns.png")

    # ACF / PACF of segment B returns
    rb = r.loc[slice(*SEG_B)].dropna()
    fig, axs = plt.subplots(1, 2, figsize=(9, 3))
    plot_acf(rb, lags=21, ax=axs[0], color=C["s1"], vlines_kwargs={"colors": C["s1"]})
    plot_pacf(rb, lags=21, ax=axs[1], color=C["s1"], vlines_kwargs={"colors": C["s1"]}, method="ywm")
    axs[0].set_title("ACF, returns (Aug 12 – Nov 5)")
    axs[1].set_title("PACF, returns (Aug 12 – Nov 5)")
    for a in axs:
        for coll in a.collections:
            coll.set_facecolor(C["s1"])
            coll.set_alpha(0.15)
    save(fig, "acf_pacf.png")

    # GARCH conditional volatility
    fig, ax = plt.subplots(figsize=(9, 3))
    ax.plot(vol.index, vol.abs_resid, color=C["grid"], lw=1, label="|ARIMA residual|")
    ax.plot(vol.index, vol.cond_vol, color=C["s2"], label="GARCH conditional σ")
    ax.plot(fcast.index, fcast.garch_vol_fc, color=C["s2"], ls="--", lw=1.3, label="σ forecast")
    ax.set_title("Conditional volatility of daily food inflation (% per day)")
    ax.legend(loc="upper left", fontsize=8)
    save(fig, "garch_volatility.png")

    # IRFs: response of each store to a 1-sd A101 and Migros shock
    names = list(Y.columns)
    cols = [C["s1"], C["s2"], C["s3"], C["s4"]]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for a, shock in zip(axs, ["A101", "Migros"]):
        j = names.index(shock)
        for i, nm in enumerate(names):
            a.plot(range(11), irf.orth_irfs[:, i, j], color=cols[i], marker="o", ms=3, label=nm)
        a.axhline(0, color=C["ink2"], lw=0.6)
        a.set_title(f"Response to 1-σ {shock} shock")
        a.set_xlabel("days")
    axs[0].set_ylabel("% per day")
    axs[1].legend(fontsize=8)
    save(fig, "var_irf.png")

    # backtest RMSE
    fig, ax = plt.subplots(figsize=(9, 3.2))
    mods = [m for m in metrics.model.unique() if m.startswith("ARIMA") and "BIC" in m] + ["Historical mean", "Drift (30-day mean)", "Random walk (no change)"]
    hs = sorted(metrics.h.unique())
    w = 0.2
    for k, m in enumerate(mods):
        v = [metrics[(metrics.h == h) & (metrics.model == m)].RMSE.iloc[0] for h in hs]
        ax.bar(np.arange(len(hs)) + (k - 1.5) * w, v, w * 0.9, color=cols[k], label=m)
    ax.set_xticks(range(len(hs)))
    ax.set_xticklabels([f"{h}-day" for h in hs])
    ax.set_ylabel("RMSE of cumulative change (pp)")
    ax.set_title("Rolling-origin backtest: forecast error by horizon (lower is better)")
    ax.legend(fontsize=8, ncol=2)
    save(fig, "backtest_rmse.png")


if __name__ == "__main__":
    main()
