from fastapi import APIRouter, Depends, Response

from app.schemas import PayslipOut
from app.security import Principal, get_current_principal, require_payslip_access
from app.services import payslip_service


router = APIRouter(prefix="/payslips", tags=["payslips"])


@router.get("/{employee_id}/{run_id}", response_model=PayslipOut)
def get_payslip(
    employee_id: str,
    run_id: str,
    principal: Principal = Depends(get_current_principal),
):
    require_payslip_access(employee_id, principal)
    return payslip_service.get_payslip(employee_id, run_id)


@router.get("/{employee_id}/{run_id}/pdf", response_class=Response)
def download_payslip_pdf(
    employee_id: str,
    run_id: str,
    principal: Principal = Depends(get_current_principal),
):
    require_payslip_access(employee_id, principal)
    payslip = payslip_service.get_payslip(employee_id, run_id)
    pdf = payslip_service.create_payslip_pdf(payslip)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="payslip_{employee_id}_{run_id}.pdf"'},
    )
