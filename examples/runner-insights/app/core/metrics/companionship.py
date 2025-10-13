from __future__ import annotations

from datetime import timedelta
from typing import Dict, List

import numpy as np
import pandas as pd


def compute_companionship(
    user_id: str,
    workouts: pd.DataFrame,
    routes: pd.DataFrame,
    config: Dict[str, object],
) -> Dict[str, object]:
    if workouts is None or workouts.empty or routes is None or routes.empty:
        return {
            "score_0_100": 0,
            "co_minutes": 0.0,
            "episodes": [],
            "group_run": {"participated": False, "episodes": []},
            "reliability": {"gps": "insufficient"},
        }

    d_max_m = config.get("d_max_m", 40)
    time_lag_s = config.get("time_lag_s", 20)
    min_episode_s = config.get("min_episode_s", 240)
    group_threshold = config.get("group_threshold", 10)

    # Bucket by 30-second windows to approximate co-presence
    routes = routes.copy()
    routes["ts"] = pd.to_datetime(routes["ts"], utc=True)
    routes["bucket"] = routes["ts"].dt.floor(f"{time_lag_s}s")

    counts = (
        routes.groupby(["bucket", "h3_res10"])
        .agg({"session_id": "nunique", "speed_mps": "mean"})
        .reset_index()
    )
    group_candidates = counts[counts["session_id"] >= group_threshold]

    episodes: List[Dict[str, object]] = []
    co_minutes = 0.0

    if not group_candidates.empty:
        for bucket, frame in group_candidates.groupby("bucket"):
            episodes.append(
                {
                    "start": bucket.isoformat(),
                    "end": (bucket + timedelta(seconds=time_lag_s)).isoformat(),
                    "duration_s": time_lag_s,
                }
            )
            co_minutes += time_lag_s / 60
        score = 80 + min(20, int(co_minutes))
        reliability = {"gps": "good"}
        return {
            "score_0_100": min(100, int(score)),
            "co_minutes": round(co_minutes, 2),
            "episodes": episodes,
            "group_run": {"participated": True, "episodes": episodes},
            "reliability": reliability,
        }

    # Pairwise overlap detection
    reliability_flag = (
        "good" if routes.groupby("session_id").size().median() > 30 else "fair"
    )
    if d_max_m > 60:
        reliability_flag = "cautious"
    episodes = []
    co_seconds = 0
    by_bucket = routes.groupby(["bucket", "h3_res10"])
    for (bucket, cell), frame in by_bucket:
        if frame["session_id"].nunique() <= 1:
            continue
        duration = time_lag_s
        episodes.append(
            {
                "start": bucket.isoformat(),
                "end": (bucket + timedelta(seconds=time_lag_s)).isoformat(),
                "duration_s": duration,
            }
        )
        co_seconds += duration
    co_minutes = co_seconds / 60
    score = min(
        100, int(np.interp(co_minutes, [0, max(5, min_episode_s / 120)], [5, 90]))
    )
    return {
        "score_0_100": score,
        "co_minutes": round(co_minutes, 2),
        "episodes": episodes,
        "group_run": {"participated": False, "episodes": []},
        "reliability": {"gps": reliability_flag},
    }
