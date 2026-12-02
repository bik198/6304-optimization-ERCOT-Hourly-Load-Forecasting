"""Write web/public/data/slides.json: 8 slides + Details drawers, facts only.

Copy rule: every sentence on a slide must be traceable to `report 1.docx`, the deck notes,
or a number computed here from the saved results. Derived numbers (ratios, differences,
percentages) are computed in this file, never typed by hand, so the overview and the
slides cannot disagree. Project-specific names and colours live in beadline_project.py.

    python export_slides_data.py
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from beadline_project import MODEL, PARTS, PROJECT, SOLVER
from src import s10_model_comparison as comparison
from src.s02_hourly_ridge_features import HOURLY_FEATURE_NAMES
from src.s04_support_vector_regression import SVR_MAX_TRAINING_ROWS as SVR_MAX_TRAINING_ROWS
from src.s05_ridge_gradient_solvers import MAX_ITERATIONS as SOLVER_MAX_ITERATIONS

ROOT = Path(__file__).resolve().parent
PRELIMINARY_DIR = ROOT / "preliminary"
RESULTS_DIR = ROOT / "optimization" / "results"
DECK = ROOT / "presentation_v2.pptx"
WEB_DATA = ROOT / "web" / "public" / "data"
OUT_PATH = WEB_DATA / "slides.json"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LEARNED_MODELS = ("lstm", "ffn_sgd", "ffn_armijo", "ridge", "svr")


def round_or_none(value, decimals=2):
    return None if value is None or not np.isfinite(value) else round(float(value), decimals)


def fmt_number(value, decimals=2):
    """1234.5 -> '1,234.50'."""
    return f"{value:,.{decimals}f}"


def ordinal(n: int) -> str:
    """1 -> 'first', 2 -> 'second', ... (rank words used in spoken copy)."""
    return ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth")[n - 1]


def clock12(hour: int) -> str:
    """13 -> '1 PM', 3 -> '3 AM'."""
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def pct_lower(a, b):
    """Percent by which `a` is lower than `b`."""
    return 100 * (1 - a / b)


def deck_notes() -> dict[int, dict]:
    """Speaker notes from presentation_v2.pptx keyed by slide number (if the deck exists)."""
    notes = {}
    if not DECK.exists():
        return notes
    with zipfile.ZipFile(DECK) as z:
        for name in z.namelist():
            notes_match = re.match(r"ppt/notesSlides/notesSlide(\d+)\.xml$", name)
            if not notes_match:
                continue
            xml = z.read(name).decode("utf-8")
            paras = ["".join(re.findall(r"<a:t>(.*?)</a:t>", p)) for p in re.findall(r"<a:p>.*?</a:p>", xml, re.S)]
            text = " ".join(p for p in paras if p.strip() and not p.strip().isdigit())
            text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            head = re.match(r"\s*(.+?)\s*\|\s*(\d+:\d\d)\s*(.*)", text, re.S)
            if head:
                notes[int(notes_match.group(1))] = {"speaker": head.group(1), "time": head.group(2), "text": head.group(3).strip()}
            elif text.strip():
                notes[int(notes_match.group(1))] = {"speaker": "", "time": "", "text": text.strip()}
        by_slide = {}
        for name in z.namelist():
            slide_match = re.match(r"ppt/slides/_rels/slide(\d+)\.xml\.rels$", name)
            if slide_match:
                notes_ref = re.search(r"notesSlide(\d+)\.xml", z.read(name).decode("utf-8"))
                if notes_ref and int(notes_ref.group(1)) in notes:
                    by_slide[int(slide_match.group(1))] = notes[int(notes_ref.group(1))]
    return by_slide


def log_sample(frame: pd.DataFrame, col: str, n: int = 80) -> pd.DataFrame:
    vals = frame[col].to_numpy()
    if len(vals) <= n:
        return frame
    targets = np.unique(np.round(np.geomspace(max(vals.min(), 1), vals.max(), n)))
    idx = np.unique(np.concatenate([[0, len(vals) - 1], np.searchsorted(vals, targets).clip(0, len(vals) - 1)]))
    return frame.iloc[idx]


# ---------------------------------------------------------------- charts

def series(key, points, **extra):
    label, color = MODEL[key]
    return {"label": label, "color": color, "points": points, **extra}


def chart_ridge_alpha():
    results = pd.read_csv(PRELIMINARY_DIR / "ridge_validation_results.csv")
    return {"type": "line", "title": "Ridge validation MAE by regularization α", "x": {"label": "α", "log": True},
            "y": {"label": "Validation MAE", "unit": "MW"},
            "series": [series("ridge", [[round_or_none(alpha, 4), round_or_none(mae)] for alpha, mae in zip(results["Alpha"], results["MAE_MW"])], markers=True)]}


def chart_svr_grid():
    results = pd.read_csv(PRELIMINARY_DIR / "svr_validation_results.csv").sort_values("MAE_MW")
    rows = [{"label": f"C {C:g} · ε {epsilon:g} · γ {gamma}", "value": round_or_none(mae), "highlight": i == 0}
            for i, (C, epsilon, gamma, mae) in enumerate(zip(results["C"], results["epsilon"], results["gamma"], results["MAE_MW"]))]
    return {"type": "dots", "title": "RBF-SVR validation MAE, 12 settings", "unit": "MW", "rows": rows, "color": MODEL["svr"][1]}


def chart_solvers():
    hist = pd.read_csv(RESULTS_DIR / "ridge" / "history.csv")
    out = []
    for method, color in SOLVER.items():
        part = hist[(hist["method"] == method) & (hist["iteration"] >= 1) & (hist["objective_gap"] > 0)]
        part = log_sample(part, "iteration")
        out.append({"label": method, "color": color,
                    "points": [[int(i), float(f"{g:.4g}")] for i, g in zip(part["iteration"], part["objective_gap"])]})
    return {"type": "line", "title": "Ridge objective gap by iteration (same objective, same start)",
            "x": {"label": "Iteration (log scale)", "log": True},
            "y": {"label": "Objective gap", "unit": "MW²", "log": True}, "series": out}


def chart_ffn():
    hist = pd.read_csv(RESULTS_DIR / "feedforward" / "training_history.csv")
    out = []
    for method, key in (("Armijo GD", "ffn_armijo"), ("SGD 0.03", "ffn_sgd")):
        part = hist[(hist["method"] == method) & (hist["pass"] >= 1)]
        out.append(series(key, [[round_or_none(seconds, 3), round_or_none(mae)] for seconds, mae in zip(part["optimizer_seconds"], part["validation_mae_mw"])]))
    return {"type": "line", "title": "Feed-forward validation MAE vs. optimizer time, 100 passes, seed 42",
            "x": {"label": "Optimizer time", "unit": "s"}, "y": {"label": "Validation MAE", "unit": "MW"}, "series": out}


def chart_lstm_screen():
    results = pd.read_csv(RESULTS_DIR / "lstm" / "screening.csv").sort_values("mae_mw")
    rows = [{"label": f"{lookback}d lookback · {hidden} units · lr {lr:g}" + (" (original)" if name == "original" else ""),
             "value": round_or_none(mae), "highlight": name == "original"}
            for name, lookback, hidden, lr, mae in zip(results["name"], results["lookback"], results["hidden"], results["lr"], results["mae_mw"])]
    return {"type": "dots", "title": "LSTM validation screen, 11 settings, seed 42", "unit": "MW", "rows": rows,
            "color": MODEL["lstm"][1]}


def chart_peak_day(frame, worst):
    """Actual, LSTM and the worst learned forecast in colour; the other models as grey context lines."""
    peak = frame.loc[frame["actual"].idxmax()]
    day = frame[frame["timestamp"].dt.normalize() == peak["timestamp"].normalize()]
    pts = lambda col: [[int(t.hour), round_or_none(v)] for t, v in zip(day["timestamp"], day[col])]
    out = [{"label": "Measured load", "color": None, "points": pts("actual")}, series("lstm", pts("lstm")), series(worst, pts(worst))]
    out += [series(k, pts(k), secondary=True) for k in ("ffn_sgd", "ffn_armijo", "ridge", "svr") if k != worst]
    return {"type": "line", "title": f"Day of the 2026 maximum ({peak['timestamp']:%b %d, %Y}): forecasts vs. measured load",
            "x": {"label": "Hour of day", "hours": True}, "y": {"label": "Load", "unit": "MW"}, "series": out}


def chart_full_test_set(frame):
    """Daily mean forecast vs. measured load across all 301 matched test days (Jan–Nov 2026)."""
    daily = (
        frame.assign(day=frame["timestamp"].dt.normalize())
        .groupby("day")[["actual", "lstm", "ffn_sgd", "ffn_armijo", "ridge", "svr", "previous_day"]]
        .mean()
        .sort_index()
    )
    dates = [f"{dt:%b %d, %Y}" for dt in daily.index]
    ticks = [
        {"v": i, "label": f"{dt:%b}"}
        for i, dt in enumerate(daily.index)
        if i == 0 or dt.month != daily.index[i - 1].month
    ]
    pts = lambda col: [[i, round_or_none(v, 0)] for i, v in enumerate(daily[col])]
    out = [
        {"label": "Measured load", "color": None, "points": pts("actual")},
        series("lstm", pts("lstm")),
        series("ridge", pts("ridge")),
        series("ffn_sgd", pts("ffn_sgd"), secondary=True),
        series("ffn_armijo", pts("ffn_armijo"), secondary=True),
        series("svr", pts("svr"), secondary=True),
        series("previous_day", pts("previous_day"), secondary=True),
    ]
    return {
        "type": "line",
        "title": f"Full 2026 test set ({daily.index.min():%b %d} – {daily.index.max():%b %d, %Y}, {len(daily)} matched days): daily mean forecast vs. measured load",
        "x": {"label": "2026 test date (daily mean)", "ticks": ticks, "dates": dates},
        "y": {"label": "Daily mean load", "unit": "MW"},
        "series": out,
    }


def chart_last_test_day(frame):
    """Forecast vs. measured load on the final matched test day in the 2026 evaluation cohort."""
    last_date = frame["timestamp"].dt.normalize().max()
    day = frame[frame["timestamp"].dt.normalize() == last_date].sort_values("timestamp")
    pts = lambda col: [[int(t.hour), round_or_none(v)] for t, v in zip(day["timestamp"], day[col])]
    out = [
        {"label": "Measured load", "color": None, "points": pts("actual")},
        series("lstm", pts("lstm")),
        series("ffn_sgd", pts("ffn_sgd")),
        series("ridge", pts("ridge")),
        series("ffn_armijo", pts("ffn_armijo"), secondary=True),
        series("svr", pts("svr"), secondary=True),
        series("previous_day", pts("previous_day"), secondary=True),
    ]
    return {
        "type": "line",
        "title": f"Last matched test day ({last_date:%b %d, %Y}): forecasts vs. measured load",
        "x": {"label": "Hour of day", "hours": True},
        "y": {"label": "Load", "unit": "MW"},
        "series": out,
    }


def chart_scores(frame):
    table = comparison.rank_models_by_error(frame)
    rows = [{"label": MODEL[m][0], "value": round_or_none(v), "highlight": m == "lstm"} for m, v in zip(table["model"], table["mae_mw"])]
    return {"type": "bars", "title": f"2026 MAE on {len(frame):,} matched hours (lower is better)", "unit": "MW", "rows": rows, "color": MODEL["lstm"][1]}


def chart_by_hour(frame, keys=("lstm", "previous_day")):
    hours = comparison.mae_by_hour_of_day(frame, keys)
    return {"type": "line", "title": "2026 MAE at each forecast hour",
            "x": {"label": "Hour of day", "hours": True}, "y": {"label": "MAE", "unit": "MW", "zero": True},
            "series": [series(k, [[int(h), round_or_none(v)] for h, v in zip(hours.index, hours[k])]) for k in keys]}


def chart_first_week():
    first_week = pd.read_csv(PRELIMINARY_DIR / "ercot_ml_24hour_forecasts.csv", parse_dates=["timestamp"]).head(168)
    ticks = [{"v": i, "label": f"{t:%b %d}"} for i, t in enumerate(first_week["timestamp"]) if t.hour == 0]
    out = [{"label": "Measured load", "color": None, "points": [[i, round_or_none(v)] for i, v in enumerate(first_week["actual_load_mw"])]},
           series("ridge", [[i, round_or_none(v)] for i, v in enumerate(first_week["ridge_forecast_mw"])]),
           series("svr", [[i, round_or_none(v)] for i, v in enumerate(first_week["svr_forecast_mw"])])]
    return {"type": "line", "title": "Measured load and both classical forecasts, first 168 test hours",
            "x": {"label": "Date", "ticks": ticks, "hourly": True}, "y": {"label": "Load", "unit": "MW"}, "series": out}


def chart_high_load(frame):
    high_load_scores = comparison.score_high_load_hours(frame, list(LEARNED_MODELS)).sort_values("top_mae_mw")
    rows = [{"label": MODEL[m][0], "value": round_or_none(v), "highlight": m == "lstm"} for m, v in zip(high_load_scores["model"], high_load_scores["top_mae_mw"])]
    return {"type": "bars", "title": f"MAE on the {int(high_load_scores['top_hours'].iloc[0])} highest-load 2026 hours", "unit": "MW", "rows": rows,
            "color": MODEL["lstm"][1]}


def chart_seasons(frame, keys):
    s = comparison.mae_by_season(frame, list(keys))
    return {"type": "line", "title": "2026 MAE by block of months",
            "x": {"label": "Months", "ticks": [{"v": i, "label": m} for i, m in enumerate(s["months"])]},
            "y": {"label": "MAE", "unit": "MW", "zero": True},
            "series": [series(k, [[i, round_or_none(v)] for i, v in enumerate(s[k])], markers=True) for k in keys]}


def chart_monthly(eda):
    rows = [{"label": MONTHS[m["month"] - 1], "value": m["mean"], "highlight": m["month"] in (3, 8)} for m in eda["monthly"]]
    return {"type": "bars", "title": "Average ERCOT load by month (2018–2026, years pooled)", "unit": "MW", "rows": rows, "color": 0, "keepOrder": True}


# ---------------------------------------------------------------- facts

def compute_facts(eda):
    """Every derived number used in copy, computed once."""
    frame = comparison.load_shared_test_hours()
    test_scores = comparison.rank_models_by_error(frame).set_index("model")
    high_load_scores = comparison.score_high_load_hours(frame, list(LEARNED_MODELS)).set_index("model")
    by_hour = comparison.mae_by_hour_of_day(frame, ("lstm",))
    season_keys = ("lstm", "ffn_sgd", "ridge", "svr")
    season_mae = comparison.mae_by_season(frame, list(season_keys)).set_index("months")
    solver = pd.read_csv(RESULTS_DIR / "ridge" / "solver_summary.csv").set_index("method")
    ffn_seed_summary = pd.read_csv(RESULTS_DIR / "feedforward" / "robustness_summary.csv").set_index("method")
    ridge_val = pd.read_csv(PRELIMINARY_DIR / "ridge_validation_results.csv").set_index("Alpha")
    svr_val = pd.read_csv(PRELIMINARY_DIR / "svr_validation_results.csv").sort_values("MAE_MW").iloc[0]
    splits = {s["split"]: s for s in eda["splits"]}
    overall = eda["hourly"]["overall"]
    month = {m["month"]: m["mean"] for m in eda["monthly"]}
    peak_err = {m: high_load_scores.loc[m, "peak_error_mw"] for m in LEARNED_MODELS}
    spring_worst = all(season_mae[k].idxmax() == "Mar–May" for k in season_keys)
    audit = json.loads((ROOT / "outputs" / "step0_audit_summary.json").read_text(encoding="utf-8"))
    ffn_runs = pd.read_csv(RESULTS_DIR / "feedforward" / "comparison.csv").set_index("method")
    ffn_seeds = pd.read_csv(RESULTS_DIR / "feedforward" / "robustness_trials.csv").pivot(
        index="seed", columns="method", values="validation_mae_mw")
    screen = pd.read_csv(RESULTS_DIR / "lstm" / "screening.csv")
    screen_original = screen.query("name == 'original' and seed == 42").iloc[0]
    screen_best = screen.loc[screen["mae_mw"].idxmin()]
    ensembles = pd.read_csv(RESULTS_DIR / "lstm" / "validation_ensembles.csv").set_index("name")
    rank = {m: i + 1 for i, m in enumerate(test_scores.index)}
    # Qualitative sentences in the copy are only true if these hold; fail the export otherwise.
    assert list(test_scores.sort_values("rmse_mw").index) == list(test_scores.index), "copy says MAE and RMSE rank the same"
    assert (ffn_seeds["Mini-batch SGD"] < ffn_seeds["Armijo GD"]).all(), "copy says SGD wins for every seed"
    assert ensembles["mae_mw"].idxmin() == "original", "copy says the original LSTM configuration ranked first"
    return {
        "frame": frame, "test_scores": test_scores, "high_load_scores": high_load_scores, "season_mae": season_mae, "season_keys": season_keys, "solver": solver, "ffn_seed_summary": ffn_seed_summary,
        "ridge_val": ridge_val, "svr_val": svr_val, "splits": splits, "month": month,
        "lo": int(np.argmin(overall)), "hi": int(np.argmax(overall)), "lo_mw": overall[int(np.argmin(overall))], "hi_mw": overall[int(np.argmax(overall))],
        "growth": pct_lower(splits["train"]["mean"], splits["test"]["mean"]) * -1,  # % rise train -> test
        "growth_pct": 100 * (splits["test"]["mean"] / splits["train"]["mean"] - 1),
        "speedup": solver.loc["Armijo GD", "elapsed_ms"] / solver.loc["Conjugate gradient", "elapsed_ms"],
        "sgd_gain": ffn_seed_summary.loc["Armijo GD", "mean_validation_mae_mw"] - ffn_seed_summary.loc["Mini-batch SGD", "mean_validation_mae_mw"],
        "svr_val_gain": ridge_val["MAE_MW"].min() - svr_val["MAE_MW"],
        "ridge_test_gain": test_scores.loc["svr", "mae_mw"] - test_scores.loc["ridge", "mae_mw"],
        "lead": test_scores.loc["ffn_sgd", "mae_mw"] - test_scores.loc["lstm", "mae_mw"],
        "vs_prev": pct_lower(test_scores.loc["lstm", "mae_mw"], test_scores.loc["previous_day", "mae_mw"]),
        "vs_ridge": pct_lower(test_scores.loc["lstm", "mae_mw"], test_scores.loc["ridge", "mae_mw"]),
        "vs_ffn": pct_lower(test_scores.loc["lstm", "mae_mw"], test_scores.loc["ffn_sgd", "mae_mw"]),
        "hour0": by_hour["lstm"].iloc[0], "hour23": by_hour["lstm"].iloc[-1],
        "peak_err": peak_err, "all_under": all(v < 0 for v in peak_err.values()),
        "worst_peak": min(peak_err, key=peak_err.get),
        "spring_worst": spring_worst,
        "wins": comparison.count_daily_wins(frame, "lstm", "ridge"),
        "peak_mw": float(frame["actual"].max()),
        "hours": len(frame),
        "rank": rank,
        "ridge_alpha": float(ridge_val["MAE_MW"].idxmin()),
        "svr_best": svr_val,
        "svr_settings": len(pd.read_csv(PRELIMINARY_DIR / "svr_validation_results.csv")),
        "n_hourly_features": len(HOURLY_FEATURE_NAMES),
        "svr_sample_rows": SVR_MAX_TRAINING_ROWS,
        "solver_cap": SOLVER_MAX_ITERATIONS,
        "ffn_train_days": audit["day_ahead_sample_counts"]["train_days"],
        "ffn_n_features": audit["day_ahead_sample_counts"]["n_features"],
        "ffn_updates_sgd": int(ffn_runs.loc["SGD 0.03", "gradient_evaluations"]),
        "ffn_updates_armijo": int(ffn_runs.loc["Armijo GD", "gradient_evaluations"]),
        "ffn_seconds_sgd": float(ffn_runs.loc["SGD 0.03", "optimizer_seconds"]),
        "ffn_seconds_armijo": float(ffn_runs.loc["Armijo GD", "optimizer_seconds"]),
        "ffn_sgd_test_gain_pct": pct_lower(test_scores.loc["ffn_sgd", "mae_mw"], test_scores.loc["ffn_armijo", "mae_mw"]),
        "screen_original_mae": float(screen_original["mae_mw"]),
        "screen_gain": float(screen_original["mae_mw"] - screen_best["mae_mw"]),
        "screen_best_lookback": int(screen_best["lookback"]),
        "last_day_label": f"{frame['timestamp'].dt.normalize().max():%b %d, %Y}",
        "last_day_mae": {
            m: float((frame.loc[frame["timestamp"].dt.normalize() == frame["timestamp"].dt.normalize().max(), m]
                      - frame.loc[frame["timestamp"].dt.normalize() == frame["timestamp"].dt.normalize().max(), "actual"]).abs().mean())
            for m in ("lstm", "ffn_sgd", "ffn_armijo", "ridge", "svr", "previous_day")
        },
    }


# ---------------------------------------------------------------- 8 slides

def build_slides(eda, notes, facts):
    test_scores, high_load_scores, solver, splits, month = facts["test_scores"], facts["high_load_scores"], facts["solver"], facts["splits"], facts["month"]
    frame, ridge_val, svr_val = facts["frame"], facts["ridge_val"], facts["svr_val"]
    seeds = pd.read_csv(RESULTS_DIR / "lstm" / "validation_trials.csv").query("name == 'original'").set_index("seed")
    lstm_ensembles = pd.read_csv(RESULTS_DIR / "lstm" / "validation_ensembles.csv").set_index("name")
    batch = pd.read_csv(RESULTS_DIR / "lstm" / "batch_size" / "validation_summary.csv").sort_values("batch_size")
    robust = pd.read_csv(RESULTS_DIR / "feedforward" / "robustness_trials.csv").pivot(index="seed", columns="method", values="validation_mae_mw")
    ffn_seed_summary = facts["ffn_seed_summary"]
    cg_row, armijo_row, fixed_step_row = (solver.loc[m] for m in ("Conjugate gradient", "Armijo GD", "Fixed-step GD"))
    speed = f"{facts['speedup']:.0f}×"
    season_mae = facts["season_mae"]
    lstm_spring, lstm_summer = season_mae.loc["Mar–May", "lstm"], season_mae.loc["Jun–Aug", "lstm"]
    worst = facts["worst_peak"]

    def merge_notes(*slides, cue: str):
        chunks = [notes[s]["text"] for s in slides if s in notes and notes[s].get("text")]
        return {"speaker": "", "time": "", "text": "\n\n".join(chunks) if chunks else cue}

    peak_line = "All five learned forecasts were below" if facts["all_under"] else "Forecasts missed"
    season_line = "spring had the highest error for each model" if facts["spring_worst"] else "error varied by season"

    return [
        {
            "id": "slide1", "part": 1, "step": "audit_and_deduplicate",
            "steps": ["audit_and_deduplicate", "load_hourly_system_table", "build_daily_load_profiles", "build_day_ahead_features"],
            "title": "Cleaning the Data",
            "headline": f"{eda['meta']['rawRows']:,} zone rows reduce to {eda['meta']['hours']:,} system hours, split by year",
            "sub": "The raw file repeats ERCOT system demand on all eight weather-zone rows for each hour; the audit found a 0 MW spread across zones. "
                   "Keeping one row per timestamp and daylight-saving flag leaves one target per physical hour. "
                   "Fitting used 2018–2023, selection used 2024–2025, and scoring used 2026 through November 4.",
            "say": f"The raw file repeats system demand on all eight zone rows, so {eda['meta']['rawRows']:,} rows reduce to {eda['meta']['hours']:,} hours, split by year into train, validation, and test.",
            "stats": [
                [f"{eda['meta']['rawRows']:,} → {eda['meta']['hours']:,}", "Zone rows → system hours"],
                ["2018–23 · 2024–25 · 2026", "Train · Validation · Test"],
                [f"{facts['wins']['days']} days · {facts['hours']:,} h", "Matched 2026 test hours for every model"],
            ],
            "charts": [{"type": "eda:pipeline"}, {"type": "eda:splits"}],
            "callouts": [
                ["Forecast timing", "At the end of day d, each model forecasts the 24 hourly loads of day d + 1 from historical loads and calendar information. Observed target-day weather is excluded."],
            ],
            "details": {
                "label": "Details: split sizes and data-issue treatments (report Tables 2–3)",
                "tables": [
                    {"columns": ["Period", "System hours", "Step 0 target days", "Mean load"],
                     "rows": [[lbl, f"{splits[k]['hours']:,}", f"{splits[k]['days']:,}", f"{splits[k]['mean'] / 1000:.2f} GW"]
                              for k, lbl in (("train", "2018–2023"), ("val", "2024–2025"), ("test", "Jan 1–Nov 4, 2026"))]},
                    {"columns": ["Audit finding", "Treatment"],
                     "rows": [
                         ["Nine repeated fall-back hours", "Both records kept in the hourly audit; neural inputs average the repeated hour for a fixed 24-slot day."],
                         ["Nine skipped spring-forward hours", "Neural pipelines interpolate the missing slot; Ridge/SVR excludes affected days and incomplete lag profiles."],
                         ["Entire day missing on October 30, 2026", "No test target for that day; the LSTM fills input history with the same hour one week earlier."],
                         ["274 raw weather cells missing", "Imputed with training-period medians; target-day observed weather is excluded from forecast features."],
                     ]},
                ],
            },
            "notes": merge_notes(2, 3, 4, cue="Zone rows to system hours; year-based split."),
        },
        {
            "id": "slide2", "part": 1, "step": "load_hourly_system_table",
            "steps": ["load_hourly_system_table", "build_daily_load_profiles"],
            "title": "Load Patterns",
            "headline": f"Average load rose {facts['growth_pct']:.1f}% from training to test; the daily mean swings {(facts['hi_mw'] - facts['lo_mw']) / 1000:.2f} GW",
            "sub": f"Mean load was {splits['train']['mean'] / 1000:.2f} GW in 2018–2023, {splits['val']['mean'] / 1000:.2f} GW in 2024–2025, and {splits['test']['mean'] / 1000:.2f} GW in 2026. "
                   f"The average day has its low near {facts['lo']:02d}:00 ({facts['lo_mw'] / 1000:.2f} GW) and its high near {facts['hi']:02d}:00 ({facts['hi_mw'] / 1000:.2f} GW). "
                   "Seasonal peaks and the shift in load level motivate lag and calendar inputs.",
            "say": f"Average load rose {facts['growth_pct']:.1f}% from training to test, and the average day swings about {(facts['hi_mw'] - facts['lo_mw']) / 1000:.0f} gigawatts between {clock12(facts['lo'])} and {clock12(facts['hi'])}.",
            "stats": [
                [f"{splits['train']['mean'] / 1000:.2f} → {splits['test']['mean'] / 1000:.2f} GW", f"Mean load, train → test (+{facts['growth_pct']:.1f}%)"],
                [f"{facts['lo_mw'] / 1000:.2f} → {facts['hi_mw'] / 1000:.2f} GW", f"Hourly mean, {facts['lo']:02d}:00 → {facts['hi']:02d}:00"],
                [f"{month[3] / 1000:.2f} → {month[8] / 1000:.2f} GW", "Monthly mean, March → August"],
            ],
            "charts": [{"type": "eda:growth"}, {"type": "eda:hourly"}],
            "callouts": [
                ["Winter Storm Uri", "Flagged for 168 system hours, February 14–20, 2021, inside the training period. The primary LSTM excluded 21 training windows that intersect it."],
            ],
            "details": {
                "label": "Details: monthly means and the Winter Storm Uri interval",
                "charts": [chart_monthly(eda), {"type": "eda:uri"}],
            },
            "notes": merge_notes(5, 6, cue="Level shift across splits; daily cycle."),
        },
        {
            "id": "slide3", "part": 2, "step": "search_ridge_alpha",
            "steps": ["keep_complete_days", "build_hourly_examples", "search_ridge_alpha", "fit_ridge_cholesky_reference", "subsample_svr_training_hours", "fit_rbf_svr", "search_svr_grid"],
            "title": "Ridge vs. RBF-SVR",
            "headline": "RBF-SVR beat Ridge on 2024–2025 validation; Ridge beat RBF-SVR on the 2026 test",
            "sub": f"Both models use the same {facts['n_hourly_features']} inputs per hour: same-hour load one day and one week earlier, summaries of the previous day, and calendar encodings. "
                   "Ridge fits an L2-penalized linear relationship; the RBF kernel can represent nonlinear relationships. "
                   "Settings were selected by validation MAE.",
            "say": f"With the same {facts['n_hourly_features']} inputs, RBF-SVR was {facts['svr_val_gain']:.0f} megawatts better on validation, but Ridge was {facts['ridge_test_gain']:.0f} megawatts better on the 2026 test.",
            "stats": [
                [f"{facts['n_hourly_features']} inputs per hour", "Lags, previous-day summaries, calendar"],
                [f"{fmt_number(svr_val['MAE_MW'])} vs {fmt_number(ridge_val['MAE_MW'].min())} MW", f"Validation MAE: RBF-SVR vs Ridge (SVR −{facts['svr_val_gain']:.2f})"],
                [f"{fmt_number(test_scores.loc['ridge', 'mae_mw'])} vs {fmt_number(test_scores.loc['svr', 'mae_mw'])} MW", f"2026 test MAE: Ridge vs RBF-SVR (Ridge −{facts['ridge_test_gain']:.2f})"],
            ],
            "charts": [chart_first_week()],
            "callouts": [
                ["Ranking did not carry over", f"The validation ranking did not carry over to test. The 2026 maximum ({splits['test']['peak'] / 1000:.2f} GW) is above the training maximum ({splits['train']['peak'] / 1000:.2f} GW)."],
            ],
            "details": {
                "label": f"Details: the {facts['n_hourly_features']} inputs, Ridge α search, and {facts['svr_settings']} SVR settings (report Tables 5–6)",
                "charts": [chart_ridge_alpha(), chart_svr_grid()],
                "tables": [
                    {"columns": ["Input group", "Count", "Inputs"],
                     "rows": [["Same-hour lags", "2", "Load 24 hours and 7 days earlier"],
                              ["Previous-day summaries", "3", "Previous day mean, maximum, and minimum load"],
                              ["Calendar", "7", "Sine/cosine of hour, weekday, month; weekend flag"]]},
                    {"columns": ["Model", "Selected settings", "Validation MAE", "2026 test MAE"],
                     "rows": [["Ridge", f"α = {facts['ridge_alpha']:g}; standardized inputs", f"{fmt_number(ridge_val['MAE_MW'].min())} MW", f"{fmt_number(test_scores.loc['ridge', 'mae_mw'])} MW"],
                              ["RBF-SVR", f"C = {facts['svr_best']['C']:g}, ε = {float(facts['svr_best']['epsilon']):.2f}, γ = {facts['svr_best']['gamma']}; {facts['svr_sample_rows']:,} rows", f"{fmt_number(svr_val['MAE_MW'])} MW", f"{fmt_number(test_scores.loc['svr', 'mae_mw'])} MW"]]},
                ],
            },
            "notes": merge_notes(12, 14, cue="Validation winner differs from test winner."),
        },
        {
            "id": "slide4", "part": 2, "step": "average_lstm_seeds",
            "steps": ["build_day_grid", "build_lstm_calendar", "build_lstm_windows", "build_lstm_tensors", "build_lstm_network", "train_lstm", "load_lstm_checkpoint", "forecast_lstm_mw", "average_lstm_seeds"],
            "title": "LSTM Ensemble",
            "headline": f"The 3-seed LSTM ensemble reads 14 days of history and had the lowest 2026 MAE: {fmt_number(test_scores.loc['lstm', 'mae_mw'])} MW",
            "sub": "Each input holds 14 daily steps of 24 hourly loads plus calendar features, with load divided by the preceding seven-day average. "
                   "Two 64-unit LSTM layers feed a head that predicts all 24 hours jointly. "
                   "Forecasts from seeds 42, 7, and 2026 are averaged in MW before scoring.",
            "say": f"The LSTM reads 14 days of hourly history, predicts all 24 hours together, and averages three seeds; its 2026 MAE was {facts['vs_prev']:.1f}% lower than the previous-day baseline.",
            "flow": [
                ["Normalize 14 days", "Divide each 14-day window of hourly load by the preceding seven-day average."],
                ["2 × 64 LSTM layers", "Recurrent stack; the head adds target-day calendar and recent load level."],
                ["Average 3 seeds", "Predict 24 hours jointly, convert back to MW, average seeds 42, 7, 2026."],
            ],
            "stats": [
                [f"{fmt_number(test_scores.loc['lstm', 'mae_mw'])} MW", "2026 test MAE (lowest of all forecasts)"],
                [f"−{facts['vs_prev']:.1f}%", "MAE vs. previous-day, same-hour baseline"],
                [f"−{facts['vs_ridge']:.1f}%", "MAE vs. Ridge"],
            ],
            "charts": [chart_by_hour(frame, ("lstm", "previous_day"))],
            "callouts": [
                ["Ensemble vs. single seeds", "Validation MAE: seed 42 " + fmt_number(seeds.loc[42, 'mae_mw']) + ", seed 7 " + fmt_number(seeds.loc[7, 'mae_mw']) + ", seed 2026 " + fmt_number(seeds.loc[2026, 'mae_mw'])
                 + f" MW. Averaged forecast: {fmt_number(lstm_ensembles.loc['original', 'mae_mw'])} MW."],
            ],
            "details": {
                "label": "Details: checkpoints, Uri and weather checks (report Table 7, Figure 6)",
                "charts": [{"type": "image", "src": "img/lstm_training.png", "title": "Original LSTM training diagnostics (objective, validation loss, gradient norm, learning rate)", "source": "Preliminary LSTM notebook"}],
                "tables": [
                    {"columns": ["Run (2024–25 validation)", "Best epoch", "MAE", "RMSE"],
                     "rows": [[f"Seed {s}", str(int(seeds.loc[s, 'best_epoch'])), f"{fmt_number(seeds.loc[s, 'mae_mw'])} MW", f"{fmt_number(seeds.loc[s, 'rmse_mw'])} MW"] for s in (42, 7, 2026)]
                     + [["Forecast ensemble", "—", f"{fmt_number(lstm_ensembles.loc['original', 'mae_mw'])} MW", f"{fmt_number(lstm_ensembles.loc['original', 'rmse_mw'])} MW"]],
                     "highlight": 3},
                    {"columns": ["Seed-42 sensitivity run", "Validation MAE", "Report note"],
                     "rows": [["Primary (Uri windows excluded)", f"{fmt_number(facts['screen_original_mae'])} MW", "Configuration used in the ensemble"],
                              ["Uri windows retained", "1,645.89 MW", "Sensitivity check"],
                              ["Observed target-day weather added", "1,061.97 MW", "Hindsight upper bound; unavailable at issuance, excluded from the comparison"]],
                     "highlight": 0},
                ],
            },
            "notes": merge_notes(7, 8, 9, 10, 11, cue="14-day input, joint 24-hour output, 3-seed average."),
        },
        {
            "id": "slide5", "part": 3, "step": "conjugate_gradient",
            "steps": ["fit_ridge_cholesky_reference", "build_ridge_quadratic", "fixed_step_gradient_descent", "armijo_gradient_descent", "conjugate_gradient"],
            "title": "Ridge Solvers",
            "headline": f"On the same Ridge objective, conjugate gradient reached tolerance in {int(cg_row['iteration'])} iterations; Armijo needed {int(armijo_row['iteration']):,}",
            "sub": f"All three solvers minimize the same strictly convex quadratic from zero and stop when the gradient norm falls to 10⁻⁸ of its starting value, or at {facts['solver_cap']:,} iterations. "
                   "Fixed-step gradient descent uses step 1/L; Armijo tests step 1.0 and halves it as needed; linear conjugate gradient solves the normal equations.",
            "say": f"On the same Ridge objective, conjugate gradient converged in {int(cg_row['iteration'])} iterations, Armijo in {int(armijo_row['iteration']):,}, and fixed-step descent hit the {facts['solver_cap']:,} cap; CG's median time was {speed} shorter than Armijo's.",
            "stats": [
                [f"{int(cg_row['iteration'])} it · {cg_row['elapsed_ms']:.3f} ms", f"Conjugate gradient ({speed} less time than Armijo)"],
                [f"{int(armijo_row['iteration']):,} it · {armijo_row['elapsed_ms']:.2f} ms", f"Armijo GD ({int(armijo_row['line_search_evaluations']):,} line-search evaluations)"],
                [f"{int(fixed_step_row['iteration']):,} it · {fixed_step_row['elapsed_ms']:.2f} ms", f"Fixed-step GD (cap reached; up to {fixed_step_row['max_validation_difference_mw']:.3f} MW from reference)"],
            ],
            "charts": [chart_solvers()],
            "callouts": [
                ["Same solution", f"CG and Armijo validation predictions agreed with the Cholesky reference within {armijo_row['max_validation_difference_mw']:.3f} MW; both had validation MAE ≈ {fmt_number(cg_row['mae_mw'])} MW."],
                ["Iteration bound", f"In exact arithmetic, linear CG terminates in at most d iterations on a d-dimensional quadratic [Nocedal & Wright]. Here d = {facts['n_hourly_features']}."],
            ],
            "details": {
                "label": "Details: objective and solver table (report Table 11)",
                "formula": f"f(w) = (‖Xw − y‖² + α‖w‖²) / (2n),   α = {facts['ridge_alpha']:g};   stop when ‖∇f‖ ≤ 10⁻⁸ ‖∇f₀‖ or {facts['solver_cap']:,} iterations",
                "tables": [
                    {"columns": ["Solver", "Iterations", "Median ms", "Line-search evals", "Final objective gap", "Max diff vs reference"],
                     "rows": [[m, f"{int(solver.loc[m, 'iteration']):,}", f"{solver.loc[m, 'elapsed_ms']:.3f}", f"{int(solver.loc[m, 'line_search_evaluations']):,}",
                               f"{solver.loc[m, 'objective_gap']:.2e} MW²", f"{solver.loc[m, 'max_validation_difference_mw']:.2e} MW"] for m in SOLVER],
                     "highlight": 2},
                ],
            },
            "notes": merge_notes(17, 18, cue="Same objective; iterations and time per solver."),
        },
        {
            "id": "slide6", "part": 3, "step": "train_ffn",
            "steps": ["build_day_ahead_features", "load_day_ahead_arrays", "standardize_ffn_targets", "build_ffn_network", "armijo_full_batch_step", "sgd_minibatch_epoch", "train_ffn", "forecast_ffn"],
            "title": "Network Optimizers",
            "headline": "On the feed-forward network, mini-batch SGD gave lower validation MAE than full-batch Armijo for all three seeds",
            "sub": f"Both methods started from identical weights and ran {facts['ffn_updates_armijo']} passes through the {facts['ffn_train_days']:,} training days of a {facts['ffn_n_features']} → 64 → 24 ReLU network. "
                   f"Full-batch Armijo took one gradient step per pass ({facts['ffn_updates_armijo']} total); mini-batch SGD used shuffled batches of 32 ({facts['ffn_updates_sgd']:,} updates). "
                   "Each kept its lowest-validation-MAE checkpoint.",
            "say": f"With a 100-pass budget, mini-batch SGD beat full-batch Armijo on validation for all three seeds, by {facts['sgd_gain']:.0f} megawatts on average; Armijo used less optimizer time.",
            "stats": [
                [f"{facts['ffn_updates_sgd']:,} vs {facts['ffn_updates_armijo']}", f"Gradient updates in {facts['ffn_updates_armijo']} passes: SGD vs Armijo"],
                [f"{ffn_seed_summary.loc['Mini-batch SGD', 'mean_validation_mae_mw']:,.2f} vs {ffn_seed_summary.loc['Armijo GD', 'mean_validation_mae_mw']:,.2f} MW",
                 f"3-seed mean validation MAE: SGD vs Armijo (−{facts['sgd_gain']:.2f})"],
                [f"{facts['ffn_seconds_sgd']:.2f} s vs {facts['ffn_seconds_armijo']:.2f} s", "Optimizer time, seed 42: SGD vs Armijo"],
            ],
            "charts": [chart_ffn()],
            "callouts": [
                ["2026 test", f"SGD-trained network: {fmt_number(test_scores.loc['ffn_sgd', 'mae_mw'])} MW; Armijo-trained: {fmt_number(test_scores.loc['ffn_armijo', 'mae_mw'])} MW ({facts['ffn_sgd_test_gain_pct']:.1f}% lower with SGD)."],
                ["LSTM tuning", f"The best single-seed screen trial ({facts['screen_best_lookback']}-day lookback) improved seed 42 by {facts['screen_gain']:.2f} MW; across three seeds the original configuration ranked first ({fmt_number(lstm_ensembles.loc['original', 'mae_mw'])} MW)."],
            ],
            "details": {
                "label": "Details: paired seeds and LSTM tuning (report Tables 13–15, 17)",
                "charts": [chart_lstm_screen()],
                "tables": [
                    {"columns": ["Seed", "Armijo validation MAE", "SGD validation MAE", "Reduction"],
                     "rows": [[str(s), f"{fmt_number(robust.loc[s, 'Armijo GD'])} MW", f"{fmt_number(robust.loc[s, 'Mini-batch SGD'])} MW",
                               f"{fmt_number(robust.loc[s, 'Armijo GD'] - robust.loc[s, 'Mini-batch SGD'])} MW"] for s in (7, 42, 2026)]},
                    {"columns": ["LSTM configuration (3-seed ensemble)", "Lookback", "Hidden", "Validation MAE"],
                     "rows": [[("Original" if n == "original" else "Candidate") + f" (lr {lstm_ensembles.loc[n, 'lr']:g})",
                               f"{int(lstm_ensembles.loc[n, 'lookback'])} days", str(int(lstm_ensembles.loc[n, "hidden"])), f"{fmt_number(lstm_ensembles.loc[n, 'mae_mw'])} MW"] for n in lstm_ensembles.index]
                     + [[f"Original, batch size {int(b)}", "14 days", "64", f"{fmt_number(m)} MW"] for b, m in zip(batch["batch_size"], batch["ensemble_mae_mw"])],
                     "highlight": 0},
                ],
            },
            "notes": merge_notes(19, 20, 21, cue="100 vs 6,900 updates; three seeds; time trade-off."),
        },
        {
            "id": "slide7", "part": 4, "step": "rank_models_by_error",
            "steps": ["mae_and_rmse", "load_shared_test_hours", "rank_models_by_error", "count_daily_wins"],
            "title": "2026 Results",
            "headline": f"On {facts['wins']['days']} matched 2026 days, the LSTM ensemble ranked {ordinal(facts['rank']['lstm'])} and led second place by {facts['lead']:.2f} MW",
            "sub": f"Every forecast is scored on the same {facts['wins']['days']} days and {facts['hours']:,} hours. "
                   f"The LSTM's MAE was {facts['vs_prev']:.1f}% lower than the previous-day baseline, {facts['vs_ridge']:.1f}% lower than Ridge, and {facts['vs_ffn']:.1f}% lower than the SGD-trained network. "
                   "The ranking is the same for MAE and RMSE.",
            "say": f"On the same {facts['hours']:,} hours, the LSTM ensemble ranked {ordinal(facts['rank']['lstm'])} at {test_scores.loc['lstm', 'mae_mw']:,.0f} megawatts MAE, the SGD-trained network {ordinal(facts['rank']['ffn_sgd'])} at {test_scores.loc['ffn_sgd', 'mae_mw']:,.0f}, and Ridge and RBF-SVR {ordinal(facts['rank']['ridge'])} and {ordinal(facts['rank']['svr'])}.",
            "stats": [
                [f"#{facts['rank']['lstm']} · {fmt_number(test_scores.loc['lstm', 'mae_mw'])} MW", "LSTM ensemble"],
                [f"#{facts['rank']['ffn_sgd']} · {fmt_number(test_scores.loc['ffn_sgd', 'mae_mw'])} MW", "Feed-forward network, SGD"],
                [f"{facts['wins']['wins']} of {facts['wins']['days']} days", f"LSTM daily MAE below Ridge ({facts['wins']['share'] * 100:.1f}%)"],
            ],
            "charts": [chart_scores(frame), {"type": "forecast:explorer", "title": "2026 forecast vs. measured load (interactive date range)"}],
            "callouts": [
                ["Report conclusion", "The LSTM ensemble delivered the best observed 24-hour forecast. Feature representations and training sizes differ across model families, so the ranking compares complete pipelines."],
                [f"Last test day ({facts['last_day_label']})",
                 f"Daily MAE on the final matched test day: Feed-forward · SGD {fmt_number(facts['last_day_mae']['ffn_sgd'])} MW, "
                 f"LSTM ensemble {fmt_number(facts['last_day_mae']['lstm'])} MW, Ridge {fmt_number(facts['last_day_mae']['ridge'])} MW, "
                 f"RBF-SVR {fmt_number(facts['last_day_mae']['svr'])} MW, and previous-day baseline {fmt_number(facts['last_day_mae']['previous_day'])} MW."],
            ],
            "details": {
                "label": "Details: MAE and RMSE for all seven forecasts (report Table 8)",
                "tables": [
                    {"columns": ["Rank · Forecast", "MAE", "RMSE"],
                     "rows": [[f"#{i + 1} · {MODEL[m][0]}", f"{fmt_number(test_scores.loc[m, 'mae_mw'])} MW", f"{fmt_number(test_scores.loc[m, 'rmse_mw'])} MW"] for i, m in enumerate(test_scores.index)],
                     "highlight": 0},
                ],
            },
            "notes": merge_notes(16, 22, cue="Read the ranking top to bottom."),
        },
        {
            "id": "slide8", "part": 4, "step": "score_high_load_hours",
            "steps": ["score_high_load_hours", "mae_by_hour_of_day", "mae_by_season"],
            "title": "Peak Hours & Limits",
            "headline": f"{peak_line} the {facts['peak_mw'] / 1000:.2f} GW peak, and {season_line}",
            "sub": f"At the 2026 maximum (July 22, 17:00, {facts['peak_mw']:,.2f} MW) the LSTM was {abs(facts['peak_err']['lstm']):,.2f} MW low, the smallest miss of the five learned forecasts. "
                   f"Across the year, LSTM MAE was {lstm_spring:,.2f} MW in March–May and {lstm_summer:,.2f} MW in June–August, "
                   f"and rose from {facts['hour0']:,.2f} MW at hour 00 to {facts['hour23']:,.2f} MW at hour 23.",
            "say": f"Every learned forecast came in under the {facts['peak_mw'] / 1000:.1f} gigawatt peak, the LSTM by {abs(facts['peak_err']['lstm']) / 1000:.1f}; spring was the hardest season for each model.",
            "stats": [
                [f"{facts['peak_err']['lstm'] / 1000:.2f} GW", "LSTM error at the 2026 peak hour"],
                [f"{facts['peak_err'][worst] / 1000:.2f} GW", f"{MODEL[worst][0]} error at the same hour (largest miss)"],
                [f"{lstm_spring:,.0f} vs {lstm_summer:,.0f} MW", "LSTM MAE, Mar–May vs Jun–Aug"],
            ],
            "charts": [chart_peak_day(frame, worst), chart_seasons(frame, facts["season_keys"])],
            "callouts": [
                ["Limitations (report)", "Testing covers one partial year. Preliminary 2026 results were viewed before the optimization follow-ups. "
                 "Six LSTM test days absent from the Ridge/SVR export are omitted. An autoregressive benchmark and battery dispatch were outside the completed experiments."],
            ],
            "details": {
                "label": "Details: top-decile hours and peak-hour errors (report Tables 9–10)",
                "charts": [chart_high_load(frame)],
                "tables": [
                    {"columns": ["Forecast", "2026 MAE", f"Top {int(high_load_scores['top_hours'].iloc[0])} hours MAE", "Error at peak"],
                     "rows": [[MODEL[m][0], f"{fmt_number(test_scores.loc[m, 'mae_mw'])} MW", f"{fmt_number(high_load_scores.loc[m, 'top_mae_mw'])} MW", f"{high_load_scores.loc[m, 'peak_error_mw']:,.2f} MW"] for m in LEARNED_MODELS],
                     "highlight": 0},
                    {"columns": ["Months", "Hours"] + [MODEL[k][0] for k in facts["season_keys"]],
                     "rows": [[blk, f"{int(season_mae.loc[blk, 'hours']):,}"] + [f"{season_mae.loc[blk, k]:,.2f}" for k in facts["season_keys"]] for blk in season_mae.index]},
                ],
            },
            "notes": merge_notes(15, 23, 24, 25, cue="Peak-hour misses; seasonal and lead-time error."),
        },
    ]


def build_overview(eda, facts):
    """Start-here overview. Facts from the report abstract and research questions."""
    frame, test_scores, solver = facts["frame"], facts["test_scores"], facts["solver"]
    day = frame.assign(err=(frame["lstm"] - frame["actual"]).abs()).groupby(frame["timestamp"].dt.normalize())["err"].mean()
    median_day = day.sort_values().index[len(day) // 2]
    d = frame[frame["timestamp"].dt.normalize() == median_day]
    pts = lambda col: [[int(t.hour), round_or_none(v)] for t, v in zip(d["timestamp"], d[col])]
    chart = {"type": "line", "title": f"Median-error 2026 day for the LSTM ({median_day:%b %d, %Y}): forecast vs. measured load",
             "x": {"label": "Hour of day", "hours": True}, "y": {"label": "Load", "unit": "MW"},
             "series": [{"label": "Measured load", "color": None, "points": pts("actual")}, series("lstm", pts("lstm"))]}
    meta, splits = eda["meta"], facts["splits"]
    return {
        "what": "We forecast each of the next 24 hourly electricity loads for the Electric Reliability Council of Texas (ERCOT), using observed system load from January 2018 through November 4, 2026. "
                "At the end of day d, each model forecasts the 24 hourly loads of day d + 1. "
                "Two questions: which model predicts most accurately on identical out-of-time hours, and how do the optimizers compare on a shared Ridge objective and a shared neural network?",
        "pipeline": [
            ["Clean the data", f"{meta['rawRows']:,} zone rows → {meta['hours']:,} system hours; split by year.", 1],
            ["Compare forecasts", "Persistence, Ridge, RBF-SVR, feed-forward network, LSTM ensemble.", 2],
            ["Compare optimizers", "Fixed-step GD, Armijo, and CG on Ridge; Armijo vs. SGD on a network.", 3],
            ["Score on 2026", f"{facts['wins']['days']} matched days ({facts['hours']:,} hours), including the {facts['peak_mw'] / 1000:.2f} GW maximum.", 4],
        ],
        "answer": [
            [f"{fmt_number(test_scores.loc['lstm', 'mae_mw'])} MW", f"Lowest 2026 MAE: LSTM ensemble ({facts['vs_prev']:.1f}% below previous-day baseline)"],
            [f"{int(solver.loc['Conjugate gradient', 'iteration'])} iterations", f"Conjugate gradient on Ridge vs. {int(solver.loc['Armijo GD', 'iteration']):,} for Armijo ({facts['speedup']:.0f}× less time)"],
            [f"−{facts['sgd_gain']:.2f} MW", "SGD vs. Armijo, 3-seed mean validation MAE on the feed-forward network"],
        ],
        "chart": chart,
        "terms": [
            ["MAE", "Mean absolute hourly error in MW (forecast minus measured load). Lower is better."],
            ["RMSE", "Square root of the mean squared hourly error in MW; gives more weight to large errors."],
            ["Load level", f"1 GW = 1,000 MW. Mean load: {splits['train']['mean'] / 1000:.2f} GW (2018–2023), {splits['test']['mean'] / 1000:.2f} GW (2026); 2026 maximum {facts['peak_mw'] / 1000:.2f} GW."],
            ["Inputs", "Historical load and calendar information. Observed target-day weather is excluded because it is unavailable when the forecast is issued."],
        ],
        "howto": [
            ["Slides (← / →)", "Eight slides in four parts. Each slide has a Details section with the report tables, search grids, and equations."],
            ["Present mode (F)", "Hides the sidebar, moves the paragraph into the notes, and shows stats, chart, and text one click at a time."],
            ["Speaker view (P)", "Opens the notes, a timer, and the next slide in a second window that follows this one."],
            ["Code steps (M) and ↓", "Shows the 38 Python functions in seven groups. ↓ opens the code, the numbers at that step, and the 64-bit binary of a value."],
            ["Print / PDF", "Add ?print=1 to the address (or run npm run pdf) for one page per slide."],
        ],
    }


def export_test_series(frame: pd.DataFrame) -> None:
    """Write compact 301-day hourly actuals + model forecasts for the interactive Slide 07 explorer."""
    ordered = frame.sort_values("timestamp").reset_index(drop=True)
    days = [d.strftime("%Y-%m-%d") for d in ordered["timestamp"].dt.normalize().drop_duplicates()]
    assert len(ordered) == len(days) * 24, "Expected complete 24-hour matched days"
    peak_date = ordered.loc[ordered["actual"].idxmax(), "timestamp"].strftime("%Y-%m-%d")
    model_keys = ["lstm", "ffn_sgd", "ridge", "ffn_armijo", "svr", "previous_day"]
    payload = {
        "days": days,
        "peakDate": peak_date,
        "models": [
            {"key": k, "label": MODEL[k][0], "color": MODEL[k][1], "defaultOn": k in ("lstm", "ffn_sgd", "ridge")}
            for k in model_keys
        ],
        "actual": [int(round(v)) for v in ordered["actual"]],
        **{k: [int(round(v)) for v in ordered[k]] for k in model_keys},
    }
    out = WEB_DATA / "test_series.json"
    out.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.1f} KB, {len(days)} days / {len(ordered):,} hrs)")


def main() -> None:
    eda = json.loads((WEB_DATA / "eda.json").read_text(encoding="utf-8"))
    notes = deck_notes()
    if DECK.exists():
        with zipfile.ZipFile(DECK) as z:
            (WEB_DATA / "img").mkdir(exist_ok=True)
            (WEB_DATA / "img" / "lstm_training.png").write_bytes(z.read("ppt/media/image3.png"))
    facts = compute_facts(eda)
    export_test_series(facts["frame"])
    slides = build_slides(eda, notes, facts)
    for s in slides:  # rail titles must fit one line in the 264px sidebar
        assert len(s["title"]) <= 22, s["title"]
    payload = {
        "project": {**PROJECT, "inspectNumber": {
            "val": round(float(facts["test_scores"].loc["lstm", "mae_mw"]), 2),
            "label": f"{MODEL['lstm'][0]} · 2026 test MAE (MW)"}},
        "title": PROJECT["title"],
        "subtitle": PROJECT["subtitle"],
        "byline": PROJECT["byline"],
        "opening": notes.get(1),
        "parts": PARTS,
        "intro": build_overview(eda, facts),
        "slides": slides,
    }
    OUT_PATH.write_text(json.dumps(payload, separators=(",", ":"), default=str), encoding="utf-8")
    print(f"wrote {OUT_PATH.relative_to(ROOT)} ({OUT_PATH.stat().st_size / 1024:.1f} KB, {len(slides)} slides; "
          f"speedup {facts['speedup']:.1f}x, all_under={facts['all_under']}, spring_worst={facts['spring_worst']}, worst_peak={facts['worst_peak']})")


if __name__ == "__main__":
    main()
