"""Build a normalized (category, source, product_key, date, price) panel from the
upstream InflationItems/Datas tree.

Output: data/processed/panel.parquet  +  data/processed/panel_excluded.csv
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATAS = ROOT / "data" / "raw" / "upstream" / "InflationItems" / "Datas"
OUT = ROOT / "data" / "processed"

START, END = pd.Timestamp("2026-01-01"), pd.Timestamp("2026-11-15")
DATE_RE = re.compile(r"(20\d\d)[-_.]?(\d\d)[-_.]?(\d\d)")

NAME_COLS = ["product_name", "name", "Product Name", "urun_adi"]
PRICE_COLS = ["price", "price_tl", "Price", "fee_tl", "price_avg", "total"]


def parse_price(s: pd.Series) -> pd.Series:
    """Parse prices written as 59.90 / 1.234,56 / '59,90 TL' / 1234 to float."""
    if s.dtype.kind in "fi":
        return s.astype(float)
    x = s.astype(str).str.replace(r"[^\d,.\-]", "", regex=True)
    both = x.str.contains(",") & x.str.contains(r"\.")
    # 1.234,56 -> 1234.56
    x = x.where(~both, x.str.replace(".", "", regex=False))
    x = x.str.replace(",", ".", regex=False)
    # 1.234.567 (thousand dots only) -> remove dots
    multi = x.str.count(r"\.") > 1
    x = x.where(~multi, x.str.replace(".", "", regex=False))
    return pd.to_numeric(x, errors="coerce")


def norm_name(s: pd.Series) -> pd.Series:
    return (
        s.astype(str)
        .str.lower()
        .str.replace("i̇", "i", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def file_date(p: Path) -> pd.Timestamp | None:
    m = DATE_RE.findall(p.stem)
    if not m:
        return None
    try:
        return pd.Timestamp(*map(int, m[-1]))
    except ValueError:
        return None


def read_one(p: Path) -> pd.DataFrame | None:
    for enc in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            sep = "\t" if p.suffix.lower() == ".tsv" else ","
            return pd.read_csv(p, encoding=enc, sep=sep, dtype=str, on_bad_lines="skip")
        except UnicodeDecodeError:
            continue
        except Exception:
            return None
    return None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frames, excluded = [], []
    files = [p for p in DATAS.rglob("*") if p.suffix.lower() in (".csv", ".tsv")]
    print(len(files), "files")
    for i, p in enumerate(files):
        rel = p.relative_to(DATAS).parts
        d = file_date(p)
        if d is None:
            excluded.append((str(p.relative_to(DATAS)), "no date in filename"))
            continue
        if not (START <= d <= END):
            continue
        df = read_one(p)
        if df is None or df.empty:
            excluded.append((str(p.relative_to(DATAS)), "unreadable/empty"))
            continue
        ncol = next((c for c in NAME_COLS if c in df.columns), None)
        pcol = next((c for c in PRICE_COLS if c in df.columns), None)
        if ncol is None or pcol is None:
            excluded.append((str(p.relative_to(DATAS)), f"no name/price cols: {list(df.columns)[:6]}"))
            continue
        # category = first folder, source = path of folders (without filename)
        cat = rel[0]
        src = "/".join(rel[1:-1]) or rel[0]
        out = pd.DataFrame(
            {
                "category": cat,
                "source": src,
                "product_key": norm_name(df[ncol]),
                "date": d,
                "price": parse_price(df[pcol]),
            }
        )
        out = out[out.price.notna() & (out.price > 0) & (out.product_key != "nan")]
        frames.append(out)
        if (i + 1) % 2000 == 0:
            print(i + 1, "files done", flush=True)
    panel = pd.concat(frames, ignore_index=True)
    # average duplicates within a day (paper Sec. IV-A)
    panel = (
        panel.groupby(["category", "source", "product_key", "date"], observed=True, as_index=False)
        .price.mean()
    )
    for c in ("category", "source"):
        panel[c] = panel[c].astype("category")
    panel.to_parquet(OUT / "panel.parquet", index=False)
    pd.DataFrame(excluded, columns=["file", "reason"]).to_csv(OUT / "panel_excluded.csv", index=False)
    print("panel rows", len(panel), "products", panel.groupby(["source", "product_key"]).ngroups)
    print("excluded files", len(excluded))


if __name__ == "__main__":
    sys.exit(main())
