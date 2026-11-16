from datetime import date, datetime
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Holiday
from app.schemas import AttendanceCreate
from app.services.time_service import (
    _leave_days_for_year,
    _working_dates,
    create_attendance,
)


def test_working_dates_excludes_weekends_global_and_state_holidays():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            Holiday(holiday_id="state-holiday", holiday_date=date(2026, 9, 15), name="State day", state="Karnataka"),
            Holiday(holiday_id="national-holiday", holiday_date=date(2026, 9, 16), name="National day", state=None),
            Holiday(holiday_id="other-state", holiday_date=date(2026, 9, 17), name="Other state", state="Maharashtra"),
        ])
        db.flush()

        dates = _working_dates(db, "Karnataka", date(2026, 9, 14), date(2026, 9, 20))

    assert dates == [date(2026, 9, 14), date(2026, 9, 17), date(2026, 9, 18)]
    engine.dispose()


def test_leave_days_for_year_clips_cross_year_range():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        days = _leave_days_for_year(
            db, "Karnataka", date(2025, 12, 31), date(2026, 1, 2), 2026,
        )
    engine.dispose()

    assert str(days) == "2"


def test_attendance_with_missing_checkout_credits_no_worked_minutes():
    employee = SimpleNamespace(hire_date=date(2020, 1, 1), exit_date=None)

    class EmptyQuery:
        def filter_by(self, **_kwargs):
            return self

        def first(self):
            return None

    class FakeSession:
        added = None

        def get(self, _model, _key):
            return employee

        def query(self, _model):
            return EmptyQuery()

        def add(self, record):
            self.added = record

        def commit(self):
            pass

        def refresh(self, _record):
            pass

    db = FakeSession()
    data = AttendanceCreate(
        attendance_date=date(2026, 9, 10),
        status="PRESENT",
        clock_in_at=datetime(2026, 9, 10, 9, 15),
        worked_minutes=420,
    )

    record = create_attendance(db, "EMP0001", data)

    assert record is db.added
    assert record.worked_minutes == 0
    assert record.clock_out_at is None
