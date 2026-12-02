"""Regression tests: each pipeline group must reproduce the results the notebooks saved.

Reference values come from `optimization/results/`, `preliminary/` exports and the report.
Run with:
    python -m unittest tests.test_pipeline_groups -v
"""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd
import torch

from src import code_steps
from src import s10_model_comparison as evaluate, s06_feedforward_optimizers as ffn, s05_ridge_gradient_solvers as solvers
from src.config import ROOT_DIR
from src.s01_data_preparation import build_daily_load_profiles, load_hourly_system_table
from src.s02_hourly_ridge_features import keep_complete_days, build_hourly_examples
from src.s03_ridge_regression import fit_ridge_cholesky_reference, search_ridge_alpha
from src.s04_support_vector_regression import SELECTED_SVR_PARAMETERS, fit_rbf_svr, subsample_svr_training_hours
from src.s07_lstm_input_windows import LSTM_CONFIG, build_day_grid, build_lstm_calendar, build_lstm_tensors
from src.s08_lstm_training import LSTM_SEEDS, average_lstm_seeds, load_lstm_checkpoint
from src.s09_error_metrics import mae_and_rmse

PRELIMINARY = ROOT_DIR / "preliminary"
RESULTS = ROOT_DIR / "optimization" / "results"


def _shared():
    if not hasattr(_shared, "cache"):
        system = load_hourly_system_table()
        profiles = build_daily_load_profiles(system)
        _shared.cache = {"profiles": profiles, "examples": build_hourly_examples(keep_complete_days(profiles))}
    return _shared.cache


class TestRidgeAndSvrGroups(unittest.TestCase):
    """Ridge, SVR and the three Ridge solvers."""

    @classmethod
    def setUpClass(cls):
        cls.examples = _shared()["examples"]
        cls.saved = pd.read_csv(PRELIMINARY / "ercot_ml_24hour_forecasts.csv", parse_dates=["timestamp"])
        cls.test = cls.examples.split_mask("test")

    def test_split_sizes(self):
        self.assertEqual([int(self.examples.split_mask(s).sum()) for s in ("train", "val", "test")], [51_552, 17_256, 7_224])
        np.testing.assert_array_equal(self.examples.timestamps[self.test].to_numpy(), self.saved["timestamp"].to_numpy())
        np.testing.assert_array_equal(self.examples.target_mw[self.test], self.saved["actual_load_mw"].to_numpy())

    def test_ridge_search_matches_saved(self):
        model, results = search_ridge_alpha(self.examples)
        saved = pd.read_csv(PRELIMINARY / "ridge_validation_results.csv")
        np.testing.assert_allclose([r["mae_mw"] for r in results], saved["MAE_MW"], rtol=0, atol=1e-6)
        self.assertLess(np.abs(model.predict(self.examples.features[self.test]) - self.saved["ridge_forecast_mw"]).max(), 1e-6)

    def test_svr_selected_setting_matches_saved(self):
        model = fit_rbf_svr(*subsample_svr_training_hours(self.examples), **SELECTED_SVR_PARAMETERS)
        self.assertLess(np.abs(model.predict(self.examples.features[self.test]) - self.saved["svr_forecast_mw"]).max(), 1e-6)

    def test_solvers_match_saved_summary(self):
        ridge_fit = fit_ridge_cholesky_reference(self.examples)
        quadratic = solvers.build_ridge_quadratic(self.examples, ridge_fit)
        val = self.examples.split_mask("val")
        reference_val = ridge_fit.reference.predict(ridge_fit.standardized_features[val])
        saved = pd.read_csv(RESULTS / "ridge" / "solver_summary.csv").set_index("method")
        for label, solve in solvers.SOLVERS.items():
            with self.subTest(solver=label):
                trace, converged = solve(quadratic)
                weights = trace[-1][1]
                row = saved.loc[label]
                self.assertEqual(len(trace) - 1, row["iteration"])
                self.assertEqual(trace[-1][3], row["line_search_evaluations"])
                self.assertEqual(converged, bool(row["converged"]))
                diff = np.abs(quadratic.predict(ridge_fit.standardized_features[val], weights) - reference_val).max()
                self.assertAlmostEqual(diff, row["max_validation_difference_mw"], delta=1e-6)
                self.assertAlmostEqual(quadratic.gap(weights, ridge_fit.reference.coef_), row["objective_gap"],
                                       delta=1e-9 + 1e-6 * abs(row["objective_gap"]))


class TestFeedForward(unittest.TestCase):
    """Armijo GD vs SGD at seed 42 must repeat the saved validation trials."""

    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.ffn_data = ffn.standardize_ffn_targets(ffn.load_day_ahead_arrays())
        cls.starting_network = ffn.build_ffn_network(ffn.NETWORK_SEED)
        cls.saved = pd.read_csv(RESULTS / "feedforward" / "validation_trials.csv").set_index("method")

    def check(self, method, rate):
        run = ffn.train_ffn(self.ffn_data, method, rate, self.starting_network)
        row = self.saved.loc[method]
        self.assertEqual(run["summary"]["best_pass"], row["best_pass"])
        self.assertEqual(run["summary"]["gradient_evaluations"], row["gradient_evaluations"])
        self.assertEqual(run["summary"]["line_search_evaluations"], row["line_search_evaluations"])
        self.assertAlmostEqual(run["summary"]["validation_mae_mw"], row["validation_mae_mw"], delta=1e-6)
        return run

    def test_armijo(self):
        run = self.check("Armijo GD", None)
        forecast = ffn.forecast_ffn(self.ffn_data, run["weights"])
        saved = pd.read_csv(RESULTS / "feedforward" / "test_forecasts.csv", parse_dates=["timestamp"])
        days = pd.DatetimeIndex(pd.to_datetime(self.ffn_data.target_dates[self.ffn_data.masks["test"]]))
        index = days.repeat(24) + pd.to_timedelta(np.tile(np.arange(24), len(days)), unit="h")
        mine = pd.Series(forecast.ravel(), index=index).reindex(saved["timestamp"]).to_numpy()
        self.assertLess(np.abs(mine - saved["armijo_mw"]).max(), 1e-6)

    def test_sgd(self):
        self.check("SGD 0.03", 0.03)


class TestLSTM(unittest.TestCase):
    """Saved seed weights, loaded into the module network, must reproduce the saved forecasts."""

    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)  # the notebook's thread count; float32 sums depend on it
        profiles = _shared()["profiles"]
        cls.grid = build_day_grid(profiles)
        cls.data = build_lstm_tensors(cls.grid, build_lstm_calendar(cls.grid), LSTM_CONFIG)
        cls.models = [load_lstm_checkpoint(cls.data, s) for s in LSTM_SEEDS]
        cls.saved = pd.read_csv(PRELIMINARY / "lstm_outputs" / "lstm_day_ahead_forecasts.csv")

    def test_sample_counts(self):
        self.assertEqual({k: int(m.sum()) for k, m in self.data["masks"].items()},
                         {"train": 2_156, "val": 731, "test": 307})
        self.assertEqual(sum(p.numel() for p in self.models[0].parameters()), 70_424)

    def test_ensemble_matches_saved(self):
        for split, mae in (("val", 1_621.87), ("test", None)):
            with self.subTest(split=split):
                pred = average_lstm_seeds(self.models, self.data, split)
                saved = self.saved[self.saved["split"] == split]
                self.assertLess(np.abs(pred.ravel() - saved["lstm_mw"].to_numpy()).max(), 1e-6)
                rows = self.data["windows"]["target_rows"][self.data["masks"][split]]
                np.testing.assert_array_equal(self.grid.load[rows].ravel(), saved["actual_mw"].to_numpy())
                if mae is not None:
                    self.assertAlmostEqual(mae_and_rmse(self.grid.load[rows], pred)["mae_mw"], mae, delta=0.005)


class TestEvaluation(unittest.TestCase):
    """The report's comparison tables, recomputed from the shared cohort."""

    @classmethod
    def setUpClass(cls):
        cls.frame = evaluate.load_shared_test_hours()

    def test_table8_scores(self):
        table = evaluate.rank_models_by_error(self.frame).set_index("model")
        report = {"lstm": (1691.65, 2501.63), "ffn_sgd": (1786.59, 2625.83), "ffn_armijo": (2083.21, 2934.96),
                  "ridge": (2294.08, 3199.91), "svr": (2351.17, 3302.77), "previous_day": (2393.23, 3370.57),
                  "previous_week": (4606.45, 6339.62)}
        self.assertEqual(list(table.index), list(report))
        for model, (mae, rmse) in report.items():
            self.assertAlmostEqual(table.loc[model, "mae_mw"], mae, delta=0.005)
            self.assertAlmostEqual(table.loc[model, "rmse_mw"], rmse, delta=0.005)

    def test_table9_high_load(self):
        table = evaluate.score_high_load_hours(self.frame).set_index("model")
        self.assertEqual(table["top_hours"].iloc[0], 723)
        self.assertEqual(str(table["peak_timestamp"].iloc[0]), "2026-07-22 17:00:00")
        report = {"lstm": (1948.36, -3299.60), "ffn_sgd": (2120.74, -3886.60), "ffn_armijo": (2061.52, -6149.79),
                  "ridge": (2511.88, -7965.37), "svr": (1971.95, -7051.50)}
        for model, (top, peak) in report.items():
            self.assertAlmostEqual(table.loc[model, "top_mae_mw"], top, delta=0.005)
            self.assertAlmostEqual(table.loc[model, "peak_error_mw"], peak, delta=0.005)

    def test_table10_and_hours(self):
        seasons = evaluate.mae_by_season(self.frame).set_index("months")
        self.assertEqual(list(seasons["hours"]), [1416, 2136, 2208, 1464])
        self.assertAlmostEqual(seasons.loc["Jun–Aug", "lstm"], 1525.67, delta=0.005)
        self.assertAlmostEqual(seasons.loc["Mar–May", "svr"], 2851.23, delta=0.005)
        hours = evaluate.mae_by_hour_of_day(self.frame)
        self.assertAlmostEqual(hours.loc[0, "lstm"], 555.73, delta=0.005)
        self.assertAlmostEqual(hours.loc[23, "lstm"], 2143.70, delta=0.005)
        self.assertEqual(evaluate.count_daily_wins(self.frame, "lstm", "ridge")["wins"], 214)


class TestCodeStepRegistry(unittest.TestCase):

    def test_dependencies_point_to_registered_steps(self):
        for step in code_steps.REGISTRY.values():
            for upstream in step.depends_on:
                self.assertIn(upstream, code_steps.REGISTRY, f"{step.name} -> {upstream}")

    def test_trace_records_calls(self):
        with code_steps.trace() as calls:
            mae_and_rmse([1.0, 2.0], [2.0, 4.0])
        self.assertEqual(calls[0]["step"], "mae_and_rmse")
        self.assertEqual(calls[0]["output"], {"mae_mw": 1.5, "rmse_mw": np.sqrt(2.5)})


if __name__ == "__main__":
    unittest.main()
