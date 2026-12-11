"""Accuracy of Wayback prices on days where we ALSO have a scraped price.

For each priority host: sample N product-like captures dated on days the mapped source(s)
were scraped, fetch + extract (name, price), exact-match to the panel product on that
date, and compare with the scraped price.

Output: data/raw/wayback_validate.csv (pairs), reports/imputation/wayback_accuracy.csv (per host)
        and reports/imputation/wayback_accuracy_summary.txt
"""
from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from .build_panel import norm_name, parse_price
from .wayback_extract import CDX, PROC, ROOT, observed_dates_by_host, one

OUT = ROOT / "data" / "raw" / "wayback_validate.csv"
REP = ROOT / "reports" / "imputation"
N = 60


def fetch_all(map_path: str, hosts: list[str]) -> None:
    obs = observed_dates_by_host(map_path)
    done = set()
    if OUT.exists():
        done = {r[0] for r in csv.reader(open(OUT, encoding="utf-8"))}
    new = not OUT.exists()
    with open(OUT, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["host", "date", "url", "name", "price"])
        for h in hosts:
            if h in done or not (CDX / f"{h}.csv").exists():
                continue
            c = pd.read_csv(CDX / f"{h}.csv", dtype=str)
            c = c[c.original.str.contains(r"/[^/]{8,}", regex=True)]
            c = c[c.timestamp.str[:8].isin(obs.get(h, set()))].drop_duplicates(["timestamp", "original"])
            c = c.sample(min(N, len(c)), random_state=2) if len(c) else c
            rows = list(zip(c.timestamp, c.original))
            n = 0
            with ThreadPoolExecutor(3) as ex:
                for r in ex.map(one, rows):
                    if r:
                        w.writerow([h, *r])
                        n += 1
            if not rows:
                w.writerow([h, "", "", "", ""])  # marker: nothing to test
            fh.flush()
            print(h, len(rows), "fetched,", n, "pairs", flush=True)


def evaluate(map_path: str) -> None:
    m = json.load(open(map_path, encoding="utf-8"))
    host2src: dict[str, list[str]] = {}
    for src, hosts in m.items():
        for h in hosts[:2]:
            host2src.setdefault(h.removeprefix("www."), []).append(src)
    v = pd.read_csv(OUT, dtype=str).dropna(subset=["url"])
    v["wb"] = parse_price(v["price"])
    v["product_key"] = norm_name(v["name"])
    v["date"] = pd.to_datetime(v["date"], format="%Y%m%d")
    v = v[v.wb > 0]
    pn = pd.read_parquet(PROC / "panel.parquet", columns=["category", "source", "product_key", "date", "price"])
    pn["category"], pn["source"] = pn["category"].astype(str), pn["source"].astype(str)
    out = []
    for h, g in v.groupby("host"):
        for src in host2src.get(h, []):
            cat, _, s = src.partition("/")
            k = pn[(pn.category == cat) & (pn.source == s)]
            j = g.merge(k, on=["product_key", "date"])
            if len(j):
                j["host"] = h
                out.append(j[["host", "product_key", "date", "wb", "price"]])
    if not out:
        print("no matched validation pairs")
        return
    d = pd.concat(out, ignore_index=True).drop_duplicates(["host", "product_key", "date"])
    d["ape"] = (d.wb - d.price).abs() / d.price * 100
    d["exact"] = (d.wb - d.price).abs() < 0.01
    d["within5"] = d.ape <= 5
    per = d.groupby("host").agg(n=("ape", "size"), exact_pct=("exact", "mean"), within5_pct=("within5", "mean"),
                                 median_ape=("ape", "median"), mape=("ape", "mean")).round(3)
    per.to_csv(REP / "wayback_accuracy.csv")
    tot = (f"matched validation pairs: {len(d)} across {d.host.nunique()} hosts\n"
           f"exact (<0.01 TL): {d.exact.mean() * 100:.1f}%   within 5%: {d.within5.mean() * 100:.1f}%\n"
           f"median abs % error: {d.ape.median():.2f}   MAPE: {d.ape.mean():.2f}   MAPE trimmed (<100%): {d.ape[d.ape < 100].mean():.2f}\n"
           f"Wayback price higher than scraped: {(d.wb > d.price + .01).mean() * 100:.1f}%  lower: {(d.wb < d.price - .01).mean() * 100:.1f}%\n")
    (REP / "wayback_accuracy_summary.txt").write_text(tot, encoding="utf-8")
    print(tot)
    print(per.sort_values("n", ascending=False).to_string())


if __name__ == "__main__":
    if sys.argv[1] == "eval":
        evaluate(sys.argv[2])
    else:
        hs = [h.strip() for h in open(ROOT / "data" / "raw" / "wayback_hosts_priority.txt", encoding="utf-8") if h.strip()]
        fetch_all(sys.argv[1], hs)
