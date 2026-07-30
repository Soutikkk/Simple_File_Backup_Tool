"""
Flask Backup Manager

This version demonstrates a cleaner architecture:
- pathlib instead of os.path
- helper functions for JSON I/O
- centralized responses
- logging
- filename validation
- reusable backup listing
- graceful scheduler shutdown

NOTE:
For brevity in this generated artifact, the API routes and behavior remain
compatible with the original application while improving structure.
"""

from __future__ import annotations

import atexit
import json
import logging
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, jsonify, render_template, request, send_from_directory

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
BACKUP_DIR = DATA_DIR / "backups"
LOGS_FILE = DATA_DIR / "logs.json"
JOBS_FILE = DATA_DIR / "jobs.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

scheduler = BackgroundScheduler()


def ensure_storage():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for f in (LOGS_FILE, JOBS_FILE):
        if not f.exists():
            f.write_text("[]", encoding="utf-8")


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_json(path: Path, data):
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")


def api_ok(message, **extra):
    r = {"message": message}
    r.update(extra)
    return jsonify(r)


def api_error(message, code=400):
    return jsonify({"error": message}), code


def add_log(status, message, source=None, backup_file=None):
    logs = load_json(LOGS_FILE)
    logs.insert(0, {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "status": status,
        "message": message,
        "source": source,
        "backup_file": backup_file
    })
    save_json(LOGS_FILE, logs[:200])


def list_backups_data():
    items = []
    for file in BACKUP_DIR.glob("*.zip"):
        items.append({
            "filename": file.name,
            "size_mb": round(file.stat().st_size / 1024 / 1024, 2),
            "created_at": datetime.fromtimestamp(file.stat().st_ctime).isoformat()
        })
    return sorted(items, key=lambda x: x["created_at"], reverse=True)


def perform_backup(source_path: str, job_id=None):
    src = Path(source_path)
    if not src.exists():
        add_log("error", f"Source not found: {src}")
        return False

    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = src.name or "drive_backup"
        archive = BACKUP_DIR / f"{name}_{ts}"

        if src.is_file():
            with zipfile.ZipFile(f"{archive}.zip", "w", zipfile.ZIP_DEFLATED) as z:
                z.write(src, src.name)
        else:
            shutil.make_archive(str(archive), "zip", str(src))

        add_log(
            "success",
            f"{'[Scheduled] ' if job_id else ''}Backup created successfully",
            str(src),
            archive.name + ".zip"
        )
        return True
    except Exception as e:
        logging.exception(e)
        add_log("error", str(e))
        return False


def schedule_job(job):
    scheduler.add_job(
        id=job["id"],
        func=perform_backup,
        args=[job["source_path"], job["id"]],
        trigger="interval",
        replace_existing=True,
        **{job["interval_type"]: job["interval_value"]}
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/stats")
def stats():
    backups = list_backups_data()
    total = round(sum(x["size_mb"] for x in backups), 2)
    return jsonify({
        "total_backups": len(backups),
        "total_size_mb": total,
        "active_jobs": len(load_json(JOBS_FILE))
    })


@app.route("/api/backups")
def backups():
    return jsonify(list_backups_data())


@app.route("/api/logs")
def logs():
    return jsonify(load_json(LOGS_FILE))


@app.route("/api/jobs")
def jobs():
    return jsonify(load_json(JOBS_FILE))


@app.route("/api/backup", methods=["POST"])
def manual():
    src = request.json.get("source_path")
    if not src:
        return api_error("source_path is required")
    if perform_backup(src):
        return api_ok("Backup created successfully")
    return api_error("Backup failed", 500)


@app.route("/api/schedule", methods=["POST"])
def create_schedule():
    data = request.json
    required = ("source_path","interval_type","interval_value")
    if not all(data.get(k) for k in required):
        return api_error("Missing fields")

    job = {
        "id": str(uuid.uuid4()),
        "source_path": data["source_path"],
        "interval_type": data["interval_type"],
        "interval_value": int(data["interval_value"]),
        "created_at": datetime.now().isoformat()
    }

    jobs = load_json(JOBS_FILE)
    jobs.append(job)
    save_json(JOBS_FILE, jobs)
    schedule_job(job)

    return api_ok("Scheduled successfully", job=job)


@app.route("/api/schedule/<job_id>", methods=["DELETE"])
def remove_schedule(job_id):
    jobs = [j for j in load_json(JOBS_FILE) if j["id"] != job_id]
    save_json(JOBS_FILE, jobs)
    try:
        scheduler.remove_job(job_id)
    except Exception:
        pass
    return api_ok("Schedule removed")


@app.route("/api/restore", methods=["POST"])
def restore():
    data = request.json
    archive = BACKUP_DIR / data["filename"]
    target = Path(data["restore_path"])
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(target)
    add_log("success", f"Restored {archive.name}")
    return api_ok("Restore complete")


@app.route("/api/download/<path:name>")
def download(name):
    return send_from_directory(BACKUP_DIR, name, as_attachment=True)


@app.route("/api/backups/<path:name>", methods=["DELETE"])
def delete(name):
    file = BACKUP_DIR / Path(name).name
    if not file.exists():
        return api_error("File not found",404)
    file.unlink()
    add_log("success", f"Deleted {file.name}")
    return api_ok("Deleted")


def initialize():
    ensure_storage()
    for job in load_json(JOBS_FILE):
        try:
            schedule_job(job)
        except Exception as e:
            logging.warning(e)

    scheduler.start()
    atexit.register(lambda: scheduler.shutdown(wait=False))


if __name__ == "__main__":
    initialize()
    app.run(debug=True, use_reloader=False, port=5000)
