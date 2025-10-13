from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def compute_recovery(
    user_id: str,
    daily: pd.DataFrame,
    workouts: pd.DataFrame,
    plan_rest: pd.DataFrame | None,
    config: Dict[str, object],
) -> Dict[str, object]:
    if daily is None:
        daily = pd.DataFrame(columns=["date", "hrv_ms", "rhr_bpm", "source"])
    daily = daily.copy()
    daily["date"] = pd.to_datetime(daily["date"]).dt.date

    baseline_days = int(config.get("baseline_days", 28))
    hrv_roll = int(config.get("hrv_roll_mean_d", 7))

    daily_sorted = daily.sort_values("date")
    hrv_series = daily_sorted["hrv_ms"].astype(float)
    rhr_series = daily_sorted["rhr_bpm"].astype(float)

    hrv_z = _rolling_zscore(hrv_series, baseline_days, hrv_roll)
    rhr_z = _rolling_zscore(-rhr_series, baseline_days, hrv_roll)  # lower RHR is better

    latest_index = -1 if len(daily_sorted) else None
    hrv_score = float(hrv_z.iloc[latest_index]) if len(hrv_z) else 0.0
    rhr_score = float(rhr_z.iloc[latest_index]) if len(rhr_z) else 0.0

    workout_load = _weekly_load(workouts)
    if workout_load.empty:
        monotony = 0.0
        strain = 0.0
    else:
        monotony = float(np.tanh(workout_load["monotony"].iloc[-1]))
        strain = float(np.tanh(workout_load["strain"].iloc[-1] / 1000))

    rest_adherence = _rest_day_adherence(workouts, plan_rest)

    hrv_days = int(daily_sorted["hrv_ms"].notna().sum())
    weight_hrv = 0.4
    reliability_flag = "good"
    if hrv_days < 12:
        weight_hrv = 0.2
        reliability_flag = "low"

    score = (
        weight_hrv * _sigmoid_scale(hrv_score)
        + 0.2 * _sigmoid_scale(rhr_score)
        + 0.2 * ((monotony + strain) / 2)
        + 0.2 * rest_adherence
    )
    score = int(max(0, min(100, round(score * 100))))
    return {
        "score_0_100": score,
        "hrv_z": round(float(hrv_score), 3),
        "rhr_z": round(float(rhr_score), 3),
        "monotony": round(float(monotony), 3),
        "strain": round(float(strain), 3),
        "rest_adherence": round(float(rest_adherence), 3),
        "reliability": {"hrv_days": hrv_days, "status": reliability_flag},
    }


def _rolling_zscore(series: pd.Series, baseline: int, window: int) -> pd.Series:
    if series is None or series.empty:
        return pd.Series(dtype=float)
    baseline_roll = series.rolling(baseline, min_periods=baseline // 2)
    mean = baseline_roll.mean()
    std = baseline_roll.std().replace(0, np.nan)
    current = series.rolling(window, min_periods=max(1, window // 2)).mean()
    z = (current - mean) / std
    return z.fillna(0.0)


def _weekly_load(workouts: pd.DataFrame) -> pd.DataFrame:
    if workouts is None or workouts.empty:
        return pd.DataFrame(columns=["week", "monotony", "strain"])
    df = workouts.copy()
    df["start_time"] = pd.to_datetime(df["start_time"], utc=True)
    df["date"] = df["start_time"].dt.date
    daily_load = df.groupby("date")["duration_s"].sum() / 60  # minutes
    daily_load.index = pd.to_datetime(daily_load.index)
    weekly = daily_load.resample("W-MON", label="left").sum()
    daily_stats = daily_load.resample("W-MON", label="left").agg(["mean", "std"])
    monotony = daily_stats["mean"] / (daily_stats["std"] + 1e-6)
    strain = weekly * monotony
    return pd.DataFrame({"monotony": monotony, "strain": strain}).dropna(how="all")


def _rest_day_adherence(
    workouts: pd.DataFrame, plan_rest: pd.DataFrame | None
) -> float:
    if plan_rest is None or plan_rest.empty:
        return 0.5
    plan = plan_rest.copy()
    plan["date"] = pd.to_datetime(plan["date"]).dt.date
    planned = plan[plan["planned_rest"]]["date"].unique()
    if len(planned) == 0:
        return 0.5
    workout_dates = (
        set(pd.to_datetime(workouts["start_time"]).dt.date.unique())
        if workouts is not None
        else set()
    )
    adhered = sum(1 for day in planned if day not in workout_dates)
    return adhered / len(planned)


def _sigmoid_scale(value: float) -> float:
    return float(1 / (1 + np.exp(-value)))
