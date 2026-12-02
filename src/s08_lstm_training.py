"""LSTM training: network, optimizer, training loop, forecasts and the seed ensemble.

Source logic: `preliminary/ercot_lstm_forecast.ipynb` (cells 18-21). Saved weights from
`preliminary/lstm_outputs/lstm_seed*.pt` load directly into `LSTMForecaster`.
"""

from __future__ import annotations

import copy
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from .code_steps import code_step
from .config import ROOT_DIR
from .s07_lstm_input_windows import LSTM_CONFIG, DayGrid

LSTM_SEEDS = (42, 7, 2026)
CHECKPOINT_DIR = ROOT_DIR / "preliminary" / "lstm_outputs"


class LSTMForecaster(nn.Module):
    """Two stacked LSTM layers over past days; the last hidden state joins target-day features in a dense head."""

    def __init__(self, n_sequence_inputs, n_target_day_inputs, hidden=64, layers=2, dropout=0.2, head_units=128, horizon=24):
        super().__init__()
        self.lstm = nn.LSTM(n_sequence_inputs, hidden, num_layers=layers, batch_first=True,
                            dropout=dropout if layers > 1 else 0.0)
        self.head = nn.Sequential(nn.Linear(hidden + n_target_day_inputs, head_units), nn.ReLU(),
                                  nn.Dropout(dropout), nn.Linear(head_units, horizon))

    def forward(self, sequence_inputs, target_day_inputs):
        _, (hidden_state, _) = self.lstm(sequence_inputs)
        return self.head(torch.cat([hidden_state[-1], target_day_inputs], dim=1))


@code_step("build_lstm_network", group="lstm", depends_on=("build_lstm_tensors",),
           title="2-Layer LSTM Architecture",
           io=("29 sequence + 11 target-day inputs", "70,424-param 2-layer LSTM"),
           keywords=("LSTM", "64 hidden", "2 layers", "70,424", "dropout 0.2"),
           explains="Build the LSTM forecaster sized to the input tensors.")
def build_lstm_network(data: dict, config: dict = LSTM_CONFIG) -> LSTMForecaster:
    return LSTMForecaster(data["n_sequence_inputs"], data["n_target_day_inputs"], config["hidden"], config["layers"],
                          config["dropout"], config["head_units"])


def make_optimizer(config, parameters):
    name = config["optimizer"]
    if name == "sgd":
        return torch.optim.SGD(parameters, lr=config["lr"], momentum=0.0, weight_decay=config["wd"])
    if name == "sgd_nesterov":
        return torch.optim.SGD(parameters, lr=config["lr"], momentum=config["momentum"], nesterov=True,
                               weight_decay=config["wd"])
    if name == "adam":
        return torch.optim.Adam(parameters, lr=config["lr"], weight_decay=config["wd"])
    raise ValueError(name)


@torch.no_grad()
def predict_standardized(model, sequence_inputs, target_day_inputs, batch_size=512):
    model.eval()
    return torch.cat([model(sequence_inputs[i:i + batch_size], target_day_inputs[i:i + batch_size])
                      for i in range(0, len(sequence_inputs), batch_size)]).numpy()


@code_step("train_lstm", group="lstm", depends_on=("build_lstm_network",),
           title="Nesterov SGD LSTM Training",
           io=("Nesterov SGD lr=0.03", "best early-stop weights"),
           keywords=("Nesterov", "SGD", "early stopping", "gradient clip", "LR schedule"),
           explains="Nesterov SGD on shuffled batches with gradient clipping, a plateau schedule and early stopping.")
def train_lstm(config: dict, data: dict, grid: DayGrid, seed: int = 42, verbose: bool = False):
    config = {**LSTM_CONFIG, **config}
    np.random.seed(seed)
    torch.manual_seed(seed)
    train_tensors, val_tensors = data["tensors"]["train"], data["tensors"]["val"]
    model = build_lstm_network(data, config)
    optimizer = make_optimizer(config, model.parameters())
    lr_schedule = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=config["lr_factor"],
                                                             patience=config["lr_patience"])
    loader = DataLoader(TensorDataset(*train_tensors), batch_size=config["batch"], shuffle=True,
                        generator=torch.Generator().manual_seed(seed))
    loss_fn = nn.MSELoss()
    windows, scaler, val_mask = data["windows"], data["scaler"], data["masks"]["val"]
    # history column names match the saved training logs
    history = {k: [] for k in ["epoch", "train_obj", "val_loss", "val_mae_mw", "grad_norm", "lr", "time"]}
    best_val_loss, best_state, epochs_without_gain, started = np.inf, None, 0, time.perf_counter()
    for epoch in range(1, config["max_epochs"] + 1):
        model.train()
        grad_norms = []
        for batch_sequence, batch_target_day, batch_target in loader:
            optimizer.zero_grad()
            loss = loss_fn(model(batch_sequence, batch_target_day), batch_target)
            loss.backward()
            grad_norms.append(float(nn.utils.clip_grad_norm_(model.parameters(), config["clip"])))
            optimizer.step()
        train_pred = predict_standardized(model, train_tensors[0], train_tensors[1])
        val_pred = predict_standardized(model, val_tensors[0], val_tensors[1])
        train_obj = float(((train_pred - train_tensors[2].numpy()) ** 2).mean())
        val_loss = float(((val_pred - val_tensors[2].numpy()) ** 2).mean())
        val_forecast_mw = scaler.to_mw(val_pred, windows["level_mw"][val_mask])
        val_mae = np.abs(val_forecast_mw - grid.load[windows["target_rows"][val_mask]]).mean()
        lr_schedule.step(val_loss)
        for column, value in zip(history, [epoch, train_obj, val_loss, val_mae, np.mean(grad_norms),
                                           optimizer.param_groups[0]["lr"], time.perf_counter() - started]):
            history[column].append(value)
        if verbose and (epoch % 20 == 0 or epoch == 1):
            print(f"ep {epoch:3d} train {train_obj:.4f} val {val_loss:.4f} valMAE {val_mae:7.0f} MW")
        if val_loss < best_val_loss - 1e-5:
            best_val_loss, best_state, epochs_without_gain = val_loss, copy.deepcopy(model.state_dict()), 0
        else:
            epochs_without_gain += 1
            if epochs_without_gain >= config["patience"]:
                break
    model.load_state_dict(best_state)
    history = pd.DataFrame(history)
    history.attrs["best_epoch"] = int(history.loc[history.val_loss.idxmin(), "epoch"])
    history.attrs["train_seconds"] = history["time"].iloc[-1]
    return model, history


@code_step("load_lstm_checkpoint", group="lstm", depends_on=("build_lstm_network",),
           title="Load Saved Seed Checkpoints",
           io=("lstm_seed*.pt", "restored LSTMForecaster"),
           keywords=("weights", "checkpoints", "seed 42", "seed 7", "seed 2026"),
           explains="Load the saved weights of one trained seed instead of retraining.")
def load_lstm_checkpoint(data: dict, seed: int, config: dict = LSTM_CONFIG, directory: Path = CHECKPOINT_DIR) -> LSTMForecaster:
    model = build_lstm_network(data, config)
    model.load_state_dict(torch.load(directory / f"lstm_seed{seed}.pt", map_location="cpu", weights_only=True))
    return model


@code_step("forecast_lstm_mw", group="lstm", depends_on=("train_lstm", "load_lstm_checkpoint"),
           title="Rescale LSTM Forecast to MW",
           io=("std pred × 7d level", "24h MW forecast"),
           keywords=("LSTM", "forecast", "MW", "unscale"),
           explains="Predict standardized relative load, then multiply back by each day's 7-day level to get MW.")
def forecast_lstm_mw(model, data: dict, split: str) -> np.ndarray:
    sequence_inputs, target_day_inputs, _ = data["tensors"][split]
    standardized = predict_standardized(model, sequence_inputs, target_day_inputs)
    return data["scaler"].to_mw(standardized, data["windows"]["level_mw"][data["masks"][split]])


@code_step("average_lstm_seeds", group="lstm", depends_on=("forecast_lstm_mw",),
           title="3-Seed LSTM Ensemble",
           io=("3 seeds (42, 7, 2026)", "1,691.65 MW test MAE"),
           keywords=("ensemble", "1,691.65", "2,501.63", "1,621.87", "best model", "LSTM", "3 seeds"),
           explains="Average the MW forecasts of seeds 42, 7 and 2026.")
def average_lstm_seeds(models, data: dict, split: str) -> np.ndarray:
    return np.mean([forecast_lstm_mw(m, data, split) for m in models], axis=0)
