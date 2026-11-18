from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.load_all import load_all_data

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    load_all_data()
    yield
    load_all_data()


@pytest.mark.parametrize(
    "employee_id,expected",
    [
        ("EMP0001", {"working_days": "21", "days_present": "17.5", "work_from_home_days": "1", "absent_days": "1.5", "leave_days": "1", "late_days": 3, "overtime_hours": "1.33", "missing_checkout_days": 1}),
        ("EMP0002", {"working_days": "21", "days_present": "19", "work_from_home_days": "2", "absent_days": "0", "leave_days": "0", "late_days": 0, "overtime_hours": "0.00", "missing_checkout_days": 0}),
        ("EMP0003", {"working_days": "21", "days_present": "21", "work_from_home_days": "0", "absent_days": "0", "leave_days": "0", "late_days": 0, "overtime_hours": "0.00", "missing_checkout_days": 0}),
    ],
)
def test_monthly_attendance_summary_matches_hand_counted_csv(employee_id, expected):
    response = client.get(f"/api/v1/employees/{employee_id}/attendance/monthly-summary?year=2026&month=9")
    assert response.status_code == 200
    data = response.json()
    assert data.pop("employee_id") == employee_id
    assert data.pop("year") == 2026
    assert data.pop("month") == 9
    assert data == expected


def test_leave_day_count_skips_weekends_and_holiday_and_debits_balance():
    applied = client.post(
        "/api/v1/employees/EMP0002/leave-requests",
        json={
            "leave_type_id": "LT_CL",
            "start_date": "2026-09-12",
            "end_date": "2026-09-16",
            "reason": "Holiday-aware sample",
        },
    )
    assert applied.status_code == 201
    request = applied.json()
    assert Decimal(request["requested_days"]) == Decimal("2.00")

    decided = client.patch(
        f"/api/v1/leave-requests/{request['request_id']}/decision",
        json={"status": "APPROVED", "decided_by": "EMP0001"},
    )
    assert decided.status_code == 200

    balances = client.get("/api/v1/employees/EMP0002/leave-balances?year=2026")
    casual = next(row for row in balances.json()["items"] if row["leave_type_id"] == "LT_CL")
    assert Decimal(casual["approved_days"]) == Decimal("2.00")
    assert Decimal(casual["available_days"]) == Decimal("10.00")


def test_leave_approval_rejects_insufficient_balance():
    applied = client.post(
        "/api/v1/employees/EMP0001/leave-requests",
        json={
            "leave_type_id": "LT_CL",
            "start_date": "2026-10-01",
            "end_date": "2026-10-20",
            "reason": "Exceeds remaining sample balance",
        },
    )
    assert applied.status_code == 201
    request = applied.json()
    assert Decimal(request["requested_days"]) == Decimal("14.00")

    decided = client.patch(
        f"/api/v1/leave-requests/{request['request_id']}/decision",
        json={"status": "APPROVED", "decided_by": "EMP0002"},
    )
    assert decided.status_code == 422
    assert "Insufficient CL balance" in decided.json()["detail"]


def test_half_day_leave_is_counted_as_half_a_workday():
    applied = client.post(
        "/api/v1/employees/EMP0003/leave-requests",
        json={
            "leave_type_id": "LT_SL",
            "start_date": "2026-09-16",
            "end_date": "2026-09-16",
            "half_day": True,
            "half_day_period": "AM",
            "reason": "Half-day sample",
        },
    )
    assert applied.status_code == 201
    assert Decimal(applied.json()["requested_days"]) == Decimal("0.50")
