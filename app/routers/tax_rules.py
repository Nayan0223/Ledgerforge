from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TaxSlab
from app.schemas import TaxSlabOut, TaxSlabRateUpdate
from app.schemas import PageOut
from app.pagination import page_values
from app.security import Principal, require_roles
from app.services.tax_rules import active_slabs, financial_year_for


router = APIRouter(prefix="/tax-rules", tags=["tax configuration"])


@router.get("/slabs", response_model=PageOut[TaxSlabOut])
def list_tax_slabs(
    as_of: date | None = Query(None),
    regime: str = Query("NEW", min_length=1, max_length=20),
    financial_year: str | None = Query(None, min_length=8, max_length=12),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin", "hr")),
):
    return page_values(active_slabs(db, as_of or date.today(), regime, financial_year), page, size)


@router.patch("/slabs/{slab_id}", response_model=TaxSlabOut)
def update_tax_slab_rate(
    slab_id: str,
    data: TaxSlabRateUpdate,
    db: Session = Depends(get_db),
    _principal: Principal = Depends(require_roles("admin")),
):
    today = date.today()
    if data.effective_from < today:
        raise HTTPException(status_code=422, detail="Tax rule changes cannot be backdated")

    latest = db.query(TaxSlab).filter_by(slab_id=slab_id).order_by(TaxSlab.effective_from.desc()).first()
    if latest is None:
        raise HTTPException(status_code=404, detail="Tax slab not found")
    if financial_year_for(data.effective_from) != latest.financial_year:
        raise HTTPException(status_code=422, detail="Effective date must be within the slab's financial year")
    if db.get(TaxSlab, (slab_id, data.effective_from)) is not None:
        raise HTTPException(status_code=409, detail="A version for this slab and effective date already exists")

    version = TaxSlab(
        slab_id=latest.slab_id,
        effective_from=data.effective_from,
        regime=latest.regime,
        financial_year=latest.financial_year,
        income_from=latest.income_from,
        income_to=latest.income_to,
        rate_percent=data.rate_percent,
        note=data.note if data.note is not None else latest.note,
    )
    db.add(version)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A slab version already exists for that effective date") from exc
    db.refresh(version)
    return version
