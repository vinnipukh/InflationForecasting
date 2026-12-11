"""Price-history-only baseline for Category 1 (01_Food), scraped data.

Per product: log price series, 2026-02-01..2026-11-15 (day index 0..287).
Windows (expanding): test1 fit<=Apr30 eval May-Jun | test2 fit<=Aug31 eval Sep-Oct | val fit<=Oct31 eval Nov 1-15.
Variants: "nan" = missing days stay NaN (state-space models skip them);
          "lr"  = missing days filled with the product's OLS line (price ~ day) fit ONLY on the fit window's
                  observed days, extrapolated forward through the eval window (clipped to [0.5 min, 2 max]).
Models: persistence (last value the model sees), persist_obs (last real observation), arima(1,1,1),
        sarima(1,1,1)(1,0,0,7), autoarima (AIC grid p0-2,q0-1,d=1), varima (VAR(1) on first differences,
        groups of 3 products of one sub-category), garch (GARCH(1,1) constant mean on log returns).
One-step-ahead forecasts for every eval day come from the fixed fit-window parameters (filter, no refit).
Errors are recorded only on days with a real scraped price.

Output: data/processed/food_baseline_errors.parquet
"""
from __future__ import annotations

import sys
import warnings
from multiprocessing import Pool

import numpy as np
import pandas as pd
from arch import arch_model
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.statespace.varmax import VARMAX

from .load_food import OUT as SCRAPED
from .load_food import ROOT
from .scenarios import SEL

DAYS = pd.date_range("2026-02-01", "2026-11-15")
T = len(DAYS)
WIN = {"test1": (88, 89, 149), "test2": (211, 212, 272), "val": (272, 273, 287)}  # fit_end, eval_start, eval_end
MIN_OBS = 10
RES = ROOT / "data" / "processed" / "food_baseline_errors.parquet"
warnings.filterwarnings("ignore")


def lr_fill(y: np.ndarray, fit_end: int, upto: int) -> np.ndarray:
    t = np.arange(T)
    m = ~np.isnan(y) & (t <= fit_end)
    out = y[: upto + 1].copy()
    if m.sum() == 1:
        fill = np.full(upto + 1, y[m][0])
    else:
        b, a = np.polyfit(t[m], y[m], 1)
        fill = np.clip(a + b * t[: upto + 1], 0.5 * y[m].min(), 2 * y[m].max())
    nan = np.isnan(out)
    out[nan] = fill[nan]
    return out


def last_before(x: np.ndarray) -> np.ndarray:
    out, last = np.full(len(x), np.nan), np.nan
    for i in range(len(x)):
        out[i] = last
        if not np.isnan(x[i]):
            last = x[i]
    return out


def valid_fc(f, lb, ev) -> bool:
    """A fit is rejected if it is non-finite or moves more than a factor e away from the last price."""
    v = np.asarray(f)[ev]
    return bool(np.isfinite(v).all() and np.max(np.abs(v - lb[ev])) <= 1.0)


QFLOOR = 1e-4  # variance floor (%^2) for QLIKE


def sarimax_fc(x, fit_end, order, seas=(0, 0, 0, 0)):
    kw = dict(order=order, seasonal_order=seas, trend="n", enforce_stationarity=True, enforce_invertibility=True)
    r = SARIMAX(x[: fit_end + 1], **kw).fit(disp=False, maxiter=100)
    f = SARIMAX(x, **kw).filter(r.params).get_prediction().predicted_mean
    return np.asarray(f), r.aic


def autoarima_fc(x, fit_end):
    best = None
    for p in (0, 1, 2):
        for q in (0, 1):
            try:
                kw = dict(order=(p, 1, q), trend="n", enforce_stationarity=True, enforce_invertibility=True)
                r = SARIMAX(x[: fit_end + 1], **kw).fit(disp=False, maxiter=100)
                if best is None or r.aic < best[0]:
                    best = (r.aic, kw, r.params)
            except Exception:
                continue
    if best is None:
        raise RuntimeError("no fit")
    return np.asarray(SARIMAX(x, **best[1]).filter(best[2]).get_prediction().predicted_mean), best[1]["order"]


def garch_fc(x, fit_end, lb):
    """Returns (price forecast, qlike_garch per eval return day dict, qlike_const dict, r2 dict)."""
    r = 100 * np.diff(x)  # NaN where either day is missing
    days = np.arange(1, len(x))
    ok = ~np.isnan(r)
    rt, dt = r[ok], days[ok]
    tr = dt <= fit_end
    if tr.sum() < 20 or np.nanstd(rt[tr]) == 0:
        raise RuntimeError("degenerate")
    res = arch_model(rt[tr], mean="Constant", vol="GARCH", p=1, q=1, rescale=False).fit(disp="off")
    mu = float(res.params["mu"]) / 100
    fx = arch_model(rt, mean="Constant", vol="GARCH", p=1, q=1, rescale=False).fix(res.params)
    s2 = np.asarray(fx.conditional_volatility) ** 2
    v0 = float(np.var(rt[tr]))
    s2 = np.maximum(s2, QFLOOR)
    v0 = max(v0, QFLOOR)
    ql = {int(d): (np.log(s2[i]) + rt[i] ** 2 / s2[i], np.log(v0) + rt[i] ** 2 / v0) for i, d in enumerate(dt) if d > fit_end}
    return lb + mu, ql


def run_product(args):
    key, y = args  # y: price array (T,), NaN missing
    rows = []
    t = np.arange(T)
    for w, (fe, es, ee) in WIN.items():
        real_tr = (~np.isnan(y)) & (t <= fe)
        ev = np.array([d for d in range(es, ee + 1) if not np.isnan(y[d])], dtype=int)
        if real_tr.sum() < MIN_OBS or len(ev) == 0:
            continue
        ly = np.log(y)
        for var in ("nan", "lr"):
            x = ly[: ee + 1].copy() if var == "nan" else np.log(lr_fill(y, fe, ee))
            lb = last_before(x)
            lbo = last_before(ly[: ee + 1])
            fc = {"persistence": lb, "persist_obs": lbo}
            const = np.nanstd(np.diff(x[: fe + 1][~np.isnan(x[: fe + 1])])) == 0
            for name, fn in (
                ("arima", lambda: sarimax_fc(x, fe, (1, 1, 1))[0]),
                ("sarima", lambda: sarimax_fc(x, fe, (1, 1, 1), (1, 0, 0, 7))[0]),
                ("autoarima", lambda: autoarima_fc(x, fe)[0]),
            ):
                if const:
                    fc[name] = lb
                    continue
                try:
                    f = fn()
                    if not valid_fc(f, lb, ev):
                        raise RuntimeError("unstable")
                    fc[name] = f
                except Exception:
                    fc[name] = lb  # unstable/failed fit -> persistence, counted below
                    rows.append((*key, w, var, "fail_" + name, -1, 1.0, np.nan))
            try:
                if const:
                    raise RuntimeError("const")
                g, ql = garch_fc(x, fe, lb)
                if not valid_fc(g, lb, ev):
                    raise RuntimeError("unstable")
                fc["garch"] = g
                for d, (qg, qc) in ql.items():
                    rows.append((*key, w, var, "garch_qlike", d, qg, qc))
            except Exception:
                fc["garch"] = np.full(ee + 1, np.nan)
            for m, f in fc.items():
                e = f[ev] - ly[ev]
                for d, v in zip(ev, e):
                    if not np.isnan(v):
                        rows.append((*key, w, var, m, int(d), float(v), np.nan))
    return rows


def run_varima(args):
    """args: (sub4, window, variant, [(key, y), ...]) -> rows"""
    sub4, w, var, items = args
    fe, es, ee = WIN[w]
    X = []
    for key, y in items:
        ly = np.log(y)
        X.append(ly[: ee + 1].copy() if var == "nan" else np.log(lr_fill(y, fe, ee)))
    X = np.column_stack(X)
    D = np.vstack([np.full((1, X.shape[1]), np.nan), np.diff(X, axis=0)])
    rows = []
    try:
        if np.nanstd(D[: fe + 1]) == 0:
            raise RuntimeError("const")
        Dtr = D[1 : fe + 1]
        r = VARMAX(Dtr, order=(1, 0), trend="n").fit(disp=False, maxiter=60)
        pred = np.asarray(VARMAX(D[1:], order=(1, 0), trend="n").filter(r.params).get_prediction().predicted_mean)
        pred = np.vstack([np.full((1, X.shape[1]), np.nan), pred])
    except Exception:
        return rows
    for j, (key, y) in enumerate(items):
        ly = np.log(y)
        lb = last_before(X[:, j] if var == "lr" else np.where(np.isnan(ly[: ee + 1]), np.nan, ly[: ee + 1]))
        f = lb + pred[:, j]
        if not valid_fc(f, lb, np.array([d for d in range(es, ee + 1) if not np.isnan(y[d])])):
            rows.append((*key, w, var, "fail_varima", -1, 1.0, np.nan))
            continue
        for d in range(es, ee + 1):
            if not np.isnan(y[d]) and not np.isnan(f[d]):
                rows.append((*key, w, var, "varima", d, float(f[d] - ly[d]), np.nan))
    return rows


def load_matrix(sel: pd.DataFrame):
    d = pd.read_parquet(SCRAPED, columns=["source", "product_key", "date", "price"])
    d["source"] = d.source.astype(str)
    d = d.merge(sel[["source", "product_key"]].assign(_p=np.arange(len(sel))), on=["source", "product_key"], how="inner")
    M = np.full((len(sel), T), np.nan)
    M[d._p.to_numpy(), (d.date - DAYS[0]).dt.days.to_numpy()] = d.price.to_numpy()
    return M


def main(limit: int | None = None) -> None:
    sel = pd.read_parquet(SEL)
    if limit:
        sel = sel.sample(limit, random_state=1).reset_index(drop=True)
    M = load_matrix(sel)
    keys = list(zip(sel.source, sel.product_key, sel.sub4))
    items = [(keys[i], M[i]) for i in range(len(sel))]
    with Pool(max(1, __import__("os").cpu_count() - 2)) as pool:
        rows = [r for part in pool.imap_unordered(run_product, items, chunksize=2) for r in part]
        print("univariate rows:", len(rows), flush=True)
        tasks = []
        for w, (fe, es, ee) in WIN.items():
            for sub4, grp in sel.groupby("sub4"):
                ok = [i for i in grp.index if (~np.isnan(M[i, : fe + 1])).sum() >= MIN_OBS and (~np.isnan(M[i, es : ee + 1])).any()]
                chunks = [ok[i : i + 3] for i in range(0, len(ok), 3)]
                if len(chunks) > 1 and len(chunks[-1]) == 1:
                    chunks[-2] += chunks.pop()
                for c in chunks:
                    if len(c) >= 2:
                        for var in ("nan", "lr"):
                            tasks.append((sub4, w, var, [(keys[i], M[i]) for i in c]))
        print("varima groups:", len(tasks), flush=True)
        rows += [r for part in pool.imap_unordered(run_varima, tasks, chunksize=1) for r in part]
    df = pd.DataFrame(rows, columns=["source", "product_key", "sub4", "window", "variant", "model", "day", "err", "aux"])
    df.to_parquet(RES, index=False)
    print("saved", len(df), "rows ->", RES)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
