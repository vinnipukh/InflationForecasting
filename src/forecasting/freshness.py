"""
freshness.py — fresh vs shelf-stable food inflation (COICOP 01), labelled product by product.

    uv run python -m src.forecasting.freshness            # build the indices and analyse them
    uv run python -m src.forecasting.freshness --no-build # analyse existing reports/freshness/*

1. Every scraped product is labelled fresh / shelf-stable (src/forecasting/freshness_labels.py).
2. The usual daily index (build_index: monthly-anchored two-stage Jevons, TÜİK subclass weights,
   branch-weighted stores) is built separately for
      all           every food product (the reference food index, rebuilt on the same data)
      fresh         fresh (broad: incl. bread, pasteurised milk, yoghurt, ayran, herbs)
      fresh_strict  unprocessed fresh only (meat, fish, eggs, fruit, vegetables)
      shelf         shelf-stable
3. The series are compared: monthly inflation, volatility, autocorrelation, weekday effect,
   ARCH effects, product-level frequency and size of price changes, ARIMA / GARCH fits and a
   rolling-origin backtest, a fresh↔shelf VAR, and the weight-based decomposition of food
   inflation into fresh and shelf-stable contributions.

Outputs: reports/freshness/ (one folder per variant with the build_index files, plus
summary.json, *.csv and figures/). Write-up: AI303_Group1_Freshness_Report.md.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.diagnostic import het_arch  # noqa: E402
from statsmodels.tsa.stattools import acf  # noqa: E402

from src.forecasting import build_index as B  # noqa: E402
from src.forecasting import freshness_labels as FL  # noqa: E402
from src.forecasting import models as M  # noqa: E402

warnings.filterwarnings("ignore")
OUT = Path("reports/freshness")
FIG = OUT / "figures"
VARIANTS = ["all", "fresh", "fresh_strict", "shelf"]
NAMES = {"all": "All food", "fresh": "Fresh", "fresh_strict": "Fresh (unprocessed only)",
         "shelf": "Shelf-stable"}
MIN_LINK_SUB = 30      # matched SKUs per comparison, as for all food (with 15, Gurmar's fresh range
                       # shrinking from ~200 to ~18 items in May 2026 produced fake −20 % moves)
MIN_STORES = 3
SEG_A = ("2026-02-22", "2026-06-02")
SEG_B_START = "2026-08-12"

C = {"shelf": "#2a78d6", "fresh": "#eb6834", "fresh_strict": "#1baf7a", "all": "#52514e",
     "ink": "#0b0b0b", "ink2": "#52514e", "grid": "#e4e3df", "surface": "#fcfcfb"}
plt.rcParams.update({
    "figure.facecolor": C["surface"], "axes.facecolor": C["surface"], "axes.edgecolor": C["grid"],
    "axes.labelcolor": C["ink2"], "xtick.color": C["ink2"], "ytick.color": C["ink2"],
    "axes.grid": True, "grid.color": C["grid"], "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "lines.linewidth": 1.6, "font.size": 9.5, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlecolor": C["ink"], "legend.frameon": False,
    "figure.dpi": 130,
})


# ── 1. Labels and subsets ─────────────────────────────────────────────────────
def label_all(data: dict, smap: dict, food_subs: set[str]) -> pd.DataFrame:
    """One label row per distinct (key, raw code) pair seen anywhere in the data."""
    pairs = []
    for by_date in data.values():
        d = pd.concat([df[["code"]] for df in by_date.values()]).reset_index()
        d["code"] = d["code"].fillna("").astype(str)
        pairs.append(d.drop_duplicates())
    p = pd.concat(pairs).drop_duplicates().reset_index(drop=True)
    lab = FL.label(p["key"], p["code"], smap, food_subs)
    lab["code"] = p["code"].to_numpy()
    return lab


def subsets(data: dict, lab: pd.DataFrame) -> dict[str, dict]:
    """variant -> store -> date -> DataFrame[price, code] with code = the 5-digit subclass."""
    lab = lab[lab.cls.notna()].set_index(["key", "code"])[["sub", "cls", "strict"]]
    out = {v: {} for v in ("fresh", "fresh_strict", "shelf")}
    for store, by_date in data.items():
        for date, df in by_date.items():
            d = df.reset_index()
            d["code"] = d["code"].fillna("").astype(str)
            d = d.join(lab, on=["key", "code"], how="inner").set_index("key")
            d = d.assign(code=d["sub"])
            for v, m in (("fresh", d.cls.eq("fresh")), ("fresh_strict", d.strict.astype(bool)),
                         ("shelf", d.cls.eq("shelf"))):
                if m.any():
                    out[v].setdefault(store, {})[date] = d.loc[m, ["price", "code"]]
    return out


def build_all() -> pd.DataFrame:
    dv0 = B.division("01")
    data = B.load_all(dv0)
    smap = B.subclass_map(data, dv0)
    lab = label_all(data, smap, set(dv0.sub_w))
    OUT.mkdir(parents=True, exist_ok=True)
    lab.to_csv(OUT / "product_labels.csv.gz", index=False)
    parts = subsets(data, lab)
    parts["all"] = data
    for v in VARIANTS:
        dv = B.division("01")
        dv.out, dv.prefix = OUT / v, ""
        dv.out.mkdir(parents=True, exist_ok=True)
        if v != "all":
            dv.min_link = MIN_LINK_SUB
            dv.sub_w = split_weights(lab, dv.sub_w)[v]
        res = B.build(dv, data=parts[v], smap=smap if v == "all" else {})
        B.write(res, dv)
        print(f"[{v}] stores {res['store_ret'].shape[1]}, comparisons {len(res['links'])}, "
              f"final index {res['agg'].index_branch.iloc[-1]:.2f}")
    micro = price_change_stats(parts)
    micro.to_csv(OUT / "price_change_frequency.csv", index=False, float_format="%.5f")
    return lab


# ── 2. Product-level price stickiness ─────────────────────────────────────────
def price_change_stats(parts: dict[str, dict]) -> pd.DataFrame:
    """Day-on-day comparisons of the same product in the same store (consecutive days only)."""
    rows = []
    for v in VARIANTS:
        n = ch = up = 0
        size = []
        for by_date in parts[v].values():
            dates = sorted(by_date)
            for d0, d1 in zip(dates[:-1], dates[1:]):
                if (pd.Timestamp(d1) - pd.Timestamp(d0)).days != 1:
                    continue
                m = by_date[d1][["price"]].join(by_date[d0][["price"]], rsuffix="0", how="inner")
                lr = np.log(m["price"] / m["price0"]).to_numpy()
                lr = lr[np.isfinite(lr) & (np.abs(lr) <= B.LOG_OUTLIER)]
                c = np.abs(lr) > 0.005           # ignore sub-0.5 % rounding noise
                n, ch, up = n + lr.size, ch + c.sum(), up + (lr > 0.005).sum()
                size.append(np.abs(lr[c]))
        s = np.concatenate(size) if size else np.array([])
        f = ch / n
        rows.append({"variant": v, "pairs": n, "freq_change": f, "share_up": up / max(ch, 1),
                     "mean_abs_change_pct": 100 * s.mean(), "median_abs_change_pct": 100 * np.median(s),
                     "implied_duration_days": -1 / np.log(1 - f)})
    return pd.DataFrame(rows)


# ── 3. Analysis ───────────────────────────────────────────────────────────────
def load(v: str) -> tuple[pd.DataFrame, pd.Series]:
    agg = pd.read_csv(OUT / v / "index_daily.csv", index_col=0, parse_dates=True)
    agg.index.freq = "D"
    r = agg["ret_branch"].iloc[1:].where(agg["n_stores"].iloc[1:] >= MIN_STORES)
    r.index.freq = "D"
    return agg, r


def segment_b(r: pd.Series) -> pd.Series:
    """Longest unbroken run of valid days from SEG_B_START (GARCH/VAR need no gaps)."""
    s = r.loc[SEG_B_START:]
    ok = s.notna().to_numpy()
    best, start = (0, 0), None
    for i, o in enumerate(np.append(ok, False)):
        if o and start is None:
            start = i
        if not o and start is not None:
            best = max(best, (i - start, start))
            start = None
    n, i0 = best
    return s.iloc[i0:i0 + n]


def describe(r: pd.Series) -> dict:
    v, b = r.dropna(), segment_b(r)
    wd = pd.get_dummies(v.index.weekday, drop_first=True, dtype=float)
    import statsmodels.api as sm
    ols = sm.OLS(v.to_numpy(), sm.add_constant(wd.to_numpy())).fit()
    a = acf(b, nlags=14)
    lb = M.ljung_box(b, lags=(7, 14))
    return {"n_valid_days": int(v.size), "segB_days": int(b.size),
            "segB": [str(b.index[0].date()), str(b.index[-1].date())],
            "mean_daily_pct": v.mean(), "monthly_equiv_pct": v.mean() * 30.44,
            "sd_daily_pct": v.std(), "robust_sd_daily_pct": 1.4826 * (v - v.median()).abs().median(),
            "skew": v.skew(), "excess_kurtosis": v.kurt(), "share_abs_gt_1pct": (v.abs() > 1).mean(),
            "acf1_segB": a[1], "acf7_segB": a[7], "acf_band_segB": 1.96 / np.sqrt(b.size),
            "ljungbox_p7_segB": float(lb.lb_pvalue.iloc[0]), "ljungbox_p14_segB": float(lb.lb_pvalue.iloc[1]),
            "arch_lm_p_segB": float(het_arch(b - b.mean(), nlags=7)[1]),
            "weekday_F_p": float(ols.f_pvalue), "acf_segB": a[1:].tolist()}


def monthly(aggs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    cols = {}
    for v, agg in aggs.items():
        m = agg["index_branch"].resample("MS").first()
        cols[v] = (m.shift(-1) / m - 1) * 100
    mom = pd.DataFrame(cols).dropna(how="all")
    mom = mom[mom.index >= "2026-03-01"]
    n = {v: aggs[v]["n_stores"].resample("MS").min() for v in aggs}
    mom["min_stores_all"] = n["all"].reindex(mom.index).to_numpy()
    mom["min_stores_fresh"] = n["fresh"].reindex(mom.index).to_numpy()
    mom["min_stores_shelf"] = n["shelf"].reindex(mom.index).to_numpy()
    mom.index = mom.index.strftime("%Y-%m")
    mom.index.name = "month"
    return mom


def seg_changes(agg: pd.DataFrame) -> dict:
    """Index change within each well-covered segment (the Jun–Aug gap rests on 0–2 stores)."""
    out = {}
    for name, (a, b) in {"A": SEG_A, "B": (SEG_B_START, str(agg.index[-1].date()))}.items():
        lv = agg["index_branch"].loc[a:b]
        out[name] = {"from": a, "to": b, "pct": float((lv.iloc[-1] / lv.iloc[0] - 1) * 100),
                     "monthly_equiv_pct": float(((lv.iloc[-1] / lv.iloc[0]) ** (30.44 / (len(lv) - 1)) - 1) * 100)}
    return out


def class_shares(lab: pd.DataFrame) -> pd.DataFrame:
    """Share of each 5-digit subclass's distinct labelled products in fresh / fresh_strict / shelf."""
    l = lab[lab.cls.notna()].drop_duplicates("key")
    sh = pd.crosstab(l["sub"], l["cls"], normalize="index").reindex(columns=["fresh", "shelf"], fill_value=0)
    sh["fresh_strict"] = l.groupby("sub")["strict"].mean().astype(float)
    return sh


def split_weights(lab: pd.DataFrame, food_w: dict[str, float]) -> dict[str, dict[str, float]]:
    """TÜİK subclass weights split between the classes by product shares, so that a subclass
    that is mostly fresh (meat: 3.67 of 24.4) does not get its full weight in the shelf index
    from a handful of frozen items. W_fresh + W_shelf = W for every subclass."""
    sh = class_shares(lab)
    return {v: {c: float(food_w[c] * sh.at[c, v]) for c in sh.index
                if c in food_w and sh.at[c, v] > 0} for v in ("fresh", "fresh_strict", "shelf")}


def tuik_shares(lab: pd.DataFrame, food_w: dict[str, float]) -> dict:
    """Weight of fresh / fresh_strict / shelf in the food basket (sum of the split weights)."""
    sw = split_weights(lab, food_w)
    tot = sum(sw["fresh"].values()) + sum(sw["shelf"].values())
    return {v: sum(sw[v].values()) / tot for v in sw}


def fit_models(r: pd.Series) -> tuple[dict, pd.DataFrame]:
    acf7, band = M.weekly_effect(segment_b(r))
    grid = M.arima_grid(r, seasonal=abs(acf7) > band)
    best = grid.sort_values("bic").iloc[0]
    order, P7 = (int(best.p), int(best.d), int(best.q)), int(best.P7)
    ar = M.fit_arima(r, order, P7)
    b = segment_b(r)
    e = ar.resid.loc[b.index]
    gtab, _ = M.fit_garch(e)
    lb = M.ljung_box(ar.resid[r.notna()])
    info = {"order": order, "P7": P7, "bic": float(ar.bic), "sigma": float(np.sqrt(ar.params["sigma2"])),
            "params": {k: float(x) for k, x in ar.params.items()},
            "pvalues": {k: float(x) for k, x in ar.pvalues.items()},
            "resid_ljungbox_min_p": float(lb.lb_pvalue.min()),
            "garch_best": gtab.iloc[0]["model"], "garch_persistence": float(gtab.iloc[0]["persistence"]),
            "garch_alpha": float(gtab.iloc[0]["alpha"]), "garch_alpha_p": float(gtab.iloc[0]["alpha_p"])}
    metrics, _ = M.backtest(r, order, P7, M.GARCH_SPECS["GARCH(1,1)-t"])
    return info, metrics


def var_fresh_shelf(rs: dict[str, pd.Series]) -> dict:
    Y = pd.DataFrame({"fresh": segment_b(rs["fresh"]), "shelf": segment_b(rs["shelf"])}).dropna()
    Y.index.freq = "D"
    sel = M.var_select(Y, maxlags=7)
    p = max(1, int(sel["aic"].iloc[0]))
    var = M.fit_var(Y, p)
    g = M.granger_table(var, ["fresh", "shelf"])
    corr = {lag: float(Y["fresh"].shift(lag).corr(Y["shelf"])) for lag in range(0, 8)}
    return {"nobs": len(Y), "window": [str(Y.index[0].date()), str(Y.index[-1].date())],
            "selected": {k: int(v) for k, v in sel.iloc[0].items()}, "p_used": p,
            "granger": g.to_dict("records"), "corr_fresh_lead_shelf": corr,
            "corr_contemp": float(Y.corr().iloc[0, 1])}


# ── 4. Figures ────────────────────────────────────────────────────────────────
def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name)
    plt.close(fig)


def end_label(ax, x, y, text, color):
    ax.annotate(text, (x, y), xytext=(4, 0), textcoords="offset points", va="center",
                fontsize=8.5, color=C["ink"],
                bbox=dict(boxstyle="round,pad=0.15", fc=C["surface"], ec=color, lw=1))


def plots(aggs, rs, mom, desc, micro, bts):
    FIG.mkdir(parents=True, exist_ok=True)
    order = ["shelf", "fresh", "fresh_strict", "all"]
    style = {"all": dict(lw=1.3, ls=(0, (1, 1.5))), "fresh_strict": dict(lw=1.3, ls="--")}

    # levels (masked on low-coverage days)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ends = {}
    for v in order:
        a = aggs[v]
        y = a["index_branch"].where(a["n_stores"] >= MIN_STORES)
        ax.plot(y.index, y, color=C[v], label=NAMES[v], **style.get(v, {}))
        last = y.dropna()
        ends[v] = (last.index[-1], last.iloc[-1])
    placed = []
    for v, (xe, ye) in sorted(ends.items(), key=lambda kv: -kv[1][1]):
        yl = ye if not placed or placed[-1] - ye >= 0.9 else placed[-1] - 0.9
        placed.append(yl)
        end_label(ax, xe, yl, f"{ye:.1f}", C[v])
    ax.set_title("Daily food price index by freshness (20 Feb 2026 = 100)")
    ax.set_ylabel("index")
    ax.legend(loc="upper left", ncols=2)
    ax.text(0.99, 0.02, "gaps: days with fewer than 3 stores", transform=ax.transAxes,
            ha="right", fontsize=8, color=C["ink2"])
    save(fig, "levels.png")

    # monthly m/m bars
    fig, ax = plt.subplots(figsize=(9, 4))
    vs = ["shelf", "fresh", "all"]
    mom = mom.copy()
    for v in vs:
        mom[v] = mom[v].where(mom[f"min_stores_{v}"] >= MIN_STORES)
    mom = mom.dropna(subset=vs, how="all")
    x = np.arange(len(mom))
    ax.set_axisbelow(True)
    wbar = 0.26
    for i, v in enumerate(vs):
        ax.bar(x + (i - 1) * wbar, mom[v], width=wbar - 0.03, color=C[v], label=NAMES[v])
    ax.axhline(0, color=C["ink2"], lw=0.8)
    ax.set_xticks(x, mom.index)
    ax.set_ylabel("m/m %")
    ax.set_title("Monthly inflation: fresh vs shelf-stable")
    for i, v in enumerate(vs):
        for xi, val in zip(x + (i - 1) * wbar, mom[v]):
            if pd.isna(val):
                ax.text(xi, 0.1, "n/a", ha="center", va="bottom", fontsize=7.5, color=C["ink2"])
            else:
                ax.text(xi, val, f"{val:.1f}", ha="center", va="bottom" if val >= 0 else "top",
                        fontsize=7.5, color=C["ink"])
    ax.legend(loc="upper right", ncols=3)
    ax.text(0.01, 0.02, "Jun–Aug left out (0–2 stores); n/a: fewer than 3 stores on some day of the month",
            transform=ax.transAxes, fontsize=8, color=C["ink2"])
    save(fig, "monthly_mom.png")

    # rolling volatility
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for v in ["shelf", "fresh"]:
        sd = rs[v].rolling(14, min_periods=10).std()
        ax.plot(sd.index, sd, color=C[v], label=NAMES[v])
    ax.set_title("Volatility: 14-day rolling SD of daily returns")
    ax.set_ylabel("SD, % per day")
    ax.legend(loc="upper left")
    save(fig, "rolling_sd.png")

    # ACF
    fig, ax = plt.subplots(figsize=(9, 3.6))
    lags = np.arange(1, 15)
    for i, v in enumerate(["shelf", "fresh"]):
        ax.bar(lags + (i - 0.5) * 0.38, desc[v]["acf_segB"], width=0.34, color=C[v], label=NAMES[v])
    band = max(desc["shelf"]["acf_band_segB"], desc["fresh"]["acf_band_segB"])
    ax.axhspan(-band, band, color=C["grid"], alpha=0.7, lw=0, zorder=0)
    ax.axhline(0, color=C["ink2"], lw=0.8)
    ax.set_xticks(lags)
    ax.set_xlabel("lag (days)")
    ax.set_title(f"Autocorrelation of daily returns (segment B, {desc['fresh']['segB'][0]} → {desc['fresh']['segB'][1]})")
    ax.legend(loc="upper right")
    ax.text(0.01, 0.03, "grey band: ±1.96/√n", transform=ax.transAxes, fontsize=8, color=C["ink2"])
    save(fig, "acf.png")

    # price-change frequency / size
    mi = micro.set_index("variant").loc[order]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.4))
    axs[0].xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    for ax, col, title, fmt in [(axs[0], "freq_change", "Share of products changing price per day", "{:.1%}"),
                                (axs[1], "mean_abs_change_pct", "Mean size of a price change (%)", "{:.1f}")]:
        vals = mi[col]
        ax.barh(range(len(vals)), vals, color=[C[v] for v in vals.index], height=0.6)
        ax.set_yticks(range(len(vals)), [NAMES[v] for v in vals.index])
        ax.invert_yaxis()
        ax.set_title(title, fontsize=10)
        for i, val in enumerate(vals):
            ax.text(val, i, " " + fmt.format(val), va="center", fontsize=8.5, color=C["ink"])
        ax.set_xlim(0, vals.max() * 1.25)
    save(fig, "price_changes.png")

    # backtest
    fig, ax = plt.subplots(figsize=(9, 3.6))
    hs = sorted(bts["fresh"].h.unique())
    x = np.arange(len(hs))
    for i, v in enumerate(["shelf", "fresh", "all"]):
        m = bts[v]
        y = [m[(m.h == h) & (m.model == "ARIMA")]["RMSE_vs_RW"].iloc[0] for h in hs]
        ax.bar(x + (i - 1) * 0.26, y, width=0.23, color=C[v], label=NAMES[v])
        for xi, yi in zip(x + (i - 1) * 0.26, y):
            ax.text(xi, yi, f"{yi:.2f}", ha="center", va="bottom", fontsize=8, color=C["ink"])
    ax.axhline(1, color=C["ink2"], lw=0.9, ls="--")
    ax.set_xticks(x, [f"{h} day" + ("s" if h > 1 else "") for h in hs])
    ax.set_ylabel("RMSE ÷ random-walk RMSE")
    ax.set_title("ARIMA backtest: error relative to a no-change forecast (below 1 = better)")
    ax.set_ylim(0, 1.5)
    ax.legend(loc="upper left", ncols=3)
    save(fig, "backtest.png")


def plot_weekday(weekly: dict) -> None:
    """Average daily return by weekday, fresh vs shelf-stable (the weekly discount cycle)."""
    FIG.mkdir(parents=True, exist_ok=True)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.set_axisbelow(True)
    x = np.arange(7)
    for i, v in enumerate(["shelf", "fresh"]):
        y = [weekly[v]["mean_by_weekday_pct"][d] for d in days]
        ax.bar(x + (i - 0.5) * 0.38, y, width=0.34, color=C[v], label=NAMES[v])
        for xi, yi in zip(x + (i - 0.5) * 0.38, y):
            if abs(yi) >= 0.2:
                ax.text(xi, yi, f"{yi:+.1f}", ha="center", va="bottom" if yi >= 0 else "top",
                        fontsize=8, color=C["ink"])
    ax.axhline(0, color=C["ink2"], lw=0.8)
    ax.set_xticks(x, ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
    ax.set_ylabel("average daily change, %")
    ax.set_title("Average price change by day of the week")
    ax.legend(loc="upper right")
    save(fig, "weekday.png")


# ── main ──────────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None):
    argv = sys.argv[1:] if argv is None else argv
    if "--no-build" in argv and (OUT / "product_labels.csv.gz").exists():
        lab = pd.read_csv(OUT / "product_labels.csv.gz", dtype={"sub": str, "code7": str, "code": str})
    else:
        lab = build_all()
    lab["strict"] = lab["strict"].astype(bool)

    aggs, rs = {}, {}
    for v in VARIANTS:
        aggs[v], rs[v] = load(v)
    micro = pd.read_csv(OUT / "price_change_frequency.csv")
    desc = {v: describe(rs[v]) for v in VARIANTS}
    mom = monthly(aggs)
    mom.to_csv(OUT / "monthly_mom.csv", float_format="%.3f")

    dv = B.division("01")
    shares = tuik_shares(lab, dv.sub_w)
    mom["recombined"] = shares["fresh"] * mom["fresh"] + shares["shelf"] * mom["shelf"]
    mom["fresh_contrib_pp"] = shares["fresh"] * mom["fresh"]
    mom["shelf_contrib_pp"] = shares["shelf"] * mom["shelf"]
    mom.to_csv(OUT / "monthly_mom.csv", float_format="%.3f")

    models, bts = {}, {}
    for v in VARIANTS:
        models[v], bts[v] = fit_models(rs[v])
        bts[v].insert(0, "variant", v)
        print(f"[{v}] ARIMA{models[v]['order']} P7={models[v]['P7']}")
    pd.concat(bts.values()).to_csv(OUT / "backtest_metrics.csv", index=False, float_format="%.4f")
    var = var_fresh_shelf(rs)
    weekly = {}
    for v in VARIANTS:
        re_ = aggs[v]["ret_equal"].iloc[1:].where(aggs[v]["n_stores"].iloc[1:] >= MIN_STORES)
        b = segment_b(rs[v])
        weekly[v] = {"acf7_equal_weight_segB": float(acf(re_.loc[b.index].dropna(), nlags=7)[7]),
                     "mean_by_weekday_pct": {d: float(x) for d, x in zip(
                         ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                         rs[v].groupby(rs[v].index.weekday).mean())}}
    sr = pd.read_csv(OUT / "fresh" / "returns_by_store.csv", index_col=0, parse_dates=True)
    sr = sr.loc[SEG_B_START:]
    weekly["fresh_by_store_acf7"] = {c: float(acf(sr[c].dropna(), nlags=7)[7])
                                     for c in sr if sr[c].notna().sum() > 60}

    l = lab[lab.cls.notna()].drop_duplicates("key")
    counts = {"products_labelled": int(len(l)), "fresh": int((l.cls == "fresh").sum()),
              "fresh_strict": int(l.strict.sum()), "shelf": int((l.cls == "shelf").sum()),
              "unlabelled_keys": int(lab.drop_duplicates("key").cls.isna().sum())}
    stores = {v: int(pd.read_csv(OUT / v / "returns_by_store.csv", index_col=0, nrows=1).shape[1])
              for v in VARIANTS}
    summary = {"counts": counts, "stores": stores, "tuik_weight_share": shares,
               "describe": {v: {k: x for k, x in d.items() if k != "acf_segB"} for v, d in desc.items()},
               "cum_change_pct": {v: float(aggs[v].index_branch.iloc[-1] - 100) for v in VARIANTS},
               "segment_change_pct": {v: seg_changes(aggs[v]) for v in VARIANTS},
               "period": [str(aggs["all"].index[0].date()), str(aggs["all"].index[-1].date())],
               "models": models, "var": var, "weekly": weekly}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    plots(aggs, rs, mom, desc, micro, bts)
    plot_weekday(weekly)

    pd.set_option("display.width", 200)
    print(json.dumps({k: summary[k] for k in ("counts", "stores", "tuik_weight_share", "cum_change_pct",
                                              "segment_change_pct")}, indent=1))
    print(pd.DataFrame(summary["describe"]).round(4).to_string())
    print(mom.round(2).to_string())
    print(micro.round(4).to_string())
    print(pd.concat(bts.values()).query("model in ['ARIMA','Historical mean','Random walk (no change)']")
          .round(3).to_string())
    print(json.dumps(var, indent=1, default=str))
    print(json.dumps(weekly, indent=1))


if __name__ == "__main__":
    main()
