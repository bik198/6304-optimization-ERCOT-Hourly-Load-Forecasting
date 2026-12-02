"""Code-step registry: tags each pipeline function so the presentation can find, show and trace it.

A code step is one function that performs one transformation. The `@code_step` decorator
records the step's name, its group, a one-sentence purpose, the steps it depends on, search
keywords, a summary of its input and output shapes, and its source location (file, start
line, end line). Calling the function behaves as before. Inside a `trace()` block, each
step call also records a compact summary of its inputs and output for the Numbers view.

Borrowed functions (such as the Step 0 pipeline in `data_pipeline.py`) are registered
with `register()` so their source files stay unchanged.
"""

from __future__ import annotations

import functools
import importlib
import inspect
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# One module per group of steps, in pipeline order.
GROUP_MODULES: tuple[str, ...] = (
    "src.s01_data_preparation",
    "src.s02_hourly_ridge_features",
    "src.s03_ridge_regression",
    "src.s04_support_vector_regression",
    "src.s05_ridge_gradient_solvers",
    "src.s06_feedforward_optimizers",
    "src.s07_lstm_input_windows",
    "src.s08_lstm_training",
    "src.s09_error_metrics",
    "src.s10_model_comparison",
)


@dataclass(frozen=True)
class CodeStep:
    name: str
    group: str
    explains: str
    depends_on: tuple[str, ...]
    file: str
    line: int
    qualname: str
    title: str = ""
    keywords: tuple[str, ...] = ()
    io: tuple[str, str] = ("", "")
    end_line: int = 0


REGISTRY: dict[str, CodeStep] = {}
_FUNCTIONS: dict[str, Callable] = {}
_active_trace: list[dict[str, Any]] | None = None


def _describe(fn: Callable) -> tuple[str, int, int, str]:
    """Return `(relative_file, start_line, end_line, qualname)` for an unwrapped function."""
    target = inspect.unwrap(fn)
    path = Path(inspect.getsourcefile(target)).resolve()
    try:
        file = path.relative_to(ROOT).as_posix()
    except ValueError:
        file = path.as_posix()
    lines, start_line = inspect.getsourcelines(target)
    end_line = start_line + len(lines) - 1
    return file, start_line, end_line, target.__qualname__


def source_of(name: str) -> str:
    """Return the exact Python source code lines of registered step `name`."""
    target = inspect.unwrap(_FUNCTIONS[name])
    return "".join(inspect.getsourcelines(target)[0]).rstrip("\n")


def register(
    name: str,
    fn: Callable,
    *,
    group: str,
    explains: str,
    depends_on: tuple[str, ...] = (),
    title: str = "",
    keywords: tuple[str, ...] = (),
    io: tuple[str, str] = ("", ""),
) -> Callable:
    """Register `fn` as step `name` and return a wrapper that reports to an active trace."""
    if name in REGISTRY:
        raise ValueError(f"Code step {name!r} is already registered.")
    file, line, end_line, qualname = _describe(fn)
    display_title = title or name.replace("_", " ").title()
    REGISTRY[name] = CodeStep(
        name=name,
        group=group,
        explains=explains,
        depends_on=tuple(depends_on),
        file=file,
        line=line,
        qualname=qualname,
        title=display_title,
        keywords=tuple(keywords),
        io=(io[0], io[1]),
        end_line=end_line,
    )
    _FUNCTIONS[name] = fn

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        result = fn(*args, **kwargs)
        if _active_trace is not None:
            _active_trace.append({
                "step": name,
                "inputs": summarize({"args": args, "kwargs": kwargs}),
                "output": summarize(result),
            })
        return result

    wrapper.code_step = REGISTRY[name]
    return wrapper


def code_step(
    name: str,
    *,
    group: str,
    explains: str,
    depends_on: tuple[str, ...] = (),
    title: str = "",
    keywords: tuple[str, ...] = (),
    io: tuple[str, str] = ("", ""),
) -> Callable:
    """Decorator form of `register()` for functions defined in this package."""
    return lambda fn: register(
        name,
        fn,
        group=group,
        explains=explains,
        depends_on=depends_on,
        title=title,
        keywords=keywords,
        io=io,
    )


@contextmanager
def trace() -> Iterator[list[dict[str, Any]]]:
    """Collect a summary record for every step call made inside the block."""
    global _active_trace
    previous, _active_trace = _active_trace, []
    try:
        yield _active_trace
    finally:
        _active_trace = previous


def summarize(value: Any, depth: int = 0, head: int = 5) -> Any:
    """Return a JSON-friendly sketch of a value: type, shape and the first few entries."""
    if depth > 3:
        return {"type": type(value).__name__}
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if hasattr(value, "detach") and hasattr(value, "numpy"):  # torch tensor
        value = value.detach().cpu().numpy()
    if isinstance(value, np.ndarray):
        first_values = value.ravel()[:head]
        return {
            "type": "ndarray",
            "dtype": str(value.dtype),
            "shape": list(value.shape),
            "head": [x.item() if isinstance(x, np.generic) else x for x in first_values],
        }
    if hasattr(value, "shape") and hasattr(value, "head"):  # pandas object
        sketch = {"type": type(value).__name__, "shape": list(value.shape)}
        if hasattr(value, "columns"):
            sketch["columns"] = [str(c) for c in value.columns[:20]]
        return sketch
    if isinstance(value, dict):
        return {str(k): summarize(v, depth + 1, head) for k, v in list(value.items())[:20]}
    if isinstance(value, (list, tuple)):
        return {
            "type": type(value).__name__,
            "length": len(value),
            "head": [summarize(v, depth + 1, head) for v in value[:head]],
        }
    return {"type": type(value).__name__}


def manifest(include_source: bool = False) -> list[dict[str, Any]]:
    """Every registered step as a dict, in registration order."""
    steps: list[dict[str, Any]] = []
    for step in REGISTRY.values():
        entry = asdict(step)
        if include_source:
            entry["source"] = source_of(step.name)
        steps.append(entry)
    return steps


def load_all_groups(include_source: bool = False) -> list[dict[str, Any]]:
    """Import every group module (s01..s10) so all steps are registered, then return the manifest."""
    for module in GROUP_MODULES:
        importlib.import_module(module)
    return manifest(include_source=include_source)
