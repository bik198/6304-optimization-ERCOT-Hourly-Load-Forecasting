"""Support vector regression group (RBF kernel): evenly spaced training sample and the 12-setting validation grid.

Source logic: `preliminary/ercot_ridge_and_svr.ipynb` (section 7).
"""

from __future__ import annotations

import numpy as np
from sklearn.compose import TransformedTargetRegressor
from sklearn.model_selection import ParameterGrid
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from .code_steps import code_step
from .s02_hourly_ridge_features import HourlyExamples
from .s09_error_metrics import mae_and_rmse

SVR_MAX_TRAINING_ROWS = 6000
SVR_PARAMETER_GRID = {"C": [1, 10, 100], "epsilon": [0.01, 0.1], "gamma": ["scale", 0.01]}
SELECTED_SVR_PARAMETERS = {"C": 10, "epsilon": 0.1, "gamma": 0.01}


@code_step("subsample_svr_training_hours", group="support_vector_regression", depends_on=("build_hourly_examples",),
           title="Evenly Spaced SVR Subsample",
           io=("51,552 train hrs", "6,000 spaced hrs"),
           keywords=("SVR", "6,000", "subsampling", "kernel"),
           explains="Take 6,000 training hours at evenly spaced positions to keep the kernel fit tractable.")
def subsample_svr_training_hours(examples: HourlyExamples, max_samples: int = SVR_MAX_TRAINING_ROWS) -> tuple[np.ndarray, np.ndarray]:
    train = examples.split_mask("train")
    features, target_mw = examples.features[train], examples.target_mw[train]
    if len(features) <= max_samples:
        return features, target_mw
    positions = np.linspace(0, len(features) - 1, max_samples, dtype=int)
    return features[positions], target_mw[positions]


@code_step("fit_rbf_svr", group="support_vector_regression", depends_on=("subsample_svr_training_hours",),
           title="RBF-Kernel SVR Fit",
           io=("6,000 × 12", "RBF-SVR model"),
           keywords=("RBF", "SVR", "kernel", "C=10", "epsilon=0.1", "gamma=0.01"),
           explains="Fit an RBF-kernel SVR with standardized inputs and target.")
def fit_rbf_svr(features: np.ndarray, target_mw: np.ndarray, C, epsilon, gamma) -> TransformedTargetRegressor:
    model = TransformedTargetRegressor(
        regressor=Pipeline([("scaler", StandardScaler()),
                            ("svr", SVR(kernel="rbf", C=C, epsilon=epsilon, gamma=gamma, cache_size=500))]),
        transformer=StandardScaler(),
    )
    return model.fit(features, target_mw)


@code_step("search_svr_grid", group="support_vector_regression", depends_on=("fit_rbf_svr",),
           title="12-Setting SVR Grid Search",
           io=("12-setting grid", "2,351.17 MW MAE"),
           keywords=("SVR", "2,351", "grid search", "validation"),
           explains="Try every C, epsilon and gamma in the grid and keep the lowest validation MAE.")
def search_svr_grid(examples: HourlyExamples, grid=SVR_PARAMETER_GRID) -> tuple[TransformedTargetRegressor, dict, list[dict]]:
    sample_features, sample_target_mw = subsample_svr_training_hours(examples)
    val = examples.split_mask("val")
    results, best, best_params, best_mae = [], None, None, float("inf")
    for params in ParameterGrid(grid):
        model = fit_rbf_svr(sample_features, sample_target_mw, **params)
        score = mae_and_rmse(examples.target_mw[val], model.predict(examples.features[val]))
        results.append({**params, **score})
        if score["mae_mw"] < best_mae:
            best, best_params, best_mae = model, params, score["mae_mw"]
    return best, best_params, results
