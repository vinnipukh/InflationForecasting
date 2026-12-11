"""Full metric table (R2, MSE, RMSE, MAPE, sMAPE, MASE, MSLE) for every model of the Category-1 baseline.

Forecast price = actual * exp(err) (err = log forecast - log actual, from food_baseline_errors.parquet).
Evaluated on days with a real scraped price, in TL. Per (variant, scenario) sample:
  * univariate models (persist_obs, persistence, arima, sarima, autoarima): days where all five have a forecast
  * garch / varima: days where the model and both persistence baselines have a forecast; the persist_obs row
    on those same days is printed as reference ("persist_obs@garch" / "persist_obs@varima")
R2_level  = 1 - SSE/SST on price levels (pooled; ~1 because levels differ a lot between products)
R2_change = same on the one-step change vs the last real price (0 = as good as "no change"; <0 = worse)
MASE      = per (product, window) MAE / in-sample naive MAE (consecutive real observations in the fit window), averaged
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .run_baseline import RES, WIN, load_matrix
from .scenarios import SCEN, SEL

UNI = ["persist_obs", "persistence", "arima", "sarima", "autoarima"]


def naive_scale(M: np.ndarray) -> dict:
    out = {}
    for w, (fe, _, _) in WIN.items():
        sc = np.full(len(M), np.nan)
        for i in range(len(M)):
            v = M[i, : fe + 1]
            v = v[~np.isnan(v)]
            if len(v) >= 2:
                s = np.abs(np.diff(v)).mean()
                sc[i] = s if s > 1e-3 * v.mean() else np.nan  # (near-)constant price in the fit window: MASE undefined
        out[w] = sc
    return out


def metrics(y, f, lbo, p, w_id, scale) -> dict:
    ae = np.abs(y - f)
    sse = ((y - f) ** 2).sum()
    sst = ((y - y.mean()) ** 2).sum()
    dy, df = y - lbo, f - lbo
    sst_c = ((dy - dy.mean()) ** 2).sum()
    mase_row = ae / scale
    ok = np.isfinite(mase_row)
    g = pd.DataFrame({"p": p[ok], "w": w_id[ok], "m": mase_row[ok]}).groupby(["p", "w"]).m.mean()
    return dict(
        n_days=len(y), n_products=len(np.unique(p)),
        R2_level=1 - sse / sst, R2_change=1 - ((dy - df) ** 2).sum() / sst_c,
        MSE=((y - f) ** 2).mean(), RMSE=np.sqrt(((y - f) ** 2).mean()),
        MAPE_pct=(ae / y).mean() * 100, sMAPE_pct=(2 * ae / (np.abs(y) + np.abs(f))).mean() * 100,
        MASE_mean=g.mean(), MASE_median=g.median(),
        MSLE=((np.log1p(y) - np.log1p(f)) ** 2).mean(),
    )


def main() -> None:
    sel = pd.read_parquet(SEL)
    M = load_matrix(sel)
    scale = naive_scale(M)
    e = pd.read_parquet(RES)
    e = e[~e.model.isin(["garch_qlike"]) & ~e.model.str.startswith("fail_")]
    e["source"] = e.source.astype(str)
    e = e.merge(sel[["source", "product_key"]].assign(p=np.arange(len(sel))), on=["source", "product_key"])
    wide = e.set_index(["p", "window", "variant", "day"]).pivot_table(
        index=["p", "window", "variant", "day"], columns="model", values="err").reset_index()
    p = wide.p.to_numpy()
    y_all = M[p, wide.day.to_numpy()]
    wid = wide.window.map({"test1": 0, "test2": 1, "val": 2}).to_numpy()
    sc_all = np.full(len(wide), np.nan)
    for k, w in enumerate(WIN):
        m = wid == k
        sc_all[m] = scale[w][p[m]]
    rows = []
    for var in ("nan", "lr"):
        for s in SCEN:
            m0 = (wide.variant == var).to_numpy() & sel.loc[sel[s]].index.to_series().reindex(range(len(sel))).notna().to_numpy()[p]
            groups = [("uni", UNI, UNI)] + [(x, ["persist_obs", "persistence", x], [x, "persist_obs"]) for x in ("garch", "varima")]
            for gname, need, show in groups:
                m = m0 & wide[need].notna().all(axis=1).to_numpy()
                if m.sum() == 0:
                    continue
                y = y_all[m]
                lbo = y * np.exp(wide.loc[m, "persist_obs"].to_numpy())
                for mod in show:
                    f = y * np.exp(wide.loc[m, mod].to_numpy())
                    label = mod if gname == "uni" or mod == gname else f"{mod}@{gname}"
                    rows.append(dict(variant=var, scenario=s, model=label, **metrics(y, f, lbo, p[m], wid[m], sc_all[m])))
            print(var, s, "done", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(RES.parent.parent.parent / "reports" / "model_metrics.csv", index=False)
    pd.set_option("display.width", 250)
    print(out[out.scenario == "none"].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
