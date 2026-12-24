"""Every month of 2026 with the team's own engine (upstream turkey_inflation.py), without writing upstream.

    python -m src.daily_index.team_engine_months                 # all windows
    python -m src.daily_index.team_engine_months --kind day --month 3 --month 4 --month 5   # the ASYU windows

"day":   1st of the month against the 1st of the next (the ASYU 2026 paper's windows)
"month": average prices of the month against the month before
Writes reports/daily_index/team_engine_monthly.csv. Takes a few minutes.
"""
from __future__ import annotations

import argparse
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd

import src.upstream  # noqa: F401  (puts the upstream code on sys.path)
import turkey_inflation as T

OUT = Path(__file__).resolve().parents[2] / "reports" / "daily_index"


def _no_upstream_writes() -> None:
    tmp = Path(tempfile.gettempdir())
    T._OUT_DIR, T._MONTHLY_SUMMARY = tmp, tmp / "unused_turkey_cpi_monthly.csv"


def load(kind: str, month: int, as_of: str):
    """(prices, rent) of the 1st of the month, or averaged over the month."""
    _no_upstream_writes()
    m = f"2026-{month:02d}"
    if kind == "day":
        _, prices, rent = T._load_day(f"{m}-01")
        return prices, rent
    r = T._load_month_average(m, min(T._month_end(m), datetime.fromisoformat(as_of)), 1)
    return r["prices"], r["rent"]


def change(kind: str, month: int, cur, base) -> dict:
    (c, cr), (b, br) = cur, base
    rent = T._rent_change(cr, br, "prev") if cr and br else None
    pairs, *_ = T._compute_metrics(c, b)
    without = T._tuik_cpi(pairs)
    full = T._tuik_cpi(pairs, rent) if rent is not None else without
    r = dict(kind=kind, month=f"2026-{month:02d}", without_rent=without["headline"], with_rent=full["headline"],
             rent=rent, rent_pairs=len(set(cr) & set(br)), n_matched=len(pairs), coverage=full["coverage_pct"])
    return r | {"d" + k: v for k, v in sorted(full["nodes"].items()) if len(k) == 2}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--kind", choices=["day", "month"])
    p.add_argument("--month", type=int, action="append")
    p.add_argument("--as-of", default="2026-12-22")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--out", type=Path, default=OUT / "team_engine_monthly.csv")
    a = p.parse_args()
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for kind in [a.kind] if a.kind else ["day", "month"]:
            months = a.month or list(range(3, 12 if kind == "day" else 13))
            off = 1 if kind == "day" else -1          # the other month of each comparison
            need = sorted({x for m in months for x in (m, m + off)})
            data = dict(zip(need, ex.map(load, [kind] * len(need), need, [a.as_of] * len(need))))
            for m in months:
                cur, base = (data[m + 1], data[m]) if kind == "day" else (data[m], data[m - 1])
                rows.append(change(kind, m, cur, base))
    d = pd.DataFrame(rows)
    d = d[[c for c in d if c[0] != "d"] + sorted(c for c in d if c[0] == "d")]
    d.to_csv(a.out, index=False, float_format="%.6f")
    print(d.iloc[:, :8].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
