"""Load the scraped 01_Food daily files (no imputation) with their sub-category codes.

Source: local clone of urazkagangunes/InflationResearchStudy at C:/hyperboria/InflationResearchStudy
        (includes the 2026-12-03 sub_category_number fix).
Output: data/processed/food_scraped.parquet  (source, product_key, date, price, sub4)
        sub4 = 4-digit COICOP-01 group from sub_category_number, NaN if blank/0/non-food.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.imputation.build_panel import NAME_COLS, PRICE_COLS, file_date, norm_name, parse_price, read_one

sys.path.insert(0, "C:/hyperboria/InflationResearchStudy/Inflations/Codes")
from tuik_config import normalise_item_code  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FOOD = Path("C:/hyperboria/InflationResearchStudy/InflationItems/Datas/01_Food")
OUT = ROOT / "data" / "processed" / "food_scraped.parquet"
START, END = pd.Timestamp("2026-02-01"), pd.Timestamp("2026-11-15")
SUB = "sub_category_number"


def sub4_from_code(s: pd.Series) -> pd.Series:
    d = s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    d = d.where(~d.isin(["nan", "None", ""]), "")
    d = d.str.replace(r"\D", "", regex=True)
    d = d.where(d.str.len() != 6, d.str.zfill(7))  # leading zero lost
    d = d.where(d.str.len() != 3, d.str.zfill(4))
    out = d.str[:4]
    return out.where(out.str.startswith("01") & (d.str.len() >= 4))


def main() -> None:
    frames, skipped = [], []
    for p in sorted(FOOD.rglob("*.csv")):
        d = file_date(p)
        if d is None or not (START <= d <= END):
            if d is None:
                skipped.append(p.name)
            continue
        df = read_one(p)
        if df is None or df.empty:
            continue
        ncol = next((c for c in NAME_COLS if c in df.columns), None)
        pcol = next((c for c in PRICE_COLS if c in df.columns), None)
        if ncol is None or pcol is None:
            continue
        src = p.parent.name
        raw_name = df[ncol].astype(str)
        out = pd.DataFrame(
            {
                "source": src,
                "product_key": norm_name(df[ncol]),
                "date": d,
                "price": parse_price(df[pcol]),
                "sub4": sub4_from_code(df[SUB]) if SUB in df.columns else np.nan,
                "code7": df[SUB].map(normalise_item_code).replace("", np.nan) if SUB in df.columns else np.nan,
            }
        )
        keep = out.price.notna() & (out.price > 0) & (out.product_key != "nan") & ~raw_name.str.contains("_1kg", regex=False)
        frames.append(out[keep])
    t = pd.concat(frames, ignore_index=True)
    # one row per product-day: mean price (paper Sec. IV-A), first non-null sub4
    g = t.groupby(["source", "product_key", "date"], as_index=False).agg(
        price=("price", "mean"), sub4=("sub4", "first"), code7=("code7", "first"))
    # product-level sub4 / code7: most common code across days
    mode = (
        g.dropna(subset=["sub4"]).groupby(["source", "product_key"]).sub4.agg(lambda x: x.value_counts().index[0]).rename("sub4_p")
    )
    mode7 = (
        g.dropna(subset=["code7"]).groupby(["source", "product_key"]).code7.agg(lambda x: x.value_counts().index[0]).rename("code7_p")
    )
    g = g.drop(columns=["sub4", "code7"]).join(mode, on=["source", "product_key"]).join(mode7, on=["source", "product_key"])
    g = g.rename(columns={"sub4_p": "sub4", "code7_p": "code7"})
    for c in ("source", "sub4", "code7"):
        g[c] = g[c].astype("category")
    g.to_parquet(OUT, index=False)
    prod = g.drop_duplicates(["source", "product_key"])
    print("rows", len(g), "| products", len(prod), "| with food sub4:", int(prod.sub4.notna().sum()))
    print("files without a date in the name (skipped):", len(skipped), sorted(set(skipped))[:3])


if __name__ == "__main__":
    sys.exit(main())
