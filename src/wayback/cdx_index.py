"""Build a complete Wayback Machine CDX index for every tracked host.

For each host in wayback_2026_root_snapshots.csv, list every capture of the
domain (all subdomains and paths) between --from and --to, following the CDX
resumeKey until the listing is exhausted. One CSV per host is written to
data/raw/wayback/cdx/<category>/<host>.csv; a host whose file is marked complete
is skipped on rerun, so the script can be stopped and restarted.

    uv run python -m src.wayback.cdx_index --from 20260101 --to 20261120
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import requests

CDX = "https://web.archive.org/cdx/search/cdx"
FIELDS = ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"]
OUT = Path("data/raw/wayback/cdx")
UA = {"User-Agent": "inflation-research-cdx-client/0.1"}
PAGE = 25_000


def hosts(path: Path) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8") as f:
        return sorted({(r["category"], r["host"]) for r in csv.DictReader(f)})


def get(params: dict, session: requests.Session) -> list[list[str]]:
    for attempt in range(8):
        try:
            r = session.get(CDX, params=params, headers=UA, timeout=180)
            if r.status_code == 200:
                return r.json() if r.text.strip() else []
            wait = 60 if r.status_code == 429 else 10 * (attempt + 1)
            print(f"    HTTP {r.status_code}, retry in {wait}s", flush=True)
        except (requests.RequestException, ValueError) as e:
            wait = 10 * (attempt + 1)
            print(f"    {type(e).__name__}, retry in {wait}s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"CDX failed for {params}")


def index_host(category: str, host: str, start: str, end: str, session: requests.Session) -> int:
    dest = OUT / category / f"{host}.csv"
    done = dest.with_suffix(".complete")
    if done.exists():
        return -1
    dest.parent.mkdir(parents=True, exist_ok=True)
    params = {
        "url": host, "matchType": "domain", "from": start, "to": end,
        "output": "json", "limit": PAGE, "showResumeKey": "true",
    }
    n = 0
    with dest.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        while True:
            rows = get(params, session)
            if not rows:
                break
            resume = None
            # With showResumeKey the last two rows are [] and [resumeKey].
            if len(rows) >= 2 and rows[-2] == []:
                resume = rows[-1][0]
                rows = rows[:-2]
            body = rows[1:] if rows and rows[0] == FIELDS else rows
            w.writerows(body)
            n += len(body)
            print(f"    {host}: {n} rows", flush=True)
            if not resume:
                break
            params["resumeKey"] = resume
            time.sleep(2)
    done.write_text(str(n))
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="20260101")
    ap.add_argument("--to", dest="end", required=True)
    ap.add_argument("--hosts", default="wayback_2026_root_snapshots.csv")
    a = ap.parse_args()
    s = requests.Session()
    for category, host in hosts(Path(a.hosts)):
        print(f"[{category}] {host}", flush=True)
        n = index_host(category, host, a.start, a.end, s)
        print(f"  -> {'skipped (complete)' if n < 0 else f'{n} captures'}", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()
