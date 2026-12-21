"""Fixed CPU estimators and common train/inference boundary."""

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from sklearn.base import RegressorMixin
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor

from .baselines import HORIZON
from .features import FEATURES
from .supervised import Fold

SEED = 42
NAMES = ("Ridge", "Forest", "HistGB", "XGBoost")
PARAMS = {
    "Ridge": dict(alpha=10.0),
    "Forest": dict(
        n_estimators=32,
        max_depth=10,
        min_samples_leaf=12,
        max_features=0.7,
        max_samples=0.65,
        random_state=SEED,
        n_jobs=1,
    ),
    "HistGB": dict(
        loss="poisson",
        max_iter=80,
        learning_rate=0.06,
        max_leaf_nodes=15,
        min_samples_leaf=40,
        l2_regularization=2.0,
        early_stopping=False,
        random_state=SEED,
    ),
    "XGBoost": dict(
        objective="count:poisson",
        device="cpu",
        tree_method="hist",
        n_estimators=100,
        max_depth=5,
        learning_rate=0.08,
        min_child_weight=10,
        reg_lambda=2.0,
        random_state=SEED,
        n_jobs=1,
        importance_type="gain",
    ),
}


def estimator(name: str, mean: float, overrides: dict | None = None) -> RegressorMixin:
    params = {**PARAMS[name], **(overrides or {})}
    if name == "Ridge":
        return make_pipeline(StandardScaler(), Ridge(**params))
    if name == "Forest":
        return RandomForestRegressor(**params)
    if name == "HistGB":
        return HistGradientBoostingRegressor(**params)
    return XGBRegressor(**params, base_score=mean)


@dataclass
class Output:
    values: np.ndarray
    fallback: np.ndarray
    clipped: int
    fit_seconds: float
    predict_seconds: float
    importance: dict[str, float]
    estimator_for_diagnostics: HistGradientBoostingRegressor | None = None


def nonnegative(values: np.ndarray) -> np.ndarray:
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite forecast")
    return np.maximum(values, 0)


def fit_predict(
    fold: Fold,
    fallback: np.ndarray,
    names: tuple[str, ...] = NAMES,
    *,
    save_to: Path | None = None,
    columns: tuple[str, ...] = FEATURES,
    overrides: dict | None = None,
) -> dict[str, Output]:
    fold.validate()
    if not columns or not set(columns) <= set(FEATURES):
        raise ValueError("Unexpected feature columns")
    x = fold.train.loc[:, columns].to_numpy(dtype=float)
    y = fold.train.actual_units.to_numpy(dtype=float)
    mask = fold.current.age.to_numpy() < HORIZON
    test = fold.current.loc[~mask, columns].to_numpy(dtype=float)
    if (
        len(fallback) != len(mask)
        or not all(np.isfinite(a).all() for a in (x, y, test, fallback))
        or min(y) < 0
        or not y.any()
        or min(fallback) < 0
    ):
        raise ValueError("Invalid model data or empty training volume")
    outputs = {}
    with threadpool_limits(limits=1):
        for name in names:
            model = estimator(name, float(y.mean()), overrides)
            start = perf_counter()
            model.fit(x, y)
            trained = perf_counter()
            values = fallback.astype(float, copy=True)
            raw = model.predict(test) if len(test) else np.array([])
            values[~mask] = nonnegative(raw)
            issued = perf_counter()
            if save_to is not None:
                joblib.dump(model, save_to / f"{name}.joblib", compress=3)
            importance = {}
            if name == "Ridge":
                importance = dict(
                    zip(columns, map(float, model[-1].coef_), strict=True)
                )
            elif name != "HistGB":
                importance = dict(
                    zip(columns, map(float, model.feature_importances_), strict=True)
                )
            outputs[name] = Output(
                values,
                mask,
                int((raw < 0).sum()),
                trained - start,
                issued - trained,
                importance,
            )
            if name == "HistGB":
                outputs[name].estimator_for_diagnostics = model
    return outputs


def explain_histogram(output: Output, fold: Fold, actual: np.ndarray) -> None:
    """Post-issuance only. Hold out fallback rows from estimator diagnostics."""
    selected = ~output.fallback
    if selected.any():
        with threadpool_limits(limits=1):
            delta = permutation_importance(
                output.estimator_for_diagnostics,
                fold.current.loc[selected, FEATURES].to_numpy(dtype=float),
                actual[selected],
                n_repeats=1,
                random_state=SEED,
                scoring="neg_mean_absolute_error",
                n_jobs=1,
            )
        output.importance = dict(
            zip(FEATURES, map(float, delta.importances_mean), strict=True)
        )
