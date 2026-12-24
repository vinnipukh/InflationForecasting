"""
models.py — ARIMA / VARIMA / GARCH helpers for the daily food index.

All series are daily % log-returns r_t = 100·Δlog I_t.
"""
from __future__ import annotations

import itertools
import warnings

import numpy as np
import pandas as pd
from arch import arch_model
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.api import VAR
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.statespace.varmax import VARMAX
from statsmodels.tsa.stattools import acf, adfuller, kpss

warnings.filterwarnings("ignore")


# ── Stationarity ──────────────────────────────────────────────────────────────
def stationarity(series: dict[str, pd.Series]) -> pd.DataFrame:
    rows = []
    for name, s in series.items():
        s = s.dropna()
        adf = adfuller(s, autolag="AIC")
        kp = kpss(s, regression="c", nlags="auto")
        rows.append({"series": name, "n": len(s), "adf_stat": adf[0], "adf_p": adf[1],
                     "kpss_stat": kp[0], "kpss_p": kp[1],
                     "verdict": "stationary" if adf[1] < 0.05 and kp[1] > 0.05 else
                                "non-stationary" if adf[1] >= 0.05 and kp[1] <= 0.05 else "mixed"})
    return pd.DataFrame(rows)


def weekly_effect(r: pd.Series, nlags: int = 14) -> tuple[float, float]:
    """ACF at lag 7 and its ±1.96/√n band."""
    a = acf(r.dropna(), nlags=nlags)
    return float(a[7]), 1.96 / np.sqrt(r.dropna().size)


# ── ARIMA ─────────────────────────────────────────────────────────────────────
def arima_grid(r: pd.Series, pmax: int = 3, qmax: int = 3, seasonal: bool = False) -> pd.DataFrame:
    rows = []
    for p, d, q in itertools.product(range(pmax + 1), (0, 1), range(qmax + 1)):
        for P in ((0, 1) if seasonal else (0,)):
            try:
                res = ARIMA(r, order=(p, d, q), seasonal_order=(P, 0, 0, 7),
                            trend="c" if d == 0 else "n").fit()
                rows.append({"p": p, "d": d, "q": q, "P7": P, "aic": res.aic, "bic": res.bic,
                             "llf": res.llf})
            except Exception:
                continue
    return pd.DataFrame(rows).sort_values("aic").reset_index(drop=True)


def fit_arima(r: pd.Series, order, P7: int = 0):
    d = order[1]
    return ARIMA(r, order=order, seasonal_order=(P7, 0, 0, 7), trend="c" if d == 0 else "n").fit()


def ljung_box(resid: pd.Series, lags=(7, 14, 21)) -> pd.DataFrame:
    lb = acorr_ljungbox(resid.dropna(), lags=list(lags), return_df=True)
    lb.index.name = "lag"
    return lb.reset_index()


# ── GARCH ─────────────────────────────────────────────────────────────────────
GARCH_SPECS = {
    "GARCH(1,1)-normal": dict(vol="GARCH", p=1, q=1, dist="normal"),
    "GARCH(1,1)-t":      dict(vol="GARCH", p=1, q=1, dist="t"),
    "GJR-GARCH(1,1)-t":  dict(vol="GARCH", p=1, o=1, q=1, dist="t"),
}


def fit_garch(resid: pd.Series, scale: float = 10.0) -> tuple[pd.DataFrame, dict]:
    """Fit GARCH variants on ARIMA residuals (×scale for numerical stability)."""
    e = resid.dropna() * scale
    rows, fits = [], {}
    for name, spec in GARCH_SPECS.items():
        res = arch_model(e, mean="Zero", **spec).fit(disp="off")
        prm = res.params
        persistence = prm.get("alpha[1]", 0) + prm.get("beta[1]", 0) + prm.get("gamma[1]", 0) / 2
        rows.append({"model": name, "aic": res.aic, "bic": res.bic, "llf": res.loglikelihood,
                     "omega": prm.get("omega"), "alpha": prm.get("alpha[1]"),
                     "gamma": prm.get("gamma[1]", np.nan), "beta": prm.get("beta[1]"),
                     "nu": prm.get("nu", np.nan), "persistence": persistence,
                     "alpha_p": res.pvalues.get("alpha[1]"), "beta_p": res.pvalues.get("beta[1]")})
        fits[name] = res
    return pd.DataFrame(rows).sort_values("bic").reset_index(drop=True), fits


# ── VAR / VARMA ───────────────────────────────────────────────────────────────
def var_select(Y: pd.DataFrame, maxlags: int = 7) -> pd.DataFrame:
    sel = VAR(Y).select_order(maxlags=maxlags)
    return pd.DataFrame({k: [v] for k, v in sel.selected_orders.items()})


def fit_var(Y: pd.DataFrame, p: int):
    return VAR(Y).fit(p)


def granger_table(var_res, names: list[str]) -> pd.DataFrame:
    rows = []
    for cause in names:
        for effect in names:
            if cause == effect:
                continue
            t = var_res.test_causality(effect, [cause], kind="f")
            rows.append({"cause": cause, "effect": effect, "F": t.test_statistic, "p": t.pvalue})
    return pd.DataFrame(rows).sort_values("p").reset_index(drop=True)


def fit_varma(Y: pd.DataFrame, p: int, q: int = 1):
    return VARMAX(Y, order=(p, q), trend="c").fit(disp=False, maxiter=500)


# ── Backtest ──────────────────────────────────────────────────────────────────
def backtest(r: pd.Series, order, P7: int, garch_spec: dict, horizons=(1, 7, 30),
             train_frac: float = 0.7, step: int = 2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rolling-origin forecasts of the cumulative h-day log-change (%), refitting each origin.

    Models: ARIMA (chosen order), ARIMA+GARCH (same mean, GARCH bands), historical mean,
    random walk on the level (zero change), drift RW (last 30-day mean)."""
    # r may contain NaN (low-coverage days): ARIMA's Kalman filter skips them; origins whose
    # evaluation window contains NaN are not scored.
    n0, H = int(len(r) * train_frac), max(horizons)
    rows = []
    for o in range(n0, len(r) - min(horizons) + 1, step):
        train = r.iloc[:o]
        try:
            fc = fit_arima(train, order, P7)
        except Exception:
            continue
        mean = fc.get_forecast(H).predicted_mean.to_numpy()
        # simulated cumulative paths → correct variance of the h-day sum under autocorrelation
        sims = np.asarray(fc.simulate(nsimulations=H, repetitions=300, anchor="end")).reshape(H, -1)
        cum_sd = np.cumsum(sims, axis=0).std(axis=1)
        sigma2 = float(fc.params.get("sigma2", np.nanvar(fc.resid)))
        try:
            res_c = fc.resid[train.notna()].iloc[-90:]
            g = arch_model(res_c * 10, mean="Zero", **garch_spec).fit(disp="off")
            gvar = g.forecast(horizon=H).variance.to_numpy()[-1] / 100
        except Exception:
            gvar = None
        for h in horizons:
            if o + h > len(r):
                continue
            win = r.iloc[o:o + h]
            if win.isna().any() or pd.isna(r.iloc[o - 1]):
                continue
            actual = win.sum()
            preds = {
                "ARIMA": mean[:h].sum(),
                "Historical mean": train.mean() * h,
                "Random walk (no change)": 0.0,
                "Drift (30-day mean)": train.iloc[-30:].mean() * h,
            }
            for m, p in preds.items():
                rows.append({"origin": r.index[o - 1], "h": h, "model": m, "forecast": p,
                             "actual": actual, "error": p - actual})
            sds = {"ARIMA": cum_sd[h - 1]}
            if gvar is not None:  # rescale by the GARCH vol forecast relative to the constant ARIMA σ²
                sds["ARIMA+GARCH"] = cum_sd[h - 1] * np.sqrt(gvar[:h].mean() / sigma2)
            for m, sd in sds.items():
                rows.append({"origin": r.index[o - 1], "h": h, "model": f"_cov_{m}",
                             "forecast": mean[:h].sum(), "actual": actual,
                             "error": float(abs(mean[:h].sum() - actual) <= 1.96 * sd)})
    bt = pd.DataFrame(rows)
    pts = bt[~bt.model.str.startswith("_cov")]
    metrics = (pts.groupby(["h", "model"])["error"]
               .agg(RMSE=lambda e: np.sqrt((e ** 2).mean()), MAE=lambda e: e.abs().mean(), n="size")
               .reset_index())
    rw = metrics[metrics.model == "Random walk (no change)"].set_index("h")["RMSE"]
    metrics["RMSE_vs_RW"] = metrics.apply(lambda x: x.RMSE / rw[x.h], axis=1)
    cov = (bt[bt.model.str.startswith("_cov")].groupby(["h", "model"])["error"].mean()
           .mul(100).rename("coverage_95_pct").reset_index())
    cov["model"] = cov.model.str[5:]
    return metrics, cov
