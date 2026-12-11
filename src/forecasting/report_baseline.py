"""Summarize data/processed/food_baseline_errors.parquet per scenario.

Metric: mean absolute error of the one-step log-price forecast, in % (x100), on days with a real price.
Models are compared on COMMON product-days (days where every listed model produced a forecast), because
garch / varima cannot forecast every product-day.
Gain = 1 - MAE(model) / MAE(persist_obs) on the same days (persist_obs = last real observation).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from .run_baseline import RES
from .scenarios import SCEN, SEL

MODELS = ["persist_obs", "persistence", "arima", "sarima", "autoarima", "garch", "varima"]
UNI = ["persist_obs", "persistence", "arima", "sarima", "autoarima"]


def table(e: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    """MAE (%) per model on days where all `models` have an error."""
    p = e[e.model.isin(models)].pivot_table(index=["source", "product_key", "window", "day"], columns="model", values="err")
    p = p.dropna(subset=models)
    out = (p[models].abs().mean() * 100).rename("mae_%").to_frame()
    out["gain_vs_persist_obs_%"] = (1 - out["mae_%"] / out.loc["persist_obs", "mae_%"]) * 100
    out["n_days"] = len(p)
    out["n_products"] = p.reset_index()[["source", "product_key"]].drop_duplicates().shape[0]
    return out.round(3)


def main() -> None:
    e = pd.read_parquet(RES)
    q = e[e.model == "garch_qlike"]
    fails = e[e.model.str.startswith("fail_")]
    e = e[(e.model != "garch_qlike") & ~e.model.str.startswith("fail_")]
    print("rejected/failed fits (replaced by persistence; VARIMA groups dropped), per variant x model:")
    print(fails.groupby(["variant", "model"]).size().unstack(0).to_string(), "\n")
    sel = pd.read_parquet(SEL)
    sel["_k"] = list(zip(sel.source, sel.product_key))
    ek = list(zip(e.source, e.product_key))
    e = e.assign(_k=ek)
    common = set.intersection(*[set(sel.loc[sel[s], "_k"]) for s in SCEN])
    print("products with results:", e._k.nunique(), "| common to all 5 scenario samples:", len(common), "\n")

    for var in ("nan", "lr"):
        print(f"================ variant = {var} ================")
        for s in SCEN:
            ks = set(sel.loc[sel[s], "_k"])
            ev = e[(e.variant == var) & e._k.isin(ks)]
            print(f"\n--- scenario {s} ({len(ks)} sampled products) | univariate models, common days ---")
            print(table(ev, UNI).to_string())
            for extra in ("garch", "varima"):
                t = table(ev, UNI[:2] + [extra])
                print(f"  + {extra} (common days with persist_obs/persistence): " + ", ".join(f"{m} {t.loc[m,'mae_%']}" for m in t.index) + f" | n_days {t.n_days.iloc[0]}")
        print("\n--- by window (all sampled products, scenario none) ---")
        ev = e[(e.variant == var)]
        for w in ("test1", "test2", "val"):
            print(f"[{w}]")
            print(table(ev[ev.window == w], UNI).to_string())

    print("\n================ common products (in all 5 samples) ================")
    for var in ("nan", "lr"):
        ev = e[(e.variant == var) & e._k.isin(common)]
        print(f"variant {var}"); print(table(ev, UNI).to_string())

    print("\n================ GARCH volatility (QLIKE, lower is better) ================")
    q = q.assign(_k=list(zip(q.source, q.product_key)))
    for var in ("nan", "lr"):
        qq = q[q.variant == var]
        print(var, "GARCH(1,1) QLIKE:", round(qq.err.mean(), 3), "| constant-variance QLIKE:", round(qq.aux.mean(), 3), "| n:", len(qq))

    print("\n================ coverage (error rows by model) ================")
    print(e.groupby(["variant", "model"]).size().unstack(0).to_string())


if __name__ == "__main__":
    sys.exit(main())
