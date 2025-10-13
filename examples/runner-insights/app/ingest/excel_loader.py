from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd

EXPECTED = {
    "workouts": "workouts.xlsx",
    "route_points": "route_points.xlsx",
    "hr_stream": "hr_stream.xlsx",
    "daily_recovery": "daily_recovery.xlsx",
    "plan_rest": "plan_rest.xlsx",
    "events": "events.xlsx",
}


def load_excel_dir(dir_path: str) -> Dict[str, pd.DataFrame]:
    base = Path(dir_path)
    if not base.exists():
        raise FileNotFoundError(dir_path)
    result: Dict[str, pd.DataFrame] = {}
    for key, filename in EXPECTED.items():
        path = base / filename
        if not path.exists():
            continue
        df = pd.read_excel(path)
        result[key] = df
    return result
