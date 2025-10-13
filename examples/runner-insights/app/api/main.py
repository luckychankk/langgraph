from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import List
from zipfile import ZipFile, is_zipfile

import yaml
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.core.metrics import companionship, exploration, intensity, recovery, routine
from app.core.schemas import ComputePayload
from app.ingest.apple_health_parser import parse_export_zip
from app.ingest.excel_loader import load_excel_dir
from app.ingest.normalize import to_canonical
from app.storage import duck

APP_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = APP_DIR / "frontend"
CONFIG_PATH = APP_DIR / "config" / "defaults.yaml"
CONFIG = yaml.safe_load(CONFIG_PATH.read_text())

app = FastAPI(title="Runner Insights Prototype")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse((FRONTEND_DIR / "index.html").read_text())


@app.post("/upload/apple-health")
async def upload_apple_health(file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(delete=False, suffix=file.filename) as tmp:
        tmp.write(await file.read())
        tmp_path = Path(tmp.name)
    try:
        raw = parse_export_zip(str(tmp_path))
        canonical = to_canonical(
            raw, drop_latlon=CONFIG.get("privacy", {}).get("drop_raw_latlon", False)
        )
        rows = duck.save_many(canonical)
    finally:
        tmp_path.unlink(missing_ok=True)
    return {"ok": True, "rows": rows}


@app.post("/upload/excel")
async def upload_excel(files: List[UploadFile] = File(...)):
    tmpdir = Path(tempfile.mkdtemp())
    try:
        for upload in files:
            path = tmpdir / upload.filename
            path.write_bytes(await upload.read())
            if is_zipfile(path):
                with ZipFile(path) as zf:
                    zf.extractall(tmpdir)
        dfs = load_excel_dir(str(tmpdir))
        canonical = to_canonical(
            dfs, drop_latlon=CONFIG.get("privacy", {}).get("drop_raw_latlon", False)
        )
        rows = duck.upsert_many(canonical, priority="excel")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return {"ok": True, "rows": rows}


@app.post("/compute")
async def compute(payload: ComputePayload):
    data = duck.load_window(payload.user_id, payload.window_weeks)
    results = {
        "companionship": companionship.compute_companionship(
            payload.user_id,
            data.get("workouts"),
            data.get("route_points"),
            CONFIG.get("companionship", {}),
        ),
        "routine": routine.compute_routine(
            payload.user_id,
            data.get("workouts"),
            None,
            CONFIG.get("routine", {}),
        ),
        "exploration": exploration.compute_exploration(
            payload.user_id,
            data.get("route_points"),
            CONFIG.get("exploration", {}),
        ),
        "recovery": recovery.compute_recovery(
            payload.user_id,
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
    return results


@app.get("/results/summary")
async def results_summary():
    summary = duck.load_results_summary()
    detail = duck.load_results_detail()
    reliability = {
        metric: res.get("reliability")
        for metric, res in detail.items()
        if isinstance(res, dict)
    }
    return {
        "user_id": "me",
        "window_weeks": CONFIG.get("weeks_window", 8),
        "scores": summary,
        "reliability": reliability,
    }


@app.get("/results/detail")
async def results_detail():
    return duck.load_results_detail()


@app.get("/download/{name}.csv")
async def download_csv(name: str):
    try:
        path = duck.materialize_csv(name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return FileResponse(path, media_type="text/csv", filename=f"{name}.csv")
