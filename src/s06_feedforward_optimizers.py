"""Feed-forward network optimizers: full-batch Armijo GD vs mini-batch SGD on a 67 → 64 → 24 network.

Source logic: `optimization/feedforward_optimizers.ipynb`. Inputs are the Step 0 day-ahead
bundle: the cached `.npz` when present (as in the notebook), otherwise rebuilt from the saved
hourly table with the borrowed Step 0 feature step. Targets are standardized per hour on
training days. Everything runs in float64 on one CPU thread.
"""

from __future__ import annotations

import copy
import warnings
from dataclasses import dataclass
from time import perf_counter

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn.utils import parameters_to_vector, vector_to_parameters

from .code_steps import code_step
from .config import FEATURES_NPZ_PATH, SYSTEM_CSV_PATH
from .data_pipeline import get_day_ahead_feature_names

TRAINING_PASSES, SGD_BATCH_SIZE, NETWORK_SEED = 100, 32, 42
SGD_LEARNING_RATES = (0.001, 0.01, 0.03)
ARMIJO_SETTINGS = {"initial_step": 1.0, "shrink": 0.5, "sufficient_decrease": 1e-4, "max_search": 50}
_DAY_AHEAD_ARRAY_KEYS = ("X_raw", "X_scaled", "Y", "splits", "target_dates", "feature_names", "scaler_mean")


def _feature_cache_is_current() -> bool:
    """Use the cached `.npz` only if it is at least as new as the hourly table it was built from
    and holds every array and feature this group needs; otherwise the arrays are rebuilt."""
    if not FEATURES_NPZ_PATH.is_file():
        return False
    if SYSTEM_CSV_PATH.is_file() and FEATURES_NPZ_PATH.stat().st_mtime < SYSTEM_CSV_PATH.stat().st_mtime:
        warnings.warn(f"{FEATURES_NPZ_PATH.name} is older than {SYSTEM_CSV_PATH.name}; rebuilding the features.")
        return False
    with np.load(FEATURES_NPZ_PATH, allow_pickle=False) as cache:
        if not set(_DAY_AHEAD_ARRAY_KEYS) <= set(cache.files):
            return False
        return list(cache["feature_names"]) == get_day_ahead_feature_names()


@code_step("load_day_ahead_arrays", group="feedforward_optimizers", depends_on=("build_day_ahead_features",),
           title="Load Step 0 FFN Bundle",
           io=("ercot_step0_features.npz", "X(3221×67), Y(3221×24)"),
           keywords=("FFN", "67 features", "npz", "Step 0"),
           explains="Load the 67-input, 24-target day-ahead arrays that Step 0 built.")
def load_day_ahead_arrays() -> dict[str, np.ndarray]:
    if _feature_cache_is_current():
        with np.load(FEATURES_NPZ_PATH, allow_pickle=False) as cache:
            return {key: cache[key] for key in _DAY_AHEAD_ARRAY_KEYS}
    from .s01_data_preparation import build_day_ahead_features, load_hourly_system_table
    arrays = build_day_ahead_features(load_hourly_system_table())
    return {key: arrays[key] for key in _DAY_AHEAD_ARRAY_KEYS}


@dataclass
class FFNData:
    features: torch.Tensor             # (days, 67) train-standardized inputs
    target_mw: torch.Tensor            # (days, 24) measured load, MW
    target_standardized: torch.Tensor  # (days, 24) per-hour z-scores of target_mw
    target_mean: torch.Tensor          # (24,) training mean per hour, MW
    target_std: torch.Tensor           # (24,) training standard deviation per hour, MW
    masks: dict[str, np.ndarray]
    target_dates: np.ndarray

    def split_tensors(self, split: str):
        """(features, standardized target, target in MW) for one split."""
        mask = self.masks[split]
        return self.features[mask], self.target_standardized[mask], self.target_mw[mask]


@code_step("standardize_ffn_targets", group="feedforward_optimizers", depends_on=("load_day_ahead_arrays",),
           title="Standardize FFN Targets",
           io=("Y in MW", "per-hour z-scored Y"),
           keywords=("target scaling", "float64", "FFN", "train stats"),
           explains="Standardize each of the 24 target hours with its training mean and spread.")
def standardize_ffn_targets(day_ahead_arrays: dict[str, np.ndarray]) -> FFNData:
    splits = day_ahead_arrays["splits"]
    masks = {split: splits == split for split in ("train", "val", "test")}
    features = torch.from_numpy(day_ahead_arrays["X_scaled"].astype(np.float64))
    target_mw = torch.from_numpy(day_ahead_arrays["Y"].astype(np.float64))
    mean = target_mw[masks["train"]].mean(dim=0)
    std = target_mw[masks["train"]].std(dim=0, correction=0)
    return FFNData(features, target_mw, (target_mw - mean) / std, mean, std, masks, day_ahead_arrays["target_dates"])


@code_step("build_ffn_network", group="feedforward_optimizers",
           title="67 → 64 → 24 ReLU Network",
           io=("seed=42", "67 → 64 → 24 ReLU"),
           keywords=("feed-forward", "FFN", "ReLU", "neural network", "seed 42", "67→64→24"),
           explains="Create the 67 → 64 → 24 ReLU network from a fixed seed so both optimizers start identically.")
def build_ffn_network(seed: int = NETWORK_SEED) -> nn.Sequential:
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(67, 64), nn.ReLU(), nn.Linear(64, 24)).double()


_mse_loss = nn.MSELoss()


@code_step("armijo_full_batch_step", group="feedforward_optimizers", depends_on=("build_ffn_network", "standardize_ffn_targets"),
           title="Full-Batch Armijo FFN Step",
           io=("full batch grad", "1 step + line search"),
           keywords=("Armijo", "full-batch", "backtracking", "FFN", "2,083.21"),
           explains="One full-batch gradient step; halve the step until the Armijo sufficient-decrease test passes.")
def armijo_full_batch_step(model: nn.Module, train_features: torch.Tensor, train_target: torch.Tensor) -> tuple[float, int]:
    parameters = list(model.parameters())
    model.zero_grad(set_to_none=True)
    loss = _mse_loss(model(train_features), train_target)
    loss.backward()
    with torch.no_grad():
        start_weights = parameters_to_vector(parameters)
        gradient = parameters_to_vector([parameter.grad for parameter in parameters])
        squared_norm = gradient.square().sum().item()
        base_loss = loss.item()
        step_size = ARMIJO_SETTINGS["initial_step"]
        for evaluations in range(1, ARMIJO_SETTINGS["max_search"] + 1):
            vector_to_parameters(start_weights - step_size * gradient, parameters)
            if _mse_loss(model(train_features), train_target).item() <= base_loss - ARMIJO_SETTINGS["sufficient_decrease"] * step_size * squared_norm:
                return step_size, evaluations
            step_size *= ARMIJO_SETTINGS["shrink"]
        vector_to_parameters(start_weights, parameters)
    raise RuntimeError("Armijo line search exhausted the trial steps.")


@code_step("sgd_minibatch_epoch", group="feedforward_optimizers", depends_on=("build_ffn_network", "standardize_ffn_targets"),
           title="Mini-Batch SGD Epoch",
           io=("shuffled batches of 32", "69 SGD steps/pass"),
           keywords=("mini-batch", "SGD", "batch 32", "0.03", "1,786.59"),
           explains="One shuffled pass over the training days in mini-batches of 32, one SGD step per batch.")
def sgd_minibatch_epoch(model, optimizer, generator, train_features, train_target, batch_size: int = SGD_BATCH_SIZE) -> int:
    order = torch.randperm(len(train_features), generator=generator)
    for batch in order.split(batch_size):
        optimizer.zero_grad(set_to_none=True)
        _mse_loss(model(train_features[batch]), train_target[batch]).backward()
        optimizer.step()
    return (len(order) + batch_size - 1) // batch_size


@torch.no_grad()
def _measure_progress(model, data: FFNData) -> dict[str, float]:
    train_features, train_target, _ = data.split_tensors("train")
    val_features, _, val_target_mw = data.split_tensors("val")
    train_loss = _mse_loss(model(train_features), train_target).item()
    val_mae = (model(val_features) * data.target_std + data.target_mean - val_target_mw).abs().mean().item()
    if not np.isfinite([train_loss, val_mae]).all():
        raise ValueError("Training produced a non-finite loss or validation error.")
    return {"training_mse": train_loss, "validation_mae_mw": val_mae}


@code_step("train_ffn", group="feedforward_optimizers", depends_on=("armijo_full_batch_step", "sgd_minibatch_epoch"),
           title="Train FFN for 100 Passes",
           io=("100 passes", "best val checkpoint"),
           keywords=("100 passes", "SGD vs Armijo", "1,777.38", "2,033.09", "6,900 grads"),
           explains="Run 100 passes with one optimizer and keep the weights with the lowest validation MAE.")
def train_ffn(data: FFNData, method: str, learning_rate: float | None, starting_model: nn.Module,
              shuffle_seed: int = NETWORK_SEED, passes: int = TRAINING_PASSES) -> dict:
    model = copy.deepcopy(starting_model)
    optimizer = torch.optim.SGD(model.parameters(), lr=learning_rate) if learning_rate is not None else None
    generator = torch.Generator().manual_seed(shuffle_seed)
    train_features, train_target, _ = data.split_tensors("train")
    started = perf_counter()
    history_rows, gradients, search_evals, optimizer_seconds = [], 0, 0, 0.0
    best_mae, best_pass, best_state = float("inf"), None, None
    for epoch in range(passes + 1):
        armijo_step = None
        if epoch:
            update_start = perf_counter()
            if optimizer is None:
                armijo_step, evaluations = armijo_full_batch_step(model, train_features, train_target)
                gradients += 1
                search_evals += evaluations
            else:
                gradients += sgd_minibatch_epoch(model, optimizer, generator, train_features, train_target)
            optimizer_seconds += perf_counter() - update_start
        diagnostics = _measure_progress(model, data)
        history_rows.append({"method": method, "pass": epoch, "optimizer_seconds": optimizer_seconds,
                      "gradient_evaluations": gradients, "line_search_evaluations": search_evals,
                      "armijo_step": armijo_step, **diagnostics})
        if diagnostics["validation_mae_mw"] < best_mae:
            best_mae, best_pass = diagnostics["validation_mae_mw"], epoch
            best_state = copy.deepcopy(model.state_dict())
    summary = {"method": method, "learning_rate": learning_rate, "best_pass": best_pass,
               "validation_mae_mw": best_mae, "optimizer_seconds": optimizer_seconds,
               "run_seconds": perf_counter() - started, "gradient_evaluations": gradients,
               "line_search_evaluations": search_evals}
    return {"summary": summary, "history": pd.DataFrame(history_rows), "weights": best_state}


@code_step("forecast_ffn", group="feedforward_optimizers", depends_on=("train_ffn",),
           title="FFN Test Forecast",
           io=("best weights + test X", "306 × 24 MW forecast"),
           keywords=("FFN", "1,786.59", "2,083.21", "test forecast"),
           explains="Predict a split's 24-hour profiles and convert back to MW.")
@torch.no_grad()
def forecast_ffn(data: FFNData, weights: dict, split: str = "test") -> np.ndarray:
    model = build_ffn_network()
    model.load_state_dict(weights)
    return (model(data.features[data.masks[split]]) * data.target_std + data.target_mean).numpy()
