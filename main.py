import os
import uuid
import shutil
import traceback

from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

import apk_processor as proc
from config import JOBS_DIR

app = FastAPI(title="Bubble Injector API")

# Izinkan frontend (file HTML / dev server lain) memanggil API ini.
# Ganti "*" dengan origin spesifik kalau sudah production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# job_id -> { status, summary, paths, error }
JOBS: dict[str, dict] = {}


def job_dir(job_id: str) -> str:
    return os.path.join(JOBS_DIR, job_id)


@app.post("/api/upload")
async def upload_apk(apk: UploadFile = File(...)):
    if not apk.filename.lower().endswith(".apk"):
        raise HTTPException(400, "File harus berekstensi .apk")

    job_id = uuid.uuid4().hex
    jdir = job_dir(job_id)
    os.makedirs(jdir, exist_ok=True)

    original_path = os.path.join(jdir, "original.apk")
    with open(original_path, "wb") as f:
        shutil.copyfileobj(apk.file, f)

    try:
        summary = proc.summarize_apk(original_path)
    except proc.ProcessingError as e:
        raise HTTPException(500, str(e))

    JOBS[job_id] = {
        "status": "parsed",
        "summary": summary,
        "original_path": original_path,
        "jdir": jdir,
        "error": None,
    }

    return {"job_id": job_id, **summary}


def run_pipeline(job_id: str, service_name: str, main_activity_smali_rel: str | None):
    job = JOBS[job_id]
    jdir = job["jdir"]
    try:
        job["status"] = "decoding"
        decoded_dir = proc.decode_apk(job["original_path"], os.path.join(jdir, "decoded"))

        job["status"] = "injecting"
        package = job["summary"]["package"]
        proc.copy_bubble_assets(decoded_dir, package)
        proc.patch_manifest(decoded_dir, package, service_name)
        if main_activity_smali_rel:
            proc.patch_launcher_activity(decoded_dir, package, main_activity_smali_rel, service_name)

        job["status"] = "rebuilding"
        unsigned = os.path.join(jdir, "unsigned.apk")
        proc.rebuild_apk(decoded_dir, unsigned)

        job["status"] = "signing"
        aligned = os.path.join(jdir, "aligned.apk")
        signed = os.path.join(jdir, "signed.apk")
        proc.align_and_sign(unsigned, aligned, signed)

        job["signed_path"] = signed
        job["status"] = "done"
    except Exception as e:
        job["status"] = "error"
        job["error"] = f"{e}\n{traceback.format_exc(limit=3)}"


@app.post("/api/inject/{job_id}")
async def inject(job_id: str, background_tasks: BackgroundTasks,
                  service_name: str = "FloatingBubbleService",
                  main_activity_smali_rel: str | None = None):
    if job_id not in JOBS:
        raise HTTPException(404, "job_id tidak ditemukan")
    JOBS[job_id]["status"] = "queued"
    background_tasks.add_task(run_pipeline, job_id, service_name, main_activity_smali_rel)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/status/{job_id}")
async def status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "job_id tidak ditemukan")
    job = JOBS[job_id]
    return {"status": job["status"], "error": job.get("error")}


@app.get("/api/download/{job_id}")
async def download(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "job_id tidak ditemukan")
    job = JOBS[job_id]
    if job["status"] != "done":
        raise HTTPException(409, f"Job belum selesai (status: {job['status']})")
    filename = f"{job['summary']['package']}-bubble.apk"
    return FileResponse(job["signed_path"], filename=filename, media_type="application/vnd.android.package-archive")
