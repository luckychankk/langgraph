from __future__ import annotations
import sys
from importlib import reload
from pathlib import Path
import site

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SITE_PACKAGES = Path(site.getsitepackages()[0])
if str(SITE_PACKAGES) not in sys.path:
    sys.path.insert(0, str(SITE_PACKAGES))

import pandas as pd  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture()
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from app.storage import duck

    reload(duck)
    return duck


def test_compute_pipeline(storage):
    workouts = pd.DataFrame(
        [
            {
                "user_id": "me",
                "session_id": "session-1",
                "start_time": pd.Timestamp("2024-02-01T06:00:00Z"),
                "end_time": pd.Timestamp("2024-02-01T06:45:00Z"),
                "sport_type": "running",
                "distance_km": 10.2,
                "duration_s": 2700,
                "source": "apple",
                "meta_device": "watch",
                "indoor": False,
            }
        ]
    )
    route_points = pd.DataFrame(
        {
            "session_id": ["session-1"] * 5,
            "ts": pd.date_range("2024-02-01T06:00:00Z", periods=5, freq="5min"),
            "lat": [37.0, 37.0005, 37.001, 37.0015, 37.002],
            "lon": [127.0, 127.0004, 127.0008, 127.0012, 127.0016],
            "elev_m": [10, 12, 15, 13, 14],
            "speed_mps": [3.2, 3.4, 3.5, 3.3, 3.4],
            "heading_deg": [0, 15, 20, 25, 30],
            "h3_res10": ["abc"] * 5,
        }
    )
    hr_stream = pd.DataFrame(
        {
            "session_id": ["session-1"] * 5,
            "ts": pd.date_range("2024-02-01T06:00:00Z", periods=5, freq="5min"),
            "hr_bpm": [130, 142, 150, 148, 140],
        }
    )
    daily = pd.DataFrame(
        {
            "user_id": ["me"],
            "date": [pd.Timestamp("2024-02-01").date()],
            "hrv_ms": [75.0],
            "rhr_bpm": [48.0],
            "source": ["apple"],
        }
    )

    storage.save_many(
        {
            "workouts": workouts,
            "route_points": route_points,
            "hr_stream": hr_stream,
            "daily_recovery": daily,
        }
    )

    from app.core.metrics import (
        companionship,
        exploration,
        intensity,
        recovery,
        routine,
    )
    from app.config import defaults

    payload = storage.load_window("me", 8)
    results = {
        "companionship": companionship.compute_companionship(
            "me",
            payload["workouts"],
            payload["route_points"],
            defaults.CONFIG["companionship"],
        ),
        "routine": routine.compute_routine(
            "me", payload["workouts"], None, defaults.CONFIG["routine"]
        ),
        "exploration": exploration.compute_exploration(
            "me", payload["route_points"], defaults.CONFIG["exploration"]
        ),
        "recovery": recovery.compute_recovery(
            "me",
            payload["daily_recovery"],
            payload["workouts"],
            None,
            defaults.CONFIG["recovery"],
        ),
    }
    results["intensity"] = intensity.compute_all_sessions(
        payload["workouts"],
        payload["route_points"],
        payload["hr_stream"],
        defaults.CONFIG["intensity"],
    )

    storage.save_results(results)
    summary = storage.load_results_summary()
    assert "companionship" in summary
    assert "routine" in summary
    detail = storage.load_results_detail()
    assert "recovery" in detail
