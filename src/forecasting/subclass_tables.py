"""Markdown tables of sub-class (COICOP 5-digit, food) monthly inflation: TUIK official vs web indices.

Web indices (all TUIK method: monthly mean price per store-product, Jevons per 7-digit item, mean per sub-class):
  team  : InflationResearchStudy Final_Reports/turkey_cpi_monthly_<m>.csv (all products, team pipeline)
  raw   : our scraped food panel, monthly mean of observed days  (index_fill_vs_tuik.py, scenario "none")
  ffill : same, missing days forward-filled                       (index_fill_vs_tuik.py, scenario "none")
Writes markdown fragments to reports/_fragments/*.md, which are spliced into the report.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .compare_tuik import load_web
from .load_food import ROOT

sys.path.insert(0, "C:/hyperboria/InflationResearchStudy/Inflations/Codes")
from tuik_config import CODE_NAMES, WEIGHT_TREE  # noqa: E402

OUT = ROOT / "reports" / "_fragments"
MONTHS = [f"2026-{m:02d}" for m in range(3, 12)]
TR_MONTH = {"2026-03": "Mart", "2026-04": "Nisan", "2026-05": "Mayıs", "2026-06": "Haziran", "2026-07": "Temmuz",
            "2026-08": "Ağustos", "2026-09": "Eylül", "2026-10": "Ekim", "2026-11": "Kasım (1–15 web)"}
FRESH = ("0116", "0117")  # fresh fruit (0116x) and vegetables (0117x): seasonal, very volatile


def name(code: str, n: int = 42) -> str:
    s = CODE_NAMES.get(code, ("", ""))[0]
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def f(x, d=2) -> str:
    return "–" if pd.isna(x) else f"{x:.{d}f}"


def load() -> pd.DataFrame:
    off = pd.read_csv(ROOT / "data/processed/tuik_subclass_mom.csv", dtype={"code": str})
    off = off[(off.code != "0") & off.month.isin(MONTHS)].rename(columns={"mom_pct": "tuik"})
    team = load_web().rename(columns={"mom_pct": "team"})[["month", "code", "team"]]
    idx = pd.read_parquet(ROOT / "data/processed/tuik_method_index.parquet")
    idx = idx[idx.scenario == "none"].pivot_table(index=["month", "code"], columns="fill", values="web").reset_index()
    d = off.merge(team, on=["month", "code"], how="left").merge(idx, on=["month", "code"], how="left")
    d["w"] = d.code.map(WEIGHT_TREE)
    d["grp"] = np.where(d.code.str[:4].isin(FRESH), "taze meyve-sebze", "diğer gıda ve içecek")
    return d


def err_stats(d: pd.DataFrame, col: str) -> dict:
    g = d.dropna(subset=[col])
    e = g[col] - g.tuik
    return dict(n=len(g), mae=e.abs().mean(), med=e.abs().median(), bias=e.mean(),
                corr=np.corrcoef(g[col], g.tuik)[0, 1] if len(g) > 2 else np.nan,
                sign=(np.sign(g[col]) == np.sign(g.tuik)).mean() * 100,
                wmae=np.average(e.abs(), weights=g.w))


def overall(d: pd.DataFrame) -> str:
    rows = ["| Endeks | Sınıf-ay | Ort. mutlak fark | Medyan mutlak fark | Ağırlıklı ort. mutlak fark | Ort. işaretli fark | Korelasyon | İşaret uyumu % |",
            "|---|---|---|---|---|---|---|---|"]
    lab = {"team": "Ekibin web endeksi", "raw": "Bizim panel, ham", "ffill": "Bizim panel, forward fill"}
    for c in ("team", "raw", "ffill"):
        s = err_stats(d, c)
        rows.append(f"| {lab[c]} | {s['n']} | {f(s['mae'])} | {f(s['med'])} | {f(s['wmae'])} | {f(s['bias'])} | {f(s['corr'])} | {f(s['sign'], 0)} |")
    z = d.assign(zero=0.0)
    s = err_stats(z, "zero")
    rows.append(f"| Benchmark: enflasyon = 0 | {s['n']} | {f(s['mae'])} | {f(s['med'])} | {f(s['wmae'])} | {f(s['bias'])} | – | – |")
    p = pd.read_csv(ROOT / "data/processed/tuik_subclass_mom.csv", dtype={"code": str})
    p = p[p.code != "0"].sort_values(["code", "month"])
    p["prev"] = p.groupby("code").mom_pct.shift(1)
    z = d.merge(p[["month", "code", "prev"]], on=["month", "code"], how="left")
    s = err_stats(z, "prev")
    rows.append(f"| Benchmark: geçen ayki resmî değişim | {s['n']} | {f(s['mae'])} | {f(s['med'])} | {f(s['wmae'])} | {f(s['bias'])} | {f(s['corr'])} | {f(s['sign'], 0)} |")
    return "\n".join(rows)


def by_group(d: pd.DataFrame) -> str:
    rows = ["| Grup | Alt sınıf | Endeks | Sınıf-ay | Ort. mutlak fark | Medyan | Korelasyon |", "|---|---|---|---|---|---|---|"]
    for g, gd in d.groupby("grp"):
        for c, lab in (("team", "ekip"), ("raw", "ham"), ("ffill", "forward fill")):
            s = err_stats(gd, c)
            rows.append(f"| {g} | {gd.code.nunique()} | {lab} | {s['n']} | {f(s['mae'])} | {f(s['med'])} | {f(s['corr'])} |")
    rows.append("")
    rows.append("| Grup | TÜİK aylık değişimin ortalama mutlak değeri | TÜİK aylık değişimin standart sapması |")
    rows.append("|---|---|---|")
    for g, gd in d.groupby("grp"):
        rows.append(f"| {g} | {f(gd.tuik.abs().mean())} | {f(gd.tuik.std())} |")
    return "\n".join(rows)


def by_month(d: pd.DataFrame) -> str:
    rows = ["| Ay | TÜİK (ağırlıklı) | Ekip | Ham | Forward fill | Ekip MAE | Ham MAE | FF MAE | Ekip kapsam | FF korelasyon |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for m in MONTHS:
        g = d[d.month == m]
        wa = lambda c: np.average(g.dropna(subset=[c])[c], weights=g.dropna(subset=[c]).w) if g[c].notna().any() else np.nan  # noqa: E731
        mae = lambda c: (g[c] - g.tuik).abs().mean()  # noqa: E731
        cov = g.team.notna().mean() * 100
        corr = np.corrcoef(g.dropna(subset=["ffill"])["ffill"], g.dropna(subset=["ffill"]).tuik)[0, 1]
        rows.append(f"| {TR_MONTH[m]} | {f(wa('tuik'))} | {f(wa('team'))} | {f(wa('raw'))} | {f(wa('ffill'))} | "
                    f"{f(mae('team'))} | {f(mae('raw'))} | {f(mae('ffill'))} | %{cov:.0f} | {f(corr)} |")
    return "\n".join(rows)


def cumulative(d: pd.DataFrame) -> str:
    rows = ["| Kod | Alt sınıf | Ağırlık | TÜİK Mar–Kas % | Forward fill % | Ham % | Fark (FF − TÜİK) |", "|---|---|---|---|---|---|---|"]
    out = []
    for code, g in d.groupby("code"):
        g = g.set_index("month").reindex(MONTHS)

        def cum(c):
            v = g[c]
            return np.nan if v.isna().any() else (np.prod(1 + v / 100) - 1) * 100
        out.append((code, cum("tuik"), cum("ffill"), cum("raw")))
    for code, t, ff, r in out:
        rows.append(f"| {code} | {name(code)} | {f(WEIGHT_TREE.get(code), 3)} | {f(t, 1)} | {f(ff, 1)} | {f(r, 1)} | {f(ff - t, 1)} |")
    c = pd.DataFrame(out, columns=["code", "t", "ff", "r"]).dropna(subset=["t", "ff"])
    rows.append("")
    rows.append(f"Kümülatif farkın ortalama mutlak değeri (forward fill): **{c.eval('ff - t').abs().mean():.1f} puan**, "
                f"medyan {c.eval('ff - t').abs().median():.1f} puan; korelasyon {np.corrcoef(c.ff, c.t)[0, 1]:.2f} "
                f"({len(c)} alt sınıf).")
    return "\n".join(rows)


def per_subclass(d: pd.DataFrame) -> str:
    rows = ["| Kod | Alt sınıf | Ağırlık | TÜİK ort. aylık % | FF ort. aylık % | Ekip MAE | Ham MAE | FF MAE | 0 benchmark MAE | FF korelasyon |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for code, g in d.groupby("code"):
        mae = lambda c: (g[c] - g.tuik).abs().mean()  # noqa: E731
        gg = g.dropna(subset=["ffill"])
        corr = np.corrcoef(gg["ffill"], gg.tuik)[0, 1] if len(gg) > 2 and gg["ffill"].std() > 0 else np.nan
        rows.append(f"| {code} | {name(code)} | {f(WEIGHT_TREE.get(code), 3)} | {f(g.tuik.mean())} | {f(g["ffill"].mean())} | "
                    f"{f(mae('team'))} | {f(mae('raw'))} | {f(mae('ffill'))} | {f(g.tuik.abs().mean())} | {f(corr)} |")
    return "\n".join(rows)


def monthly_detail(d: pd.DataFrame) -> str:
    parts = []
    for m in MONTHS:
        g = d[d.month == m].sort_values("code")
        parts.append(f"### {TR_MONTH[m]} 2026\n")
        parts.append("| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |")
        parts.append("|---|---|---|---|---|---|---|---|")
        for _, r in g.iterrows():
            parts.append(f"| {r.code} | {name(r.code)} | {f(r.w, 3)} | {f(r.tuik)} | {f(r.team)} | {f(r.raw)} | {f(r["ffill"])} | {f(r["ffill"] - r.tuik)} |")
        s = err_stats(g, "ffill")
        parts.append(f"\nForward fill: ortalama mutlak fark {f(s['mae'])} puan, korelasyon {f(s['corr'])}, işaret uyumu %{s['sign']:.0f}.\n")
    return "\n".join(parts)


def scenario_metrics() -> str:
    m = pd.read_csv(ROOT / "reports/model_metrics.csv", keep_default_na=False)
    names = {"none": "Filtre yok", "m90": "Eksik ≤ %90", "m80": "Eksik ≤ %80", "m75": "Eksik ≤ %75", "m70": "Eksik ≤ %70"}
    vn = {"nan": "NaN bırakılan", "lr": "Lineer regresyonla doldurulan (lr imputed)"}
    parts = []
    for v in ("nan", "lr"):
        for s, sn in names.items():
            g = m[(m.variant == v) & (m.scenario == s)]
            parts.append(f"### {vn[v]} · {sn}\n")
            parts.append("| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |")
            parts.append("|---|---|---|---|---|---|---|---|---|---|")
            for _, r in g.iterrows():
                parts.append(f"| {r.model} | {int(r.n_days):,} | {int(r.n_products):,} | {r.MAPE_pct:.2f} | {r.sMAPE_pct:.2f} | "
                             f"{r.RMSE:.1f} | {r.MSE:,.0f} | {r.R2_level:.3f} | {r.R2_change:.3f} | {r.MSLE:.4f} |".replace(",", " "))
            parts.append("")
    return "\n".join(parts)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    d = load()
    frags = {"overall": overall(d), "by_group": by_group(d), "by_month": by_month(d), "cumulative": cumulative(d),
             "per_subclass": per_subclass(d), "monthly_detail": monthly_detail(d), "scenario_metrics": scenario_metrics()}
    for k, v in frags.items():
        (OUT / f"{k}.md").write_text(v, encoding="utf-8")
        print(k, v.count("\n") + 1, "lines")
    print(frags["overall"]); print(frags["by_group"]); print(frags["by_month"])
    print(frags["cumulative"].splitlines()[-1])


if __name__ == "__main__":
    main()
