"""Query the Wayback CDX API for every retailer host in the source->domain map.

Reads  scratch src_domains.json  (source folder -> candidate hosts)
Writes data/raw/wayback_cdx/<host>.csv  (one row per URL per day, status 200 HTML)
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "wayback_cdx"
UA = "academic-price-index-research (non-commercial)"
LIMIT = 40000


def cdx(host: str) -> list[list[str]]:
    q = {
        "url": host,
        "matchType": "domain",
        "from": "20260101",
        "to": "20261115",
        "output": "json",
        "fl": "timestamp,original,mimetype,statuscode,digest",
        "filter": ["statuscode:200", "mimetype:text/html", "!original:.*(analytics|collect|favicon|/rest/|\\.js|\\.css).*"],
        "collapse": "timestamp:8",
        "limit": str(LIMIT),
    }
    url = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(q, doseq=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180) as r:
                data = json.loads(r.read().decode("utf-8") or "[]")
            return data[1:] if data else []
        except Exception as e:  # noqa: BLE001
            print("  retry", host, attempt, repr(e)[:80], flush=True)
            time.sleep(10 * (attempt + 1))
    return []


def main(map_path: str, hostlist: str | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.load(open(map_path, encoding="utf-8"))
    hosts = sorted({h.removeprefix("www.") for v in m.values() for h in v[:2]})
    if hostlist:
        keep = [x.strip() for x in open(hostlist, encoding="utf-8") if x.strip()]
        hosts = [h for h in keep if h in set(hosts)]
    print(len(hosts), "hosts", flush=True)
    for i, h in enumerate(hosts):
        f = OUT / f"{h}.csv"
        if f.exists():
            continue
        rows = cdx(h)
        import csv
        with open(f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["timestamp", "original", "mimetype", "statuscode", "digest"])
            w.writerows(rows)
        print(f"[{i + 1}/{len(hosts)}] {h}: {len(rows)} rows", flush=True)
        time.sleep(3)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
