from __future__ import annotations

from math import atan2, cos, degrees, radians, sin, sqrt

import numpy as np

EARTH_RADIUS_M = 6_371_000


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in meters between two WGS84 coordinates."""
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = sin(dlat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return EARTH_RADIUS_M * c


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(radians, [lat1, lon1, lat2, lon2])
    dlon = lon2_rad - lon1_rad
    x = sin(dlon) * cos(lat2_rad)
    y = cos(lat1_rad) * sin(lat2_rad) - sin(lat1_rad) * cos(lat2_rad) * cos(dlon)
    bearing = atan2(x, y)
    return (degrees(bearing) + 360) % 360


def rolling_speed(df, time_col: str = "ts") -> np.ndarray:
    lat = df["lat"].to_numpy()
    lon = df["lon"].to_numpy()
    times = df[time_col].astype("datetime64[ns]").to_numpy()
    speeds = np.zeros(len(df))
    for i in range(1, len(df)):
        dt = (times[i] - times[i - 1]) / np.timedelta64(1, "s")
        if dt <= 0:
            continue
        dist_m = haversine_distance(lat[i - 1], lon[i - 1], lat[i], lon[i])
        speeds[i] = dist_m / dt
    if len(speeds) > 1:
        speeds[0] = speeds[1]
    return speeds


def rolling_heading(df, time_col: str = "ts") -> np.ndarray:
    lat = df["lat"].to_numpy()
    lon = df["lon"].to_numpy()
    headings = np.zeros(len(df))
    for i in range(1, len(df)):
        headings[i] = bearing_degrees(lat[i - 1], lon[i - 1], lat[i], lon[i])
    if len(headings) > 1:
        headings[0] = headings[1]
    return headings
