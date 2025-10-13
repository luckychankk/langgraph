from __future__ import annotations

import io
from typing import Dict, List, Tuple
from zipfile import ZipFile

import gpxpy
import pandas as pd
from lxml import etree

RUNNING_TYPE = "HKWorkoutActivityTypeRunning"
HEART_RATE_TYPE = "HKQuantityTypeIdentifierHeartRate"
RESTING_HR_TYPE = "HKQuantityTypeIdentifierRestingHeartRate"
HRV_SDNN_TYPE = "HKQuantityTypeIdentifierHeartRateVariabilitySDNN"


def parse_export_zip(zip_path: str) -> Dict[str, object]:
    """Parse an Apple Health export zip into raw pandas DataFrames."""

    with ZipFile(zip_path) as zf:
        with zf.open("export.xml") as fh:
            xml_bytes = fh.read()

        workouts_raw = _parse_workouts(xml_bytes)
        records_raw = _parse_records(xml_bytes)
        routes_raw: List[Tuple[str, pd.DataFrame]] = []

        route_files = [
            name
            for name in zf.namelist()
            if name.startswith("workout-routes/") and name.endswith(".gpx")
        ]
        for route_name in route_files:
            with zf.open(route_name) as fh:
                gpx_text = fh.read().decode("utf-8")
            df = _parse_gpx(gpx_text)
            if df.empty:
                continue
            # Apple Health encodes the UUID in the filename: e.g. "workout-routes_1234.gpx"
            session_uuid = route_name.split("/")[-1].split(".")[0]
            routes_raw.append((session_uuid, df))

    return {
        "workouts_raw": workouts_raw,
        "records_raw": records_raw,
        "routes_raw": routes_raw,
    }


def _parse_workouts(xml_bytes: bytes) -> pd.DataFrame:
    root = etree.fromstring(xml_bytes)
    workouts: List[Dict[str, object]] = []
    for workout in root.findall("Workout"):
        if workout.get("workoutActivityType") != RUNNING_TYPE:
            continue
        uuid = workout.get("uuid") or workout.get("sourceName", "unknown")
        start = workout.get("startDate")
        end = workout.get("endDate")
        duration = float(workout.get("duration", "0"))
        duration_unit = workout.get("durationUnit", "min")
        if duration_unit == "min":
            duration_s = duration * 60
        elif duration_unit == "sec":
            duration_s = duration
        else:
            duration_s = duration
        distance_km = float(workout.get("totalDistance", "0"))
        distance_unit = workout.get("totalDistanceUnit", "km")
        if distance_unit in {"m", "meter"}:
            distance_km /= 1000
        calories = workout.get("totalEnergyBurned")
        entry = {
            "uuid": uuid,
            "start": start,
            "end": end,
            "duration_s": duration_s,
            "distance_km": distance_km,
            "total_energy_kcal": float(calories) if calories else None,
            "indoor": workout.get("indoorWorkout") == "true",
            "source": workout.get("sourceName", "apple"),
            "device": workout.get("device") or workout.get("deviceManufacturerName"),
        }
        workouts.append(entry)
    return pd.DataFrame(workouts)


def _parse_records(xml_bytes: bytes) -> pd.DataFrame:
    root = etree.fromstring(xml_bytes)
    records: List[Dict[str, object]] = []
    for record in root.findall("Record"):
        record_type = record.get("type")
        if record_type not in {HEART_RATE_TYPE, RESTING_HR_TYPE, HRV_SDNN_TYPE}:
            continue
        records.append(
            {
                "type": record_type,
                "start": record.get("startDate"),
                "end": record.get("endDate"),
                "value": record.get("value"),
                "unit": record.get("unit"),
            }
        )
    return pd.DataFrame(records)


def _parse_gpx(text: str) -> pd.DataFrame:
    gpx = gpxpy.parse(io.StringIO(text))
    rows: List[Dict[str, object]] = []
    for track in gpx.tracks:
        for segment in track.segments:
            for point in segment.points:
                rows.append(
                    {
                        "time": point.time.isoformat() if point.time else None,
                        "lat": point.latitude,
                        "lon": point.longitude,
                        "elev_m": point.elevation,
                    }
                )
    return pd.DataFrame(rows)
