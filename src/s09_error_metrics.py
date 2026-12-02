"""Forecast error metrics shared by every pipeline group. Residual = forecast - actual, in MW."""

from __future__ import annotations

import numpy as np

from .code_steps import code_step


@code_step("mae_and_rmse", group="model_comparison",
           title="MAE & RMSE Error Metric",
           io=("actual, forecast MW", "MAE & RMSE in MW"),
           keywords=("MAE", "RMSE", "residual", "metrics", "MW"),
           explains="Score a forecast by mean absolute error and root mean squared error in MW.")
def mae_and_rmse(actual, forecast) -> dict[str, float]:
    residual = np.asarray(forecast, dtype=np.float64).ravel() - np.asarray(actual, dtype=np.float64).ravel()
    return {"mae_mw": float(np.abs(residual).mean()), "rmse_mw": float(np.sqrt(np.mean(residual ** 2)))}
