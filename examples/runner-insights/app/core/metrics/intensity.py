from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def compute_intensity(
    session_id: str,
    hr: pd.DataFrame | None,
    pace: pd.DataFrame,
    cs_estimate: float | None,
    config: Dict[str, object],
) -> Dict[str, object]:
    if pace is None or pace.empty:
        return {
            "session_id": session_id,
            "score_0_100": 0,
            "high_intensity_ratio": 0.0,
            "interval_compliance": 0.0,
            "hr_available": hr is not None and not hr.empty,
        }

    speeds = pace["speed_mps"].replace([np.inf, -np.inf], np.nan).dropna()
    if speeds.empty:
        hi_ratio = 0.0
    else:
        threshold = speeds.quantile(0.8)
        hi_ratio = float((speeds > threshold).mean())

    if hr is not None and not hr.empty:
        hr_values = hr["hr_bpm"].dropna()
        if hr_values.empty:
            hr_hi_ratio = hi_ratio
        else:
            hr_threshold = max(hr_values.quantile(0.75), 140)
            hr_hi_ratio = float((hr_values >= hr_threshold).mean())
        hi_ratio = max(hi_ratio, hr_hi_ratio)

    pace_diff = speeds.diff().abs().dropna()
    if pace_diff.empty:
        interval_compliance = 1.0
    else:
        cv = pace_diff.std() / (pace_diff.mean() + 1e-6)
        interval_compliance = 1 / (1 + cv)

    score = int(
        max(0, min(100, round((0.7 * hi_ratio + 0.3 * interval_compliance) * 100)))
    )
    return {
        "session_id": session_id,
        "score_0_100": score,
        "high_intensity_ratio": round(hi_ratio, 3),
        "interval_compliance": round(interval_compliance, 3),
        "hr_available": bool(hr is not None and not hr.empty),
    }


def compute_all_sessions(
    workouts: pd.DataFrame,
    routes: pd.DataFrame,
    hr_stream: pd.DataFrame | None,
    config: Dict[str, object],
) -> Dict[str, object]:
    if workouts is None or workouts.empty:
        return {"sessions": [], "score_0_100": 0}

    sessions: List[Dict[str, object]] = []
    for _, workout in workouts.iterrows():
        session_id = workout["session_id"]
        pace = (
            routes[routes["session_id"] == session_id]
            if routes is not None
            else pd.DataFrame()
        )
        hr = None
        if hr_stream is not None:
            hr = hr_stream[hr_stream["session_id"] == session_id]
        result = compute_intensity(session_id, hr, pace, None, config)
        result["start_time"] = workout["start_time"]
        sessions.append(result)

    if not sessions:
        return {"sessions": [], "score_0_100": 0}
    session_df = pd.DataFrame(sessions)
    score = int(session_df["score_0_100"].mean())
    return {"sessions": sessions, "score_0_100": score}
