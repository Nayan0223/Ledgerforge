"""Exercise the public LedgerForge release with a seeded login and payroll month."""

import argparse
import calendar
import json
import os
import sys
from datetime import date

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.getenv("BASE_URL", "http://localhost:8000"))
    parser.add_argument("--period", default=os.getenv("SMOKE_PERIOD", "2026-09"), help="Payroll month in YYYY-MM format")
    parser.add_argument("--employee-id", default=os.getenv("SMOKE_EMPLOYEE_ID", "EMP0001"))
    args = parser.parse_args()
    username = os.getenv("SMOKE_USERNAME")
    password = os.getenv("SMOKE_PASSWORD")
    if not username or not password:
        parser.error("Set SMOKE_USERNAME and SMOKE_PASSWORD in the shell environment")
    try:
        year, month = (int(part) for part in args.period.split("-", 1))
        if not 1 <= month <= 12:
            raise ValueError
    except ValueError:
        parser.error("--period must be a valid YYYY-MM month")

    base = args.base_url.rstrip("/")
    with httpx.Client(base_url=base, timeout=60, follow_redirects=True) as client:
        docs = client.get("/docs")
        docs.raise_for_status()
        assert "swagger-ui" in docs.text.lower(), "API docs page did not render"
        print("PASS /docs is reachable")

        health = client.get("/health")
        health.raise_for_status()
        assert health.json().get("database") == "ok", "database health check is not ok"
        print("PASS /health checks the database")

        response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        response.raise_for_status()
        token = response.json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        print("PASS login returns an access token")

        health = client.get("/api/v1/health")
        health.raise_for_status()
        assert health.json().get("status") == "ok", "health response is not ok"
        print("PASS authenticated health endpoint")

        start = date(year, month, 1)
        end = date(year, month, calendar.monthrange(year, month)[1])
        runs_response = client.get("/api/v1/payroll-runs")
        runs_response.raise_for_status()
        run = next((item for item in runs_response.json()["items"] if item["period_start"] == start.isoformat()), None)
        if run is None:
            created = client.post("/api/v1/payroll-runs", json={
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "pay_date": end.isoformat(),
                "run_by": "smoke-test",
                "idempotency_key": f"smoke:{args.period}",
            })
            created.raise_for_status()
            run = created.json()
        if run["status"] == "DRAFT":
            processed = client.post(f"/api/v1/payroll-runs/{run['run_id']}/process")
            processed.raise_for_status()
            run = processed.json()
        assert run["status"] in {"PROCESSED", "APPROVED", "PAID"}, f"payroll is in {run['status']} state"
        assert run["employees_paid"] > 0, "payroll calculation produced no employees"
        print(f"PASS payroll calculation {run['run_id']}: {run['employees_paid']} employees, net={run['total_net']}")

        payslip = client.get(f"/api/v1/payslips/{args.employee_id}/{run['run_id']}")
        payslip.raise_for_status()
        slip = payslip.json()
        assert slip["net_pay"] is not None, "payslip has no net pay"
        print(f"PASS payslip {slip['employee_id']}: net={slip['net_pay']}")

    print(json.dumps({"base_url": base, "period": args.period, "run_id": run["run_id"], "result": "passed"}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (httpx.HTTPError, AssertionError, KeyError) as exc:
        print(f"FAIL smoke test: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
