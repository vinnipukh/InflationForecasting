"""Rank retailer hosts by whether their archived pages contain prices.

For each host: cheap CDX query (<=300 captures, 2026, 200 HTML), sample up to
4 non-root pages, fetch the raw archived HTML, test for price patterns.
Writes data/raw/wayback_probe.csv (host, n_cdx, tested, with_price, example_url).
"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "wayback_probe.csv"
UA = "academic-price-index-research (non-commercial)"
PRICE = re.compile(
    r'(\d{1,6}[.,]\d{2})\s*(?:₺|TL|&#8378;|&nbsp;TL)|(?:₺|TL)\s*(\d{1,6}[.,]\d{2})'
    r'|"price"\s*:\s*"?(\d+[.,]?\d*)|itemprop="price"[^>]*content="([\d.,]+)'
    r'|product:price:amount"[^>]*content="([\d.,]+)|data-price="([\d.,]+)'
)


def get(url: str, timeout=90) -> str | None:
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:  # noqa: BLE001
            time.sleep(5 * (a + 1))
    return None


def probe(host: str):
    q = {
        "url": host, "matchType": "domain", "from": "20260101", "to": "20261115", "output": "json",
        "fl": "timestamp,original", "filter": ["statuscode:200", "mimetype:text/html",
        "!original:.*(analytics|collect|favicon|/rest/|\\.js|\\.css).*"], "collapse": "urlkey", "limit": "300",
    }
    raw = get("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(q, doseq=True), 120)
    try:
        rows = json.loads(raw)[1:] if raw else []
    except Exception:  # noqa: BLE001
        rows = []
    deep = [r for r in rows if urllib.parse.urlparse(r[1]).path.strip("/").count("/") >= 0
            and len(urllib.parse.urlparse(r[1]).path.strip("/")) > 3]
    random.seed(1)
    sample = random.sample(deep, min(4, len(deep)))
    ok, ex = 0, ""
    for ts, u in sample:
        h = get(f"https://web.archive.org/web/{ts}id_/{u}")
        if h and PRICE.search(h):
            ok += 1
            ex = ex or u
        time.sleep(1)
    return host, len(rows), len(sample), ok, ex


def main(map_path: str) -> None:
    m = json.load(open(map_path, encoding="utf-8"))
    hosts = sorted({h.removeprefix("www.") for v in m.values() for h in v[:2]})
    done = set()
    if OUT.exists():
        done = {r[0] for r in csv.reader(open(OUT, encoding="utf-8"))}
    todo = [h for h in hosts if h not in done]
    print(len(todo), "hosts to probe", flush=True)
    new = not OUT.exists()
    with open(OUT, "a", newline="", encoding="utf-8") as fh, ThreadPoolExecutor(3) as ex:
        w = csv.writer(fh)
        if new:
            w.writerow(["host", "n_cdx", "tested", "with_price", "example_url"])
        for res in ex.map(probe, todo):
            w.writerow(res)
            fh.flush()
            print(res, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
