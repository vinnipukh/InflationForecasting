"""One pooled linear regression for all Gurmar products, minimal features (one per signal family).

Same target / weights / blocks / metrics as Phase 1: OLS on clipped ``target_pct_change``, weighted by ``base_price``.
Missing history (no 7d / 30d window yet) → 0 = "no movement".

Usage: python -m src.models.classical_ml.linear_run
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LinearRegression

from src.evaluation import metrics as M
from src.models.classical_ml import phase1 as P
from src.preprocessing.features import feature_columns

log = logging.getLogger("linear_run")

FEATURES = [
    "on_sale_lag1",        # sale yesterday → price reverts up
    "ratio_lag1_mean30",   # deviation from 30-day mean → mean reversion
    "price_momentum_7d",   # recent trend
    "tuik_food_3m_cum",    # macro food inflation (released, lagged)
]


def design(frame: pd.DataFrame) -> pd.DataFrame:
    X = frame[FEATURES].fillna(0)
    price_feats = ["ratio_lag1_mean30", "price_momentum_7d"]
    X[price_feats] = X[price_feats].clip(-P.CLIP, P.CLIP)  # same artifact clip as the target
    return X


def main() -> pd.DataFrame:
    processed = Path("data/processed")
    feat = pd.read_parquet(processed / "gurmar_features.parquet")
    blocks = json.loads((processed / "gurmar_blocks.json").read_text())["blocks"]
    best = json.loads(Path("configs/phase1_best_params.json").read_text())
    lgbm_runs = {  # label: (model, features, categorical)
        "lightgbm_all": ("lightgbm", feature_columns(), True),
        "lightgbm_hurdle_all": ("lightgbm_hurdle", feature_columns(), True),
        "lightgbm_4feat": ("lightgbm", FEATURES, False),
    }

    rows, coefs = [], []
    for block in blocks:
        train = P.split_rows(feat, block["train_start"], block["train_end"])
        train = train[~train["in_outage"]]
        test = P.split_rows(feat, block["test_start"], block["test_end"])
        _, y, w = P.xyw(train, [], categorical=False)

        model = LinearRegression().fit(design(train), y, sample_weight=w)
        coefs.append({"block": block["block"], "intercept": model.intercept_, **dict(zip(FEATURES, model.coef_))})

        for base_name, base_pred in M.baselines(test).items():
            rows.append(M.evaluate(test, base_pred, base_name).assign(block=block["block"]))
        pct = model.predict(design(test))
        rows.append(M.evaluate(test, P.to_price(test, pct), "linear_pooled").assign(block=block["block"]))
        log.info("%s: train %d rows, test %d rows", block["block"], len(train), len(test))

        for label, (name, features, categorical) in lgbm_runs.items():
            _, lgb_test, pct, n_est = P.train_block(name, best[name], feat, block, features, categorical)
            rows.append(M.evaluate(lgb_test, P.to_price(lgb_test, pct), label).assign(block=block["block"]))
            log.info("%s %s trees=%s", block["block"], label, n_est)

    res = M.add_improvement(pd.concat(rows, ignore_index=True))
    res.to_csv(processed / "phase1_linear_results.csv", index=False)
    pd.DataFrame(coefs).to_csv(processed / "phase1_linear_coefs.csv", index=False)
    return res


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    main()
