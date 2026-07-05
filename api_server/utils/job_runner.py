"""
后台任务执行器：subprocess 启动爬虫脚本，socket 广播日志
"""
import subprocess
import os
import json
import asyncio
import threading
from datetime import datetime, timezone

JOBS = {}          # job_id -> {id, script, status, log, started_at}
_job_counter = 0


def _run_script(job_id: str, script_path: str, cwd: str):
    """在子线程中运行脚本，捕获输出追加到 log"""
    proc = subprocess.Popen(
        ["python", "-u", script_path],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    JOBS[job_id]["pid"] = proc.pid

    for line in proc.stdout:
        JOBS[job_id]["log"].append(line.rstrip())

    proc.wait()
    JOBS[job_id]["status"] = "done" if proc.returncode == 0 else "failed"
    JOBS[job_id]["returncode"] = proc.returncode


async def start_job(script_name: str) -> dict:
    """启动一个脚本任务，返回 job 信息"""
    global _job_counter
    _job_counter += 1
    job_id = f"job_{_job_counter}"

    base = os.path.dirname(os.path.dirname(__file__))
    script_path = os.path.join(base, "scripts", script_name)

    if not os.path.isfile(script_path):
        raise FileNotFoundError(f"脚本不存在: {script_path}")

    job = {
        "id": job_id,
        "script": script_name,
        "status": "running",
        "log": [],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "pid": None,
        "returncode": None,
    }
    JOBS[job_id] = job

    t = threading.Thread(target=_run_script, args=(job_id, script_path, base), daemon=True)
    t.start()

    return job


def get_job(job_id: str) -> dict | None:
    return JOBS.get(job_id)


def list_jobs() -> list:
    return sorted(JOBS.values(), key=lambda j: j["started_at"], reverse=True)
