"""Service layer for salary structures, date-effective lookups, and revision management."""

from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import Employee, SalaryComponent, SalaryRevision, SalaryStructure
from app.schemas import SalaryComponentAmount, SalaryStructureOut, SalaryRevisionCreate


def get_structure(employee_id: str, as_of: date, db: Session) -> SalaryStructureOut:
    """Answers: 'What was this person's pay on any date?'
    Filters active components effective on the requested date using Decimal precision.
    """
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")

    # Find structures active on date `as_of`
    structures = (
        db.query(SalaryStructure)
        .join(SalaryComponent, SalaryStructure.component_id == SalaryComponent.component_id)
        .filter(
            SalaryStructure.employee_id == employee_id,
            SalaryStructure.effective_from <= as_of,
            (SalaryStructure.effective_to.is_(None) | (SalaryStructure.effective_to >= as_of)),
        )
        .order_by(SalaryComponent.display_order)
        .all()
    )

    if not structures:
        raise HTTPException(
            status_code=404,
            detail=f"No active salary structure found for employee '{employee_id}' as of {as_of.isoformat()}"
        )

    component_list: list[SalaryComponentAmount] = []
    monthly_gross = Decimal("0.00")

    for s in structures:
        comp_amt = SalaryComponentAmount(
            component_id=s.component.component_id,
            component_code=s.component.component_code,
            component_name=s.component.component_name,
            component_type=s.component.component_type,
            amount=Decimal(str(s.amount)),
            currency=s.currency,
            effective_from=s.effective_from,
            effective_to=s.effective_to,
        )
        component_list.append(comp_amt)
        if s.component.component_type == "EARNING":
            monthly_gross += Decimal(str(s.amount))

    return SalaryStructureOut(
        employee_id=employee_id,
        as_of=as_of,
        monthly_fixed_gross=monthly_gross,
        components=component_list,
    )


def get_revisions(employee_id: str, db: Session) -> list[SalaryRevision]:
    """Retrieves full salary revision history for an employee in reverse chronological order."""
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")

    return (
        db.query(SalaryRevision)
        .filter(SalaryRevision.employee_id == employee_id)
        .order_by(SalaryRevision.effective_date.desc(), SalaryRevision.created_at.desc())
        .all()
    )


def revise_salary(
    employee_id: str,
    data: SalaryRevisionCreate,
    db: Session,
) -> SalaryRevision:
    """Closes old salary structure rows and opens new ones on effective date.
    Performs boundary checks, calculates percentage changes, and preserves audit trail.
    """
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")

    # Fetch latest revision to determine previous gross
    latest_rev = (
        db.query(SalaryRevision)
        .filter(SalaryRevision.employee_id == employee_id)
        .order_by(SalaryRevision.effective_date.desc())
        .first()
    )

    previous_gross = None
    percent_change = None

    if latest_rev:
        if data.effective_date <= latest_rev.effective_date:
            raise HTTPException(
                status_code=422,
                detail=f"Effective date {data.effective_date} must be strictly after the latest revision date ({latest_rev.effective_date})"
            )
        previous_gross = Decimal(str(latest_rev.new_gross))
        if previous_gross > 0:
            diff = data.monthly_fixed_gross - previous_gross
            percent_change = round((diff / previous_gross) * Decimal("100"), 4)

    # Close old open structures: set effective_to = effective_date - 1 day
    closing_date = data.effective_date - timedelta(days=1)
    open_structures = (
        db.query(SalaryStructure)
        .filter(
            SalaryStructure.employee_id == employee_id,
            SalaryStructure.effective_to.is_(None),
        )
        .all()
    )

    for st in open_structures:
        st.effective_to = closing_date

    # Generate revision ID
    rev_count = db.query(SalaryRevision).count() + 1
    revision_id = f"REV{rev_count:05d}"

    new_rev = SalaryRevision(
        revision_id=revision_id,
        employee_id=employee_id,
        effective_date=data.effective_date,
        previous_gross=previous_gross,
        new_gross=data.monthly_fixed_gross,
        percent_change=percent_change,
        reason=data.reason,
        approved_by=data.approved_by,
        notes=data.notes,
    )
    db.add(new_rev)
    db.flush()

    # Calculate standard Indian salary component breakdown
    # Basic = 40%, HRA = 20%, Conv = 1600, Medical = 1250, LTA = 5%, Special = remainder
    gross = data.monthly_fixed_gross
    basic = round(gross * Decimal("0.40"), 2)
    hra = round(gross * Decimal("0.20"), 2)
    conv = Decimal("1600.00")
    medical = Decimal("1250.00")
    lta = round(gross * Decimal("0.05"), 2)
    special = gross - basic - hra - conv - medical - lta

    if special < 0:
        special = Decimal("0.00")
        basic = gross - hra - conv - medical - lta

    component_breakdown = [
        ("SC01", basic),
        ("SC02", hra),
        ("SC03", conv),
        ("SC04", medical),
        ("SC05", special),
        ("SC06", lta),
    ]

    struct_base_count = db.query(SalaryStructure).count()
    for idx, (comp_id, amt) in enumerate(component_breakdown, start=1):
        sid = f"SAL{struct_base_count + idx:06d}"
        new_st = SalaryStructure(
            structure_id=sid,
            employee_id=employee_id,
            component_id=comp_id,
            revision_id=revision_id,
            amount=amt,
            currency="INR",
            effective_from=data.effective_date,
            effective_to=None,
        )
        db.add(new_st)

    db.commit()
    db.refresh(new_rev)
    return new_rev
