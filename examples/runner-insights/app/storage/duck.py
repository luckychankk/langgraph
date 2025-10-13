from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List

import duckdb
import pandas as pd

from app.core.schemas import CANONICAL_TABLES, StoragePaths, ensure_columns

UPSERT_KEYS: Dict[str, List[str]] = {
    "workouts": ["session_id"],
    "route_points": ["session_id", "ts"],
    "hr_stream": ["session_id", "ts"],
    "daily_recovery": ["user_id", "date"],
    "plan_rest": ["user_id", "date"],
    "events": ["event_id"],
}

DATA_DIR = Path(os.environ.get("DATA_DIR", "./data")).resolve()
PATHS = StoragePaths(DATA_DIR)
PATHS.base_dir.mkdir(parents=True, exist_ok=True)
PATHS.results_dir().mkdir(parents=True, exist_ok=True)


def _conn() -> duckdb.DuckDBPyConnection:
    db_path = PATHS.base_dir / "warehouse.duckdb"
    conn = duckdb.connect(str(db_path))
    return conn


def save_many(dfs: Dict[str, pd.DataFrame]) -> Dict[str, int]:
    rows = {}
    with _conn() as con:
        for name, df in dfs.items():
            if df is None:
                continue
            table = ensure_columns(df, name) if name in CANONICAL_TABLES else df
            rows[name] = len(table)
            parquet_path = PATHS.table_path(name)
            table.to_parquet(parquet_path, index=False)
            con.register("_tmp", table)
            con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _tmp")
    return rows


def upsert_many(
    dfs: Dict[str, pd.DataFrame], priority: str = "excel"
) -> Dict[str, int]:
    rows = {}
    with _conn() as con:
        for name, df in dfs.items():
            if df is None:
                continue
            table = ensure_columns(df, name) if name in CANONICAL_TABLES else df
            try:
                existing = con.execute(f"SELECT * FROM {name}").fetch_df()
            except duckdb.CatalogException:
                existing = pd.DataFrame(columns=table.columns)
            combined = pd.concat([existing, table], ignore_index=True)
            subset_cols = UPSERT_KEYS.get(name, table.columns.tolist())
            combined = combined.drop_duplicates(subset=subset_cols, keep="last")
            rows[name] = len(combined)
            parquet_path = PATHS.table_path(name)
            combined.to_parquet(parquet_path, index=False)
            con.register("_tmp", combined)
            con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _tmp")
    return rows


def load_table(name: str) -> pd.DataFrame:
    parquet_path = PATHS.table_path(name)
    if parquet_path.exists():
        return pd.read_parquet(parquet_path)
    with _conn() as con:
        try:
            return con.execute(f"SELECT * FROM {name}").fetch_df()
        except duckdb.CatalogException:
            return pd.DataFrame(columns=CANONICAL_TABLES.get(name, []))


def load_window(user_id: str, window_weeks: int) -> Dict[str, pd.DataFrame]:
    workouts = load_table("workouts")
    if workouts.empty:
        return {
            name: pd.DataFrame(columns=cols) for name, cols in CANONICAL_TABLES.items()
        }
    workouts["start_time"] = pd.to_datetime(workouts["start_time"], utc=True)
    end = workouts["start_time"].max()
    start = end - pd.Timedelta(weeks=window_weeks)
    mask = (workouts["start_time"] >= start) & (workouts["start_time"] <= end)
    workouts_win = workouts.loc[mask].copy()

    routes = load_table("route_points")
    if not routes.empty and "ts" in routes.columns:
        routes["ts"] = pd.to_datetime(routes["ts"], utc=True)
        routes = routes[
            routes["session_id"].isin(workouts_win["session_id"])
            & (routes["ts"] >= start)
            & (routes["ts"] <= end)
        ]

    hr = load_table("hr_stream")
    if not hr.empty and "ts" in hr.columns:
        hr["ts"] = pd.to_datetime(hr["ts"], utc=True)
        hr = hr[
            hr["session_id"].isin(workouts_win["session_id"])
            & (hr["ts"] >= start)
            & (hr["ts"] <= end)
        ]

    daily = load_table("daily_recovery")
    if not daily.empty:
        start_date = start.tz_convert("UTC").date() if start.tzinfo else start.date()
        end_date = end.tz_convert("UTC").date() if end.tzinfo else end.date()
        daily_dates = pd.to_datetime(daily["date"]).dt.date
        mask_daily = (daily_dates >= start_date) & (daily_dates <= end_date)
        daily = daily.loc[mask_daily]

    plan_rest = load_table("plan_rest")
    events = load_table("events")
    return {
        "workouts": workouts_win,
        "route_points": routes,
        "hr_stream": hr,
        "daily_recovery": daily,
        "plan_rest": plan_rest,
        "events": events,
    }


def save_results(results: Dict[str, object]) -> None:
    summary = {
        metric: res["score_0_100"]
        if isinstance(res, dict) and "score_0_100" in res
        else None
        for metric, res in results.items()
    }
    (PATHS.results_dir() / "summary.json").write_text(json.dumps(summary, indent=2))
    (PATHS.results_dir() / "results.json").write_text(
        json.dumps(_jsonify(results), indent=2)
    )
    pd.DataFrame([summary]).to_parquet(PATHS.metrics_table_path("summary"), index=False)
    for metric, res in results.items():
        path = PATHS.metrics_table_path(metric)
        if metric == "intensity" and isinstance(res, dict) and "sessions" in res:
            pd.DataFrame(res["sessions"]).to_parquet(path, index=False)
        elif isinstance(res, dict):
            pd.DataFrame([res]).to_parquet(path, index=False)
        elif isinstance(res, list):
            pd.DataFrame(res).to_parquet(path, index=False)


def load_results_summary() -> Dict[str, int]:
    path = PATHS.results_dir() / "summary.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def load_results_detail() -> Dict[str, object]:
    path = PATHS.results_dir() / "results.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def materialize_csv(name: str) -> Path:
    table_path = PATHS.metrics_table_path(name)
    if not table_path.exists():
        raise FileNotFoundError(name)
    df = pd.read_parquet(table_path)
    csv_path = PATHS.results_dir() / f"{name}.csv"
    df.to_csv(csv_path, index=False)
    return csv_path


def _jsonify(data: Dict[str, object]) -> Dict[str, object]:
    def _convert(value):
        if isinstance(value, pd.DataFrame):
            return value.to_dict(orient="records")
        if isinstance(value, (pd.Timestamp, pd.Timedelta)):
            return value.isoformat()
        if isinstance(value, dict):
            return {k: _convert(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_convert(v) for v in value]
        return value

    return {k: _convert(v) for k, v in data.items()}
