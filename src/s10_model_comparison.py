"""Model comparison: the shared 2026 test hours and the comparison tables in the report.

Source logic: `shared_baselines()` in `optimization/ridge_solvers.ipynb`, cell 8 of
`optimization/feedforward_optimizers.ipynb` and `test_results()` in
`optimization/lstm_tuning.ipynb`, which each join the saved exports the same way.
Every function takes a frame with `timestamp`, `actual` and one column per forecast, so
fresh forecasts from the group modules can be scored the same way as saved ones.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .code_steps import code_step
from .config import ROOT_DIR
from .s09_error_metrics import mae_and_rmse

PRELIMINARY_DIR = ROOT_DIR / "preliminary"
RESULTS_DIR = ROOT_DIR / "optimization" / "results"
MODEL_KEYS = ("lstm", "ffn_sgd", "ffn_armijo", "ridge", "svr", "previous_day", "previous_week")
MODEL_LABELS = {
    "lstm": "LSTM ensemble", "ffn_sgd": "Feed-forward network, mini-batch SGD",
    "ffn_armijo": "Feed-forward network, Armijo GD", "ridge": "Ridge regression",
    "svr": "RBF support vector regression", "previous_day": "Previous day, same hour",
    "previous_week": "Previous week, same hour",
}
SEASON_MONTHS = {"Jan–Feb": (1, 2), "Mar–May": (3, 4, 5), "Jun–Aug": (6, 7, 8), "Sep–Nov": (9, 10, 11)}


@code_step("load_shared_test_hours", group="model_comparison", depends_on=("search_ridge_alpha", "search_svr_grid", "forecast_ffn", "average_lstm_seeds"),
           title="Match 301 Test Days",
           io=("ML + LSTM + FFN CSVs", "301 days / 7,224 hrs"),
           keywords=("301 days", "7,224 hours", "shared cohort", "2026 test", "comparison"),
           explains="Join every model's saved test forecasts on timestamp and keep the 301 days all of them cover.")
def load_shared_test_hours() -> pd.DataFrame:
    ridge_svr_baselines = pd.read_csv(PRELIMINARY_DIR / "ercot_ml_24hour_forecasts.csv", parse_dates=["timestamp"])
    lstm_forecasts = pd.read_csv(PRELIMINARY_DIR / "lstm_outputs" / "lstm_day_ahead_forecasts.csv", parse_dates=["timestamp"])
    ffn_forecasts = pd.read_csv(RESULTS_DIR / "feedforward" / "test_forecasts.csv", parse_dates=["timestamp"])
    shared = ridge_svr_baselines.merge(lstm_forecasts[lstm_forecasts["split"] == "test"], on="timestamp", validate="one_to_one")
    shared = shared.merge(ffn_forecasts.drop(columns="actual_mw"), on="timestamp", validate="one_to_one").sort_values("timestamp")
    hours_per_day = shared.groupby(shared["timestamp"].dt.normalize()).size()
    if len(hours_per_day) != 301 or not (hours_per_day == 24).all():
        raise ValueError("The saved exports must share 301 complete forecast days.")
    np.testing.assert_array_equal(shared["actual_load_mw"].to_numpy(), shared["actual_mw"].to_numpy())
    return pd.DataFrame({
        "timestamp": shared["timestamp"].to_numpy(), "actual": shared["actual_mw"].to_numpy(),
        "lstm": shared["lstm_mw"].to_numpy(), "ffn_sgd": shared["sgd_mw"].to_numpy(),
        "ffn_armijo": shared["armijo_mw"].to_numpy(), "ridge": shared["ridge_forecast_mw"].to_numpy(),
        "svr": shared["svr_forecast_mw"].to_numpy(), "previous_day": shared["naive_prev_day_mw"].to_numpy(),
        "previous_week": shared["naive_prev_week_mw"].to_numpy(),
    })


def _models_present(frame, models):
    return [m for m in (models or MODEL_KEYS) if m in frame.columns]


@code_step("rank_models_by_error", group="model_comparison", depends_on=("load_shared_test_hours", "mae_and_rmse"),
           title="Rank All 7 Forecasts",
           io=("7,224 hrs × 7 models", "ranked MAE/RMSE table"),
           keywords=("ranking", "1,691.65", "1,786.59", "2,294.08", "2,351.17", "2,393.23", "Table 8"),
           explains="Rank every forecast by MAE and RMSE on the same hours.")
def rank_models_by_error(frame: pd.DataFrame, models=None) -> pd.DataFrame:
    rows = [{"model": m, "hours": len(frame), **mae_and_rmse(frame["actual"], frame[m])} for m in _models_present(frame, models)]
    return pd.DataFrame(rows).sort_values("mae_mw", ignore_index=True)


@code_step("score_high_load_hours", group="model_comparison", depends_on=("load_shared_test_hours",),
           title="Error at Top 10% and Peak Hours",
           io=("top 10% = 723 hrs", "peak 2026-07-22 17:00"),
           keywords=("peak", "91.1 GW", "2026-07-22", "top 10%", "723 hours", "high load", "Table 9"),
           explains="Score the top tenth of hours by measured load, and the error at the single highest hour.")
def score_high_load_hours(frame: pd.DataFrame, models=None, share: float = 0.1) -> pd.DataFrame:
    n = int(np.ceil(share * len(frame)))
    top = frame.nlargest(n, "actual")
    peak = frame.loc[frame["actual"].idxmax()]
    return pd.DataFrame([{"model": m, "top_hours": n, "top_mae_mw": float((top[m] - top["actual"]).abs().mean()),
                          "peak_timestamp": peak["timestamp"], "peak_error_mw": float(peak[m] - peak["actual"])}
                         for m in _models_present(frame, models)])


@code_step("mae_by_hour_of_day", group="model_comparison", depends_on=("load_shared_test_hours",),
           title="Error by Forecast Hour (0–23)",
           io=("7,224 hrs", "24-hour MAE curve"),
           keywords=("horizon", "hour of day", "555.73", "2,143.70", "lead hour"),
           explains="Average absolute error separately for each of the 24 forecast hours.")
def mae_by_hour_of_day(frame: pd.DataFrame, models=None) -> pd.DataFrame:
    cols = _models_present(frame, models)
    return frame[cols].sub(frame["actual"], axis=0).abs().groupby(frame["timestamp"].dt.hour).mean().rename_axis("hour")


@code_step("mae_by_season", group="model_comparison", depends_on=("load_shared_test_hours",),
           title="Seasonal Error Breakdown",
           io=("4 season blocks", "Jun-Aug 1,525.67 MW"),
           keywords=("seasonal", "summer", "Jun-Aug", "1,525.67", "Mar-May", "Table 10"),
           explains="Average absolute error within each block of months.")
def mae_by_season(frame: pd.DataFrame, models=None) -> pd.DataFrame:
    cols, month = _models_present(frame, models), frame["timestamp"].dt.month
    rows = []
    for block, months in SEASON_MONTHS.items():
        part = frame[month.isin(months)]
        rows.append({"months": block, "hours": len(part),
                     **{m: float((part[m] - part["actual"]).abs().mean()) for m in cols}})
    return pd.DataFrame(rows)


@code_step("count_daily_wins", group="model_comparison", depends_on=("load_shared_test_hours",),
           title="Count Days Each Model Wins",
           io=("301 paired days", "LSTM beats Ridge 214/301"),
           keywords=("214", "71%", "daily wins", "head-to-head", "LSTM vs Ridge"),
           explains="Count the days on which one forecast's daily MAE beats another's.")
def count_daily_wins(frame: pd.DataFrame, model: str, rival: str) -> dict:
    day = frame["timestamp"].dt.normalize()
    daily = frame[[model, rival]].sub(frame["actual"], axis=0).abs().groupby(day).mean()
    wins = int((daily[model] < daily[rival]).sum())
    return {"model": model, "rival": rival, "days": len(daily), "wins": wins, "share": wins / len(daily)}
