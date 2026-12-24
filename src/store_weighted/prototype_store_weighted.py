"""
Prototype: two-stage store-weighted inflation on the ASYU paper windows.

Reads the upstream InflationResearchStudy read-only (see src/upstream.py): uses
turkey_inflation._load_all_stores (current loader, unchanged). Writes into reports/store_weighted/.

    uv run python -m src.store_weighted.prototype_store_weighted

Stage 1  R_{m,c} = Jevons of matched price ratios of store m in TÜİK subclass c (n >= N_MIN)
         pi_m    = sum_c W_c R_{m,c} / sum_c W_c - 1     (over the store's subclasses)
Stage 2  Pi_d    = sum_c W_c sum_m w~_{m|c} R_{m,c} / sum_c W_c - 1   (subclass level)
         fallback when a division classifies < MIN_CLASSIFIED of matched SKUs:
         Pi_d    = sum_m w_m J_m - 1,  J_m = Jevons over all of store m's matched SKUs
Stage 3  aggregate = sum_d W_d Pi_d / sum_d W_d   over observed divisions, rent excluded.
"""
import logging
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src import upstream  # noqa: E402  (puts upstream Codes on sys.path)

HERE = Path(__file__).resolve().parent   # weights_food.csv / weights_nonfood.csv
OUT = Path("reports/store_weighted")
CODES = upstream.CODES
logging.basicConfig(level=logging.ERROR)

import turkey_inflation as ti  # noqa: E402
from tuik_config import TUIK_WEIGHTS  # noqa: E402

WINDOWS = {
    "March": ("2026-03-01", "2026-04-01"),
    "April": ("2026-04-01", "2026-05-01"),
    "May":   ("2026-05-01", "2026-06-01"),
}
N_MIN = 3
MIN_CLASSIFIED = 0.40
OUTLIER = ti._OUTLIER_THRESHOLD / 100.0
REFERENCE = {  # paper Table III
    "March": {"TUIK": 1.94, "ENAG": 4.10, "ITO": 2.97},
    "April": {"TUIK": 4.18, "ENAG": 5.07, "ITO": 3.74},
    "May":   {"TUIK": 1.71, "ENAG": 2.16, "ITO": 1.53},
}

# ── TÜİK tree ─────────────────────────────────────────────────────────────────
tree = pd.read_csv(CODES / "product-to-ctagory" / "tuik_cpi_categories_comma.csv",
                   dtype=str, encoding="utf-8-sig")
tree["w"] = pd.to_numeric(tree["weight"].str.replace(",", "."), errors="coerce")
# Aggregation level per division. Clothing names rarely carry gender (Koton/Mudo/Vakko/
# Bershka: 0-2%), but TÜİK's 5-digit clothing subclasses are split by gender, so clothing
# is aggregated at the 4-digit group (garments / accessories / footwear).
AGG_LEVEL = {"03": 4}


def level(div: str) -> int:
    return AGG_LEVEL.get(div, 5)


SUBCLASS_W = {r.code: r.w for r in tree.itertuples()
              if len(r.code) == level(r.code[:2]) and r.w > 0}
LEAVES = tree[tree["code"].str.len() == 7][["code", "turkish_name"]]

# ── Classifier ────────────────────────────────────────────────────────────────
_STOP = {"diger", "urun", "urunu", "urunleri", "malzemeleri", "malzemesi", "icin", "ucreti",
         "hizmetleri", "hizmeti", "takimi", "eti", "vb", "vb.", "ve", "ile", "satilan",
         "yerlerde", "dahil", "turu", "turleri", "cesitleri"}
# Gender/age qualifiers are dropped in divisions aggregated above the gender split.
_QUALIFIERS = {"erkek", "kadin", "kiz", "cocuk", "bebek"}
# Common garment words missing from TÜİK leaf names: (target code, words).
_EXTRA = [
    ("0312", ["jean", "kot", "bluz", "yelek", "sort", "bermuda", "atlet", "blazer", "trenckot",
              "hoodie", "kapri", "jogger", "boxer", "sutyen", "kulot", "body", "triko", "crop",
              "polo", "t-shirt", "tshirt", "tunik", "kimono", "palto", "parka", "pardesu",
              "sweat", "esofman", "takim"]),
    ("0313", ["sal", "kravat", "sapka", "bere", "eldiven", "atki", "fular", "papyon"]),
    ("0321", ["sneaker", "cizme", "sandalet", "loafer", "babet", "terlik", "makosen", "espadril",
              "ayakkabi", "bot"]),
]


def _token_regex(t: str) -> re.Pattern:
    # Light stemming: long tokens drop their last 2 chars so suffixed forms match
    # (ayakkabisi -> ayakkabi, tulumu -> tulu*). Prefix match for >= 4 chars, whole word otherwise.
    stem = t[:-2] if len(t) >= 6 else t
    return re.compile(rf"\b{re.escape(stem)}" if len(stem) >= 4 else rf"\b{re.escape(stem)}\b")


def _leaf_patterns() -> list[tuple[str, list[re.Pattern], int]]:
    """Each leaf name part -> list of token regexes that must ALL match."""
    pats = []
    for code, name in LEAVES.itertuples(index=False):
        div = code[:2]
        name = re.sub(r"\(.*?\)", " ", name)
        for part in re.split(r",|/| ve ", name):
            toks = [t for t in re.findall(r"[a-z0-9]+", ti._norm(part)) if t not in _STOP and len(t) >= 2]
            if div in AGG_LEVEL:
                toks = [t for t in toks if t not in _QUALIFIERS]
            if not toks:
                continue
            pats.append((code[:level(div)], [_token_regex(t) for t in toks], sum(len(t) for t in toks)))
    for target, words in _EXTRA:
        for wd in words:
            pats.append((target, [_token_regex(wd)], len(wd)))
    pats.sort(key=lambda p: -p[2])  # most specific first
    return pats


LEAF_PATS = _leaf_patterns()
_map = pd.read_csv(CODES / "product-to-ctagory" / "product-category-map.csv", dtype=str)
_map["k"] = _map["collected_string"].map(ti._norm)
_map = _map.dropna(subset=["matched_category_code"]).drop_duplicates("k")
EXACT_MAP = dict(zip(_map["k"], _map["matched_category_code"]))


def classify(names: pd.Series, division: str) -> pd.Series:
    """canonical_key -> subclass at the division's aggregation level (only inside `division`), else None."""
    uniq = pd.Series(names.unique())
    out = uniq.map(lambda k: EXACT_MAP.get(k)).where(lambda s: s.str[:2] == division).str[:level(division)]
    via = pd.Series("exact", index=uniq.index).where(out.notna())
    todo = out.isna()
    for sub, regs, _ in LEAF_PATS:
        if sub[:2] != division or sub not in SUBCLASS_W or not todo.any():
            continue
        hit = todo.copy()
        for rg in regs:
            hit &= uniq.str.contains(rg)
        out[hit] = sub
        via[hit] = "leaf"
        todo &= ~hit
    m = dict(zip(uniq, out))
    return names.map(m)


# ── Weights ───────────────────────────────────────────────────────────────────
def load_weights() -> pd.DataFrame:
    food = pd.read_csv(HERE / "weights_food.csv", dtype={"division": str})
    frames = [food]
    nf = HERE / "weights_nonfood.csv"
    if nf.exists():
        frames.append(pd.read_csv(nf, dtype={"division": str}))
    w = pd.concat(frames, ignore_index=True)
    w["division"] = w["division"].str.zfill(2)
    w["branch_count"] = pd.to_numeric(w["branch_count"], errors="coerce")
    w["imputed"] = w["branch_count"].isna() | (w["branch_count"] <= 0)
    # impute: segment median of known counts, else division median, else 1
    for idx, r in w[w["imputed"]].iterrows():
        known = w[(w.division == r.division) & ~w.imputed]
        seg = known[known.segment == r.segment]["branch_count"]
        val = seg.median() if not seg.empty else known["branch_count"].min() if not known.empty else 1.0
        w.loc[idx, "branch_count"] = val
    return w


WEIGHTS = load_weights()


def market_weights(division: str, present: list[str], basis: str) -> pd.Series:
    """Segment-preserving renormalisation over stores present in the window."""
    if basis == "equal" or not present:
        return pd.Series(1.0 / len(present), index=present) if present else pd.Series(dtype=float)
    w = WEIGHTS[WEIGHTS.division == division].set_index("store_dir")
    if w.empty:  # no weight data for this division (e.g. health) -> equal
        return market_weights(division, present, "equal")
    x = pd.Series({s: (w.loc[s, "branch_count"] if s in w.index else np.nan) for s in present})
    if x.isna().any():  # stores missing from weights file -> division median (flagged in output)
        x = x.fillna(w["branch_count"].median() if not w.empty else 1.0)
    seg_of = {s: (w.loc[s, "segment"] if s in w.index else "unknown") for s in present}
    seg_total = w.groupby("segment")["branch_count"].sum()
    present_segs = set(seg_of.values())
    covered = seg_total[seg_total.index.isin(present_segs)]
    orphan = seg_total[~seg_total.index.isin(present_segs)].sum()
    total = covered.sum() + orphan
    out = {}
    for s in present:
        seg = seg_of[s]
        seg_share = (covered.get(seg, 0) / total) if total else 0
        in_seg = sum(x[t] for t in present if seg_of[t] == seg)
        out[s] = seg_share * x[s] / in_seg if in_seg else 0
    out = pd.Series(out)
    return out / out.sum()  # orphan segments' weight spread proportionally


def observed_weight_share(division: str, present: list[str]) -> float | None:
    w = WEIGHTS[WEIGHTS.division == division]
    if w.empty:
        return None
    return float(w[w.store_dir.isin(present)]["branch_count"].sum() / w["branch_count"].sum())


# ── Core ──────────────────────────────────────────────────────────────────────
def jevons(ratios: pd.Series) -> float:
    return float(np.exp(np.log(ratios).mean()))


def run_window(label: str, d0: str, d1: str, cache: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    for d in (d0, d1):
        if d not in cache:
            cache[d] = ti._load_all_stores(d)[0]
    past, cur = cache[d0], cache[d1]
    keys = ["store", "canonical_key", "tuik_category", "sector"]
    m = cur.merge(past[keys + ["price"]].rename(columns={"price": "p0"}), on=keys)
    m = m[m.tuik_category != "04"]  # rent handled separately as in the paper
    m["ratio"] = m["price"] / m["p0"]
    m = m[(m["ratio"] - 1).abs() <= OUTLIER]
    m["subclass"] = None
    for div, idx in m.groupby("tuik_category").groups.items():
        m.loc[idx, "subclass"] = classify(m.loc[idx, "canonical_key"], div).values

    store_rows, div_rows = [], []
    for div, g in m.groupby("tuik_category"):
        sub_w = {c: w for c, w in SUBCLASS_W.items() if c[:2] == div}
        div_total_w = sum(sub_w.values())
        # Stage 1
        rel = (g.dropna(subset=["subclass"]).groupby(["store", "subclass"])["ratio"]
                .agg(R=jevons, n="size").reset_index())
        rel = rel[(rel.n >= N_MIN) & rel.subclass.isin(sub_w)]
        rel["W"] = rel.subclass.map(sub_w)
        J = g.groupby("store")["ratio"].agg(J=jevons, n="size")
        J = J[J.n >= N_MIN]
        present = sorted(J.index)
        classified_share = g["subclass"].notna().mean()
        fallback = classified_share < MIN_CLASSIFIED or rel.empty
        wts = {b: market_weights(div, present, b) for b in ("branch", "equal")}
        for s in present:
            rs = rel[rel.store == s]
            pi = (rs.W @ rs.R / rs.W.sum() - 1) * 100 if not rs.empty else np.nan
            gs = g[g.store == s]
            store_rows.append({
                "window": label, "division": div, "store": s,
                "pi_basket": pi, "pi_jevons_all": (J.loc[s, "J"] - 1) * 100,
                "n_matched": len(gs), "classified_share": gs["subclass"].notna().mean() * 100,
                "n_subclasses": len(rs),
                "basket_coverage_pct": rs.W.sum() / div_total_w * 100 if div_total_w else np.nan,
                "w_branch": wts["branch"].get(s), "w_equal": wts["equal"].get(s),
                "weight_imputed": bool(WEIGHTS[(WEIGHTS.division == div) & (WEIGHTS.store_dir == s)]["imputed"].any())
                if s in set(WEIGHTS[WEIGHTS.division == div].store_dir) else "missing_from_file",
            })
        row = {"window": label, "division": div, "n_stores": len(present), "n_matched": len(g),
               "classified_share": classified_share * 100, "method": "division_jevons" if fallback else "subclass",
               "subclass_coverage_pct": rel.drop_duplicates("subclass").W.sum() / div_total_w * 100 if div_total_w else np.nan,
               "observed_weight_share_branch": observed_weight_share(div, present)}
        for b, w in wts.items():
            # Stage 2, subclass level
            Pi_sub = np.nan
            if not rel.empty:
                acc, wsum = 0.0, 0.0
                for c, rc in rel.groupby("subclass"):
                    ws = rc.store.map(w)
                    if ws.sum() <= 0:
                        continue
                    acc += sub_w[c] * float((ws * rc.R).sum() / ws.sum())
                    wsum += sub_w[c]
                Pi_sub = (acc / wsum - 1) * 100 if wsum else np.nan
            Pi_jev = float((w * (J.loc[w.index, "J"] - 1)).sum() * 100) if len(w) else np.nan
            pis = pd.Series({r["store"]: r["pi_basket"] for r in store_rows
                             if r["window"] == label and r["division"] == div}).dropna()
            ww = w[pis.index] if len(pis) else w.iloc[:0]
            row[f"Pi_subclass_{b}"] = Pi_sub
            row[f"Pi_division_jevons_{b}"] = Pi_jev
            row[f"pi_store_avg_{b}"] = float((ww / ww.sum() * pis).sum()) if ww.sum() else np.nan
            row[f"Pi_{b}"] = Pi_jev if fallback else Pi_sub
        div_rows.append(row)
    return pd.DataFrame(store_rows), pd.DataFrame(div_rows)


def aggregate(div_df: pd.DataFrame, col: str) -> float:
    d = div_df.dropna(subset=[col])
    w = d.division.map(lambda c: TUIK_WEIGHTS[c]["weight"])
    return float((w * d[col]).sum() / w.sum()) if w.sum() else np.nan


def main():
    cache: dict = {}
    OUT.mkdir(parents=True, exist_ok=True)
    paper = pd.read_csv(upstream.FINAL_REPORTS / "turkey_inflation_summary.csv",
                        dtype={"date": str, "compare_date": str})
    all_store, all_div, comp = [], [], []
    for label, (d0, d1) in WINDOWS.items():
        st, dv = run_window(label, d0, d1, cache)
        st["rank_in_division"] = st.groupby("division")["pi_basket"].rank(ascending=False)
        st.sort_values(["division", "rank_in_division"]).to_csv(OUT / f"leaderboard_{label}.csv", index=False)
        dv.to_csv(OUT / f"division_{label}.csv", index=False)
        all_store.append(st)
        all_div.append(dv)
        prow = paper[(paper.date == d1) & (paper.compare_date == d0)]
        prow = prow.iloc[0] if not prow.empty else None
        rec = {"window": label, "dates": f"{d0}→{d1}",
               "paper_aggregate": prow["tuik_weighted_products_compare"] if prow is not None else np.nan,
               "proto_equal": aggregate(dv, "Pi_equal"), "proto_branch": aggregate(dv, "Pi_branch"),
               "proto_storeavg_branch": aggregate(dv, "pi_store_avg_branch"),
               **REFERENCE[label],
               "rent_paper": prow.get("rent_inflation_04_compare") if prow is not None else np.nan}
        for r in dv.itertuples():
            pc = f"avg_inflation_{r.division}_compare"
            rec[f"{r.division}_paper"] = prow[pc] if prow is not None and pc in prow.index else np.nan
            rec[f"{r.division}_equal"] = r.Pi_equal
            rec[f"{r.division}_branch"] = r.Pi_branch
            rec[f"{r.division}_method"] = r.method
            rec[f"{r.division}_n_stores"] = r.n_stores
        comp.append(rec)
    comp = pd.DataFrame(comp)
    comp.to_csv(OUT / "comparison.csv", index=False)
    pd.concat(all_store).to_csv(OUT / "leaderboard_all.csv", index=False)
    pd.concat(all_div).to_csv(OUT / "division_all.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 60)
    print(comp.T.to_string())
    print(pd.concat(all_div).round(2).to_string())


if __name__ == "__main__":
    main()
