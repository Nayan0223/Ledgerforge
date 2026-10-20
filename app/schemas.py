from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    department_id: str
    department_name: str
    cost_center: str
    description: str | None = None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role_id: str
    role_title: str
    job_family: str
    level: int
    overtime_eligible: str
    grade: str


class EmployeeBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200)
    work_email: EmailStr
    phone: str | None = Field(None, max_length=30)
    department_id: str
    role_id: str
    manager_id: str | None = None
    hire_date: date
    work_location: str = "Bengaluru"
    work_mode: str = "HYBRID"
    employment_type: str = "PERMANENT"
    city: str = "Bengaluru"
    state: str = "Karnataka"

    @field_validator("full_name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("full_name must not be empty")
        return stripped


class EmployeeCreate(EmployeeBase):
    employee_id: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    work_email: EmailStr | None = None
    phone: str | None = None
    department_id: str | None = None
    role_id: str | None = None
    manager_id: str | None = None
    work_location: str | None = None
    work_mode: str | None = None
    employment_status: str | None = None


class EmployeeOut(BaseModel):
    """Public employee payload. Date of birth is never included."""

    model_config = ConfigDict(from_attributes=True)

    employee_id: str
    full_name: str
    work_email: str
    phone: str | None
    department_id: str
    role_id: str
    manager_id: str | None
    hire_date: date
    exit_date: date | None
    employment_status: str
    work_location: str
    work_mode: str
    is_active: bool


class EmployeeListOut(BaseModel):
    items: list[EmployeeOut]
    total: int
    page: int
    size: int
    pages: int


class SalaryComponentAmount(BaseModel):
    component_id: str
    component_code: str
    component_name: str
    component_type: str
    amount: Decimal
    currency: str = "INR"
    effective_from: date
    effective_to: date | None


class SalaryStructureOut(BaseModel):
    employee_id: str
    as_of: date
    monthly_fixed_gross: Decimal
    components: list[SalaryComponentAmount]


class SalaryRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    revision_id: str
    employee_id: str
    effective_date: date
    previous_gross: Decimal | None
    new_gross: Decimal
    percent_change: Decimal | None
    reason: str
    notes: str | None


class SalaryRevisionCreate(BaseModel):
    effective_date: date
    monthly_fixed_gross: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=1, max_length=80)
    notes: str | None = None
    approved_by: str | None = None