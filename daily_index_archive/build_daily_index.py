"""
build_daily_index.py  —  Step 1: daily price-index series from scraped data
Turns the daily store CSVs in InflationItems/Datas into one chained daily
index per TÜİK category plus a TÜİK-weighted total, for ARIMA / SARIMA /
VARIMA modeling.

Loading, product matching and deduplication follow
Inflations/Codes/turkey_inflation.py, so the series uses the same
methodology as the published index. What differs:

  Gaps        Stores miss days. Each store is compared with its own most
              recent earlier file (at most MAX_GAP_DAYS back), not strictly
              with yesterday.
  Aggregation Daily product changes are combined with a geometric mean
              (Jevons). Chaining an arithmetic mean (Carli) day after day
              drifts upward, which a geometric mean avoids.
  Basket      The total uses a FIXED set of categories (CORE_CATEGORIES),
              weighted by TÜİK 2026 weights renormalised over that set.
              Letting categories enter as they appear would put jumps in
              the series. The total starts on the first day all are present.
  Rent        Group 04 is excluded (listings are not repeat-priced items).
  Outliers    Filtered symmetrically on the log ratio (see MAX_LOG_CHANGE).

Output (Forecasting/Datas/daily_index.csv), one row per day:
  chg_<code>  daily log change ×100 (≈ % change); NaN if no match that day
  idx_<code>  chained index, 100 on the category's first day
  n_<code>    products matched that day
  for codes in CORE_CATEGORIES and 'total'.

Usage:
    python Forecasting/Codes/00_DataPreparation/build_daily_index.py
    python Forecasting/Codes/00_DataPreparation/build_daily_index.py --start 2026-03-01 --end 2026-10-23
"""

import argparse
import importlib.util
import logging
import re
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ── Paths ────────────────────────────────────────────────────────────────────
_THIS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _THIS_DIR.parents[2]              # InflationResearchStudy/
OUTPUT_CSV = _PROJECT_ROOT / 'Forecasting' / 'Datas' / 'daily_index.csv'


def _import_turkey_inflation():
    """Load Inflations/Codes/turkey_inflation.py by path (it is not a package)."""
    path = _PROJECT_ROOT / 'Inflations' / 'Codes' / 'turkey_inflation.py'
    spec = importlib.util.spec_from_file_location('turkey_inflation', path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)   # it adds its own folder to sys.path for tuik_config
    return module


ti = _import_turkey_inflation()
TUIK_WEIGHTS = ti.TUIK_WEIGHTS

# ── Settings ─────────────────────────────────────────────────────────────────
# Categories with continuous daily data since spring 2026 (see README coverage).
CORE_CATEGORIES = ['01', '03', '05', '08', '13']
EXCLUDED_CATEGORIES = {'04'}
# A store's previous file older than this is not used as a comparison base.
MAX_GAP_DAYS = 7
# Category-days with fewer matched products than this are treated as missing.
MIN_PRODUCTS = 30
# Outlier filter, symmetric in log terms: drop changes beyond ×1.8 or ÷1.8.
# turkey_inflation.py drops |change| > 80%, which keeps a −50% sale price (×0.5)
# but drops the +100% return to full price (×2); chained daily, that drags the
# index down.
MAX_LOG_CHANGE = 100 * np.log(1.8)

_DATE_RE = re.compile(r'(\d{4}-\d{2}-\d{2})')


def available_dates():
    """All dates that appear in a data file name under InflationItems/Datas."""
    dates = set()
    for f in ti._DATA_ROOT.rglob('*.csv'):
        m = _DATE_RE.search(f.name)
        if m:
            dates.add(m.group(1))
    return sorted(pd.to_datetime(sorted(dates), errors='coerce').dropna())


def daily_category_changes(cur, past):
    """
    Geometric-mean (Jevons) log change ×100 per category between two pools.
    Matching keys and the two-stage dedup follow turkey_inflation._compute_metrics;
    the outlier filter is applied symmetrically on the log ratio instead (see
    MAX_LOG_CHANGE).
    """
    keys = ['store', 'canonical_key', 'tuik_category', 'sector']
    matched = cur.merge(past[keys + ['price']].rename(columns={'price': 'past_price'}),
                        on=keys, how='inner')
    if matched.empty:
        return {}, {}
    matched['log_rel'] = 100 * np.log(matched['price'] / matched['past_price'])
    matched = matched[matched['log_rel'].abs() <= MAX_LOG_CHANGE]

    # Dedup: average across stores, then across sectors sharing a TÜİK category.
    products = (matched
                .groupby(['canonical_key', 'tuik_category', 'sector'])['log_rel'].mean()
                .groupby(['canonical_key', 'tuik_category']).mean())
    grouped = products.groupby(level='tuik_category')
    return grouped.mean().to_dict(), grouped.size().to_dict()


def build(start, end):
    dates = [d for d in available_dates() if start <= d <= end]
    print(f'{len(dates)} dates with files: {dates[0].date()} → {dates[-1].date()}', flush=True)

    last_seen = {}   # store → (date, DataFrame of that store's products)
    rows = []
    for i, day in enumerate(dates, 1):
        day_str = day.strftime('%Y-%m-%d')
        pool, _, _ = ti._load_all_stores(day_str)
        pool = pool[~pool['tuik_category'].isin(EXCLUDED_CATEGORIES)]

        # Comparison base: each store's own most recent earlier file.
        cutoff = day - timedelta(days=MAX_GAP_DAYS)
        today_stores = set(pool['store'])
        past_frames = [df for store, (d, df) in last_seen.items()
                       if store in today_stores and d >= cutoff]
        past = pd.concat(past_frames, ignore_index=True) if past_frames else pd.DataFrame()

        changes, counts = daily_category_changes(pool, past) if not past.empty else ({}, {})
        row = {'date': day}
        for code in CORE_CATEGORIES:
            n = counts.get(code, 0)
            row[f'chg_{code}'] = changes.get(code) if n >= MIN_PRODUCTS else np.nan
            row[f'n_{code}'] = n
        rows.append(row)

        for store, df in pool.groupby('store'):
            last_seen[store] = (day, df)

        if i % 20 == 0 or i == len(dates):
            print(f'  {i}/{len(dates)}  {day_str}', flush=True)

    df = pd.DataFrame(rows).set_index('date').asfreq('D')
    return add_total_and_indices(df)


def add_total_and_indices(df):
    w = pd.Series({c: TUIK_WEIGHTS[c]['weight'] for c in CORE_CATEGORIES})
    w = w / w.sum()

    chg = df[[f'chg_{c}' for c in CORE_CATEGORIES]]
    chg.columns = CORE_CATEGORIES
    # Total only on days every core category has a change (fixed basket).
    df['chg_total'] = chg.mul(w).sum(axis=1).where(chg.notna().all(axis=1))
    df['n_total'] = df[[f'n_{c}' for c in CORE_CATEGORIES]].sum(axis=1)

    for code in CORE_CATEGORIES + ['total']:
        c = df[f'chg_{code}']
        first = c.first_valid_index()
        if first is None:
            df[f'idx_{code}'] = np.nan
            continue
        # Index = 100 on the day before the first change; missing days hold the level.
        level = 100 * np.exp(c.loc[first:].fillna(0).cumsum() / 100)
        df[f'idx_{code}'] = level.reindex(df.index)
    return df


def main():
    parser = argparse.ArgumentParser(description='Build daily chained price indices.')
    parser.add_argument('--start', default='2026-01-01')
    parser.add_argument('--end', default=None, help='YYYY-MM-DD (default: today)')
    args = parser.parse_args()

    logging.basicConfig(level=logging.ERROR)
    start = pd.Timestamp(args.start)
    end = pd.Timestamp(args.end) if args.end else pd.Timestamp.today().normalize()

    df = build(start, end)
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, float_format='%.6f')

    print(f'\nSaved → {OUTPUT_CSV}')
    summary = pd.DataFrame({
        'first_day': {c: df[f'chg_{c}'].first_valid_index() for c in CORE_CATEGORIES + ['total']},
        'valid_days': {c: df[f'chg_{c}'].notna().sum() for c in CORE_CATEGORIES + ['total']},
        'missing_days': {c: df[f'chg_{c}'].loc[df[f'chg_{c}'].first_valid_index():].isna().sum()
                         for c in CORE_CATEGORIES + ['total']},
        'cum_change_%': {c: df[f'idx_{c}'].dropna().iloc[-1] - 100 for c in CORE_CATEGORIES + ['total']},
    })
    print(summary.to_string(float_format='%.2f'))


if __name__ == '__main__':
    main()
