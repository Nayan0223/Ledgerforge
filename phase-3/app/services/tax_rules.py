from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import StatutoryRate, TaxParameter, TaxSlab


def financial_year_for(day: date) -> str:
    start_year = day.year if day.month >= 4 else day.year - 1
    return f"FY{start_year}-{str(start_year + 1)[-2:]}"


def _latest_by(rows, key_fn):
    latest = {}
    for row in sorted(rows, key=lambda item: item.effective_from):
        latest[key_fn(row)] = row
    return latest


def configuration_for(
    db: Session,
    as_of: date,
    regime: str = "NEW",
    financial_year: str | None = None,
) -> dict:
    financial_year = financial_year or financial_year_for(as_of)
    slabs = db.query(TaxSlab).filter(
        TaxSlab.regime == regime.upper(),
        TaxSlab.financial_year == financial_year,
        TaxSlab.effective_from <= as_of,
    ).all()
    active_slabs = _latest_by(slabs, lambda row: row.slab_id)
    if not active_slabs:
        raise HTTPException(status_code=422, detail=f"No {regime} tax slabs configured for {financial_year} on {as_of}")

    params = db.query(TaxParameter).filter(TaxParameter.effective_from <= as_of).all()
    rates = db.query(StatutoryRate).filter(StatutoryRate.effective_from <= as_of).all()
    active_params = _latest_by(params, lambda row: row.parameter)
    active_rates = _latest_by(rates, lambda row: row.parameter)

    return {
        "regime": regime.upper(),
        "financial_year": financial_year,
        "rates": {key: row.value for key, row in active_rates.items()},
        "tax_parameters": {key: row.value for key, row in active_params.items()},
        "slabs": [
            (
                row.income_from,
                row.income_to,
                row.rate_percent / Decimal("100"),
            )
            for row in sorted(active_slabs.values(), key=lambda item: item.income_from)
        ],
    }


def active_slabs(db: Session, as_of: date, regime: str = "NEW", financial_year: str | None = None) -> list[TaxSlab]:
    financial_year = financial_year or financial_year_for(as_of)
    rows = db.query(TaxSlab).filter(
        TaxSlab.regime == regime.upper(),
        TaxSlab.financial_year == financial_year,
        TaxSlab.effective_from <= as_of,
    ).all()
    return sorted(_latest_by(rows, lambda row: row.slab_id).values(), key=lambda item: item.income_from)
