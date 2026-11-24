"""
arima_sarima.py  —  ARIMA / SARIMA on monthly TÜİK inflation (statsmodels)

The "manual" route: orders are searched over an explicit grid with
statsmodels' SARIMAX, instead of letting pmdarima's auto_arima pick them.
ARIMA is the special case with no seasonal terms (P = Q = 0).

Pipeline
  1. Target: monthly inflation x_t = 100 * Δlog CPI_t (total CPI, 2025=100).
     Models are fitted on x_t; forecasts are converted back to the % change
     TÜİK publishes:  mom% = 100 * (exp(x/100) - 1).
  2. Split: the last TEST_MONTHS months are the test window, everything
     before (from --start) is training.
  3. Grid search on the training data:
        p, q ∈ 0..3     d ∈ {0, 1}  (on inflation, i.e. d = 1 or 2 on log CPI)
        P, Q ∈ 0..1     D = 0, s = 12
     d = 0 models get a constant, d = 1 models do not.
     AIC is only comparable between models with the same d (the likelihood
     is computed on a different series), so the top --top models by AIC are
     kept separately for each (type, d) group.
  4. Each candidate is evaluated on the test window with rolling one-step
     forecasts (re-estimated every month unless --no-refit), against two
     baselines: naive (next = this month) and seasonal naive (next = same
     month last year).
  5. Residual checks on the training fit: Ljung-Box (lags 12, 24),
     Jarque-Bera (normality), ARCH-LM (volatility clustering).
  6. The model with the lowest test RMSE is re-fitted on all data and
     forecasts the next 12 months (monthly and implied annual inflation).
     Note: choosing on the test window makes its RMSE slightly optimistic;
     compare methods on the full evaluation table, not only the winner.

Input:   data/processed/tuik_cpi_monthly.csv  (src.tuik.download_evds)
Outputs → reports/statsmodels/start_<YYYY-MM>/  (one folder per --start;
          PNGs tracked, CSVs git-ignored)
  grid_search.csv         every fitted order with AIC, BIC, convergence
  evaluation.csv          candidates + baselines: RMSE, MAE, 95% coverage,
                          residual-test p-values  (the table to compare with
                          auto-arima)
  test_forecasts.csv      one-step forecasts per test month for every model
  forecast_vs_actual.png  test window: actual vs best ARIMA, best SARIMA, naive
  residuals_best.png      residual diagnostics of the best model
  forecast_next12.csv/png next 12 months from the best model

Usage:
    uv run python -m src.statsmodels_models.arima_sarima
    uv run python -m src.statsmodels_models.arima_sarima --start 2019-01 --test-months 12
    uv run python -m src.statsmodels_models.arima_sarima --no-refit      # faster
"""

import argparse
import itertools
import os
import time
import warnings

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.stats.stattools import jarque_bera
from statsmodels.tsa.statespace.sarimax import SARIMAX

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_CSV = os.path.join(_ROOT, 'data', 'processed', 'tuik_cpi_monthly.csv')
OUT_DIR = os.path.join(_ROOT, 'reports', 'statsmodels')

P_RANGE = range(0, 4)
Q_RANGE = range(0, 4)
D_RANGE = (0, 1)
SP_RANGE = range(0, 2)
SQ_RANGE = range(0, 2)
SEASON = 12
ALPHA = 0.05          # 95% prediction intervals
BURN_IN = 13          # residuals dropped before diagnostics (initialisation)


# ── Data ─────────────────────────────────────────────────────────────────────

def load_inflation(start):
    df = pd.read_csv(DATA_CSV, index_col='date', parse_dates=True)
    cpi = df['cpi_total'].dropna().asfreq('MS')
    if cpi.isna().any():
        raise ValueError('cpi_total has gaps; re-run src.tuik.download_evds')
    x = (100 * np.log(cpi).diff()).dropna()
    x = x[x.index >= pd.Timestamp(start)]
    x.name = 'inflation_log'
    return x


def to_pct(x):
    """Log change ×100 → % change (the scale TÜİK publishes)."""
    return 100 * (np.exp(np.asarray(x, dtype=float) / 100) - 1)


# ── Models ───────────────────────────────────────────────────────────────────

def spec_name(order, sorder):
    p, d, q = order
    P, D, Q, s = sorder
    if P == 0 and Q == 0:
        return f'ARIMA({p},{d},{q})'
    return f'SARIMA({p},{d},{q})({P},{D},{Q}){s}'


def fit(y, order, sorder, start_params=None):
    trend = 'c' if order[1] == 0 else 'n'
    model = SARIMAX(y, order=order, seasonal_order=sorder, trend=trend)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = model.fit(disp=False, maxiter=200, start_params=start_params)
    return res


def grid_search(train):
    rows = []
    combos = [((p, d, q), (P, 0, Q, SEASON))
              for d, p, q, P, Q in itertools.product(D_RANGE, P_RANGE, Q_RANGE,
                                                     SP_RANGE, SQ_RANGE)]
    t0 = time.time()
    for i, (order, sorder) in enumerate(combos, 1):
        try:
            res = fit(train, order, sorder)
            rows.append({'model': spec_name(order, sorder),
                         'type': 'ARIMA' if sorder[0] == sorder[2] == 0 else 'SARIMA',
                         'order': order, 'seasonal_order': sorder,
                         'd': order[1], 'k_params': len(res.params),
                         'aic': res.aic, 'bic': res.bic,
                         'converged': bool(res.mle_retvals.get('converged', True))})
        except Exception as e:  # noqa: BLE001 — a failed order is just skipped
            rows.append({'model': spec_name(order, sorder), 'order': order,
                         'seasonal_order': sorder, 'd': order[1],
                         'aic': np.nan, 'bic': np.nan, 'converged': False,
                         'error': str(e)[:120]})
        if i % 16 == 0 or i == len(combos):
            print(f'  grid {i}/{len(combos)}  ({time.time() - t0:.0f}s)')
    return pd.DataFrame(rows)


def pick_candidates(grid, top):
    ok = grid[grid['converged'] & grid['aic'].notna()]
    return (ok.sort_values('aic')
              .groupby(['type', 'd'], group_keys=False)
              .head(top)
              .reset_index(drop=True))


def rolling_one_step(x, test_index, order, sorder, refit):
    """One-step forecasts for each test month, using data up to the month before."""
    first = x.index.get_loc(test_index[0])
    res = fit(x.iloc[:first], order, sorder)
    if not refit:
        # Keep the training parameters, run the filter over all data, and read
        # off the one-step-ahead predictions for the test months.
        full = res.apply(x)
        pred = full.get_prediction(start=test_index[0], end=test_index[-1])
        ci = pred.conf_int(alpha=ALPHA)
        return pred.predicted_mean.values, ci.iloc[:, 0].values, ci.iloc[:, 1].values, res

    means, lo, hi = [], [], []
    params = res.params
    for t in test_index:
        end = x.index.get_loc(t)
        r = fit(x.iloc[:end], order, sorder, start_params=params)
        params = r.params
        f = r.get_forecast(1)
        ci = f.conf_int(alpha=ALPHA)
        means.append(f.predicted_mean.iloc[0])
        lo.append(ci.iloc[0, 0])
        hi.append(ci.iloc[0, 1])
    return np.array(means), np.array(lo), np.array(hi), res


def residual_tests(res, d):
    resid = res.resid.iloc[BURN_IN + d:]
    lb = acorr_ljungbox(resid, lags=[12, 24], return_df=True)['lb_pvalue']
    return {'lb12_p': lb.loc[12], 'lb24_p': lb.loc[24],
            'jb_p': jarque_bera(resid)[1],
            'arch_p': _arch_p(resid)}


def _arch_p(resid):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', FutureWarning)   # return-type change notice
        return het_arch(resid, nlags=12)[1]


def metrics(actual, pred, lo=None, hi=None):
    err = np.asarray(pred) - np.asarray(actual)
    out = {'rmse': np.sqrt(np.mean(err ** 2)), 'mae': np.mean(np.abs(err)),
           'bias': np.mean(err)}
    if lo is not None:
        out['coverage95'] = np.mean((actual >= lo) & (actual <= hi))
    return out


# ── Plots ────────────────────────────────────────────────────────────────────

def plot_test(actual_pct, forecasts, best_arima, best_sarima, out_path):
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(actual_pct.index, actual_pct.values, 'o-', color='black', lw=2, label='Actual (TÜİK)')
    for name, color in ((best_arima, 'tab:blue'), (best_sarima, 'tab:orange')):
        if name is None:
            continue
        f = forecasts[name]
        ax.plot(f.index, f['pred'], 's--', color=color, label=name)
        ax.fill_between(f.index, f['lo'], f['hi'], color=color, alpha=0.12)
    ax.plot(actual_pct.index, forecasts['Naive']['pred'], ':', color='gray', label='Naive')
    ax.set_title('Test window: one-step forecasts of monthly inflation (%), 95% intervals',
                 loc='left', fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_next12(history_pct, fc, name, out_path):
    fig, ax = plt.subplots(figsize=(11, 5))
    hist = history_pct.iloc[-36:]
    ax.plot(hist.index, hist.values, color='black', lw=1.5, label='Actual (TÜİK)')
    ax.plot(fc.index, fc['mom_pct'], 'o-', color='tab:red', label=f'Forecast: {name}')
    ax.fill_between(fc.index, fc['mom_lo'], fc['mom_hi'], color='tab:red', alpha=0.15)
    ax.set_title('Monthly inflation (%): next 12 months, 95% interval', loc='left', fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--start', default='2005-02', help='first month of training data (YYYY-MM)')
    ap.add_argument('--test-months', type=int, default=12, help='length of the test window')
    ap.add_argument('--top', type=int, default=3,
                    help='candidates kept per (ARIMA/SARIMA, d) group, by AIC')
    ap.add_argument('--no-refit', action='store_true',
                    help='keep training parameters during the test window (faster)')
    args = ap.parse_args()
    refit = not args.no_refit
    out_dir = os.path.join(OUT_DIR, f'start_{args.start}')
    os.makedirs(out_dir, exist_ok=True)

    x = load_inflation(args.start)
    train, test = x.iloc[:-args.test_months], x.iloc[-args.test_months:]
    actual_pct = pd.Series(to_pct(test), index=test.index)
    print(f'Training {train.index[0]:%Y-%m}..{train.index[-1]:%Y-%m} ({len(train)} months), '
          f'test {test.index[0]:%Y-%m}..{test.index[-1]:%Y-%m} ({len(test)} months), '
          f'refit={refit}')

    # 1. Grid search
    print('\nGrid search on training data ...')
    grid = grid_search(train)
    grid.sort_values(['d', 'aic']).to_csv(os.path.join(out_dir, 'grid_search.csv'), index=False)
    cands = pick_candidates(grid, args.top)
    print(f'{grid["converged"].sum()}/{len(grid)} fits converged; '
          f'{len(cands)} candidates kept')

    # 2. Rolling evaluation
    print('\nRolling one-step evaluation on the test window ...')
    rows, forecasts, fits = [], {}, {}
    for _, c in cands.iterrows():
        mean, lo, hi, res = rolling_one_step(x, test.index, c['order'], c['seasonal_order'], refit)
        f = pd.DataFrame({'pred': to_pct(mean), 'lo': to_pct(lo), 'hi': to_pct(hi)},
                         index=test.index)
        forecasts[c['model']] = f
        fits[c['model']] = (res, c['order'], c['seasonal_order'])
        rows.append({'model': c['model'], 'type': c['type'], 'd': c['d'],
                     'aic': c['aic'], 'bic': c['bic'],
                     **metrics(actual_pct.values, f['pred'].values, f['lo'].values, f['hi'].values),
                     **residual_tests(res, c['d'])})
        print(f'  {c["model"]:<26} RMSE {rows[-1]["rmse"]:.3f}')

    # Baselines on the % scale
    all_pct = pd.Series(to_pct(x), index=x.index)
    for name, lag in (('Naive', 1), ('Seasonal naive', 12)):
        pred = all_pct.shift(lag).loc[test.index]
        forecasts[name] = pd.DataFrame({'pred': pred.values}, index=test.index)
        rows.append({'model': name, 'type': 'baseline',
                     **metrics(actual_pct.values, pred.values)})

    evaluation = pd.DataFrame(rows).sort_values('rmse').reset_index(drop=True)
    evaluation.round(4).to_csv(os.path.join(out_dir, 'evaluation.csv'), index=False)

    test_fc = pd.DataFrame({'actual': actual_pct})
    for name, f in forecasts.items():
        test_fc[name] = f['pred']
    test_fc.round(4).to_csv(os.path.join(out_dir, 'test_forecasts.csv'), index_label='date')

    show = ['model', 'rmse', 'mae', 'bias', 'coverage95', 'aic', 'lb12_p', 'arch_p']
    print('\n' + evaluation[show].round(3).to_string(index=False))

    # 3. Plots for the best of each type
    models_only = evaluation[evaluation['type'] != 'baseline']
    best_of = lambda t: (models_only[models_only['type'] == t]['model'].iloc[0]
                         if (models_only['type'] == t).any() else None)
    best_arima, best_sarima = best_of('ARIMA'), best_of('SARIMA')
    plot_test(actual_pct, forecasts, best_arima, best_sarima,
              os.path.join(out_dir, 'forecast_vs_actual.png'))

    best = models_only['model'].iloc[0]
    res_best, order, sorder = fits[best]
    fig = res_best.plot_diagnostics(figsize=(11, 8), lags=24)
    fig.suptitle(f'Residual diagnostics (training fit): {best}', fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, 'residuals_best.png'), dpi=130)
    plt.close(fig)

    # 4. Next 12 months from the best model, fitted on all data
    final = fit(x, order, sorder, start_params=res_best.params)
    f = final.get_forecast(12)
    ci = f.conf_int(alpha=ALPHA)
    mean_log = f.predicted_mean
    # Implied annual inflation: sum of the last 12 log changes (actual + forecast)
    path = pd.concat([x, mean_log])
    yoy = 100 * (np.exp(path.rolling(12).sum() / 100) - 1)
    fc = pd.DataFrame({'mom_pct': to_pct(mean_log),
                       'mom_lo': to_pct(ci.iloc[:, 0]), 'mom_hi': to_pct(ci.iloc[:, 1]),
                       'yoy_pct': yoy.loc[mean_log.index].values},
                      index=mean_log.index)
    fc.round(3).to_csv(os.path.join(out_dir, 'forecast_next12.csv'), index_label='date')
    plot_next12(all_pct, fc, best, os.path.join(out_dir, 'forecast_next12.png'))

    print(f'\nBest on test window: {best}  (best ARIMA: {best_arima}, best SARIMA: {best_sarima})')
    print('Next 12 months (% change):')
    print(fc.round(2).to_string())
    print(f'\nSaved → {out_dir}'.replace('→', '->'))


if __name__ == '__main__':
    main()
