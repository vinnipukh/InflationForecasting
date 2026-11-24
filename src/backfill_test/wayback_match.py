"""Match Wayback captures to scraped products: which (store, product, day) has a capture?

A capture counts when it is an HTML page that returned 200 and whose URL slug
matches a scraped product name (token Jaccard >= MIN_JACCARD, best match only).
Category / listing pages are counted separately: they may hold many prices, but
which products they show is unknown until the page is downloaded and parsed.

Source: the full CDX index in data/raw/wayback/cdx/ for hosts whose listing is
complete, otherwise the partial wayback_2026_*_domain_records CSVs.

    uv run python -m src.backfill_test.wayback_match
Output: data/processed/backfill_test/wayback_product_days.parquet
        data/processed/backfill_test/wayback_listing_days.parquet
"""
from __future__ import annotations

import glob
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pandas as pd

from src.target_days.stores import fold

STORE_DOMAIN = {
    "A101": "a101.com.tr", "Arden": "ardenmarket.com.tr", "Basdas": "basdasonline.com",
    "Baskent": "baskentmarket.com.tr", "BizimMarket": "bizimtoptan.com.tr", "Cagri": "cagri.com",
    "CarrefourSA": "carrefoursa.com", "Gurmar": "gurmar.com.tr", "Hapeloglu": "hapeloglu.com",
    "HappyCenter": "happycenter.com.tr", "Ideal": "ideal.com.tr", "Kale": "kalemarketleri.com",
    "Kim": "kimgeldi.com", "Macrocenter": "macrocenter.com.tr", "Marketzade": "marketzade.com",
    "Migros": "migros.com.tr", "Mopas": "mopas.com.tr", "Onur": "onur360.com",
    "Sariyer": "sariyermarket.com", "SozSanal": "afyonsoz.com",
    "Tarım Kredi Kooperatif": "tkkoop.com.tr", "sehzade": "sehzadeonline.com",
    "sok_market": "sokmarket.com.tr",
}
CDX_DIR = Path("data/raw/wayback/cdx")
OUT = Path("data/processed/backfill_test")
MIN_JACCARD = 0.6
MIN_TOKENS = 2
SKIP_EXT = re.compile(r"\.(?:js|css|png|jpe?g|gif|svg|webp|ico|mp3|mp4|woff2?|json|xml|pdf)$", re.I)
LISTING_HINT = re.compile(r"(?:/c/|-c$|/kategori|urun-kategori|/marka/|/s/|search|arama|\?)", re.I)


UNIT = {"lt": "l", "litre": "l", "gr": "g", "gram": "g", "kg": "kg", "ml": "ml", "cl": "cl", "adet": ""}


def tokens(text: str) -> frozenset[str]:
    s = re.sub(r"(\d)([a-z])", r"\1 \2", fold(text))  # 200ml -> 200 ml
    out = set()
    for t in re.split(r"[^a-z0-9]+", s):
        t = UNIT.get(t, t)
        if t and not (t.isdigit() and len(t) >= 5):  # drop product ids
            out.add(t)
    return frozenset(out)


def numbers(ts: frozenset[str]) -> frozenset[str]:
    return frozenset(t for t in ts if t.isdigit())


def slug_tokens(url: str) -> frozenset[str]:
    segs = [s for s in unquote(urlsplit(url).path).split("/") if s]
    if not segs:
        return frozenset()
    # the product slug is the most hyphenated segment (mopas /slug/p/123, ideal /urun/slug/82127)
    last = max(segs, key=lambda s: (s.count("-") + s.count("_"), len(s)))
    last = re.sub(r"\.(html?|aspx?|php)$", "", last, flags=re.I)
    # drop trailing product ids such as -p-1a2b3c, -p-4422, -40113-p, -S2312
    last = re.sub(r"(-p)?-[a-z]?\d[\da-z]{2,}(-p)?$", "", last, flags=re.I)
    last = re.sub(r"-p-[\da-f]{4,}$", "", last, flags=re.I)
    return tokens(last.replace("-", " ").replace("_", " "))


def captures() -> pd.DataFrame:
    frames = []
    complete = {p.stem for p in CDX_DIR.glob("*/*.complete")}
    for p in CDX_DIR.glob("*/*.csv"):
        if p.stem in complete:
            d = pd.read_csv(p, dtype=str, usecols=["timestamp", "original", "mimetype", "statuscode"])
            frames.append(d.assign(domain=p.stem).rename(columns={"original": "url"}))
    for f in glob.glob("wayback_2026_*_domain_records_partial*.csv"):
        d = pd.read_csv(f, dtype=str, usecols=["domain", "timestamp", "original_url", "mimetype", "statuscode"])
        frames.append(d[~d.domain.isin(complete)].rename(columns={"original_url": "url"}))
    d = pd.concat(frames, ignore_index=True)
    d = d[(d.statuscode == "200") & d.mimetype.str.contains("html", na=False)]
    d = d[~d.url.str.contains(SKIP_EXT, na=False)]
    d["date"] = pd.to_datetime(d.timestamp.str[:8], format="%Y%m%d")
    print("hosts from full index:", sorted(complete))
    return d.drop_duplicates(["domain", "url", "date"])


def match_store(caps: pd.DataFrame, names: pd.Series) -> pd.DataFrame:
    name_tok = {n: tokens(n) for n in names.unique()}
    inv: dict[str, set[str]] = defaultdict(set)
    for n, ts in name_tok.items():
        for t in ts:
            inv[t].add(n)
    rows = []
    for url, g in caps.groupby("url"):
        st = slug_tokens(url)
        if len(st) < MIN_TOKENS:
            continue
        cand = set().union(*(inv.get(t, set()) for t in st))
        best, score = None, 0.0
        sn = numbers(st)
        for n in cand:
            nt = name_tok[n]
            if not sn <= numbers(nt):  # pack sizes must agree
                continue
            j = len(st & nt) / len(st | nt)
            if j > score:
                best, score = n, j
        if best and score >= MIN_JACCARD:
            rows += [(best, d, url, score) for d in g.date.unique()]
    return pd.DataFrame(rows, columns=["name", "date", "url", "jaccard"])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    caps = captures()
    panel = pd.read_parquet("data/processed/all_stores_regular.parquet", columns=["store", "name"])
    matched, listing = [], []
    for store, domain in STORE_DOMAIN.items():
        c = caps[caps.domain == domain]
        names = panel.loc[panel.store == store, "name"]
        m = match_store(c, names).assign(store=store)
        matched.append(m)
        lst = c[c.url.str.contains(LISTING_HINT, na=False)]
        listing.append(lst.groupby("date").size().rename("listing_pages").reset_index().assign(store=store))
        print(f"{store:24s} captures={len(c):7d} matched_urls={m.url.nunique():6d} "
              f"product_days={len(m.drop_duplicates(['name', 'date'])):6d}")
    pd.concat(matched).drop_duplicates(["store", "name", "date"]).to_parquet(OUT / "wayback_product_days.parquet")
    pd.concat(listing).to_parquet(OUT / "wayback_listing_days.parquet")


if __name__ == "__main__":
    main()
