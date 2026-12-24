"""
build_index.py — Daily price index per COICOP division (food = 01 is the forecasting target).

Reads the upstream InflationResearchStudy read-only (src/upstream.py). Food (01) writes to
reports/forecasting/food_*.csv as before; every other division writes to reports/index/<dd>/.

    uv run python -m src.forecasting.build_index                 # food only (as before)
    uv run python -m src.forecasting.build_index --division 03   # one division
    uv run python -m src.forecasting.build_index --division all  # every division folder

Method (monthly-anchored, drift-free within the month)
------------------------------------------------------
1. Load every dated CSV under InflationItems/Datas/<dd>_<Name>/ (header variants
   mapped to product_name / price; ₺ / Turkish formats parsed by
   turkey_inflation._parse_price). Duplicate names within a store-day → median.
   A "store" is the folder path holding the files, minus container folders
   (ProductData, Archive, Datas): 01_Food/A101 → A101,
   05_Furnishings/HomeGoods/Karaca → HomeGoods/Karaca, 03_Clothing/Bershka/ProductData → Bershka.
2. Bilateral relative between two dates of one store: products matched on the
   normalised name, ratios with |log r| > log(1.8) dropped (symmetric version of
   the repo's ±80 % outlier rule — the asymmetric rule keeps −50 % promos but
   drops the +100 % rebound and makes chained indices drift down), then the
   two-stage Jevons of store_weighted_prototype:
      J_c = exp(mean log r) in TÜİK subclass c (5-digit; 4-digit for clothing, n >= N_MIN)
      R   = Σ_c W_c J_c / Σ_c W_c        if >= 40 % of SKUs are classified
      R   = Jevons over all matched SKUs  otherwise
3. Anchors: the first observed date of each month per store. Anchors are chained
   directly anchor→anchor (gap <= MAX_ANCHOR_GAP). If that link fails (too far apart or
   too few matched SKUs), the store's last linked date before the anchor is linked to it
   instead ("bridge", e.g. 1 Jun → 11 Aug across the scraping gap); only if that fails too
   does the store start a new segment. Every other date t in month k
   is compared DIRECTLY with that month's anchor:
      log I_t = log I_{a_k} + log R(a_k, t)
   (daily chaining was tested and drifts −10…−40 % for promo-heavy chains).
   Clothing (UNMATCHED) uses relative_unmatched instead: geometric mean of all listed prices per
   7-digit product cell, so new-season items count at their real price (see that function).
4. The store's log-index is linearly interpolated across missing days (gaps up
   to MAX_GAP days; longer gaps → NaN) and differenced into daily log-returns.
   Longer gaps inside a segment are left NaN here; src/forecasting/impute.py fills them.
5. Aggregate daily return = branch-count-weighted mean over stores observed that
   day (segment-preserving weights, store_weighted_prototype.market_weights; stores are
   looked up by their last folder name); equal-weight version also stored.
   Level = 100·exp(cumsum), base 100 on day 1.
   The same is done per 4-digit COICOP group (subgroup series for VARIMA).
"""
from __future__ import annotations

import logging
import pickle
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from src import upstream  # noqa: E402  (puts upstream Codes on sys.path)

logging.basicConfig(level=logging.ERROR)

import turkey_inflation as ti  # noqa: E402
from src.store_weighted import prototype_store_weighted as proto  # noqa: E402

MAX_GAP = 45          # days of interpolation allowed between two observations
MAX_ANCHOR_GAP = 100  # days between consecutive monthly anchors (bridges Jun–Jul)
N_MIN = 3             # SKUs per subclass for a subclass Jevons
MIN_LINK_N = {"01": 30}   # matched SKUs needed for a comparison to count
MIN_LINK_N_DEFAULT = 10   # non-food stores often list few items (tariffs, fees, tuition)
MIN_CLASSIFIED = proto.MIN_CLASSIFIED
LOG_OUTLIER = np.log(1 + ti._OUTLIER_THRESHOLD / 100.0)
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
CONTAINERS = {"productdata", "archive", "datas"}   # folders that hold a store's files, not stores

NAME_COLS = ["product_name", "price_name", "name", "isim", "ad", "ürün adı", "product name"]
PRICE_COLS = ["price", "price (tl)", "fiyat", "product_price", "product cost"]
CODE_COLS = ["sub_category_number", "subcategory_number"]

DIVISIONS = {p.name[:2]: p.name for p in sorted(upstream.DATAS.iterdir())
             if p.is_dir() and re.match(r"^\d\d_", p.name)}


@dataclass
class Div:
    """Everything that differs between divisions."""
    code: str
    data: Path
    out: Path
    prefix: str                     # output file prefix ("food_" keeps the old food names)
    level: int                      # subclass code length used for weights (5, or 4 for clothing)
    min_link: int
    sub_w: dict = field(default_factory=dict)
    group_names: dict = field(default_factory=dict)


def division(code: str) -> Div:
    code = code.zfill(2)
    if code not in DIVISIONS:
        raise ValueError(f"no data folder for division {code}; have {sorted(DIVISIONS)}")
    out, prefix = (Path("reports/forecasting"), "food_") if code == "01" else (Path("reports/index") / code, "")
    out.mkdir(parents=True, exist_ok=True)
    return Div(code=code, data=upstream.DATAS / DIVISIONS[code], out=out, prefix=prefix,
               level=proto.level(code), min_link=MIN_LINK_N.get(code, MIN_LINK_N_DEFAULT),
               sub_w={c: w for c, w in proto.SUBCLASS_W.items() if c[:2] == code},
               group_names={r.code: r.english_name for r in proto.tree.itertuples()
                            if len(r.code) == 4 and r.code[:2] == code})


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


def store_of(rel: Path) -> str | None:
    """Store id for a file path relative to the division folder; None if the file is skipped."""
    dirs = rel.parts[:-1]
    if not dirs or any(p in ti._SKIP_SUBDIRS for p in dirs[1:]):
        return None
    kept = [p for p in dirs if p.lower() not in CONTAINERS]
    return "/".join(kept) if kept else None


def weight_name(store: str) -> str:
    """Name used in the weights CSVs (store_dir): the last folder of the store id."""
    return store.rsplit("/", 1)[-1]


def load_all(dv: Div) -> dict[str, dict[str, pd.DataFrame]]:
    """store -> date -> DataFrame[key, price, code]  (cached in <out>/cache_prices.pkl)."""
    cache = dv.out / "cache_prices.pkl"
    files = sorted(f for f in dv.data.rglob("*.csv")
                   if DATE_RE.search(f.name) and store_of(f.relative_to(dv.data)) is not None)
    sig = [(str(f), f.stat().st_size) for f in files]
    if cache.exists():
        with cache.open("rb") as fh:
            c = pickle.load(fh)
        if c["sig"] == sig:
            return c["data"]
    raw: dict[tuple[str, str], list[pd.DataFrame]] = {}
    for f in files:
        store = store_of(f.relative_to(dv.data))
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
def subclass_map(data, dv: Div) -> dict[str, str | None]:
    cache = dv.out / "cache_subclass.pkl"
    keys = sorted({k for s in data.values() for df in s.values() for k in df.index})
    known: dict[str, str | None] = {}
    if cache.exists():
        with cache.open("rb") as fh:
            known = pickle.load(fh)
    todo = [k for k in keys if k not in known]
    if todo:
        cls = proto.classify(pd.Series(todo), dv.code)
        known.update(dict(zip(todo, cls.where(cls.notna(), None))))
        with cache.open("wb") as fh:
            pickle.dump(known, fh)
    return known


# ── Bilateral relative ────────────────────────────────────────────────────────
def relative(p0: pd.DataFrame, p1: pd.DataFrame, smap: dict, dv: Div) -> dict | None:
    m = p1.join(p0[["price"]].rename(columns={"price": "p0"}), how="inner")
    lr = np.log(m["price"] / m["p0"])
    m = m.assign(lr=lr)[lr.abs() <= LOG_OUTLIER]
    if len(m) < dv.min_link:
        return None
    code = m["code"].fillna("").astype(str).str.replace(r"\D", "", regex=True)
    # restore a dropped leading zero ("732101" in 07 → "0732101"); "011621" in 01 is already fine
    lost = ~code.str.startswith(dv.code) & ("0" + code).str.startswith(dv.code)
    code = code.where(~lost, "0" + code).str[:dv.level]
    sub = code.where(code.isin(dv.sub_w))
    sub = sub.fillna(pd.Series(m.index.map(smap), index=m.index))
    m = m.assign(sub=sub)
    cls_share = m["sub"].notna().mean()
    agg = m.dropna(subset=["sub"]).groupby("sub")["lr"].agg(["mean", "size"])
    agg = agg[agg["size"] >= N_MIN]
    W = agg.index.map(dv.sub_w).to_numpy(dtype=float)
    if cls_share >= MIN_CLASSIFIED and len(agg):
        logR, method = float(np.log((W * np.exp(agg["mean"])).sum() / W.sum())), "subclass"
    else:
        logR, method = float(m["lr"].mean()), "jevons_all"
    groups = {}
    for g, gs in agg.groupby(agg.index.str[:4]):
        w = gs.index.map(dv.sub_w).to_numpy(dtype=float)
        groups[g] = float(np.log((w * np.exp(gs["mean"])).sum() / w.sum()))
    return {"logR": logR, "n": len(m), "classified": cls_share, "method": method, "groups": groups}


UNMATCHED = {"03"}   # divisions with seasonal product churn → unmatched geometric-mean relative
CELL_DIGITS, CELL_MIN = 7, 5


def _codes(df: pd.DataFrame, dv: Div) -> pd.Series:
    c = df["code"].fillna("").astype(str).str.replace(r"\D", "", regex=True)
    c = c.where(c.str.startswith(dv.code), "0" + c)
    return c.where(c.str.startswith(dv.code) & (c.str.len() >= CELL_DIGITS))


def relative_unmatched(p0: pd.DataFrame, p1: pd.DataFrame, dv: Div) -> dict | None:
    """Clothing: matched models only follow items into their markdowns, while new-season items
    enter at full price and are never compared (the matched index fell ~36 % Mar→Nov 2026 while
    TÜİK rose ~28 %). Instead compare the geometric mean of ALL listed prices in each 7-digit
    product cell (cells with >= CELL_MIN items on both dates, |log change| <= log 1.8), average
    the cells within each TÜİK 4-digit subclass and weight the subclasses as usual."""
    cells = []
    for p in (p0, p1):
        d = p.assign(c=_codes(p, dv), lp=np.log(p["price"])).dropna(subset=["c"])
        cells.append(d.groupby("c")["lp"].agg(["mean", "size"]))
    j = cells[0].join(cells[1], lsuffix="0", rsuffix="1", how="inner")
    j = j[(j["size0"] >= CELL_MIN) & (j["size1"] >= CELL_MIN)]
    j = j.assign(lr=j["mean1"] - j["mean0"], g=j.index.str[:dv.level])
    j = j[(j["lr"].abs() <= LOG_OUTLIER) & j["g"].isin(dv.sub_w)]
    if j.empty or j[["size0", "size1"]].min(axis=1).sum() < dv.min_link:
        return None
    g = j.groupby("g")["lr"].mean()
    W = g.index.map(dv.sub_w).to_numpy(dtype=float)
    return {"logR": float(np.log((W * np.exp(g)).sum() / W.sum())),
            "n": int(j[["size0", "size1"]].min(axis=1).sum()), "classified": 1.0,
            "method": "unmatched_gm", "groups": {k: float(v) for k, v in g.items()}}


def relative_any(p0: pd.DataFrame, p1: pd.DataFrame, smap: dict, dv: Div) -> dict | None:
    if dv.code in UNMATCHED:
        res = relative_unmatched(p0, p1, dv)
        if res is not None:
            return res
    return relative(p0, p1, smap, dv)


# ── Store log-index ───────────────────────────────────────────────────────────
def store_levels(by_date: dict[str, pd.DataFrame], smap: dict, dv: Div):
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
            res = relative_any(by_date[prev_a], by_date[a], smap, dv) if gap <= MAX_ANCHOR_GAP else None
            base, gbase, kind = A, {g: v for g, v in GA.items()}, "anchor"
            if res is None:
                # bridge: the last linked date before the gap → this anchor (e.g. 1 Jun → 11 Aug
                # when the May anchor is too far from the August one)
                last = max((d for d in level if d < a and level[d][0] == seg), default=None)
                if last is not None and last != prev_a \
                        and (pd.Timestamp(a) - pd.Timestamp(last)).days <= MAX_ANCHOR_GAP:
                    res = relative_any(by_date[last], by_date[a], smap, dv)
                    if res is not None:
                        base, kind = level[last][1], "bridge"
                        gbase = {g: glevel[g][last] for g in glevel if last in glevel[g]
                                 and glevel[g][last][0] == GA.get(g, (None,))[0]}
                        row("bridge", last, a, res)
            if res is None:
                seg, A, GA = seg + 1, 0.0, {}
            else:
                A = base + res["logR"]
                if kind == "anchor":
                    row("anchor", prev_a, a, res)
                newGA = {}
                for g, v in res["groups"].items():
                    if g in gbase:
                        newGA[g] = (gbase[g][0], gbase[g][1] + v)
                    else:  # group not continuous → new group segment
                        gseg[g] = gseg.get(g, 0) + 1
                        newGA[g] = (gseg[g], v)
                GA = newGA
        prev_a = a
        level[a] = (seg, A)
        for d in [x for x in dates if x[:7] == month and x != a]:
            res = relative_any(by_date[a], by_date[d], smap, dv)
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


def store_weights(code: str, present: list[str], basis: str) -> pd.Series:
    """market_weights keyed by store id (weights CSVs use the last folder name)."""
    names = [weight_name(s) for s in present]
    if len(set(names)) < len(names):   # two stores share a folder name → look up by full id
        names = list(present)
    w = proto.market_weights(code, names, basis)
    return pd.Series(w[names].to_numpy(), index=present)


def weighted(df: pd.DataFrame, basis: str, code: str = "01") -> pd.Series:
    out = pd.Series(np.nan, index=df.index)
    for t, row in df.iterrows():
        r = row.dropna()
        if r.empty:
            continue
        w = store_weights(code, list(r.index), basis)
        out[t] = float((w * r[w.index]).sum())
    return out


def aggregate(store_ret: pd.DataFrame, code: str) -> pd.DataFrame:
    """Daily aggregate (n_stores, ret_*, index_*) from per-store log-returns (not in %)."""
    agg = pd.DataFrame(index=store_ret.index)
    agg.index.name = "date"
    agg["n_stores"] = store_ret.notna().sum(axis=1)
    for b in ("branch", "equal"):
        r = weighted(store_ret, b, code)
        agg[f"ret_{b}"] = r * 100  # % log-return
        agg[f"index_{b}"] = 100 * np.exp(r.fillna(0).cumsum())
    return agg


def build(dv: Div | None = None, data: dict | None = None, smap: dict | None = None) -> dict[str, pd.DataFrame]:
    """Index from the division's data, or from `data` (store -> date -> DataFrame) if given,
    e.g. a subset of products (src/forecasting/freshness.py)."""
    dv = dv or division("01")
    data = load_all(dv) if data is None else data
    smap = subclass_map(data, dv) if smap is None else smap
    all_dates = sorted({d for s in data.values() for d in s})
    days = pd.date_range(all_dates[0], all_dates[-1], freq="D")
    store_ret = pd.DataFrame(index=days, dtype=float)
    group_ret: dict[str, pd.DataFrame] = {}
    links, lv_rows = [], []
    for store, by_date in sorted(data.items()):
        level, glevel, rows = store_levels(by_date, smap, dv)
        links += [{"store": store, **r} for r in rows]
        lv_rows += [{"store": store, "date": d, "seg": sg, "log_level": v} for d, (sg, v) in sorted(level.items())]
        r = to_daily_returns(level, days)
        if r.notna().any():
            store_ret[store] = r
        for g, lv in glevel.items():
            gr = to_daily_returns(lv, days)
            if gr.notna().sum() > 0:
                group_ret.setdefault(g, pd.DataFrame(index=days, dtype=float))[store] = gr

    agg = aggregate(store_ret, dv.code)
    store_ret.index.name = "date"
    store_idx = (100 * np.exp(store_ret.fillna(0).cumsum())).where(store_ret.notna().cumsum() > 0)
    grp = pd.DataFrame({g: weighted(df, "branch", dv.code) * 100 for g, df in sorted(group_ret.items())},
                       index=days)
    grp.index.name = "date"
    grp_n = pd.DataFrame({g: df.notna().sum(axis=1) for g, df in sorted(group_ret.items())}, index=days)
    return {"agg": agg, "store_ret": store_ret * 100, "store_idx": store_idx,
            "group_ret": grp, "group_n": grp_n,
            "links": pd.DataFrame(links), "levels": pd.DataFrame(lv_rows)}


def write(res: dict, dv: Div) -> None:
    p, o = dv.prefix, dv.out
    res["agg"].to_csv(o / f"{p}index_daily.csv", float_format="%.6f")
    res["store_ret"].to_csv(o / f"{p}returns_by_store.csv", float_format="%.6f")
    res["store_idx"].to_csv(o / f"{p}index_by_store.csv", float_format="%.4f")
    res["group_ret"].to_csv(o / f"{p}returns_by_subgroup.csv", float_format="%.6f")
    res["group_n"].to_csv(o / f"{p}subgroup_store_counts.csv")
    res["links"].to_csv(o / "links.csv", index=False, float_format="%.4f")
    res["levels"].to_csv(o / f"{p}store_levels.csv", index=False, float_format="%.6f")


def report(res: dict, dv: Div) -> None:
    a = res["agg"]
    print(f"[{dv.code} {DIVISIONS[dv.code]}] days {a.index[0].date()} → {a.index[-1].date()} ({len(a)}), "
          f"stores {res['store_ret'].shape[1]}, comparisons {len(res['links'])}")
    print(f"days with 0 stores: {(a.n_stores == 0).sum()}, with >=3 stores: {(a.n_stores >= 3).sum()}")
    print(f"index_branch final {a.index_branch.iloc[-1]:.2f}, index_equal final {a.index_equal.iloc[-1]:.2f}")
    m = a[["index_branch", "index_equal"]].resample("MS").first()
    m["mom_branch_%"] = m.index_branch.pct_change() * 100
    print(m.round(2).to_string())
    si = res["store_idx"].ffill().iloc[-1].sort_values()
    print("store final index:\n", si.round(1).to_string())


def main(argv: list[str] | None = None):
    argv = sys.argv[1:] if argv is None else argv
    arg = argv[argv.index("--division") + 1] if "--division" in argv else "01"
    codes = sorted(DIVISIONS) if arg == "all" else [c.strip().zfill(2) for c in arg.split(",")]
    for code in codes:
        dv = division(code)
        res = build(dv)
        if res["store_ret"].empty:
            print(f"[{code} {DIVISIONS[code]}] no store has two linkable dates; nothing written")
            continue
        write(res, dv)
        report(res, dv)


if __name__ == "__main__":
    main()
