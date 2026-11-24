"""
download_evds.py  —  Step 0: official monthly CPI and macro series from EVDS
Downloads TÜİK consumer price indices and two macro drivers from the CBRT
EVDS data service, for ARIMA / SARIMA / VARIMA modeling and for comparison
with the web-scraped index.

Series (all monthly):
  cpi_total        TÜİK CPI, general index (2025=100)
  cpi_01 … cpi_13  TÜİK CPI main groups, COICOP 2018 (2025=100) — the same
                   group codes the scrapers use (upstream Inflations/Codes/tuik_config.py)
  cpi_core_b/_c    core indicators B and C (2025=100)
  cpi_sa           seasonally adjusted general index (2025=100)
  cpi_2003         old general index (2003=100), still published; it starts
                   in 2003 whereas the 2025=100 series start in 2005
  usdtry           USD/TRY buying rate, monthly average
  funding_rate     CBRT weighted average cost of funding (%), monthly average;
                   the effective policy rate, available from 2011

TÜİK back-calculated the 2025=100 series to 2005, so no base-year linking is
needed. Inflation rates are derived from the index levels:
  mom_total   monthly change (%)
  yoy_total   annual change (%)

Output: data/processed/tuik_cpi_monthly.csv (git-ignored), one row per month.

Needs EVDS_API_KEY in the repo's .env (free key from evds2.tcmb.gov.tr →
Profile → API Key).

Usage:
    uv run python -m src.tuik.download_evds
"""

import os
import sys
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

# ── Paths ────────────────────────────────────────────────────────────────────
_THIS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _THIS_DIR.parents[1]              # repo root
OUTPUT_CSV = _PROJECT_ROOT / 'data' / 'processed' / 'tuik_cpi_monthly.csv'

# ── Settings ─────────────────────────────────────────────────────────────────
# EVDS moved its API from evds2.tcmb.gov.tr/service/evds/ (now returns HTML).
BASE_URL = 'https://evds3.tcmb.gov.tr/igmevdsms-dis/'
START = '01-01-2003'
CHUNK = 10   # series per request

# column → (EVDS code, monthly aggregation of higher-frequency data)
SERIES = {
    'cpi_total':    ('TP.TUKFIY2025.GENEL', 'last'),
    **{f'cpi_{g:02d}': (f'TP.TUKFIY2025.{g:02d}', 'last') for g in range(1, 14)},
    'cpi_core_b':   ('TP.FE25.OKTG03', 'last'),
    'cpi_core_c':   ('TP.FE25.OKTG04', 'last'),
    'cpi_sa':       ('TP.TUKFIYARND.OKTG01', 'last'),
    'cpi_2003':     ('TP.GENENDEKS.T1', 'last'),
    'usdtry':       ('TP.DK.USD.A.YTL', 'avg'),
    'funding_rate': ('TP.APIFON4', 'avg'),
}


def fetch(columns, key, end):
    codes = [SERIES[c][0] for c in columns]
    aggs = [SERIES[c][1] for c in columns]
    url = (f"{BASE_URL}series={'-'.join(codes)}&startDate={START}&endDate={end}"
           f"&type=json&frequency=5&aggregationTypes={'-'.join(aggs)}")
    r = requests.get(url, headers={'key': key, 'User-Agent': 'Mozilla/5.0'}, timeout=120)
    r.raise_for_status()
    try:
        items = r.json()['items']
    except (ValueError, KeyError):
        raise RuntimeError(f'Unexpected EVDS response ({r.status_code}): {r.text[:200]}')

    df = pd.DataFrame(items)
    df['date'] = pd.to_datetime(df['Tarih'], format='%Y-%m')
    df = df.set_index('date')
    out = pd.DataFrame(index=df.index)
    for col, code in zip(columns, codes):
        field = code.replace('.', '_')
        out[col] = pd.to_numeric(df[field], errors='coerce') if field in df else float('nan')
    return out


def main():
    load_dotenv(_PROJECT_ROOT / '.env')
    key = os.environ.get('EVDS_API_KEY')
    if not key:
        sys.exit('EVDS_API_KEY not found in .env')

    end = pd.Timestamp.today().strftime('%d-%m-%Y')
    cols = list(SERIES)
    parts = [fetch(cols[i:i + CHUNK], key, end) for i in range(0, len(cols), CHUNK)]
    df = pd.concat(parts, axis=1).sort_index()
    # Drop trailing months that have no CPI yet (FX / rates run ahead).
    df = df.loc[:df['cpi_total'].last_valid_index()]

    df['mom_total'] = 100 * df['cpi_total'].pct_change(fill_method=None)
    df['yoy_total'] = 100 * df['cpi_total'].pct_change(12, fill_method=None)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, float_format='%.4f')

    print(f'Saved -> {OUTPUT_CSV}')
    summary = pd.DataFrame({
        'code': {c: SERIES[c][0] for c in cols},
        'first': {c: df[c].first_valid_index() for c in cols},
        'last': {c: df[c].last_valid_index() for c in cols},
        'n': df[cols].notna().sum(),
    })
    summary['first'] = pd.to_datetime(summary['first']).dt.strftime('%Y-%m')
    summary['last'] = pd.to_datetime(summary['last']).dt.strftime('%Y-%m')
    print(summary.to_string())
    print('\nLast 6 months:')
    print(df[['cpi_total', 'mom_total', 'yoy_total', 'usdtry', 'funding_rate']].tail(6)
          .to_string(float_format='%.2f'))


if __name__ == '__main__':
    main()
