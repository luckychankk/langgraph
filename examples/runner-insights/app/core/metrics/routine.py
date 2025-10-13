from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def compute_routine(
    user_id: str,
    workouts: pd.DataFrame,
    intensity_bins: pd.DataFrame | None,
    config: Dict[str, object],
) -> Dict[str, object]:
    if workouts is None or workouts.empty:
        return {
            "score_0_100": 0,
            "components": {
                "circular_regular": 0.0,
                "weekly_autocorr": 0.0,
                "composition_stability": 0.0,
            },
            "reliability": {"sessions": 0},
        }

    df = workouts.copy()
    df["start_time"] = pd.to_datetime(df["start_time"], utc=True)

    seconds = (
        df["start_time"].dt.hour * 3600
        + df["start_time"].dt.minute * 60
        + df["start_time"].dt.second
    )
    angles = 2 * np.pi * (seconds / (24 * 3600))
    vectors = np.exp(1j * angles)
    circular_regular = abs(vectors.mean()).real

    weekly = df.set_index("start_time").resample("W")[["duration_s"]].sum().fillna(0)
    weekly_autocorr = weekly["duration_s"].autocorr(lag=1)
    if pd.isna(weekly_autocorr):
        weekly_autocorr = 0.0

    weekday_pivot = df.groupby(df["start_time"].dt.weekday)["duration_s"].sum()
    if len(weekday_pivot) == 0:
        composition = 0.0
    else:
        cv = weekday_pivot.std() / (weekday_pivot.mean() + 1e-6)
        composition = 1 / (1 + cv)

    score_value = (
        0.5 * circular_regular + 0.3 * max(0.0, weekly_autocorr) + 0.2 * composition
    )
    if not np.isfinite(score_value):
        score_value = 0.0
    score = int(max(0, min(100, round(score_value * 100))))
    return {
        "score_0_100": score,
        "components": {
            "circular_regular": round(float(circular_regular), 3),
            "weekly_autocorr": round(float(weekly_autocorr), 3),
            "composition_stability": round(float(composition), 3),
        },
        "reliability": {"sessions": int(len(df))},
    }
