from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Department
from ..schemas import DepartmentOut, PageOut
from ..pagination import page_query
router = APIRouter(prefix="/departments", tags=["departments"])
@router.get("", response_model=PageOut[DepartmentOut])
def list_departments(
    page: int = Query(1, ge=1), size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Department).order_by(Department.department_id)
    return page_query(query, page, size)
@router.get("/{department_id}", response_model=DepartmentOut)
def get_department(department_id: str, db: Session = Depends(get_db)):
    d = db.get(Department, department_id)
    if not d: raise HTTPException(404, "Department not found")
    return d
