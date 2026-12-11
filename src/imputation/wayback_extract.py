"""Fetch archived product pages and extract (name, price) pairs.

Per host: read data/raw/wayback_cdx/<host>.csv (build with wayback_cdx.py), keep
product-like captures (<= CAP per host, spread over dates), fetch the raw archived
HTML, extract a price via JSON-LD Product/Offer, itemprop/meta tags, then keep only
pairs whose normalized name exactly matches a product of the mapped source
(precision first).

Output: data/raw/wayback_pairs/<host>.csv (all pairs), and
        data/processed/wayback_prices.parquet (matched rows; same schema as panel.parquet)
"""
from __future__ import annotations

import csv
import html as htmlmod
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from .build_panel import norm_name, parse_price

ROOT = Path(__file__).resolve().parents[2]
CDX = ROOT / "data" / "raw" / "wayback_cdx"
PAIRS = ROOT / "data" / "raw" / "wayback_pairs"
PROC = ROOT / "data" / "processed"
UA = "academic-price-index-research (non-commercial)"
CAP = 6000

LD = re.compile(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
META_PRICE = re.compile(
    r'(?:itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)|content=["\']([\d.,]+)["\'][^>]*itemprop=["\']price'
    r'|property=["\'](?:product|og):price:amount["\'][^>]*content=["\']([\d.,]+))', re.I)
OG_TITLE = re.compile(r'property=["\']og:title["\'][^>]*content=["\']([^"\']+)', re.I)
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)


def fetch(url: str) -> str | None:
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:  # noqa: BLE001
            time.sleep(3 * (a + 1))
    return None


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def extract(h: str):
    """Return (name, price_string) or None."""
    for m in LD.findall(h):
        try:
            data = json.loads(m.strip())
        except Exception:  # noqa: BLE001
            continue
        for o in walk(data):
            t = o.get("@type")
            if t == "Product" or (isinstance(t, list) and "Product" in t):
                offers = o.get("offers")
                for of in walk(offers) if offers else []:
                    p = of.get("price") or of.get("lowPrice")
                    if p and o.get("name"):
                        return str(o["name"]), str(p)
    mp = META_PRICE.search(h)
    if mp:
        price = next(g for g in mp.groups() if g)
        t = OG_TITLE.search(h) or H1.search(h)
        if t:
            return htmlmod.unescape(re.sub(r"<[^>]+>", "", t.group(1))).strip(), price
    return None


def one(row):
    ts, url = row
    h = fetch(f"https://web.archive.org/web/{ts}id_/{url}")
    time.sleep(0.5)
    if not h:
        return None
    r = extract(h)
    return (ts[:8], url, r[0], r[1]) if r else None


def observed_dates_by_host(map_path: str) -> dict[str, set[str]]:
    """Dates (YYYYMMDD) on which EVERY source mapped to the host has scraped data."""
    m = json.load(open(map_path, encoding="utf-8"))
    host2src: dict[str, list[str]] = {}
    for src, hosts in m.items():
        for h in hosts[:2]:
            host2src.setdefault(h.removeprefix("www."), []).append(src)
    pn = pd.read_parquet(PROC / "panel.parquet", columns=["category", "source", "date"]).drop_duplicates()
    pn["key"] = pn["category"].astype(str) + "/" + pn["source"].astype(str)
    days = pn.groupby("key")["date"].agg(lambda s: set(s.dt.strftime("%Y%m%d")))
    out = {}
    for h, srcs in host2src.items():
        sets = [days.get(x, set()) for x in srcs]
        out[h] = set.intersection(*sets) if sets else set()
    return out


def run_host(host: str, observed: set[str]) -> None:
    """Fetch only captures dated on days the source has NO scraped data; resumable."""
    PAIRS.mkdir(parents=True, exist_ok=True)
    out, done_f, flag = PAIRS / f"{host}.csv", PAIRS / f"{host}.done", PAIRS / f"{host}.complete"
    if flag.exists():
        return
    cdx = pd.read_csv(CDX / f"{host}.csv", dtype=str)
    cdx = cdx[cdx.original.str.contains(r"/[^/]{8,}", regex=True)]  # skip root / short paths
    cdx = cdx[~cdx.timestamp.str[:8].isin(observed)]  # keep only days we lack data for
    cdx = cdx.drop_duplicates(["timestamp", "original"])
    if len(cdx) > CAP:
        cdx = cdx.sample(CAP, random_state=1)
    rows = list(zip(cdx.timestamp, cdx.original))
    done = set(done_f.read_text(encoding="utf-8").splitlines()) if done_f.exists() else set()
    todo = [r for r in rows if f"{r[0]} {r[1]}" not in done]
    new = not out.exists()
    n_pairs = 0
    with open(out, "a", newline="", encoding="utf-8") as fh, open(done_f, "a", encoding="utf-8") as df_:
        w = csv.writer(fh)
        if new:
            w.writerow(["date", "url", "name", "price"])
        with ThreadPoolExecutor(4) as ex:
            for i in range(0, len(todo), 200):
                chunk = todo[i:i + 200]
                for r in ex.map(one, chunk):
                    if r:
                        w.writerow(r)
                        n_pairs += 1
                fh.flush()
                df_.write("".join(f"{t} {u}\n" for t, u in chunk))
                df_.flush()
    flag.write_text("ok")
    print(host, len(rows), "candidate captures,", len(todo), "fetched now,", n_pairs, "pairs", flush=True)


def match_all(map_path: str) -> None:
    m = json.load(open(map_path, encoding="utf-8"))
    host2src: dict[str, list[str]] = {}
    for src, hosts in m.items():
        for h in hosts[:2]:
            host2src.setdefault(h.removeprefix("www."), []).append(src)
    panel_keys = pd.read_parquet(PROC / "panel.parquet", columns=["category", "source", "product_key"]).drop_duplicates()
    panel_keys["category"] = panel_keys["category"].astype(str)
    panel_keys["source"] = panel_keys["source"].astype(str)
    out = []
    for f in PAIRS.glob("*.csv"):
        host = f.stem
        try:
            p = pd.read_csv(f, dtype=str, on_bad_lines="skip")
        except pd.errors.EmptyDataError:
            continue
        if p.empty or host not in host2src:
            continue
        p["price"] = parse_price(p["price"])
        p["product_key"] = norm_name(p["name"])
        p["date"] = pd.to_datetime(p["date"], format="%Y%m%d")
        p = p[p.price > 0]
        for src in host2src[host]:
            cat, _, s = src.partition("/")
            k = panel_keys[(panel_keys.category == cat) & (panel_keys.source == s)]
            j = p.merge(k, on="product_key")
            if len(j):
                out.append(j[["category", "source", "product_key", "date", "price"]])
    w = pd.concat(out, ignore_index=True).groupby(["category", "source", "product_key", "date"], as_index=False).price.mean()
    w.to_parquet(PROC / "wayback_prices.parquet", index=False)
    print("matched wayback rows:", len(w))


if __name__ == "__main__":
    if sys.argv[1] == "match":
        match_all(sys.argv[2])
    else:
        obs = observed_dates_by_host(sys.argv[1])
        hosts = [h for h in sys.argv[2:]]
        with ThreadPoolExecutor(2) as hx:
            list(hx.map(lambda h: run_host(h, obs.get(h, set())), hosts))
