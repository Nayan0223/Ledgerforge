from pathlib import Path

from app.celery_app import celery_app
from app.config import settings
from scripts.process_payroll_history import process_all, source_runs


@celery_app.task(bind=True, name="ledgerforge.process_payroll_history")
def process_payroll_history(self) -> dict[str, int]:
    data_dir = Path(settings.payroll_data_dir)
    total = len(source_runs(data_dir))

    def report_progress(current: int, _total: int, run_id: str) -> None:
        self.update_state(
            state="PROGRESS",
            meta={"current": current, "total": total, "current_run": run_id},
        )

    processed = process_all(data_dir, progress_callback=report_progress)
    return {"processed_runs": processed, "total_runs": total}
