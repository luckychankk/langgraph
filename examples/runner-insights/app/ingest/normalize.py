from __future__ import annotations

import uuid
from typing import Dict, Iterable, List, Tuple

import h3
import numpy as np
import pandas as pd

from app.core.schemas import CANONICAL_TABLES, ensure_columns
from app.core.utils_geo import rolling_heading, rolling_speed


APPLE_HEART_RATE = "HKQuantityTypeIdentifierHeartRate"
APPLE_RESTING_HR = "HKQuantityTypeIdentifierRestingHeartRate"
APPLE_HRV = "HKQuantityTypeIdentifierHeartRateVariabilitySDNN"


def to_canonical(
    df_dict: Dict[str, object], tz: str = "Asia/Seoul", drop_latlon: bool = False
) -> Dict[str, pd.DataFrame]:
    result: Dict[str, pd.DataFrame] = {}
    workouts_df, session_map = _normalize_workouts(df_dict)
    if workouts_df is not None:
        result["workouts"] = workouts_df

    if "routes_raw" in df_dict:
        routes_df = _normalize_routes(df_dict["routes_raw"], session_map, drop_latlon)
        if routes_df is not None:
            result["route_points"] = routes_df
    elif "route_points" in df_dict:
        result["route_points"] = ensure_columns(df_dict["route_points"], "route_points")

    hr_df, daily_df = _normalize_records(df_dict, workouts_df)
    if hr_df is not None and not hr_df.empty:
        result["hr_stream"] = hr_df
    if daily_df is not None and not daily_df.empty:
        result["daily_recovery"] = daily_df

    if "plan_rest" in df_dict:
        result["plan_rest"] = ensure_columns(df_dict["plan_rest"], "plan_rest")
    if "events" in df_dict:
        result["events"] = ensure_columns(df_dict["events"], "events")

    return result


def _normalize_workouts(
    df_dict: Dict[str, object],
) -> tuple[pd.DataFrame | None, Dict[str, str]]:
    session_map: Dict[str, str] = {}
    if "workouts_raw" in df_dict:
        raw = df_dict["workouts_raw"].copy()
        if raw.empty:
            return pd.DataFrame(columns=CANONICAL_TABLES["workouts"]), session_map
        raw["start"] = pd.to_datetime(raw["start"], utc=True, errors="coerce")
        raw["end"] = pd.to_datetime(raw["end"], utc=True, errors="coerce")
        rows: List[Dict[str, object]] = []
        for _, row in raw.iterrows():
            start = row["start"]
            end = row["end"]
            base_uuid = str(row.get("uuid") or uuid.uuid4())
            session_id = uuid.uuid5(
                uuid.NAMESPACE_URL, f"{base_uuid}-{start.isoformat()}-{end.isoformat()}"
            ).hex
            session_map[base_uuid] = session_id
            session_map[session_id] = session_id
            duration_s = int(float(row.get("duration_s", 0)))
            entry = {
                "user_id": "me",
                "session_id": session_id,
                "start_time": start,
                "end_time": end,
                "sport_type": "running",
                "distance_km": float(row.get("distance_km", 0.0)),
                "duration_s": duration_s,
                "source": row.get("source", "apple"),
                "meta_device": row.get("device") or "watch",
                "indoor": bool(row.get("indoor", False)),
            }
            rows.append(entry)
        workouts_df = pd.DataFrame(rows)
        return workouts_df, session_map

    if "workouts" in df_dict:
        df = df_dict["workouts"].copy()
        if "session_id" in df.columns:
            for session_id in df["session_id"].astype(str).tolist():
                session_map[session_id] = session_id
        return ensure_columns(df, "workouts"), session_map

    return None, session_map


def _normalize_routes(
    routes_raw: Iterable[Tuple[str, pd.DataFrame]],
    session_map: Dict[str, str],
    drop_latlon: bool,
) -> pd.DataFrame | None:
    frames: List[pd.DataFrame] = []
    for raw_uuid, df in routes_raw:
        session_id = session_map.get(raw_uuid)
        if session_id is None:
            base = raw_uuid.split("_")[0]
            session_id = session_map.get(base)
        if session_id is None:
            for key, value in session_map.items():
                if key and key in raw_uuid:
                    session_id = value
                    break
        if session_id is None:
            continue
        tmp = df.copy()
        tmp["ts"] = pd.to_datetime(tmp["time"], utc=True, errors="coerce")
        tmp = tmp.drop(columns=[col for col in ["time"] if col in tmp.columns])
        tmp["session_id"] = session_id
        tmp = tmp.dropna(subset=["lat", "lon", "ts"])
        tmp = tmp.sort_values("ts")
        if tmp.empty:
            continue
        speeds = rolling_speed(tmp)
        headings = rolling_heading(tmp)
        tmp["speed_mps"] = speeds
        tmp["heading_deg"] = headings
        tmp["h3_res10"] = tmp.apply(
            lambda r: h3.geo_to_h3(r["lat"], r["lon"], 10), axis=1
        )
        if drop_latlon:
            tmp["lat"] = np.nan
            tmp["lon"] = np.nan
        frames.append(
            tmp[[col for col in CANONICAL_TABLES["route_points"] if col in tmp.columns]]
        )
    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


def _normalize_records(
    df_dict: Dict[str, object], workouts: pd.DataFrame | None
) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    hr_rows: List[Dict[str, object]] = []
    daily_rows: Dict[str, Dict[str, object]] = {}
    records = df_dict.get("records_raw")
    if records is not None and workouts is not None and not workouts.empty:
        records = records.copy()
        records["start"] = pd.to_datetime(records["start"], utc=True, errors="coerce")
        records["value"] = pd.to_numeric(records["value"], errors="coerce")
        for _, workout in workouts.iterrows():
            start = workout["start_time"]
            end = workout["end_time"]
            mask = (records["start"] >= start) & (records["start"] <= end)
            subset = records.loc[mask]
            for _, rec in subset.iterrows():
                if rec["type"] == APPLE_HEART_RATE:
                    hr_rows.append(
                        {
                            "session_id": workout["session_id"],
                            "ts": rec["start"],
                            "hr_bpm": int(rec["value"]),
                        }
                    )
            # aggregate daily metrics for resting HR and HRV
        rest_mask = records["type"].isin({APPLE_RESTING_HR, APPLE_HRV})
        for _, rec in records.loc[rest_mask].iterrows():
            day = rec["start"].date()
            bucket = daily_rows.setdefault(
                str(day), {"date": day, "user_id": "me", "source": "apple"}
            )
            if rec["type"] == APPLE_RESTING_HR:
                bucket["rhr_bpm"] = float(rec["value"])
            elif rec["type"] == APPLE_HRV:
                bucket["hrv_ms"] = float(rec["value"])

    hr_df = pd.DataFrame(hr_rows)
    daily_df = pd.DataFrame(daily_rows.values())
    return (
        hr_df if not hr_df.empty else None,
        daily_df if not daily_df.empty else None,
    )
