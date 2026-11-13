Phase 2, Day 6: Attendance and Leave
====================================

Hand count and monthly summary
------------------------------

Source rows: `data/csv/attendance.csv`, `data/csv/leave_requests.csv`, and `data/csv/holidays.csv` for EMP0001 in September 2026. The holiday file marks September 14 as a company holiday. Weekends and that holiday leave 21 company working days in the month.

| Measure | EMP0001 hand/API | EMP0002 hand/API | EMP0003 hand/API |
|---|---:|---:|---:|
| Working days | 21 | 21 | 21 |
| Present days | 17.5 | 19 | 21 |
| Work from home days | 1 | 2 | 0 |
| Absent days | 1.5 | 0 | 0 |
| Approved leave days | 1 | 0 | 0 |
| Late arrivals | 3 | 0 | 0 |
| Overtime hours | 1.33 | 0.00 | 0.00 |
| Missing checkouts | 1 | 0 | 0 |

The hand-count values match the API output for all three employees. EMP0001's present total includes 17 full PRESENT records and one HALF_DAY record (17.5 days). Absent includes one ABSENT record and the other half of the HALF_DAY (1.5 days). The full day of approved Casual Leave is September 15. Late arrivals are September 1, 2, and 8. Overtime is 50 minutes on September 2 plus 30 minutes on September 9, rounded to 1.33 hours. September 8 has a clock-in but no checkout. EMP0002 has 19 PRESENT and 2 WFH days; EMP0003 has 21 PRESENT days.

Leave rules
-----------

- Monday through Friday are workdays; Saturday and Sunday are not.
- A global holiday or a holiday matching the employee's state is excluded from leave-day counts.
- Leave requests are counted by the server. Requests spanning years are split by year when checking balances.
- An approved request increments the corresponding annual `used_days` balance in the same database transaction as the status change. Insufficient balances are rejected.
- A half-day request must cover one working date and specify `AM` or `PM`; it consumes 0.5 days. Attendance status `HALF_DAY` counts as 0.5 present and 0.5 absent.
- An arrival after the scheduled shift start is late; no grace period is applied. A missing checkout is retained with the clock-in, but credited work time and overtime are set to zero. The monthly summary still checks the clock-in for lateness.

Loading and verification
------------------------

The loader streams `attendance.csv` in chunks of 5,000 rows. `tests/test_time_tracking.py` checks the hand-counted summary, weekday/holiday leave counting, half-day requests, and insufficient-balance rejection. Full suite result: **25 passed**.

The CSVs in this report are a small, deterministic sample for hand checking. The loader uses the same chunked path for larger attendance files.
