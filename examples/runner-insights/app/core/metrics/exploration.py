from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def compute_exploration(
    user_id: str,
    routes: pd.DataFrame,
    config: Dict[str, object],
    home_office_h3: List[str] | None = None,
) -> Dict[str, object]:
    if routes is None or routes.empty:
        return {
            "score_0_100": 0,
            "entropy_norm": 0.0,
            "novel_ratio": 0.0,
            "reliability": {"gps": "insufficient"},
        }

    df = routes.copy()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df = df.sort_values("ts")

    counts = df["h3_res10"].value_counts()
    probs = counts / counts.sum()
    entropy = -(probs * np.log(probs + 1e-9)).sum()
    entropy_norm = entropy / np.log(len(probs)) if len(probs) > 1 else 0.0

    if home_office_h3:
        mask = probs.index.isin(home_office_h3)
        if mask.any():
            weights = probs.copy()
            weights.loc[mask] *= 0.5
            weights /= weights.sum()
            entropy = -(weights * np.log(weights + 1e-9)).sum()
            entropy_norm = entropy / np.log(len(weights))

    novel_cutoff = df["ts"].max() - pd.Timedelta(
        weeks=config.get("novel_window_weeks", 8)
    )
    recent = df[df["ts"] >= novel_cutoff]
    if recent.empty:
        novel_ratio = 0.0
    else:
        recent_unique = recent["h3_res10"].nunique()
        prior_unique = df[df["ts"] < novel_cutoff]["h3_res10"].nunique()
        novel_ratio = recent_unique / max(1, prior_unique + recent_unique)

    score = int(max(0, min(100, round((0.6 * entropy_norm + 0.4 * novel_ratio) * 100))))
    reliability = {
        "gps": "good" if df.groupby("session_id").size().median() > 30 else "fair"
    }
    return {
        "score_0_100": score,
        "entropy_norm": round(float(entropy_norm), 3),
        "novel_ratio": round(float(novel_ratio), 3),
        "reliability": reliability,
    }
