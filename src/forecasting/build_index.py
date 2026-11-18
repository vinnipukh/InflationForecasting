"""
build_index.py — Daily food (COICOP 01) price index for forecasting.

Reads the upstream InflationResearchStudy read-only (src/upstream.py) and writes
only into reports/forecasting/.

Method (monthly-anchored, drift-free within the month)
------------------------------------------------------
1. Load every dated CSV in InflationItems/Datas/01_Food/<Store>/ (header variants
   mapped to product_name / price; ₺ / Turkish formats parsed by
   turkey_inflation._parse_price). Duplicate names within a store-day → median.
2. Bilateral relative between two dates of one store: products matched on the
   normalised name, ratios with |log r| > log(1.8) dropped (symmetric version of
   the repo's ±80 % outlier rule — the asymmetric rule keeps −50 % promos but
   drops the +100 % rebound and makes chained indices drift down), then the
   two-stage Jevons of store_weighted_prototype:
      J_c = exp(mean log r) in TÜİK 5-digit subclass c   (n >= N_MIN)
      R   = Σ_c W_c J_c / Σ_c W_c        if >= 40 % of SKUs are classified
      R   = Jevons over all matched SKUs  otherwise
3. Anchors: the first observed date of each month per store. Anchors are chained
   directly anchor→anchor (gap <= MAX_ANCHOR_GAP). Every other date t in month k
   is compared DIRECTLY with that month's anchor:
      log I_t = log I_{a_k} + log R(a_k, t)
   (daily chaining was tested and drifts −10…−40 % for promo-heavy chains).
4. The store's log-index is linearly interpolated across missing days (gaps up
   to MAX_GAP days; longer gaps → NaN) and differenced into daily log-returns.
5. Aggregate daily return = branch-count-weighted mean over stores observed that
   day (segment-preserving weights, store_weighted_prototype.market_weights);
   equal-weight version also stored. Level = 100·exp(cumsum), base 100 on day 1.
   The same is done per 4-digit COICOP group (subgroup series for VARIMA).
"""
from __future__ import annotations

import logging
import pickle
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src import upstream  # noqa: E402  (puts upstream Codes on sys.path)

OUT = Path("reports/forecasting")
OUT.mkdir(parents=True, exist_ok=True)
DATA = upstream.DATAS / "01_Food"
logging.basicConfig(level=logging.ERROR)

import turkey_inflation as ti  # noqa: E402
from src.store_weighted import prototype_store_weighted as proto  # noqa: E402

MAX_GAP = 45          # days of interpolation allowed between two observations
MAX_ANCHOR_GAP = 100  # days between consecutive monthly anchors (bridges Jun–Jul)
N_MIN = 3             # SKUs per subclass for a subclass Jevons
MIN_LINK_N = 30       # matched SKUs needed for a comparison to count
MIN_CLASSIFIED = proto.MIN_CLASSIFIED
LOG_OUTLIER = np.log(1 + ti._OUTLIER_THRESHOLD / 100.0)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")

NAME_COLS = ["product_name", "price_name", "name", "isim", "ad", "ürün adı", "product name"]
PRICE_COLS = ["price", "price (tl)", "fiyat", "product_price", "product cost"]
CODE_COLS = ["sub_category_number", "subcategory_number"]

SUB_W = {c: w for c, w in proto.SUBCLASS_W.items() if c[:2] == "01"}
GROUP_NAMES = {r.code: r.english_name for r in proto.tree.itertuples()
               if len(r.code) == 4 and r.code[:2] == "01"}


# ── Loading ───────────────────────────────────────────────────────────────────
def _pick(cols: dict[str, str], options: list[str]) -> str | None:
    for o in options:
        if o in cols:
            return cols[o]
    return None


def load_file(f: Path) -> pd.DataFrame | None:
    try:
        df = pd.read_csv(f, dtype=str, on_bad_lines="skip", encoding="utf-8-sig")
    except Exception:
        return None
    cols = {c.strip().lstrip("﻿").lower(): c for c in df.columns}
    nc, pc, cc = _pick(cols, NAME_COLS), _pick(cols, PRICE_COLS), _pick(cols, CODE_COLS)
    if nc is None or pc is None:
        return None
    out = pd.DataFrame({
        "key": df[nc].astype(str).map(ti._norm),
        "price": df[pc].map(ti._parse_price),
        "code": df[cc].astype(str).str.strip() if cc else None,
    })
    out = out[(out.key != "") & (out.key != "nan")].dropna(subset=["price"])
    return out if not out.empty else None


def load_all() -> dict[str, dict[str, pd.DataFrame]]:
    """store -> date -> DataFrame[key, price, code]  (cached in out/cache_prices.pkl)."""
    cache = OUT / "cache_prices.pkl"
    files = sorted(f for f in DATA.rglob("*.csv")
                   if DATE_RE.search(f.name)
                   and not any(p in ti._SKIP_SUBDIRS for p in f.relative_to(DATA).parts[1:-1]))
    sig = [(str(f), f.stat().st_size) for f in files]
    if cache.exists():
        with cache.open("rb") as fh:
            c = pickle.load(fh)
        if c["sig"] == sig:
            return c["data"]
    raw: dict[tuple[str, str], list[pd.DataFrame]] = {}
    for f in files:
        store = f.relative_to(DATA).parts[0]
        d = load_file(f)
        if d is not None:
            raw.setdefault((store, DATE_RE.search(f.name).group(1)), []).append(d)
    data: dict[str, dict[str, pd.DataFrame]] = {}
    for (store, date), parts in raw.items():
        g = pd.concat(parts).groupby("key").agg(price=("price", "median"), code=("code", "first"))
        data.setdefault(store, {})[date] = g
    with cache.open("wb") as fh:
        pickle.dump({"sig": sig, "data": data}, fh)
    return data


# ── Classification (once per unique name, cached) ─────────────────────────────
def subclass_map(data) -> dict[str, str | None]:
    cache = OUT / "cache_subclass.pkl"
    keys = sorted({k for s in data.values() for df in s.values() for k in df.index})
    known: dict[str, str | None] = {}
    if cache.exists():
        with cache.open("rb") as fh:
            known = pickle.load(fh)
    todo = [k for k in keys if k not in known]
    if todo:
        cls = proto.classify(pd.Series(todo), "01")
        known.update(dict(zip(todo, cls.where(cls.notna(), None))))
        with cache.open("wb") as fh:
            pickle.dump(known, fh)
    return known


# ── Bilateral relative ────────────────────────────────────────────────────────
def relative(p0: pd.DataFrame, p1: pd.DataFrame, smap: dict) -> dict | None:
    m = p1.join(p0[["price"]].rename(columns={"price": "p0"}), how="inner")
    lr = np.log(m["price"] / m["p0"])
    m = m.assign(lr=lr)[lr.abs() <= LOG_OUTLIER]
    if len(m) < MIN_LINK_N:
        return None
    code = m["code"].fillna("").astype(str).str.replace(r"\D", "", regex=True).str[:5]
    sub = code.where(code.isin(SUB_W))
    sub = sub.fillna(pd.Series(m.index.map(smap), index=m.index))
    m = m.assign(sub=sub)
    cls_share = m["sub"].notna().mean()
    agg = m.dropna(subset=["sub"]).groupby("sub")["lr"].agg(["mean", "size"])
    agg = agg[agg["size"] >= N_MIN]
    W = agg.index.map(SUB_W).to_numpy(dtype=float)
    if cls_share >= MIN_CLASSIFIED and len(agg):
        logR, method = float(np.log((W * np.exp(agg["mean"])).sum() / W.sum())), "subclass"
    else:
        logR, method = float(m["lr"].mean()), "jevons_all"
    groups = {}
    for g, gs in agg.groupby(agg.index.str[:4]):
        w = gs.index.map(SUB_W).to_numpy(dtype=float)
        groups[g] = float(np.log((w * np.exp(gs["mean"])).sum() / w.sum()))
    return {"logR": logR, "n": len(m), "classified": cls_share, "method": method, "groups": groups}


# ── Store log-index ───────────────────────────────────────────────────────────
def store_levels(by_date: dict[str, pd.DataFrame], smap: dict):
    """Log-levels at observed dates as {date: (segment, value)}, same per 4-digit group,
    plus the comparison rows. A failed/too-long anchor link starts a new segment."""
    dates = sorted(by_date)
    anchors: dict[str, str] = {}
    for d in dates:
        anchors.setdefault(d[:7], d)
    level, glevel, rows = {}, {}, []
    seg, A = 0, 0.0
    GA: dict[str, tuple[int, float]] = {}   # group -> (segment, log level at current anchor)
    gseg: dict[str, int] = {}
    prev_a = None

    def row(kind, d0, d1, res):
        rows.append({"kind": kind, "d0": d0, "d1": d1,
                     "gap": (pd.Timestamp(d1) - pd.Timestamp(d0)).days, "n_matched": res["n"],
                     "classified_share": res["classified"], "method": res["method"],
                     "pct_change": np.expm1(res["logR"]) * 100})

    for month in sorted(anchors):
        a = anchors[month]
        if prev_a is not None:
            gap = (pd.Timestamp(a) - pd.Timestamp(prev_a)).days
            res = relative(by_date[prev_a], by_date[a], smap) if gap <= MAX_ANCHOR_GAP else None
            if res is None:
                seg, A, GA = seg + 1, 0.0, {}
            else:
                A += res["logR"]
                row("anchor", prev_a, a, res)
                newGA = {}
                for g, v in res["groups"].items():
                    if g in GA:
                        newGA[g] = (GA[g][0], GA[g][1] + v)
                    else:  # group not continuous → new group segment
                        gseg[g] = gseg.get(g, 0) + 1
                        newGA[g] = (gseg[g], v)
                GA = newGA
        prev_a = a
        level[a] = (seg, A)
        for d in [x for x in dates if x[:7] == month and x != a]:
            res = relative(by_date[a], by_date[d], smap)
            if res is None:
                continue
            level[d] = (seg, A + res["logR"])
            row("within", a, d, res)
            for g, v in res["groups"].items():
                if g not in GA:
                    gseg[g] = gseg.get(g, 0) + 1
                    GA[g] = (gseg[g], 0.0)
                gs, gv = GA[g]
                glevel.setdefault(g, {})[a] = (gs, gv)
                glevel[g][d] = (gs, gv + v)
        for g, (gs, gv) in GA.items():
            glevel.setdefault(g, {})[a] = (gs, gv)
    return level, glevel, rows


def to_daily_returns(level: dict[str, tuple[int, float]], days: pd.DatetimeIndex) -> pd.Series:
    """Interpolate the log level within segments (gaps <= MAX_GAP) and difference it."""
    out = pd.Series(np.nan, index=days)
    if len(level) < 2:
        return out
    s = pd.DataFrame([(pd.Timestamp(d), sg, v) for d, (sg, v) in sorted(level.items())],
                     columns=["date", "seg", "v"])
    for _, g in s.groupby("seg"):
        g = g.sort_values("date")
        for (d0, v0), (d1, v1) in zip(g[["date", "v"]].values[:-1], g[["date", "v"]].values[1:]):
            gap = (d1 - d0).days
            if gap > MAX_GAP:
                continue
            span = pd.date_range(d0 + pd.Timedelta(days=1), d1)
            out[span] = (v1 - v0) / gap
    return out


def weighted(df: pd.DataFrame, basis: str) -> pd.Series:
    out = pd.Series(np.nan, index=df.index)
    for t, row in df.iterrows():
        r = row.dropna()
        if r.empty:
            continue
        w = proto.market_weights("01", list(r.index), basis)
        out[t] = float((w * r[w.index]).sum())
    return out


def build() -> dict[str, pd.DataFrame]:
    data = load_all()
    smap = subclass_map(data)
    all_dates = sorted({d for s in data.values() for d in s})
    days = pd.date_range(all_dates[0], all_dates[-1], freq="D")
    store_ret = pd.DataFrame(index=days, dtype=float)
    group_ret: dict[str, pd.DataFrame] = {}
    links = []
    for store, by_date in sorted(data.items()):
        level, glevel, rows = store_levels(by_date, smap)
        links += [{"store": store, **r} for r in rows]
        r = to_daily_returns(level, days)
        if r.notna().any():
            store_ret[store] = r
        for g, lv in glevel.items():
            gr = to_daily_returns(lv, days)
            if gr.notna().sum() > 0:
                group_ret.setdefault(g, pd.DataFrame(index=days, dtype=float))[store] = gr

    agg = pd.DataFrame(index=days)
    agg.index.name = "date"
    agg["n_stores"] = store_ret.notna().sum(axis=1)
    for b in ("branch", "equal"):
        r = weighted(store_ret, b)
        agg[f"ret_{b}"] = r * 100  # % log-return
        agg[f"index_{b}"] = 100 * np.exp(r.fillna(0).cumsum())
    store_ret.index.name = "date"
    store_idx = (100 * np.exp(store_ret.fillna(0).cumsum())).where(store_ret.notna().cumsum() > 0)
    grp = pd.DataFrame({g: weighted(df, "branch") * 100 for g, df in sorted(group_ret.items())})
    grp.index.name = "date"
    grp_n = pd.DataFrame({g: df.notna().sum(axis=1) for g, df in sorted(group_ret.items())})
    return {"agg": agg, "store_ret": store_ret * 100, "store_idx": store_idx,
            "group_ret": grp, "group_n": grp_n,
            "links": pd.DataFrame(links)}


def main():
    res = build()
    res["agg"].to_csv(OUT / "food_index_daily.csv", float_format="%.6f")
    res["store_ret"].to_csv(OUT / "food_returns_by_store.csv", float_format="%.6f")
    res["store_idx"].to_csv(OUT / "food_index_by_store.csv", float_format="%.4f")
    res["group_ret"].to_csv(OUT / "food_returns_by_subgroup.csv", float_format="%.6f")
    res["group_n"].to_csv(OUT / "food_subgroup_store_counts.csv")
    res["links"].to_csv(OUT / "links.csv", index=False, float_format="%.4f")
    a = res["agg"]
    print(f"days {a.index[0].date()} → {a.index[-1].date()} ({len(a)}), comparisons {len(res['links'])}")
    print(f"days with 0 stores: {(a.n_stores == 0).sum()}, with >=3 stores: {(a.n_stores >= 3).sum()}")
    print(f"index_branch final {a.index_branch.iloc[-1]:.2f}, index_equal final {a.index_equal.iloc[-1]:.2f}")
    m = a[["index_branch", "index_equal"]].resample("MS").first()
    m["mom_branch_%"] = m.index_branch.pct_change() * 100
    print(m.round(2).to_string())
    si = res["store_idx"].ffill().iloc[-1].sort_values()
    print("store final index:\n", si.round(1).to_string())


if __name__ == "__main__":
    main()
