"""Ridge and SVR inputs: 12 predictors per target hour, built on the Step 0 daily profiles.

Source logic: `preliminary/ercot_ridge_and_svr.ipynb` (section 2) and the vectorized
`build_hourly_examples()` in `optimization/ridge_solvers.ipynb`. Only days with 24 distinct
clock hours are used, and both the previous day and the same weekday one week earlier
must be complete. That excludes daylight-saving days and the days next to 2026-10-30.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from .code_steps import code_step

# Column order of `HourlyExamples.features`; every load is the hourly system load in MW.
HOURLY_FEATURE_NAMES = (
    "load_1_day_before_same_hour", "load_7_days_before_same_hour",
    "load_1_day_before_mean", "load_1_day_before_max", "load_1_day_before_min",
    "hour_of_day_sin", "hour_of_day_cos", "day_of_week_sin", "day_of_week_cos", "month_sin", "month_cos",
    "is_weekend",
)


@dataclass(frozen=True)
class HourlyExamples:
    features: np.ndarray          # (hours, 12), columns in HOURLY_FEATURE_NAMES order
    target_mw: np.ndarray         # (hours,) measured load, MW
    timestamps: pd.DatetimeIndex  # target hour of each row

    def split_mask(self, name: str) -> np.ndarray:
        """Boolean mask: train 2018-2023, val 2024-2025, test 2026."""
        years = self.timestamps.year
        return {"train": years <= 2023, "val": years.isin([2024, 2025]), "test": years == 2026}[name]


@code_step("keep_complete_days", group="ridge_regression", depends_on=("build_daily_load_profiles",),
           title="Filter Complete 24h Days",
           io=("3,229 daily", "complete 24h days"),
           keywords=("DST", "October 30", "complete days", "24h"),
           explains="Keep only days with 24 distinct clock hours, excluding daylight-saving days.")
def keep_complete_days(profiles: dict[date, dict[str, Any]]) -> pd.DataFrame:
    days = sorted(day for day, profile in profiles.items() if profile["raw_hour_count"] == 24)
    return pd.DataFrame(np.vstack([profiles[day]["load_24"] for day in days]),
                        index=pd.DatetimeIndex(days), columns=range(24))


@code_step("build_hourly_examples", group="ridge_regression", depends_on=("keep_complete_days",),
           title="Build 12 Inputs per Hour",
           io=("complete days", "(76,032, 12) hourly"),
           keywords=("12 features", "51,552", "17,256", "7,224", "lags", "calendar", "sine cosine"),
           explains="Turn each target hour into 12 predictors: yesterday, last week, yesterday's summary, and calendar.")
def build_hourly_examples(daily_load: pd.DataFrame) -> HourlyExamples:
    dates = daily_load.index
    yesterday = dates - pd.Timedelta(days=1)
    last_week = dates - pd.Timedelta(days=7)
    valid = yesterday.isin(dates) & last_week.isin(dates)
    dates = dates[valid]
    yesterday_load = daily_load.loc[yesterday[valid]].to_numpy()
    last_week_load = daily_load.loc[last_week[valid]].to_numpy()
    hours = np.tile(np.arange(24), len(dates))
    target_dates = dates.repeat(24)
    hour_angle = 2 * np.pi * hours / 24
    day_of_week = target_dates.day_of_week
    day_of_week_angle = 2 * np.pi * day_of_week / 7
    month_angle = 2 * np.pi * target_dates.month / 12
    features = np.column_stack([
        yesterday_load.ravel(), last_week_load.ravel(),
        yesterday_load.mean(axis=1).repeat(24), yesterday_load.max(axis=1).repeat(24),
        yesterday_load.min(axis=1).repeat(24),
        np.sin(hour_angle), np.cos(hour_angle), np.sin(day_of_week_angle), np.cos(day_of_week_angle),
        np.sin(month_angle), np.cos(month_angle), day_of_week >= 5,
    ])
    target_mw = daily_load.loc[dates].to_numpy().ravel()
    return HourlyExamples(features, target_mw, target_dates + pd.to_timedelta(hours, unit="h"))
