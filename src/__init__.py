"""ASDS 6304 ERCOT Hourly Load Forecasting and Battery Dispatch Optimization.

This package houses the shared configuration constants, the leakage-safe Step 0 data
engineering pipeline, the code-step registry (`code_steps.py`), and the pipeline groups
(`s01_data_preparation` through `s10_model_comparison`) used across forecasting, optimization,
and the 5-layer Beadline presentation frontend.
"""

# Public submodules exposed when importing `src`
__all__ = ["code_steps", "config", "data_pipeline"]
