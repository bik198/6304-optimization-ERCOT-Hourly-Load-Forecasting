"""LSTM inputs: day grid, calendar, 14-day input windows and training-only scaling.

Source logic: `preliminary/ercot_lstm_forecast.ipynb` (cells 9-14). The notebook builds its
own 24-slot day grid. Here the grid comes from the Step 0 daily profiles (fall-back hours
averaged, spring-forward hours interpolated) and is identical. A whole missing day
(2026-10-30) is filled with the same hours one week earlier and is never scored.
The hindsight weather upper-bound variant is not carried over.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
import torch
from pandas.tseries.holiday import USFederalHolidayCalendar

from .code_steps import code_step
from .s01_data_preparation import split_of_day

# Keys mirror preliminary/lstm_outputs/lstm_config.json so saved runs and this code agree.
LSTM_CONFIG: dict[str, Any] = {
    "mode": "day", "lookback": 14, "level_days": 7,
    "hidden": 64, "layers": 2, "dropout": 0.2, "head_units": 128,
    "optimizer": "sgd_nesterov", "lr": 0.03, "momentum": 0.9, "batch": 32, "wd": 0.0, "clip": 1.0,
    "lr_factor": 0.5, "lr_patience": 8, "max_epochs": 200, "patience": 25,
}


@dataclass(frozen=True)
class DayGrid:
    days: pd.DatetimeIndex
    load: np.ndarray               # (days, 24) MW
    has_measured_load: np.ndarray  # day has measured load and may be scored
    touches_uri: np.ndarray        # day is inside the Winter Storm Uri window
    split: np.ndarray              # "train" / "val" / "test"


@code_step("build_day_grid", group="lstm", depends_on=("build_daily_load_profiles",),
           title="Continuous 24h Day Grid",
           io=("3,229 daily", "3,230 × 24 continuous"),
           keywords=("October 30", "day grid", "missing day", "LSTM"),
           explains="Lay every calendar day on a 24-slot grid; a missing day borrows last week's hours as input only.")
def build_day_grid(profiles: dict[date, dict[str, Any]]) -> DayGrid:
    first_day, last_day = min(profiles), max(profiles)
    days = pd.date_range(first_day, last_day, freq="D")
    load = np.empty((len(days), 24))
    has_measured_load = np.zeros(len(days), dtype=bool)
    touches_uri = np.zeros(len(days), dtype=bool)
    for i, day in enumerate(days.date):
        if day in profiles:
            load[i], has_measured_load[i], touches_uri[i] = profiles[day]["load_24"], True, profiles[day]["is_uri"]
        else:
            load[i] = load[i - 7]
    return DayGrid(days, load, has_measured_load, touches_uri, np.array([split_of_day(day) for day in days.date]))


def _sine_cosine(value, period):
    return np.sin(2 * np.pi * value / period), np.cos(2 * np.pi * value / period)


@dataclass(frozen=True)
class Calendar:
    day_of_week: np.ndarray       # 0 = Monday .. 6 = Sunday
    is_off_day: np.ndarray        # 1.0 on weekends and US federal holidays
    day_of_year_sin: np.ndarray
    day_of_year_cos: np.ndarray
    daily_inputs: np.ndarray      # (days, 5): weekday sin/cos, off-day, day-of-year sin/cos


@code_step("build_lstm_calendar", group="lstm", depends_on=("build_day_grid",),
           title="Cyclical Calendar & Holidays",
           io=("3,230 dates", "5-col calendar + holidays"),
           keywords=("holidays", "calendar", "off-day", "sine cosine"),
           explains="Encode weekday and day-of-year as sine/cosine pairs and flag weekends and federal holidays.")
def build_lstm_calendar(grid: DayGrid) -> Calendar:
    days = grid.days
    holidays = USFederalHolidayCalendar().holidays(days.min(), days.max())
    day_of_week = days.day_of_week.to_numpy()
    is_off_day = ((day_of_week >= 5) | days.isin(holidays)).astype(float)
    weekday_sin, weekday_cos = _sine_cosine(day_of_week, 7)
    day_of_year_sin, day_of_year_cos = _sine_cosine(days.day_of_year.to_numpy(), 365.25)
    daily_inputs = np.column_stack([weekday_sin, weekday_cos, is_off_day, day_of_year_sin, day_of_year_cos])
    return Calendar(day_of_week, is_off_day, day_of_year_sin, day_of_year_cos, daily_inputs)


@code_step("build_lstm_windows", group="lstm", depends_on=("build_lstm_calendar",),
           title="14-Day Normalized Windows",
           io=("14-day window", "relative load / 7d mean"),
           keywords=("14-day lookback", "7-day mean", "level normalization", "LSTM", "sequence"),
           explains="For each target day, stack the previous 14 days divided by the trailing 7-day mean load.")
def build_lstm_windows(grid: DayGrid, calendar: Calendar, lookback: int, level_days: int = 7) -> dict[str, np.ndarray]:
    load = grid.load
    target_rows = np.array([t for t in range(max(lookback, level_days), len(load)) if grid.has_measured_load[t]])
    level_mw = np.array([load[t - level_days:t].mean() for t in target_rows])
    relative_load_windows = np.stack([load[t - lookback:t] for t in target_rows]) / level_mw[:, None, None]
    target_day_inputs = np.column_stack([
        np.eye(7)[calendar.day_of_week[target_rows]], calendar.is_off_day[target_rows],
        calendar.day_of_year_sin[target_rows], calendar.day_of_year_cos[target_rows], np.log(level_mw),
    ])
    return dict(
        target_rows=target_rows,                       # index into the day grid of each target day
        level_mw=level_mw,                             # trailing 7-day mean load, MW
        relative_load_windows=relative_load_windows,   # (samples, lookback, 24) load / level
        calendar_windows=np.stack([calendar.daily_inputs[t - lookback:t] for t in target_rows]),
        target_day_inputs=target_day_inputs,           # weekday one-hot, off-day, day of year, log level
        relative_target=load[target_rows] / level_mw[:, None],
        split=grid.split[target_rows],
        touches_uri=np.array([grid.touches_uri[t - lookback:t + 1].any() for t in target_rows]),
    )


class TrainOnlyScaler:
    """Standardization fit on training samples only; one scale shared by load inputs and target."""

    def fit(self, windows, train_mask):
        relative_load = windows["relative_load_windows"][train_mask]
        self.load_mean, self.load_std = relative_load.mean(), relative_load.std()
        self.target_mean, self.target_std = self.load_mean, self.load_std
        target_day = windows["target_day_inputs"][train_mask]
        self.target_day_mean, self.target_day_std = target_day.mean(0), target_day.std(0)
        self.target_day_std[self.target_day_std == 0] = 1.0
        # weekday one-hot and off-day flag (first 8 columns) stay unscaled
        self.target_day_mean[:8], self.target_day_std[:8] = 0.0, 1.0
        return self

    def transform(self, windows):
        sequence = np.concatenate([(windows["relative_load_windows"] - self.load_mean) / self.load_std,
                                   windows["calendar_windows"]], axis=2)
        target_day = (windows["target_day_inputs"] - self.target_day_mean) / self.target_day_std
        target = (windows["relative_target"] - self.target_mean) / self.target_std
        return sequence.astype(np.float32), target_day.astype(np.float32), target.astype(np.float32)

    def to_mw(self, standardized_prediction, level_mw):
        return (standardized_prediction * self.target_std + self.target_mean) * level_mw[:, None]


@code_step("build_lstm_tensors", group="lstm", depends_on=("build_lstm_windows",),
           title="Uri Exclusion & Tensor Split",
           io=("sequences + Uri mask", "2,156 train / 731 val / 307 test"),
           keywords=("Winter Storm Uri", "Uri exclusion", "21 windows", "2,156", "tensors", "leakage"),
           explains="Drop training samples that touch Winter Storm Uri, fit the scaler on training days, and build tensors.")
def build_lstm_tensors(grid: DayGrid, calendar: Calendar, config: dict, exclude_uri_train: bool = True) -> dict[str, Any]:
    windows = build_lstm_windows(grid, calendar, config["lookback"], config["level_days"])
    uri_mask = windows["touches_uri"] if exclude_uri_train else np.zeros_like(windows["touches_uri"])
    train = (windows["split"] == "train") & ~uri_mask
    scaler = TrainOnlyScaler().fit(windows, train)
    sequence, target_day, target = scaler.transform(windows)
    masks = {"train": train, "val": windows["split"] == "val", "test": windows["split"] == "test"}
    tensors = {split: tuple(torch.tensor(array[mask]) for array in (sequence, target_day, target))
               for split, mask in masks.items()}
    return dict(windows=windows, scaler=scaler, masks=masks, tensors=tensors,
                n_sequence_inputs=sequence.shape[2], n_target_day_inputs=target_day.shape[1])
