from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import pytz


def ensure_tz(dt: pd.Series, tz: str) -> pd.Series:
    zone = pytz.timezone(tz)
    series = pd.to_datetime(dt, utc=True, errors="coerce")
    return series.dt.tz_convert(zone)


def window_filter(
    df: pd.DataFrame, column: str, start: datetime, end: datetime
) -> pd.DataFrame:
    if column not in df.columns or df.empty:
        return df.copy()
    series = pd.to_datetime(df[column], utc=True)
    mask = (series >= start.astimezone(timezone.utc)) & (
        series <= end.astimezone(timezone.utc)
    )
    return df.loc[mask].copy()


def iso_week_bounds(end: datetime, weeks: int) -> tuple[datetime, datetime]:
    end_utc = end.astimezone(timezone.utc)
    start = end_utc - timedelta(weeks=weeks)
    return start, end_utc
