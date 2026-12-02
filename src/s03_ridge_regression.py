"""Ridge regression group: alpha search on validation and the Cholesky reference fit.

Source logic: `preliminary/ercot_ridge_and_svr.ipynb` (section 6) and the reference fit
in `optimization/ridge_solvers.ipynb`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .code_steps import code_step
from .s02_hourly_ridge_features import HourlyExamples
from .s09_error_metrics import mae_and_rmse

RIDGE_ALPHA_GRID = (0.1, 1, 10, 100, 1000)
SELECTED_RIDGE_ALPHA = 0.1


@code_step("search_ridge_alpha", group="ridge_regression", depends_on=("build_hourly_examples",),
           title="Ridge Alpha Validation Sweep",
           io=("train/val 12-feat", "best α = 0.1"),
           keywords=("Ridge", "alpha", "0.1", "2,294", "2,307.95", "regularization", "L2"),
           explains="Fit standardized Ridge for each alpha and keep the lowest validation MAE.")
def search_ridge_alpha(examples: HourlyExamples, alphas=RIDGE_ALPHA_GRID) -> tuple[Pipeline, list[dict]]:
    train, val = examples.split_mask("train"), examples.split_mask("val")
    results, best, best_mae = [], None, float("inf")
    for alpha in alphas:
        model = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=alpha))]).fit(examples.features[train], examples.target_mw[train])
        score = mae_and_rmse(examples.target_mw[val], model.predict(examples.features[val]))
        results.append({"alpha": alpha, **score})
        if score["mae_mw"] < best_mae:
            best, best_mae = model, score["mae_mw"]
    return best, results


@dataclass(frozen=True)
class StandardizedRidgeFit:
    scaler: StandardScaler
    standardized_features: np.ndarray  # all rows, standardized with training statistics
    reference: Ridge                   # Cholesky solution, the optimum the solvers are measured against


@code_step("fit_ridge_cholesky_reference", group="ridge_regression", depends_on=("build_hourly_examples",),
           title="Cholesky Reference Fit",
           io=("train scaled", "Cholesky w* (12)"),
           keywords=("Cholesky", "exact optimum", "StandardScaler", "Ridge", "reference"),
           explains="Standardize on training hours and solve Ridge exactly with Cholesky.")
def fit_ridge_cholesky_reference(examples: HourlyExamples, alpha: float = SELECTED_RIDGE_ALPHA) -> StandardizedRidgeFit:
    train = examples.split_mask("train")
    scaler = StandardScaler().fit(examples.features[train])
    standardized = scaler.transform(examples.features)
    reference = Ridge(alpha=alpha, solver="cholesky").fit(standardized[train], examples.target_mw[train])
    return StandardizedRidgeFit(scaler, standardized, reference)
