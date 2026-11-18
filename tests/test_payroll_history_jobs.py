from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.tasks import process_payroll_history


client = TestClient(app)


def test_payroll_history_task_reports_month_progress(monkeypatch, tmp_path):
    progress = []
    monkeypatch.setattr("app.tasks.settings.payroll_data_dir", str(tmp_path))
    monkeypatch.setattr("app.tasks.source_runs", lambda _path: [{"run_id": "PR-2025-04"}, {"run_id": "PR-2025-05"}])

    def fake_process_all(_path, progress_callback):
        progress_callback(1, 2, "PR-2025-04")
        progress_callback(2, 2, "PR-2025-05")
        return 2

    monkeypatch.setattr("app.tasks.process_all", fake_process_all)
    monkeypatch.setattr(process_payroll_history, "update_state", lambda **kwargs: progress.append(kwargs))

    result = process_payroll_history.run()

    assert result == {"processed_runs": 2, "total_runs": 2}
    assert [state["meta"]["current"] for state in progress] == [1, 2]
    assert progress[-1]["meta"]["current_run"] == "PR-2025-05"


def test_payroll_history_job_endpoints_show_queue_and_progress(monkeypatch):
    monkeypatch.setattr(
        "app.routers.payroll_history.process_payroll_history.delay",
        lambda: SimpleNamespace(id="job-123"),
    )
    queued = client.post("/api/v1/payroll-history/jobs")
    assert queued.status_code == 202
    assert queued.json() == {
        "job_id": "job-123",
        "state": "PENDING",
        "status_url": "/api/v1/payroll-history/jobs/job-123",
    }

    fake_result = SimpleNamespace(
        info={"current": 9, "total": 18, "current_run": "PR-2025-12"},
        state="PROGRESS",
        successful=lambda: False,
        failed=lambda: False,
        result=None,
    )
    monkeypatch.setattr("app.routers.payroll_history.AsyncResult", lambda *_args, **_kwargs: fake_result)
    status = client.get("/api/v1/payroll-history/jobs/job-123")
    assert status.status_code == 200
    assert status.json() == {
        "job_id": "job-123",
        "state": "PROGRESS",
        "current": 9,
        "total": 18,
        "percentage": 50.0,
        "current_run": "PR-2025-12",
    }


def test_unversioned_api_is_not_exposed():
    assert client.get("/health").status_code == 200
    assert client.get("/departments").status_code == 404
