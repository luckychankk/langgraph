from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import pandas as pd
from pydantic import BaseModel, Field


CANONICAL_TABLES = {
    "workouts": [
        "user_id",
        "session_id",
        "start_time",
        "end_time",
        "sport_type",
        "distance_km",
        "duration_s",
        "source",
        "meta_device",
        "indoor",
    ],
    "route_points": [
        "session_id",
        "ts",
        "lat",
        "lon",
        "elev_m",
        "speed_mps",
        "heading_deg",
        "h3_res10",
    ],
    "hr_stream": ["session_id", "ts", "hr_bpm"],
    "daily_recovery": [
        "user_id",
        "date",
        "hrv_ms",
        "rhr_bpm",
        "source",
    ],
    "plan_rest": ["user_id", "date", "planned_rest"],
    "events": ["event_id", "name", "start_time", "end_time", "route_h3_set"],
}


@dataclass
class StoragePaths:
    base_dir: Path

    def table_path(self, name: str) -> Path:
        return self.base_dir / f"{name}.parquet"

    def results_dir(self) -> Path:
        return self.base_dir / "results"

    def metrics_table_path(self, name: str) -> Path:
        return self.results_dir() / f"{name}.parquet"


class ComputePayload(BaseModel):
    user_id: str = Field(default="me")
    window_weeks: int = Field(default=8, ge=1, le=52)


class UploadSummary(BaseModel):
    ok: bool
    rows: Dict[str, int]


class MetricResult(BaseModel):
    score_0_100: int = Field(..., ge=0, le=100)
    reliability: Dict[str, object] = Field(default_factory=dict)


class SummaryResponse(BaseModel):
    user_id: str
    window_weeks: int
    scores: Dict[str, int]
    reliability: Dict[str, object]


def ensure_columns(df: pd.DataFrame, table: str) -> pd.DataFrame:
    expected = CANONICAL_TABLES[table]
    missing = [col for col in expected if col not in df.columns]
    if missing:
        raise ValueError(f"{table} missing columns: {missing}")
    return df[expected]


def coerce_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    return pd.to_datetime(series, utc=True, errors="coerce")


def coerce_date(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.date
    return pd.to_datetime(series, errors="coerce").dt.date
