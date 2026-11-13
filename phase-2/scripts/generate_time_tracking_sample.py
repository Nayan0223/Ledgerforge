import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path


DATA_DIR = Path("data/csv")


def write_csv(name: str, rows: list[dict]) -> None:
    with (DATA_DIR / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate_sample_data() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    write_csv("shifts.csv", [{
        "shift_id": "SHIFT_DAY", "shift_name": "Day Shift", "start_time": "09:00",
        "end_time": "18:00", "break_minutes": 60, "expected_work_minutes": 480,
        "is_active": "TRUE",
    }])
    write_csv("leave_types.csv", [
        {"leave_type_id": "LT_CL", "code": "CL", "name": "Casual Leave", "annual_quota": "12.00", "carry_forward_limit": "0.00", "is_paid": "TRUE", "is_active": "TRUE"},
        {"leave_type_id": "LT_SL", "code": "SL", "name": "Sick Leave", "annual_quota": "12.00", "carry_forward_limit": "0.00", "is_paid": "TRUE", "is_active": "TRUE"},
        {"leave_type_id": "LT_EL", "code": "EL", "name": "Earned Leave", "annual_quota": "18.00", "carry_forward_limit": "5.00", "is_paid": "TRUE", "is_active": "TRUE"},
    ])
    write_csv("holidays.csv", [{
        "holiday_id": "HOL-2026-09-14", "holiday_date": "2026-09-14",
        "name": "Company Demo Holiday", "state": "",
    }])
    write_csv("leave_balances.csv", [{
        "balance_id": "BAL-EMP0001-CL-2026", "employee_id": "EMP0001",
        "leave_type_id": "LT_CL", "year": 2026, "entitled_days": "12.00", "used_days": "1.00",
    }])
    write_csv("leave_requests.csv", [{
        "request_id": "LR-EMP0001-20260915", "employee_id": "EMP0001", "leave_type_id": "LT_CL",
        "start_date": "2026-09-15", "end_date": "2026-09-15", "requested_days": "1.00",
        "half_day": "FALSE", "half_day_period": "", "reason": "Approved sample leave",
        "status": "APPROVED", "decided_by": "EMP0002", "decision_note": "Sample data",
        "decided_at": "2026-09-01T12:00:00",
    }])

    workdays = []
    current = date(2026, 9, 1)
    while current <= date(2026, 9, 30):
        if current.weekday() < 5 and current != date(2026, 9, 14):
            workdays.append(current)
        current += timedelta(days=1)

    rows = []
    for employee_id in ("EMP0001", "EMP0002", "EMP0003"):
        for index, day in enumerate(workdays):
            if employee_id == "EMP0001" and day == date(2026, 9, 15):
                continue
            status = "PRESENT"
            clock_in = datetime.combine(day, time(9, 0))
            clock_out = datetime.combine(day, time(18, 0))
            notes = ""
            if employee_id == "EMP0001" and index == 0:
                clock_in = datetime.combine(day, time(9, 15))
                notes = "Late arrival sample"
            elif employee_id == "EMP0001" and index == 1:
                clock_in = datetime.combine(day, time(9, 10))
                clock_out = datetime.combine(day, time(19, 0))
                notes = "Late and overtime sample"
            elif employee_id == "EMP0001" and index == 2:
                status, notes = "WFH", "Work from home sample"
            elif employee_id == "EMP0001" and index == 3:
                status, clock_in, clock_out, notes = "ABSENT", None, None, "Absent sample"
            elif employee_id == "EMP0001" and index == 4:
                status = "HALF_DAY"
                clock_out = datetime.combine(day, time(13, 30))
                notes = "Half-day sample"
            elif employee_id == "EMP0001" and index == 5:
                clock_in, clock_out, notes = datetime.combine(day, time(9, 20)), None, "Missing checkout sample"
            elif employee_id == "EMP0001" and index == 6:
                clock_out, notes = datetime.combine(day, time(18, 30)), "Overtime sample"
            elif employee_id == "EMP0002" and index in (4, 10):
                status, notes = "WFH", "Work from home sample"
            worked_minutes = 0
            if clock_in and clock_out:
                worked_minutes = max(0, int((clock_out - clock_in).total_seconds() // 60) - 60)
            rows.append({
                "attendance_id": f"AT-{employee_id}-{day:%Y%m%d}",
                "employee_id": employee_id, "attendance_date": day.isoformat(),
                "shift_id": "SHIFT_DAY", "status": status,
                "clock_in_at": clock_in.isoformat(sep=" ") if clock_in else "",
                "clock_out_at": clock_out.isoformat(sep=" ") if clock_out else "",
                "worked_minutes": worked_minutes, "notes": notes,
            })
    write_csv("attendance.csv", rows)
    print(f"Phase 2 sample CSVs generated; attendance.csv has {len(rows)} rows.")


if __name__ == "__main__":
    generate_sample_data()
