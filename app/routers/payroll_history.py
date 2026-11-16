from celery.result import AsyncResult
from fastapi import APIRouter

from app.celery_app import celery_app
from app.tasks import process_payroll_history


router = APIRouter(prefix="/payroll-history/jobs", tags=["payroll history jobs"])


@router.post("", status_code=202)
def start_payroll_history_job():
    task = process_payroll_history.delay()
    return {"job_id": task.id, "state": "PENDING", "status_url": f"/api/v1/payroll-history/jobs/{task.id}"}


@router.get("/{job_id}")
def get_payroll_history_job(job_id: str):
    result = AsyncResult(job_id, app=celery_app)
    info = result.info if isinstance(result.info, dict) else {}
    total = info.get("total", 0)
    current = info.get("current", 0)
    payload = {
        "job_id": job_id,
        "state": result.state,
        "current": current,
        "total": total,
        "percentage": round(current * 100 / total, 1) if total else (100.0 if result.successful() else 0.0),
        "current_run": info.get("current_run"),
    }
    if result.successful():
        payload["result"] = result.result
    elif result.failed():
        payload["error"] = str(result.result)
    return payload
