from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from app.core.metrics import companionship, exploration, intensity, recovery, routine
from app.ingest.apple_health_parser import parse_export_zip
from app.ingest.excel_loader import load_excel_dir
from app.ingest.normalize import to_canonical
from app.storage import duck

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config" / "defaults.yaml"
CONFIG = yaml.safe_load(CONFIG_PATH.read_text())


def cmd_ingest_health(args: argparse.Namespace) -> None:
    raw = parse_export_zip(args.file)
    canonical = to_canonical(
        raw, drop_latlon=CONFIG.get("privacy", {}).get("drop_raw_latlon", False)
    )
    rows = duck.save_many(canonical)
    print(f"Ingested Apple Health data: {rows}")


def cmd_ingest_excel(args: argparse.Namespace) -> None:
    dfs = load_excel_dir(args.dir)
    canonical = to_canonical(
        dfs, drop_latlon=CONFIG.get("privacy", {}).get("drop_raw_latlon", False)
    )
    rows = duck.upsert_many(canonical, priority="excel")
    print(f"Ingested Excel overrides: {rows}")


def cmd_compute(args: argparse.Namespace) -> None:
    data = duck.load_window("me", CONFIG.get("weeks_window", 8))
    results = {
        "companionship": companionship.compute_companionship(
            "me",
            data.get("workouts"),
            data.get("route_points"),
            CONFIG.get("companionship", {}),
        ),
        "routine": routine.compute_routine(
            "me", data.get("workouts"), None, CONFIG.get("routine", {})
        ),
        "exploration": exploration.compute_exploration(
            "me", data.get("route_points"), CONFIG.get("exploration", {})
        ),
        "recovery": recovery.compute_recovery(
            "me",
            data.get("daily_recovery"),
            data.get("workouts"),
            data.get("plan_rest"),
            CONFIG.get("recovery", {}),
        ),
    }
    intensity_result = intensity.compute_all_sessions(
        data.get("workouts"),
        data.get("route_points"),
        data.get("hr_stream"),
        CONFIG.get("intensity", {}),
    )
    results["intensity"] = intensity_result
    duck.save_results(results)
    print("Computed metrics:")
    for metric, res in results.items():
        score = res.get("score_0_100") if isinstance(res, dict) else None
        print(f"  {metric}: {score}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Runner Insights CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    health = sub.add_parser("ingest-health")
    health.add_argument("file", type=str, help="Path to export.zip")
    health.set_defaults(func=cmd_ingest_health)

    excel = sub.add_parser("ingest-excel")
    excel.add_argument("dir", type=str, help="Directory containing Excel templates")
    excel.set_defaults(func=cmd_ingest_excel)

    compute = sub.add_parser("compute")
    compute.set_defaults(func=cmd_compute)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
