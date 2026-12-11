"""Map every (source, product_key) to its sub_category_number (COICOP code).

Output: data/processed/product_subcat.parquet  (source, product_key, sub_code, n_days)
        data/processed/source_no_subcat.csv    (sources/files that have no sub_category_number)
"""
from __future__ import annotations

import sys

import pandas as pd

from .build_panel import DATAS, NAME_COLS, OUT, START, END, file_date, norm_name, read_one

SUB = "sub_category_number"


def main() -> None:
    parts, nosub = [], {}
    files = [p for p in DATAS.rglob("*") if p.suffix.lower() in (".csv", ".tsv")]
    for i, p in enumerate(files):
        d = file_date(p)
        if d is None or not (START <= d <= END):
            continue
        df = read_one(p)
        if df is None or df.empty:
            continue
        rel = p.relative_to(DATAS).parts
        src = "/".join(rel[1:-1]) or rel[0]
        ncol = next((c for c in NAME_COLS if c in df.columns), None)
        if ncol is None:
            continue
        if SUB not in df.columns:
            nosub[(rel[0], src)] = nosub.get((rel[0], src), 0) + 1
            continue
        t = pd.DataFrame(
            {
                "category": rel[0],
                "source": src,
                "product_key": norm_name(df[ncol]),
                "sub_code": df[SUB].astype(str).str.strip().str.replace(r"\.0$", "", regex=True),
            }
        ).drop_duplicates()
        parts.append(t)
        if (i + 1) % 3000 == 0:
            print(i + 1, "files", flush=True)
    m = pd.concat(parts, ignore_index=True)
    m = m.groupby(["category", "source", "product_key", "sub_code"], as_index=False).size()
    m = m.sort_values("size", ascending=False).drop_duplicates(["category", "source", "product_key"])
    OUT.mkdir(parents=True, exist_ok=True)
    m.rename(columns={"size": "n_files"}).to_parquet(OUT / "product_subcat.parquet", index=False)
    pd.DataFrame([(c, s, n) for (c, s), n in nosub.items()], columns=["category", "source", "files"]).to_csv(
        OUT / "source_no_subcat.csv", index=False
    )
    print("products with sub code:", len(m), "sources without sub code:", len(nosub))


if __name__ == "__main__":
    sys.exit(main())
