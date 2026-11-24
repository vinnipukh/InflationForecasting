"""
explore.py  —  Step 2: understand the monthly TÜİK CPI before modeling
Reads data/processed/tuik_cpi_monthly.csv (built by src.tuik.download_evds) and
writes plots and tables to reports/tuik_monthly/ (PNGs tracked, CSVs git-ignored):

  series.png           log CPI, monthly and annual inflation, USD/TRY, policy rate
  groups_yoy.png       annual inflation of the 13 COICOP groups
  seasonality.png      monthly inflation by calendar month + STL decomposition
  acf_pacf.png         ACF/PACF of monthly inflation, 36 lags (seasonal lags 12/24/36)
  stationarity_tests.csv
                       ADF / KPSS on log level, diff 1, diff 12 and diff 1 + diff 12 for the total,
                       core B/C and each group, plus the d and D that
                       pmdarima's ndiffs / nsdiffs suggest
  summary.csv          observations, first/last month, mean and std of
                       monthly inflation per series

What to read off for each method:
  ARIMA   d from the stationarity table, p/q from the ACF/PACF cut-offs
  SARIMA  D from nsdiffs and the spikes at lags 12/24/36, P/Q from the same
  VARIMA  which transformations make all series stationary together

Monthly inflation is the log change ×100, the same scale as the daily index.
The 2025=100 index starts in 2005-01; earlier months are dropped.

Usage:
    uv run python -m src.tuik.explore
"""

import os
import warnings

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pmdarima.arima import ndiffs, nsdiffs
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.tools.sm_exceptions import InterpolationWarning
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import adfuller, kpss

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_CSV = os.path.join(_ROOT, 'data', 'processed', 'tuik_cpi_monthly.csv')
OUT_DIR = os.path.join(_ROOT, 'reports', 'tuik_monthly')

GROUPS = {
    '01': 'Food & non-alcoholic beverages', '02': 'Alcohol & tobacco',
    '03': 'Clothing & footwear', '04': 'Housing', '05': 'Furnishings',
    '06': 'Health', '07': 'Transport', '08': 'Information & communication',
    '09': 'Recreation & culture', '10': 'Education',
    '11': 'Restaurants & accommodation', '12': 'Insurance & financial services',
    '13': 'Personal care & misc.',
}
SERIES = {'cpi_total': 'Total', 'cpi_core_b': 'Core B', 'cpi_core_c': 'Core C',
          **{f'cpi_{k}': f'{k} {v}' for k, v in GROUPS.items()}}
ALPHA = 0.05
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
          'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def load():
    df = pd.read_csv(DATA_CSV, index_col='date', parse_dates=True)
    df = df[df['cpi_total'].notna()].asfreq('MS')
    if df['cpi_total'].isna().any():
        raise ValueError('cpi_total has gaps inside the sample; re-run src.tuik.download_evds')
    return df


def unit_root_tests(s):
    s = s.dropna()
    with warnings.catch_warnings():
        # KPSS p-values are capped at 0.01 / 0.10, and statsmodels warns about
        # a future return-type change; both warnings are just noise here.
        warnings.simplefilter('ignore', InterpolationWarning)
        warnings.simplefilter('ignore', FutureWarning)
        adf_p = adfuller(s, autolag='AIC')[1]
        kpss_p = kpss(s, regression='c', nlags='auto')[1]
    if adf_p < ALPHA and kpss_p >= ALPHA:
        verdict = 'stationary'
    elif adf_p >= ALPHA and kpss_p < ALPHA:
        verdict = 'non-stationary'
    else:
        verdict = 'inconclusive'
    return adf_p, kpss_p, verdict


def stationarity_table(df):
    rows = []
    for col, name in SERIES.items():
        log_level = np.log(df[col].dropna())
        transforms = {
            'log level': log_level,
            'diff 1 (monthly)': log_level.diff(),
            'diff 12 (annual)': log_level.diff(12),
            'diff 1 + diff 12': log_level.diff().diff(12),
        }
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            d = ndiffs(log_level, alpha=ALPHA, test='kpss')
            D = nsdiffs(log_level.diff().dropna(), m=12, test='ocsb')
        for label, s in transforms.items():
            adf_p, kpss_p, verdict = unit_root_tests(s)
            rows.append({'series': name, 'transform': label,
                         'n': int(s.notna().sum()),
                         'adf_p': round(adf_p, 4), 'kpss_p': round(kpss_p, 4),
                         'verdict': verdict,
                         'ndiffs_d': d, 'nsdiffs_D': D})
    return pd.DataFrame(rows)


def summary_table(mom):
    rows = []
    for col, name in SERIES.items():
        s = mom[col].dropna()
        rows.append({'series': name, 'n': len(s),
                     'first': s.index.min().strftime('%Y-%m'),
                     'last': s.index.max().strftime('%Y-%m'),
                     'mom_mean': round(s.mean(), 3), 'mom_std': round(s.std(), 3),
                     'mom_last12_mean': round(s.iloc[-12:].mean(), 3)})
    return pd.DataFrame(rows)


def plot_series(df, mom, yoy):
    fig, axes = plt.subplots(4, 1, figsize=(11, 12), sharex=True)
    axes[0].plot(df.index, np.log(df['cpi_total']), color='black')
    axes[0].set_title('log CPI (2025=100)', loc='left', fontsize=10)
    axes[1].bar(mom.index, mom['cpi_total'], width=25, color='tab:blue')
    axes[1].set_title('Monthly inflation, total (log change ×100)', loc='left', fontsize=10)
    axes[2].plot(yoy.index, yoy['cpi_total'], color='black', lw=2, label='Total')
    axes[2].plot(yoy.index, yoy['cpi_core_b'], lw=1, label='Core B')
    axes[2].plot(yoy.index, yoy['cpi_core_c'], lw=1, label='Core C')
    axes[2].legend(fontsize=8)
    axes[2].set_title('Annual inflation (log change ×100)', loc='left', fontsize=10)
    axes[3].plot(df.index, df['usdtry'], color='tab:green', label='USD/TRY')
    axes[3].set_ylabel('USD/TRY')
    ax_r = axes[3].twinx()
    ax_r.plot(df.index, df['funding_rate'], color='tab:red', label='CBRT funding rate')
    ax_r.set_ylabel('funding rate, %')
    axes[3].set_title('USD/TRY (left) and CBRT funding rate (right, from 2011)',
                      loc='left', fontsize=10)
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'series.png'), dpi=130)
    plt.close(fig)


def plot_groups(yoy):
    fig, axes = plt.subplots(5, 3, figsize=(13, 14), sharex=True)
    for ax, (k, name) in zip(axes.flat, GROUPS.items()):
        ax.plot(yoy.index, yoy['cpi_total'], color='lightgray', lw=1)
        ax.plot(yoy.index, yoy[f'cpi_{k}'], lw=1.2)
        ax.set_title(f'{k} {name}', fontsize=9)
        ax.grid(alpha=0.3)
    for ax in list(axes.flat)[len(GROUPS):]:
        ax.axis('off')
    fig.suptitle('Annual inflation by COICOP group (grey = total)', fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'groups_yoy.png'), dpi=130)
    plt.close(fig)


def plot_seasonality(mom):
    s = mom['cpi_total'].dropna()
    fig = plt.figure(figsize=(11, 12))
    ax0 = fig.add_subplot(5, 1, 1)
    by_month = [s[s.index.month == m].values for m in range(1, 13)]
    ax0.boxplot(by_month, tick_labels=MONTHS)
    ax0.set_title('Monthly inflation by calendar month, total', loc='left', fontsize=10)
    ax0.grid(alpha=0.3)

    # STL of monthly inflation; robust=True keeps the 2021-2023 spikes from
    # distorting the seasonal pattern. Seasonal window 13 months.
    res = STL(s, period=12, robust=True, seasonal=13).fit()
    for i, (part, label) in enumerate(((res.observed, 'observed'),
                                       (res.trend, 'trend'),
                                       (res.seasonal, 'seasonal'),
                                       (res.resid, 'residual')), start=2):
        ax = fig.add_subplot(5, 1, i)
        ax.plot(part.index, part.values, lw=1, color='black' if i == 2 else None)
        ax.set_title(f'STL of monthly inflation — {label}', loc='left', fontsize=10)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'seasonality.png'), dpi=130)
    plt.close(fig)
    return res


def plot_acf_pacf(mom):
    s = mom['cpi_total'].dropna()
    fig, axes = plt.subplots(2, 1, figsize=(11, 7))
    plot_acf(s, lags=36, ax=axes[0], title='ACF — monthly inflation, total')
    plot_pacf(s, lags=36, ax=axes[1], method='ywm', title='PACF — monthly inflation, total')
    for ax in axes:
        for lag in (12, 24, 36):
            ax.axvline(lag, color='tab:red', alpha=0.3, lw=3)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'acf_pacf.png'), dpi=130)
    plt.close(fig)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    df = load()
    cols = list(SERIES)
    mom = np.log(df[cols]).diff() * 100
    yoy = np.log(df[cols]).diff(12) * 100

    summary = summary_table(mom)
    summary.to_csv(os.path.join(OUT_DIR, 'summary.csv'), index=False)
    print(summary.to_string(index=False))

    tests = stationarity_table(df)
    tests.to_csv(os.path.join(OUT_DIR, 'stationarity_tests.csv'), index=False)
    print('\n' + tests[tests['series'].isin(['Total', 'Core B', 'Core C'])]
          .to_string(index=False))

    plot_series(df, mom, yoy)
    plot_groups(yoy)
    stl = plot_seasonality(mom)
    plot_acf_pacf(mom)

    var_resid = np.var(stl.resid)
    strength = max(0.0, 1 - var_resid / np.var(stl.seasonal + stl.resid))
    print(f'\nSeasonal strength of monthly inflation (STL, 0-1): {strength:.2f}')
    print(f'Saved tables and plots -> {OUT_DIR}')


if __name__ == '__main__':
    main()
