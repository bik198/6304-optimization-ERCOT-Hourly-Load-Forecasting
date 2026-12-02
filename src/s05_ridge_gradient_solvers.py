"""Ridge gradient solvers: fixed-step GD, Armijo GD and conjugate gradient on the Ridge quadratic.

Source logic: `optimization/ridge_solvers.ipynb` (cells 6 and 8). The notebook's single
`solve()` is split into one code step per method with the same arithmetic, so iteration counts
and traces match. Each trace entry is (elapsed seconds, weights, gradient norm, line-search trials).
"""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import numpy as np

from .code_steps import code_step
from .s02_hourly_ridge_features import HourlyExamples
from .s03_ridge_regression import StandardizedRidgeFit

RELATIVE_TOLERANCE = 1e-8
MAX_ITERATIONS = 10_000
ARMIJO_INITIAL_STEP, ARMIJO_SHRINK, ARMIJO_SUFFICIENT_DECREASE = 1.0, 0.5, 1e-4


@dataclass(frozen=True)
class Quadratic:
    hessian: np.ndarray
    linear_term: np.ndarray
    feature_means: np.ndarray
    target_mean: float

    def gap(self, weights: np.ndarray, optimum: np.ndarray) -> float:
        """f(w) - f(w*), computed from the difference to avoid cancelling large objective values."""
        delta = weights - optimum
        return float(delta @ (self.hessian @ optimum - self.linear_term) + 0.5 * delta @ self.hessian @ delta)

    def predict(self, standardized_features: np.ndarray, weights: np.ndarray) -> np.ndarray:
        return (standardized_features - self.feature_means) @ weights + self.target_mean


@code_step("build_ridge_quadratic", group="ridge_gradient_solvers", depends_on=("fit_ridge_cholesky_reference",),
           title="Form Ridge Quadratic (H, b)",
           io=("scaled train (12)", "H(12×12), b(12)"),
           keywords=("quadratic", "Hessian", "convex", "Ridge", "f(w)"),
           explains="Center the scaled training data and write Ridge as f(w) = ½wᵀHw − bᵀw.")
def build_ridge_quadratic(examples: HourlyExamples, ridge_fit: StandardizedRidgeFit) -> Quadratic:
    train = examples.split_mask("train")
    feature_means, target_mean = ridge_fit.standardized_features[train].mean(axis=0), examples.target_mw[train].mean()
    centered_features, centered_target = ridge_fit.standardized_features[train] - feature_means, examples.target_mw[train] - target_mean
    n, d = centered_features.shape
    alpha = ridge_fit.reference.alpha
    hessian = (centered_features.T @ centered_features + alpha * np.eye(d)) / n
    return Quadratic(hessian, (centered_features.T @ centered_target) / n, feature_means, float(target_mean))


def _initial_state(quadratic: Quadratic):
    weights = np.zeros_like(quadratic.linear_term)
    gradient = -quadratic.linear_term
    squared_norm = float(gradient @ gradient)
    return weights, gradient, squared_norm, RELATIVE_TOLERANCE ** 2 * squared_norm


@code_step("fixed_step_gradient_descent", group="ridge_gradient_solvers", depends_on=("build_ridge_quadratic",),
           title="Fixed-Step Gradient Descent",
           io=("H, b, step=1/L", "10,000 iters (cap)"),
           keywords=("fixed step", "gradient descent", "1/L", "eigenvalue", "10,000", "0.168 MW"),
           explains="Step against the gradient by 1/L, where L is the largest Hessian eigenvalue.")
def fixed_step_gradient_descent(quadratic: Quadratic):
    started = perf_counter()
    weights, gradient, squared_norm, tolerance_squared = _initial_state(quadratic)
    step = 1 / np.linalg.eigvalsh(quadratic.hessian)[-1]
    trace = [(perf_counter() - started, weights, np.sqrt(squared_norm), 0)]
    while squared_norm > tolerance_squared and len(trace) <= MAX_ITERATIONS:
        weights = weights - step * gradient
        gradient = quadratic.hessian @ weights - quadratic.linear_term
        squared_norm = float(gradient @ gradient)
        trace.append((perf_counter() - started, weights, np.sqrt(squared_norm), 0))
    return trace, squared_norm <= tolerance_squared


@code_step("armijo_gradient_descent", group="ridge_gradient_solvers", depends_on=("build_ridge_quadratic",),
           title="Armijo Backtracking GD",
           io=("H, b, backtrack", "4,749 iters / 35.5 ms"),
           keywords=("Armijo", "backtracking", "line search", "4,749", "35.5 ms", "9,501"),
           explains="Try step 1, halve until the objective falls by at least 1e-4 · step · ‖∇f‖², then step.")
def armijo_gradient_descent(quadratic: Quadratic):
    started = perf_counter()
    weights, gradient, squared_norm, tolerance_squared = _initial_state(quadratic)
    trials = 0
    trace = [(perf_counter() - started, weights, np.sqrt(squared_norm), trials)]
    while squared_norm > tolerance_squared and len(trace) <= MAX_ITERATIONS:
        step = ARMIJO_INITIAL_STEP
        curvature = float(gradient @ (quadratic.hessian @ gradient))
        while True:  # exact objective change of a quadratic along -gradient
            trials += 1
            change = -step * squared_norm + 0.5 * step ** 2 * curvature
            if change <= -ARMIJO_SUFFICIENT_DECREASE * step * squared_norm:
                break
            step *= ARMIJO_SHRINK
        weights = weights - step * gradient
        gradient = quadratic.hessian @ weights - quadratic.linear_term
        squared_norm = float(gradient @ gradient)
        trace.append((perf_counter() - started, weights, np.sqrt(squared_norm), trials))
    return trace, squared_norm <= tolerance_squared


@code_step("conjugate_gradient", group="ridge_gradient_solvers", depends_on=("build_ridge_quadratic",),
           title="Linear Conjugate Gradient",
           io=("H, b, H-conjugate", "13 iters / 0.12 ms"),
           keywords=("conjugate gradient", "CG", "13 iterations", "0.12 ms", "orthogonal", "fastest solver"),
           explains="Move along directions that are conjugate under H, so each step never undoes an earlier one.")
def conjugate_gradient(quadratic: Quadratic):
    started = perf_counter()
    weights, gradient, squared_norm, tolerance_squared = _initial_state(quadratic)
    direction = -gradient
    trace = [(perf_counter() - started, weights, np.sqrt(squared_norm), 0)]
    while squared_norm > tolerance_squared and len(trace) <= MAX_ITERATIONS:
        curvature = quadratic.hessian @ direction
        step = squared_norm / (direction @ curvature)
        weights = weights + step * direction
        gradient = quadratic.hessian @ weights - quadratic.linear_term
        new_squared_norm = float(gradient @ gradient)
        direction = -gradient + (new_squared_norm / squared_norm) * direction
        squared_norm = new_squared_norm
        trace.append((perf_counter() - started, weights, np.sqrt(squared_norm), 0))
    return trace, squared_norm <= tolerance_squared


SOLVERS = {"Fixed-step GD": fixed_step_gradient_descent, "Armijo GD": armijo_gradient_descent, "Conjugate gradient": conjugate_gradient}
