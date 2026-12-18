"""
direction.py — how well do the forecasts get the *direction* of the price change right?

The RMSE tables score the size of the error. This script scores the same forecasts as a
binary classification problem: does the index go up (positive class) or down?

1. Daily food indices (total, fresh, shelf-stable; reports/freshness/<variant>/index_daily.csv),
   rolling-origin backtest with one refit per day, horizons 1, 7 and 30 days. Models:
   the BIC-chosen ARIMA of each index (reports/freshness/summary.json), the historical mean,
   the 30-day drift, and two direction baselines: "always up" (majority class) and
   "same direction as the last h days". The random walk forecasts zero change, so it has
   no direction and is left out.
2. The 13 COICOP divisions, from the December forecast's rehearsal on November
   (reports/forecast_dec/division_forecast.csv): does monthly inflation speed up or slow down
   from October to November?

Metrics: accuracy, balanced accuracy, precision / recall / F1 for "up" and for "down",
Matthews correlation (MCC), the confusion matrix, and the Pesaran–Timmermann (1992) test of
whether forecast and actual directions are independent (one-sided p-value; h = 1 only, since
overlapping 7- and 30-day windows are not independent).

    uv run python -m src.forecasting.direction
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.forecasting import models as M

warnings.filterwarnings("ignore")

FRESH = Path("reports/freshness")
DEC = Path("reports/forecast_dec")
OUT = Path("reports/direction")
OUT.mkdir(parents=True, exist_ok=True)
MIN_STORES = 3
HORIZONS = (1, 7, 30)
TRAIN_FRAC = 0.7
VARIANTS = {"all": "Total food", "fresh": "Fresh", "shelf": "Shelf-stable"}


# ── Metrics ───────────────────────────────────────────────────────────────────
def pesaran_timmermann(pred_up: np.ndarray, act_up: np.ndarray) -> tuple[float, float]:
    """PT statistic and one-sided p-value; NaN when the forecast never changes direction."""
    n = len(act_up)
    p = (pred_up == act_up).mean()
    py, px = act_up.mean(), pred_up.mean()
    ps = py * px + (1 - py) * (1 - px)
    v_p = ps * (1 - ps) / n
    v_ps = ((2 * py - 1) ** 2 * px * (1 - px) / n + (2 * px - 1) ** 2 * py * (1 - py) / n
            + 4 * py * px * (1 - py) * (1 - px) / n ** 2)
    if v_p - v_ps <= 0:
        return float("nan"), float("nan")
    s = (p - ps) / np.sqrt(v_p - v_ps)
    return float(s), float(1 - norm.cdf(s))


def scores(pred_up: np.ndarray, act_up: np.ndarray) -> dict:
    pred_up, act_up = pred_up.astype(bool), act_up.astype(bool)
    tp = int((pred_up & act_up).sum())
    fp = int((pred_up & ~act_up).sum())
    fn = int((~pred_up & act_up).sum())
    tn = int((~pred_up & ~act_up).sum())
    n = tp + fp + fn + tn

    def div(a, b):
        return a / b if b else float("nan")

    prec_up, rec_up = div(tp, tp + fp), div(tp, tp + fn)
    prec_dn, rec_dn = div(tn, tn + fn), div(tn, tn + fp)

    def f1(p, r):
        return div(2 * p * r, p + r) if not (np.isnan(p) or np.isnan(r)) else float("nan")

    den = np.sqrt(float((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)))
    mcc = (tp * tn - fp * fn) / den if den else float("nan")
    pt, pt_p = pesaran_timmermann(pred_up, act_up)
    return {"n": n, "share_up_actual": div(tp + fn, n), "share_up_pred": div(tp + fp, n),
            "accuracy": div(tp + tn, n),
            "balanced_accuracy": np.nanmean([rec_up, rec_dn]),
            "precision_up": prec_up, "recall_up": rec_up, "f1_up": f1(prec_up, rec_up),
            "precision_down": prec_dn, "recall_down": rec_dn, "f1_down": f1(prec_dn, rec_dn),
            "mcc": mcc, "pt_stat": pt, "pt_p": pt_p, "TP": tp, "FP": fp, "FN": fn, "TN": tn}


# ── 1. Daily backtest ─────────────────────────────────────────────────────────
def load(v: str) -> pd.Series:
    agg = pd.read_csv(FRESH / v / "index_daily.csv", index_col=0, parse_dates=True)
    agg.index.freq = "D"
    r = agg["ret_branch"].iloc[1:].where(agg["n_stores"].iloc[1:] >= MIN_STORES)
    r.index.freq = "D"
    return r


def backtest_points(r: pd.Series, order, P7: int) -> pd.DataFrame:
    """Same design as models.backtest (70 % initial window, refit at each origin, windows with
    a missing day are not scored), but one origin per day and every forecast kept."""
    n0, H = int(len(r) * TRAIN_FRAC), max(HORIZONS)
    rows = []
    for o in range(n0, len(r)):
        train = r.iloc[:o]
        try:
            mean = M.fit_arima(train, order, P7).get_forecast(H).predicted_mean.to_numpy()
        except Exception:
            continue
        for h in HORIZONS:
            if o + h > len(r):
                continue
            win = r.iloc[o:o + h]
            last = train.iloc[-h:]
            if win.isna().any() or last.isna().any():
                continue
            preds = {
                "ARIMA": mean[:h].sum(),
                "Historical mean": train.mean() * h,
                "Drift (30-day mean)": train.iloc[-30:].mean() * h,
                "Majority direction of past days": 1.0 if (train.dropna() > 0).mean() >= 0.5 else -1.0,
                "Same direction as last h days": last.sum(),
            }
            for m, p in preds.items():
                rows.append({"origin": r.index[o - 1], "h": h, "model": m,
                             "forecast": p, "actual": win.sum()})
    return pd.DataFrame(rows)


def daily() -> pd.DataFrame:
    models = json.loads((FRESH / "summary.json").read_text())["models"]
    out, pts_all = [], []
    for v, name in VARIANTS.items():
        r = load(v)
        info = models[v]
        pts = backtest_points(r, tuple(info["order"]), info["P7"])
        pts.insert(0, "index", name)
        pts_all.append(pts)
        for (h, m), g in pts.groupby(["h", "model"], sort=False):
            s = scores(g.forecast.to_numpy() > 0, g.actual.to_numpy() > 0)
            if h != 1:
                s["pt_stat"] = s["pt_p"] = float("nan")
            out.append({"index": name, "h": h, "model": m,
                        "test_from": str(g.origin.min().date()), "test_to": str(g.origin.max().date()), **s})
    pd.concat(pts_all).to_csv(OUT / "daily_points.csv", index=False, float_format="%.5f")
    return pd.DataFrame(out)


# ── 2. Divisions: does inflation speed up or slow down? ───────────────────────
def divisions() -> tuple[pd.DataFrame, pd.DataFrame]:
    d = pd.read_csv(DEC / "division_forecast.csv", dtype={"division": str})
    d["actual_change"] = d.tuik_nov - d.tuik_oct
    tab = d[["division", "folder", "tuik_oct", "tuik_nov", "reh_nov_fc", "reh_nov_drift"]].copy()
    tab["actual"] = np.where(d.actual_change > 0, "faster", "slower")
    rows = []
    for col, name in {"reh_nov_fc": "ARIMA (rehearsal)", "reh_nov_drift": "Drift (October trend)"}.items():
        pred_up = (d[col] - d.tuik_oct).to_numpy() > 0
        tab[f"pred_{col}"] = np.where(pred_up, "faster", "slower")
        rows.append({"model": name, **scores(pred_up, d.actual_change.to_numpy() > 0)})
    always_slow = np.zeros(len(d), bool)
    rows.append({"model": "Always slower (majority class)", **scores(always_slow, d.actual_change.to_numpy() > 0)})
    return pd.DataFrame(rows), tab


def main():
    dm = daily()
    dm.to_csv(OUT / "daily_direction_metrics.csv", index=False, float_format="%.4f")
    vm, vtab = divisions()
    vm.to_csv(OUT / "division_direction_metrics.csv", index=False, float_format="%.4f")
    vtab.to_csv(OUT / "division_direction_table.csv", index=False, float_format="%.3f")
    cols = ["index", "h", "model", "n", "share_up_actual", "accuracy", "balanced_accuracy",
            "f1_up", "f1_down", "mcc", "pt_p"]
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(dm[cols].round(3).to_string(index=False))
        print(vm.round(3).to_string(index=False))
        print(vtab.to_string(index=False))


if __name__ == "__main__":
    main()
