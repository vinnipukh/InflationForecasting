"""
stationarity.py  —  Step 1b: exploratory plots and unit-root tests
Reads Forecasting/Datas/daily_index.csv (built by build_daily_index.py) and
reports, for each category and the total:
  - log index level   (expected: non-stationary, trending with prices)
  - daily change      (the series we model; expected: stationary)
using
  - ADF  (H0: unit root      → small p-value = stationary)
  - KPSS (H0: stationary     → small p-value = NOT stationary)

The verdict tells you the differencing order d for ARIMA and which
transformation to feed into VARIMA. ACF/PACF plots of the daily change
give starting values for p and q; ACF of squared changes checks for
volatility clustering left in the residuals.

Usage:
    python Forecasting/Codes/00_DataPreparation/stationarity.py
"""

import os
import warnings

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from statsmodels.tools.sm_exceptions import InterpolationWarning
from statsmodels.tsa.stattools import adfuller, kpss

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_FORECASTING_DIR = os.path.dirname(os.path.dirname(_THIS_DIR))
DATA_CSV = os.path.join(_FORECASTING_DIR, 'Datas', 'daily_index.csv')
OUT_DIR = os.path.join(_FORECASTING_DIR, 'Outputs')

CODES = ['01', '03', '05', '08', '13', 'total']
NAMES = {'01': 'Food', '03': 'Clothing', '05': 'Furnishings',
         '08': 'Communication', '13': 'Personal care', 'total': 'Total (weighted)'}
ALPHA = 0.05


def unit_root_tests(s):
    s = s.dropna()
    with warnings.catch_warnings():
        # KPSS p-values are capped at 0.01 / 0.10, and statsmodels 0.15 warns
        # about a future return-type change; both warnings are just noise.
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


def main():
    df = pd.read_csv(DATA_CSV, index_col='date', parse_dates=True)
    codes = [c for c in CODES if df[f'chg_{c}'].notna().sum() > 30]
    os.makedirs(OUT_DIR, exist_ok=True)

    # ── Tests ────────────────────────────────────────────────────────────────
    rows = []
    for c in codes:
        # Tests need a gap-free series: use the span from the first valid day,
        # with missing days in the change series dropped.
        level = np.log(df[f'idx_{c}'].dropna())
        for label, s in ((f'log index {NAMES[c]}', level),
                         (f'daily change {NAMES[c]}', df[f'chg_{c}'])):
            adf_p, kpss_p, verdict = unit_root_tests(s)
            rows.append({'series': label, 'n': s.notna().sum(),
                         'adf_p': round(adf_p, 4), 'kpss_p': round(kpss_p, 4),
                         'verdict': verdict})
    results = pd.DataFrame(rows)
    results.to_csv(os.path.join(OUT_DIR, 'stationarity_tests.csv'), index=False)
    print(results.to_string(index=False))

    # ── Plots: index levels and daily changes ────────────────────────────────
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    for c in codes:
        lw = 2.2 if c == 'total' else 1.0
        ax1.plot(df.index, df[f'idx_{c}'], lw=lw, label=NAMES[c])
    ax1.set_title('Chained daily price index (100 = first day)', loc='left', fontsize=10)
    ax1.legend(fontsize=8, ncol=3)
    ax1.grid(alpha=0.3)
    ax2.plot(df.index, df['chg_total'], lw=1.0, color='black')
    ax2.set_title('Total: daily change (log ×100)', loc='left', fontsize=10)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'series.png'), dpi=130)

    # ── Plots: ACF / PACF of the total's daily change, ACF of its square ─────
    chg = df['chg_total'].dropna()
    fig, axes = plt.subplots(3, 1, figsize=(11, 9))
    plot_acf(chg, lags=30, ax=axes[0], title='ACF — daily change (total)')
    plot_pacf(chg, lags=30, ax=axes[1], method='ywm', title='PACF — daily change (total)')
    plot_acf((chg - chg.mean()) ** 2, lags=30, ax=axes[2],
             title='ACF — squared daily change (volatility clustering)')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, 'acf_pacf_total.png'), dpi=130)

    print(f'\nSaved tests and plots → {OUT_DIR}')


if __name__ == '__main__':
    main()
